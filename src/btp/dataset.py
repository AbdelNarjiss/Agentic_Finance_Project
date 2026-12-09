"""Dataset BTP à partir des états consolidés, au format du schéma commun.

Usage : python -m src.btp.dataset
Lit data/raw/btp/<societe>/*_<annee>.pdf, écrit data/processed/btp.csv.

La lecture des pages est celle de src/btp/extracteur.py. Ce module choisit les pages
et dit quelles lignes du rapport composent chaque poste.

Conventions retenues pour comparer les trois sociétés :
- capitaux_propres et resultat_net : ensemble consolidé (minoritaires compris) ;
- resultat_exploitation : avant éléments non courants ;
- ebitda : publié, sinon résultat d'exploitation courant + dotations d'exploitation ;
- dettes_financieres : emprunts et trésorerie passive (découverts) ;
- tresorerie : trésorerie actif, sans les titres de placement ;
- investissements : acquisitions d'immobilisations, en montant positif.
"""

import csv
import hashlib
import json
import re
from pathlib import Path

import pypdfium2

from src.btp.extracteur import extraire_tableau
from src.btp.mapping import _normaliser_texte as normaliser
from src.schemas import LigneFinanciere

SOCIETES = {
    "cimar": "Ciments du Maroc",
    "lafargeholcim": "LafargeHolcim Maroc",
    "tgcc": "TGCC",
}
CACHE = Path("data/processed/cache/btp")
SOURCES = [Path(__file__), Path(__file__).with_name("extracteur.py"),
           Path(__file__).with_name("mapping.py"), Path(__file__).parents[1] / "schemas.py"]

# Un poste = des recettes essayées dans l'ordre. Une recette = des lignes à additionner,
# toutes obligatoires. "|x|" : on additionne la valeur absolue de la ligne x.
BLOCS: dict[str, dict[str, list[list[str]]]] = {
    "actif": {
        "stocks": [["stocks et en-cours"], ["stocks"]],
        "creances_clients": [["creances clients"], ["clients et comptes rattaches"]],
        "tresorerie": [["tresorerie et equivalent de tresorerie"], ["disponibilites"],
                       ["tresorerie"]],
        "total_actif": [["total actif"]],
    },
    "passif": {
        "capitaux_propres": [
            ["total capitaux propres"],
            ["capitaux propres de l'ensemble consolide"],
            ["capitaux propres ( part du groupe )", "interets minoritaires"],
        ],
        "dettes_financieres": [
            ["dettes financieres non courantes", "dettes financieres courantes"],
            ["emprunts et dettes financieres", "tresorerie - passif"],
            ["dettes et emprunts", "tresorerie"],
        ],
        "dettes_fournisseurs": [["dettes fournisseurs courantes"],
                                ["fournisseurs et comptes rattaches"]],
        "total_passif": [["total passif"], ["total du passif"],
                         ["total capitaux propres et passif"]],
    },
    "resultat": {
        "chiffre_affaires": [["chiffre d'affaires"], ["chiffres d'affaires"]],
        "ebitda": [
            ["resultat operationnel avant amortissement"],
            ["resultat d'exploitation courant", "|amortissements et provisions d'exploitation|"],
            ["resultat d'exploitation", "|dotations d'exploitation|"],
        ],
        "resultat_exploitation": [["resultat d'exploitation courant"],
                                  ["resultat operationnel"], ["resultat d'exploitation"]],
        "resultat_net": [["resultat net de l'ensemble consolide"],
                         ["resultat de l'ensemble consolide"], ["resultat net"]],
    },
    "flux": {
        "investissements": [
            ["|acquisition d'immobilisations corporelles, incorporelles et financieres|"],
            ["|acquisition d'immobilisations incorporelles|",
             "|acquisition d'immobilisations corporelles|"],
            ["|acquisitions d'immobilisations, nettes d'impot|"],
            ["|acquisitions d'immobilisations nettes d'impot|"],
        ],
    },
}
ETATS = {"actif": "bilan", "passif": "bilan", "resultat": "compte_de_resultat",
         "flux": "flux_tresorerie"}
# Mots qu'une page doit contenir pour être lue (repérage rapide).
REPERES = {
    "actif": r"total actif",
    "passif": r"total (du |capitaux propres et )?passif",
    "resultat": r"chiffres? d'affaires",
    "flux": r"acquisitions? d'immobilisations",
}


class ExtractionImpossible(Exception):
    """Une information manque : on alerte au lieu de deviner."""


def montants(lignes: list[dict]) -> dict[str, tuple[float, float]]:
    """Libellé normalisé -> (N, N-1). Si un libellé revient, la dernière ligne gagne
    (le sous-total suit le détail)."""
    trouves = {}
    for ligne in lignes:
        valeurs = [v for v in ligne["valeurs"] if v is not None]
        if len(valeurs) == 2:
            trouves[normaliser(ligne["libelle_brut"])] = (valeurs[0], valeurs[1])
    return trouves


def decouper(lignes: list[dict]) -> dict[str, list[dict]]:
    """Sépare l'actif du passif quand les deux bilans sont dans la même zone."""
    fin_actif = next((i for i, l in enumerate(lignes)
                      if normaliser(l["libelle_brut"]) == "total actif"), None)
    if fin_actif is None:
        return {"actif": [], "passif": lignes, "resultat": lignes, "flux": lignes}
    return {"actif": lignes[: fin_actif + 1], "passif": lignes[fin_actif + 1:],
            "resultat": lignes, "flux": lignes}


def composer(recettes: list[list[str]],
             lignes: dict[str, tuple[float, float]]) -> tuple[float, float] | None:
    """Première recette dont toutes les lignes sont présentes."""
    for recette in recettes:
        termes = []
        for libelle in recette:
            valeurs = lignes.get(libelle.strip("|"))
            if valeurs is None:
                break
            termes.append(tuple(map(abs, valeurs)) if libelle.startswith("|") else valeurs)
        else:
            return sum(t[0] for t in termes), sum(t[1] for t in termes)
    return None


def lire_bloc(bloc: str, lignes: list[dict]) -> dict[str, tuple[float, float]] | None:
    """Tous les postes du bloc, ou None s'il en manque un."""
    disponibles = montants(decouper(lignes)[bloc])
    valeurs = {poste: composer(recettes, disponibles) for poste, recettes in BLOCS[bloc].items()}
    return valeurs if all(v is not None for v in valeurs.values()) else None


def annonce_exercice(texte: str, annee: int) -> bool:
    motif = rf"31 decembre {annee}|31[/.]12[/.]{annee}|31-dec-{annee % 100}"
    return re.search(motif, normaliser(texte).replace("a u ", "au ")) is not None


def completer(trouves: dict, candidats: list[str], page: dict) -> None:
    """Ajoute à `trouves` les blocs complets de cette page."""
    zones: dict[int, list[dict]] = {}
    for ligne in page["lignes"]:
        zones.setdefault(ligne["zone"], []).append(ligne)
    for bloc in candidats:
        for lignes in zones.values():
            valeurs = lire_bloc(bloc, lignes)
            if bloc not in trouves and valeurs:
                trouves[bloc] = (page["page"], page["unite"], valeurs)


def trouver_blocs(chemin: Path, annee: int) -> dict[str, tuple[int, str, dict]]:
    """Pour chaque bloc : (page, unité, valeurs), sur la première page complète.

    Un bloc introuvable est retenté sur les mêmes pages, une police à la fois.
    """
    trouves: dict[str, tuple[int, str, dict]] = {}
    vues: list[tuple[list[str], dict]] = []
    rapide = pypdfium2.PdfDocument(chemin)
    try:
        for numero in range(1, len(rapide) + 1):
            apercu = normaliser(rapide[numero - 1].get_textpage().get_text_bounded())
            candidats = [b for b, motif in REPERES.items()
                         if b not in trouves and re.search(motif, apercu)]
            if not candidats:
                continue
            page = extraire_tableau(chemin, numero)
            if page["unite"] is None or not annonce_exercice(page["texte"], annee):
                continue
            completer(trouves, candidats, page)
            vues.append((candidats, page))
            if len(trouves) == len(BLOCS):
                break
    finally:
        rapide.close()
    for candidats, page in vues:
        manquants = [b for b in candidats if b not in trouves]
        for police in page["polices"] if manquants else []:
            completer(trouves, manquants, extraire_tableau(chemin, page["page"], police))
    return trouves


def extraire_rapport(chemin: Path) -> tuple[list[LigneFinanciere], list[str]]:
    """Lignes du schéma (N et N-1) et blocs introuvables."""
    societe, annee = chemin.parent.name, int(chemin.stem.split("_")[-1])
    document = f"{societe}/{chemin.name}"
    blocs = trouver_blocs(chemin, annee)
    lignes = [
        LigneFinanciere(
            societe=SOCIETES.get(societe, societe), secteur="btp",
            exercice=annee - decalage, etat=ETATS[bloc], poste=poste, valeur=valeur,
            unite=unite, document_source=document, page=page,
        )
        for bloc, (page, unite, valeurs) in blocs.items()
        for poste, paire in valeurs.items()
        for decalage, valeur in enumerate(paire)
    ]
    manquants = [f"{document} : bloc « {b} » introuvable" for b in BLOCS if b not in blocs]
    return lignes, manquants


def extraire_avec_cache(chemin: Path,
                        dossier: Path = CACHE) -> tuple[list[LigneFinanciere], list[str]]:
    """extraire_rapport, sauf si ce PDF a déjà été traité par ce même code."""
    empreinte = hashlib.sha256(f"{chemin.parent.name}/{chemin.name}".encode())
    for fichier in [chemin, *SOURCES]:
        empreinte.update(fichier.read_bytes())
    cache = dossier / f"{empreinte.hexdigest()}.json"
    if cache.exists():
        contenu = json.loads(cache.read_text("utf-8"))
        return [LigneFinanciere(**d) for d in contenu["lignes"]], contenu["manquants"]
    lignes, manquants = extraire_rapport(chemin)
    dossier.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"lignes": [l.model_dump() for l in lignes],
                                 "manquants": manquants}), "utf-8")
    return lignes, manquants


def main(racine: Path = Path("data/raw/btp"),
         sortie: Path = Path("data/processed/btp.csv")) -> list[str]:
    lignes, erreurs = [], []
    for chemin in sorted(racine.glob("*/*.pdf")):
        extrait, manquants = extraire_avec_cache(chemin)
        lignes += extrait
        erreurs += manquants
        pages = sorted({(l.etat, l.page) for l in extrait})
        print(f"{chemin} : {len(extrait)} lignes, pages {pages}", flush=True)

    sortie.parent.mkdir(parents=True, exist_ok=True)
    with sortie.open("w", newline="", encoding="utf-8") as fichier:
        ecrivain = csv.DictWriter(fichier, fieldnames=list(LigneFinanciere.model_fields))
        ecrivain.writeheader()
        ecrivain.writerows(l.model_dump() for l in lignes)
    print(f"{len(lignes)} lignes écrites dans {sortie}")
    for erreur in erreurs:
        print("ALERTE :", erreur)
    return erreurs


if __name__ == "__main__":
    main()
