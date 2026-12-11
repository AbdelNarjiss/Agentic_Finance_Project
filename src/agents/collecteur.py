"""Collecteur : récupère les rapports publics listés dans data/sources_*.md.

Usage : python -m src.agents.collecteur [--secteur banque|btp|tous]   (banque par défaut)
Il ne télécharge que les adresses de la liste, une à la fois, n'explore aucun
site et n'écrase jamais un fichier existant. Un PDF déjà présent n'est pas
retéléchargé. Code déterministe, sans LLM.
"""

import re
import sys
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SOURCES = Path("data/sources_banque.md")
LISTES = {"banque": SOURCES, "btp": Path("data/sources_btp.md")}
ESSAIS_MAX = 3
PAUSE = 2  # secondes entre deux requêtes
# | société | exercice | data/raw/....pdf | taille en octets | https://... |
LIGNE = re.compile(
    r"^\|\s*([^|]+?)\s*\|\s*(\d{4})\s*\|\s*(data/raw/[\w./-]+\.pdf)\s*\|"
    r"\s*([\d\s  ]+?)\s*\|\s*(https://\S+?)\s*\|\s*$")


@dataclass(frozen=True)
class Source:
    societe: str
    exercice: int
    fichier: str  # chemin relatif à la racine du projet
    taille: int
    url: str


def lire_sources(liste: Path = SOURCES) -> list[Source]:
    sources = []
    for ligne in liste.read_text(encoding="utf-8").splitlines():
        trouve = LIGNE.match(ligne)
        if trouve:
            societe, exercice, fichier, taille, url = trouve.groups()
            if ".." in fichier:
                raise ValueError(f"chemin refusé : {fichier}")
            sources.append(Source(societe, int(exercice), fichier,
                                  int(re.sub(r"\D", "", taille)), url))
    if not sources:
        raise ValueError(f"aucune source lisible dans {liste}")
    return sources


def telecharger(url: str) -> bytes:
    requete = urllib.request.Request(url, headers={"User-Agent": "collecteur-rapports"})
    with urllib.request.urlopen(requete, timeout=120) as reponse:
        return reponse.read()


def _controler(contenu: bytes, source: Source) -> None:
    if not contenu.startswith(b"%PDF"):
        raise ValueError("le fichier reçu n'est pas un PDF")
    if len(contenu) != source.taille:
        raise ValueError(f"{len(contenu)} octets reçus au lieu de {source.taille}")


def collecter(sources: list[Source], racine: Path = Path("."),
              telecharger: Callable[[str], bytes] = telecharger,
              attendre: Callable[[float], None] = time.sleep) -> tuple[list[str], list[str]]:
    """(fichiers téléchargés, alertes). Sans alerte, tous les rapports sont là."""
    nouveaux, alertes = [], []
    for source in sources:
        chemin = racine / source.fichier
        if chemin.exists():
            if chemin.stat().st_size != source.taille:
                alertes.append(f"{source.fichier} : taille différente de la source notée, "
                               "fichier conservé, à vérifier")
            continue
        for essai in range(1, ESSAIS_MAX + 1):
            attendre(PAUSE * essai)
            try:
                contenu = telecharger(source.url)
                _controler(contenu, source)
            except (OSError, ValueError) as erreur:
                if essai == ESSAIS_MAX:
                    alertes.append(f"{source.fichier} : {ESSAIS_MAX} échecs ({erreur})")
                continue
            chemin.parent.mkdir(parents=True, exist_ok=True)
            partiel = chemin.with_suffix(".partiel")  # jamais de PDF à moitié écrit
            partiel.write_bytes(contenu)
            partiel.replace(chemin)
            nouveaux.append(source.fichier)
            break
    return nouveaux, alertes


def lancer(liste: Path = SOURCES, societes: list[str] | None = None) -> list[str]:
    """Collecte les rapports de la liste et retourne les alertes.

    Avec `societes`, seuls les rapports de ces sociétés sont téléchargés.
    """
    sources = lire_sources(liste)
    alertes = []
    if societes:
        connues = {s.societe for s in sources}
        alertes = [f"{societe} : aucun rapport dans {liste.name}"
                   for societe in societes if societe not in connues]
        sources = [s for s in sources if s.societe in societes]
    nouveaux, alertes_collecte = collecter(sources)
    print(f"Collecte : {len(sources)} rapports listés, {len(nouveaux)} téléchargés")
    return alertes + alertes_collecte


def listes_a_collecter(secteur: str = "banque") -> list[Path]:
    """Listes d'adresses du secteur demandé ; « tous » donne celles des deux secteurs."""
    if secteur == "tous":
        return list(LISTES.values())
    if secteur not in LISTES:
        raise ValueError(f"secteur inconnu : {secteur} (banque, btp ou tous)")
    return [LISTES[secteur]]


def main(arguments: list[str] | None = None) -> int:
    """Ligne de commande : retourne 1 s'il y a une alerte, 0 sinon."""
    import argparse

    analyseur = argparse.ArgumentParser(description="Téléchargement des rapports publics")
    analyseur.add_argument("--secteur", choices=[*LISTES, "tous"], default="banque")
    options = analyseur.parse_args(arguments)
    problemes: list[str] = []
    for liste in listes_a_collecter(options.secteur):
        problemes += lancer(liste)
    for probleme in problemes:
        print("ALERTE :", probleme)
    return 1 if problemes else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
