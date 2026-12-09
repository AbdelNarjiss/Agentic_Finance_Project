"""Tableau des ratios BTP avec leurs sources.

Usage : python -m src.btp.tableau_ratios
Lit data/processed/btp.csv, écrit data/processed/ratios_btp.csv, au même format que
les ratios bancaires. Rien n'est écrit si le dataset a un écart de cohérence.
"""

import csv
from pathlib import Path

from src.banque.tableau_ratios import LigneRatio, calculer_tableau, citer, lire_donnees
from src.btp import ratios
from src.btp.coherence import verifier_coherence_dataset

DONNEES = Path("data/processed/btp.csv")
SORTIE = Path("data/processed/ratios_btp.csv")


def _bfr_en_jours(creances: float, stocks: float, fournisseurs: float, ca: float) -> float | None:
    return ratios.bfr_jours_ca(creances, stocks, fournisseurs, ca)["bfr_jours_ca"]


# ratio -> (fonction, entrées dans l'ordre des paramètres : (poste, décalage d'année))
DEFINITIONS = {
    "croissance_ca": (ratios.croissance_ca, [("chiffre_affaires", 0), ("chiffre_affaires", -1)]),
    "marge_ebitda": (ratios.marge_ebitda, [("ebitda", 0), ("chiffre_affaires", 0)]),
    "marge_nette": (ratios.marge_nette, [("resultat_net", 0), ("chiffre_affaires", 0)]),
    "roe": (ratios.roe, [("resultat_net", 0), ("capitaux_propres", 0)]),
    "gearing": (ratios.gearing,
                [("dettes_financieres", 0), ("tresorerie", 0), ("capitaux_propres", 0)]),
    "bfr_jours_ca": (_bfr_en_jours,
                     [("creances_clients", 0), ("stocks", 0), ("dettes_fournisseurs", 0),
                      ("chiffre_affaires", 0)]),
}


def calculer(lignes: list) -> list[LigneRatio]:
    return calculer_tableau(lignes, DEFINITIONS)


def main(donnees: Path = DONNEES, sortie: Path = SORTIE) -> list[str]:
    lignes = lire_donnees(donnees)
    erreurs = [f"{e['societe']} {e['exercice']} : {e['message']}"
               for e in verifier_coherence_dataset(lignes)]
    if not erreurs:
        tableau = calculer(lignes)
        with sortie.open("w", encoding="utf-8", newline="") as fichier:
            ecrivain = csv.writer(fichier)
            ecrivain.writerow(["societe", "secteur", "exercice", "ratio", "valeur", "sources"])
            for r in tableau:
                valeur = "" if r.valeur is None else r.valeur
                ecrivain.writerow([r.societe, "btp", r.exercice, r.ratio, valeur, citer(r)])
        print(f"{len(tableau)} ratios écrits dans {sortie}")
        erreurs = [f"{r.societe} {r.exercice} {r.ratio} non calculé "
                   f"({', '.join(r.manquants) or 'dénominateur nul'})"
                   for r in tableau if r.valeur is None]
    for erreur in erreurs:
        print("ALERTE :", erreur)
    return erreurs


if __name__ == "__main__":
    main()
