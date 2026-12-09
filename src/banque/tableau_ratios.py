"""Tableau des ratios bancaires avec leurs sources.

Usage : python -m src.banque.tableau_ratios
Lit data/processed/banque.csv, écrit data/processed/ratios_banque.csv.

Tous les chiffres d'un ratio de l'exercice N viennent du rapport N (y compris
le PNB N-1, pour comparer sur la même base).
"""

import csv
from dataclasses import dataclass
from pathlib import Path

from src.banque import ratios
from src.schemas import LigneFinanciere

DONNEES = Path("data/processed/banque.csv")
SORTIE = Path("data/processed/ratios_banque.csv")

# ratio -> (fonction, entrées dans l'ordre des paramètres : (poste, décalage d'année))
DEFINITIONS = {
    "croissance_pnb": (ratios.croissance_pnb,
                       [("produit_net_bancaire", 0), ("produit_net_bancaire", -1)]),
    "credits_sur_depots": (ratios.credits_sur_depots,
                           [("creances_clientele", 0), ("depots_clientele", 0)]),
    "cout_du_risque_sur_creances": (ratios.cout_du_risque_sur_creances,
                                    [("cout_du_risque", 0), ("creances_clientele", 0)]),
    "roe": (ratios.roe, [("resultat_net", 0), ("capitaux_propres", 0)]),
    "roa": (ratios.roa, [("resultat_net", 0), ("total_actif", 0)]),
}


@dataclass(frozen=True)
class LigneRatio:
    societe: str
    exercice: int
    ratio: str
    valeur: float | None  # proportion ; None si non calculable
    sources: tuple[LigneFinanciere, ...]  # les chiffres utilisés
    manquants: tuple[str, ...] = ()


def calculer_tableau(lignes: list[LigneFinanciere],
                     definitions: dict = DEFINITIONS) -> list[LigneRatio]:
    """Ratios de chaque exercice pour lequel on a le rapport."""
    rapports: dict[tuple[str, int], dict[tuple[str, int], LigneFinanciere]] = {}
    for ligne in lignes:
        # le nom du fichier finit par l'année : 2025.pdf, TGCC_RFA_2025.pdf
        annee = int(Path(ligne.document_source).stem[-4:])
        rapport = rapports.setdefault((ligne.societe, annee), {})
        rapport[(ligne.poste, ligne.exercice - annee)] = ligne

    tableau = []
    for (societe, annee), chiffres in sorted(rapports.items()):
        for nom, (fonction, entrees) in definitions.items():
            sources = tuple(chiffres[e] for e in entrees if e in chiffres)
            manquants = tuple(
                f"{poste} {annee + decalage}"
                for poste, decalage in entrees if (poste, decalage) not in chiffres
            )
            if len({s.unite for s in sources}) > 1:
                raise ValueError(f"{societe} {annee} {nom} : unités mélangées")
            valeur = None if manquants else fonction(*(s.valeur for s in sources))
            tableau.append(LigneRatio(societe, annee, nom, valeur, sources, manquants))
    return tableau


def citer(ligne: LigneRatio) -> str:
    """Sources lisibles : poste, exercice, document et page."""
    return " | ".join(
        f"{s.poste} {s.exercice} : {s.document_source} p.{s.page}" for s in ligne.sources
    )


def lire_donnees(chemin: Path = DONNEES) -> list[LigneFinanciere]:
    with chemin.open(encoding="utf-8", newline="") as fichier:
        return [LigneFinanciere(**ligne) for ligne in csv.DictReader(fichier)]


def main(donnees: Path = DONNEES, sortie: Path = SORTIE) -> None:
    tableau = calculer_tableau(lire_donnees(donnees))
    with sortie.open("w", encoding="utf-8", newline="") as fichier:
        ecrivain = csv.writer(fichier)
        ecrivain.writerow(["societe", "secteur", "exercice", "ratio", "valeur", "sources"])
        for r in tableau:
            valeur = "" if r.valeur is None else r.valeur
            ecrivain.writerow([r.societe, "banque", r.exercice, r.ratio, valeur, citer(r)])
    print(f"{len(tableau)} ratios écrits dans {sortie}")
    for r in tableau:
        if r.valeur is None:
            detail = ", ".join(r.manquants) or "dénominateur nul"
            print(f"ALERTE : {r.societe} {r.exercice} {r.ratio} non calculé ({detail})")


if __name__ == "__main__":
    main()
