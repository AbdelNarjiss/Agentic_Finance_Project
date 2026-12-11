"""Fiche d'une société : chiffres clés, ratios, rangs et points de vigilance.

Tout est calculé par le code à partir du dataset extrait et du tableau des ratios ;
aucun appel au LLM, aucun jugement (pas de « solide » ni de « fragile »).
Sans Streamlit, donc testable.
"""

import csv
from pathlib import Path

from src.agents.faits import RATIOS, formater, noms

# postes affichés en grand : ceux du dataset les plus parlants pour chaque secteur
POSTES_CLES = {
    "banque": ("produit_net_bancaire", "resultat_net", "capitaux_propres"),
    "btp": ("chiffre_affaires", "resultat_net", "capitaux_propres"),
}
LIBELLES = {
    "produit_net_bancaire": "Produit net bancaire", "chiffre_affaires": "Chiffre d'affaires",
    "resultat_net": "Résultat net", "capitaux_propres": "Capitaux propres",
}
UNITES = {"milliers_MAD": "milliers de MAD", "millions_MAD": "millions de MAD", "MAD": "MAD"}
RANG_MIN = 3  # un rang sur deux sociétés ne dit presque rien


def lire_dataset(chemin: Path) -> list[dict]:
    with chemin.open(encoding="utf-8", newline="") as fichier:
        return list(csv.DictReader(fichier))


def nombre(valeur: float) -> str:
    """1401699.0 -> '1 401 699', avec un vrai signe moins."""
    texte = f"{abs(valeur):,.0f}".replace(",", " ")
    return f"−{texte}" if valeur < 0 else texte


def pourcentage(valeur: float) -> str:
    return f"{valeur * 100:+.1f} %".replace(".", ",").replace("-", "−")


def points(ecart: float) -> str:
    return f"{ecart:+.1f} points".replace(".", ",").replace("-", "−")


def _du_rapport(lignes: list[dict], societe: str, poste: str, annee: int) -> dict | None:
    """Valeur de l'exercice tirée du rapport de cet exercice (convention des ratios)."""
    for ligne in lignes:
        if (ligne["societe"] == societe and ligne["poste"] == poste
                and int(ligne["exercice"]) == annee
                and Path(ligne["document_source"]).stem.endswith(str(annee))):
            return ligne
    return None


def chiffres_cles(lignes: list[dict], secteur: str, societe: str, exercice: int,
                  avec_precedent: bool = True) -> list[dict]:
    """Un dict par poste clé : valeur N, valeur N-1, variation calculée, sources."""
    resultat = []
    for poste in POSTES_CLES[secteur]:
        actuel = _du_rapport(lignes, societe, poste, exercice)
        if actuel is None:
            continue
        avant = _du_rapport(lignes, societe, poste, exercice - 1) if avec_precedent else None
        valeur = float(actuel["valeur"])
        precedent = float(avant["valeur"]) if avant else None
        variation = (valeur - precedent) / abs(precedent) if precedent else None
        resultat.append({
            "poste": poste, "libelle": LIBELLES[poste], "unite": UNITES.get(actuel["unite"],
                                                                           actuel["unite"]),
            "valeur": valeur, "precedent": precedent, "variation": variation,
            "source": (actuel["document_source"], int(actuel["page"])),
            "source_precedent": ((avant["document_source"], int(avant["page"]))
                                 if avant else None),
        })
    return resultat


def rangs(lignes_ratios: list[dict], societes: list[str], exercice: int) -> dict[str, dict]:
    """{ratio : {société : (rang, total)}} du plus élevé au plus bas ; vide sous RANG_MIN sociétés."""
    resultat: dict[str, dict] = {}
    for ratio in RATIOS:
        valeurs = {l["societe"]: float(l["valeur"]) for l in lignes_ratios
                   if l["ratio"] == ratio and int(l["exercice"]) == exercice
                   and l["societe"] in societes and l["valeur"] not in ("", None)}
        if len(valeurs) >= RANG_MIN:
            ordre = sorted(valeurs, key=valeurs.get, reverse=True)
            resultat[ratio] = {s: (ordre.index(s) + 1, len(ordre)) for s in ordre}
    return resultat


def tableau_ratios(lignes_ratios: list[dict], societe: str, exercice: int,
                   rang: dict[str, dict], avec_precedent: bool = True) -> list[dict]:
    """Une ligne par ratio : valeurs N-1 et N affichées, rang éventuel."""
    valeurs = {(l["ratio"], int(l["exercice"])): l for l in lignes_ratios
               if l["societe"] == societe and l["valeur"] not in ("", None)}
    lignes = []
    for ratio, (libelle, *_) in RATIOS.items():
        actuel = valeurs.get((ratio, exercice))
        if actuel is None:
            continue
        avant = valeurs.get((ratio, exercice - 1)) if avec_precedent else None
        position = rang.get(ratio, {}).get(societe)
        lignes.append({
            "ratio": ratio, "libelle": libelle,
            "precedent": formater(float(avant["valeur"]), ratio) if avant else None,
            "valeur": formater(float(actuel["valeur"]), ratio),
            "rang": (f"{'1er' if position[0] == 1 else str(position[0]) + 'e'} sur {position[1]}"
                     if position else None),
            "sources": actuel["sources"],
        })
    return lignes


def phrases(lignes_ratios: list[dict], societe: str, exercice: int, rang: dict[str, dict],
            avec_precedent: bool = True) -> list[str]:
    """Constats chiffrés écrits par le code : rangs extrêmes, plus fortes variations."""
    nom = noms(societe)[0]
    resultat = []
    en_tete = [RATIOS[r][0] for r, p in rang.items() if p.get(societe, (0,))[0] == 1]
    en_queue = [RATIOS[r][0] for r, p in rang.items()
                if societe in p and p[societe][0] == p[societe][1]]
    if en_tete:
        resultat.append(f"{nom} a la valeur la plus élevée de l'échantillon pour : "
                        + ", ".join(en_tete) + ".")
    if en_queue:
        resultat.append(f"{nom} a la valeur la plus basse de l'échantillon pour : "
                        + ", ".join(en_queue) + ".")
    if avec_precedent:
        valeurs = {(l["ratio"], int(l["exercice"])): float(l["valeur"]) for l in lignes_ratios
                   if l["societe"] == societe and l["valeur"] not in ("", None)}
        ecarts = {r: (valeurs[r, exercice] - valeurs[r, exercice - 1]) * 100
                  for r, (_, genre, *_) in RATIOS.items()
                  if genre == "pourcent" and (r, exercice) in valeurs
                  and (r, exercice - 1) in valeurs}
        if ecarts:
            haut, bas = max(ecarts, key=ecarts.get), min(ecarts, key=ecarts.get)
            if ecarts[haut] > 0:
                resultat.append(f"Plus forte hausse entre {exercice - 1} et {exercice} : "
                                f"{RATIOS[haut][0]}, {points(ecarts[haut])}.")
            if ecarts[bas] < 0:
                resultat.append(f"Plus forte baisse entre {exercice - 1} et {exercice} : "
                                f"{RATIOS[bas][0]}, {points(ecarts[bas])}.")
    return resultat


def vigilance(precautions: tuple, societe: str) -> list[str]:
    """Précautions écrites dans secteurs.py qui concernent cette société."""
    return [texte for cible, texte in precautions if cible is None or cible == societe]
