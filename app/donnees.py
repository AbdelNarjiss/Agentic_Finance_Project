"""Lecture des résultats pour l'interface (sans Streamlit, donc testable)."""

import csv
import io
import re
import threading
from pathlib import Path

import pypdfium2 as pdfium

from src.agents.faits import RATIOS, formater, noms

RATIOS_CSV = Path("data/processed/ratios_banque.csv")
RAPPORTS = Path("data/raw/banque")
# pdfium n'accepte pas les appels simultanés, et Streamlit exécute plusieurs fils :
# sans ce verrou, des clics rapprochés font planter le serveur (0xc000001d).
VERROU_PDF = threading.Lock()


class PageIllisible(Exception):
    """La page citée ne peut pas être affichée."""


def lire_ratios(chemin: Path = RATIOS_CSV) -> list[dict]:
    with chemin.open(encoding="utf-8", newline="") as fichier:
        return list(csv.DictReader(fichier))


def tableau_comparatif(lignes: list[dict], exercice: int) -> list[dict]:
    """Une ligne par ratio, une colonne par société, valeurs mises en forme."""
    valeurs = {(l["ratio"], l["societe"]): l["valeur"] for l in lignes
               if int(l["exercice"]) == exercice}
    societes = sorted({societe for _, societe in valeurs})
    resultat = []
    for ratio, (libelle, *_) in RATIOS.items():
        if any((ratio, s) in valeurs for s in societes):
            rang = {"Ratio": libelle}
            for societe in societes:
                valeur = valeurs.get((ratio, societe))
                rang[noms(societe)[0]] = formater(float(valeur), ratio) if valeur else "n.d."
            resultat.append(rang)
    return resultat


def sources_de(texte: str) -> list[tuple[str, str, int]]:
    """'poste 2025 : CIH/2025.pdf p.25 | ...' -> [(poste 2025, CIH/2025.pdf, 25), ...]."""
    return [(libelle.strip(), document, int(page)) for libelle, document, page
            in re.findall(r"([^|:]+):\s*(\S+\.pdf) p\.(\d+)", texte)]


def image_page(document: str, page: int, racine: Path = RAPPORTS) -> bytes:
    """Image PNG de la page citée ; PageIllisible avec un message clair sinon."""
    chemin = racine / document
    if not chemin.exists():
        raise PageIllisible(f"Le rapport {document} n'est pas sur cette machine.")
    try:
        with VERROU_PDF:
            pdf = pdfium.PdfDocument(chemin)
            try:
                if not 1 <= page <= len(pdf):
                    raise PageIllisible(f"La page {page} n'existe pas dans {document}.")
                feuille = pdf[page - 1]
                image = feuille.render(scale=2)
                # copie en PNG avant fermeture : l'image partage la mémoire de pdfium
                sortie = io.BytesIO()
                image.to_pil().save(sortie, format="PNG")
                image.close()
                feuille.close()
            finally:
                pdf.close()
    except PageIllisible:
        raise
    except Exception as erreur:  # fichier abîmé, erreur interne de pdfium...
        raise PageIllisible(f"Impossible d'afficher la page {page} de {document} "
                            f"({type(erreur).__name__}).") from erreur
    return sortie.getvalue()
