"""Extraction des états consolidés IFRS d'un rapport financier bancaire.

Usage : python -m src.banque.extracteur
Lit data/raw/banque/<BANQUE>/<annee>.pdf, écrit data/processed/banque.csv.

pypdfium2 (rapide) repère les pages candidates ; pdfplumber (précis) n'analyse
que celles-ci. Le résultat de chaque PDF est mis en cache.
"""

import csv
import hashlib
import json
import re
from pathlib import Path

import pdfplumber
import pypdfium2
from pdfplumber.utils import extract_text, extract_words

from src.banque.mapping import (
    DERNIERE_OCCURRENCE,
    LIBELLES,
    detecter_exercice,
    detecter_unite,
    simplifier,
    trouver_valeurs,
)
from src.schemas import LigneFinanciere

SOCIETES = {
    "BCP": "Banque Centrale Populaire",
    "CDM": "Crédit du Maroc",
    "CIH": "CIH Bank",
}
# Écart horizontal (en proportion de la hauteur du texte) entre deux cellules.
ECART_RELATIF = 0.8
CACHE = Path("data/processed/cache")
# Fichiers dont une modification invalide le cache.
SOURCES = [Path(__file__), Path(__file__).with_name("mapping.py"),
           Path(__file__).parents[1] / "schemas.py"]


class ExtractionImpossible(Exception):
    """Une information manque : on alerte au lieu de deviner."""


def dedoublonner(caracteres: list[dict], tolerance: float = 1.0) -> list[dict]:
    """Retire les lettres imprimées deux fois au même endroit (faux gras).

    Même rôle que pdfplumber.dedupe_chars, mais en temps linéaire.
    """
    vus: dict[tuple, list[dict]] = {}
    gardes = []
    for c in caracteres:
        x, y = int(c["x0"] // tolerance), int(c["top"] // tolerance)
        cle = (c["text"], c.get("fontname"))
        doublon = any(
            abs(c["x0"] - autre["x0"]) <= tolerance
            and abs(c["top"] - autre["top"]) <= tolerance
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            for autre in vus.get((*cle, x + dx, y + dy), ())
        )
        if not doublon:
            vus.setdefault((*cle, x, y), []).append(c)
            gardes.append(c)
    return gardes


def regrouper(mots: list[dict]) -> list[list[str]]:
    """Regroupe les mots de pdfplumber en lignes, puis en cellules."""
    rangees: list[list[dict]] = []
    for mot in sorted(mots, key=lambda m: (m["top"], m["x0"])):
        if rangees and abs(mot["top"] - rangees[-1][0]["top"]) < 3:
            rangees[-1].append(mot)
        else:
            rangees.append([mot])

    lignes = []
    for rangee in rangees:
        cellules: list[str] = []
        fin = None
        for mot in sorted(rangee, key=lambda m: m["x0"]):
            seuil = ECART_RELATIF * (mot["bottom"] - mot["top"])
            if fin is not None and mot["x0"] - fin < seuil:
                cellules[-1] += " " + mot["text"]
            else:
                cellules.append(mot["text"])
            fin = mot["x1"]
        lignes.append(cellules)
    return lignes


def est_candidate(texte: str, libelles: dict[str, str]) -> bool:
    """Vrai si tous les libellés de l'état apparaissent dans le texte de la page."""
    resume = simplifier(texte)
    return all(re.search(motif, resume) for motif in libelles.values())


def trouver_etats(chemin: Path) -> dict[str, tuple[int, str, dict]]:
    """Pour chaque état : (page, texte de la page, valeurs par poste).

    La page retenue est la première (numérotée à partir de 1) qui contient tous
    les postes de l'état avec une unité identifiable.
    """
    trouves: dict[str, tuple[int, str, dict]] = {}
    rapide = pypdfium2.PdfDocument(chemin)
    try:
        with pdfplumber.open(chemin) as pdf:
            for numero in range(1, len(rapide) + 1):
                apercu = rapide[numero - 1].get_textpage().get_text_bounded()
                candidats = [
                    etat for etat, libelles in LIBELLES.items()
                    if etat not in trouves and est_candidate(apercu, libelles)
                ]
                if not candidats:
                    continue
                caracteres = dedoublonner(pdf.pages[numero - 1].chars)
                texte = extract_text(caracteres)
                if detecter_unite(texte) is None:
                    continue
                lignes = regrouper(extract_words(caracteres))
                for etat in candidats:
                    valeurs = {p: trouver_valeurs(lignes, m, p in DERNIERE_OCCURRENCE)
                               for p, m in LIBELLES[etat].items()}
                    if all(valeurs.values()):
                        trouves[etat] = (numero, texte, valeurs)
                if len(trouves) == len(LIBELLES):
                    break
    finally:
        rapide.close()
    return trouves


def extraire_rapport(chemin: Path) -> list[LigneFinanciere]:
    """Lignes du schéma pour l'exercice du rapport et l'exercice précédent."""
    banque, annee = chemin.parent.name, int(chemin.stem)
    document = f"{banque}/{chemin.name}"
    resultat = []
    etats = trouver_etats(chemin)
    manquants = set(LIBELLES) - set(etats)
    if manquants:
        raise ExtractionImpossible(f"{document} : état(s) introuvable(s) {manquants}")
    for etat, (page, texte, valeurs) in etats.items():
        exercice = detecter_exercice(texte)
        if exercice != annee:
            raise ExtractionImpossible(
                f"{document} p.{page} : la page annonce {exercice}, le fichier {annee}"
            )
        for poste, montants in valeurs.items():
            for decalage, montant in enumerate(montants):  # N puis N-1
                resultat.append(LigneFinanciere(
                    societe=SOCIETES.get(banque, banque),
                    secteur="banque",
                    exercice=exercice - decalage,
                    etat=etat,
                    poste=poste,
                    valeur=montant,
                    unite=detecter_unite(texte),
                    document_source=document,
                    page=page,
                ))
    return resultat


def extraire_avec_cache(chemin: Path, dossier: Path = CACHE) -> list[LigneFinanciere]:
    """extraire_rapport, sauf si ce PDF a déjà été traité par ce même code."""
    empreinte = hashlib.sha256(f"{chemin.parent.name}/{chemin.name}".encode())
    for fichier in [chemin, *SOURCES]:
        empreinte.update(fichier.read_bytes())
    cache = dossier / f"{empreinte.hexdigest()}.json"
    if cache.exists():
        return [LigneFinanciere(**d) for d in json.loads(cache.read_text("utf-8"))]
    lignes = extraire_rapport(chemin)
    dossier.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps([ligne.model_dump() for ligne in lignes]), "utf-8")
    return lignes


def main(racine: Path = Path("data/raw/banque"),
         sortie: Path = Path("data/processed/banque.csv")) -> list[str]:
    lignes, erreurs = [], []
    for chemin in sorted(racine.glob("*/*.pdf")):
        try:
            extrait = extraire_avec_cache(chemin)
        except ExtractionImpossible as erreur:
            erreurs.append(str(erreur))
            continue
        lignes += extrait
        pages = sorted({(ligne.etat, ligne.page) for ligne in extrait})
        print(f"{chemin} : {len(extrait)} lignes, pages {pages}", flush=True)

    sortie.parent.mkdir(parents=True, exist_ok=True)
    with sortie.open("w", newline="", encoding="utf-8") as fichier:
        ecrivain = csv.DictWriter(fichier, fieldnames=list(LigneFinanciere.model_fields))
        ecrivain.writeheader()
        ecrivain.writerows(ligne.model_dump() for ligne in lignes)
    print(f"{len(lignes)} lignes écrites dans {sortie}")
    for erreur in erreurs:
        print("ALERTE :", erreur)
    return erreurs


if __name__ == "__main__":
    main()
