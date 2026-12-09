"""Données des graphiques comparatifs (sans Streamlit ni reportlab, donc testable)."""

from src.agents.faits import RATIOS, noms

UNITES = {"pourcent": "%", "jours": "jours", "multiple": "x"}


def echelle(ratio: str, valeur: float) -> float:
    """Valeur à tracer : les proportions sont tracées en pourcentage."""
    return valeur * 100 if RATIOS[ratio][1] == "pourcent" else valeur


def series(lignes: list[dict], exercice: int, avec_precedent: bool) -> list[dict]:
    """Un graphique par ratio : {ratio, titre, unite, valeurs : {société : {année : valeur}}}.

    `lignes` : lignes du tableau des ratios (societe, exercice, ratio, valeur).
    Sans `avec_precedent`, seul l'exercice demandé est tracé.
    """
    annees = {exercice - 1, exercice} if avec_precedent else {exercice}
    graphiques = []
    for ratio, (libelle, genre, *_) in RATIOS.items():
        valeurs: dict[str, dict[int, float]] = {}
        for ligne in lignes:
            annee = int(ligne["exercice"])
            if ligne["ratio"] == ratio and annee in annees and ligne["valeur"] not in ("", None):
                valeurs.setdefault(noms(ligne["societe"])[0], {})[annee] = echelle(
                    ratio, float(ligne["valeur"]))
        if any(exercice in v for v in valeurs.values()):
            graphiques.append({"ratio": ratio, "titre": libelle, "unite": UNITES[genre],
                               "annees": sorted(annees), "valeurs": valeurs})
    return graphiques
