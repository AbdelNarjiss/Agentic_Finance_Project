"""Échantillon à vérifier à l'œil dans les PDF, puis calcul de la précision.

python -m src.banque.echantillon            tire 10 lignes (ajouter un nombre pour changer)
python -m src.banque.echantillon precision  calcule la précision après vérification
"""

import csv
import random
import sys
from collections import Counter
from pathlib import Path

DONNEES = Path("data/processed/banque.csv")
ECHANTILLON = Path("data/processed/echantillon_banque.csv")
COLONNES = ["societe", "exercice", "poste", "valeur", "unite",
            "document_source", "page", "colonne", "verdict", "cause"]
# Graine fixe : on retombe toujours sur les mêmes lignes.
GRAINE = 36


def tirer(lignes: list[dict], taille: int, graine: int = GRAINE) -> list[dict]:
    """Tirage au hasard équilibré, trié par document et page.

    À chaque tour on prend, parmi les lignes mélangées, celle dont la banque,
    puis le poste, le document et la colonne (N / N-1) sont les moins servis.
    """
    if taille > len(lignes):
        raise ValueError(f"{taille} lignes demandées, {len(lignes)} disponibles")
    restantes = []
    for ligne in lignes:
        annee_document = int(Path(ligne["document_source"]).stem)
        colonne = "N" if int(ligne["exercice"]) == annee_document else "N-1"
        restantes.append({**ligne, "colonne": colonne, "verdict": "", "cause": ""})
    random.Random(graine).shuffle(restantes)

    criteres = ("societe", "poste", "document_source", "colonne")
    deja = {critere: Counter() for critere in criteres}
    choisies = []
    while len(choisies) < taille:
        # min garde la première en cas d'égalité : le mélange départage
        ligne = min(restantes, key=lambda r: [deja[c][r[c]] for c in criteres])
        restantes.remove(ligne)
        choisies.append(ligne)
        for critere in criteres:
            deja[critere][ligne[critere]] += 1
    return sorted(choisies, key=lambda r: (r["document_source"], int(r["page"]), r["poste"]))


def precision(verdicts: list[str]) -> float:
    """Part des verdicts « bon » ; refuse un verdict vide ou inconnu."""
    propres = [v.strip().lower() for v in verdicts]
    if not propres or any(v not in ("bon", "faux") for v in propres):
        raise ValueError("chaque ligne doit avoir un verdict « bon » ou « faux »")
    return propres.count("bon") / len(propres)


def ecrire(taille: int, donnees: Path = DONNEES, sortie: Path = ECHANTILLON) -> None:
    """Crée le fichier à remplir, sans jamais écraser un fichier existant."""
    if sortie.exists():
        sys.exit(f"{sortie} existe déjà : renomme-le ou supprime-le avant de retirer.")
    with donnees.open(encoding="utf-8", newline="") as fichier:
        lignes = list(csv.DictReader(fichier))
    # point-virgule et BOM : ouverture directe dans Excel en français
    with sortie.open("w", encoding="utf-8-sig", newline="") as fichier:
        ecrivain = csv.DictWriter(fichier, COLONNES, delimiter=";", extrasaction="ignore")
        ecrivain.writeheader()
        ecrivain.writerows(tirer(lignes, taille))
    print(f"{taille} lignes à vérifier dans {sortie}")


def mesurer(fichier_rempli: Path = ECHANTILLON) -> None:
    with fichier_rempli.open(encoding="utf-8-sig", newline="") as fichier:
        lignes = list(csv.DictReader(fichier, delimiter=";"))
    try:
        taux = precision([ligne["verdict"] for ligne in lignes])
    except ValueError as erreur:
        sys.exit(f"Impossible de calculer : {erreur}.")
    print(f"Précision : {taux:.0%} sur {len(lignes)} valeurs vérifiées à la main")


if __name__ == "__main__":
    if sys.argv[1:] == ["precision"]:
        mesurer()
    else:
        ecrire(int(sys.argv[1]) if sys.argv[1:] else 10)
