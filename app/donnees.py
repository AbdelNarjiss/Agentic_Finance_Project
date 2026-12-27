"""Lecture des résultats pour l'interface (sans Streamlit, donc testable)."""

import csv
import io
import re
import threading
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from PIL import Image, ImageDraw
from pdfplumber.utils import extract_words

from src.agents.faits import RATIOS, formater, noms
from src.banque.extracteur import dedoublonner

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


# --- chiffre surligné sur la page citée -------------------------------------------

# « 1 401 699 », « (2 768 329) », « - 382 678 », « 95,5 »
NOMBRE = re.compile(r"\(?[-–−]? ?\d{1,3}(?: \d{3})*(?:[.,]\d+)?\)?")
ECART_CELLULE = 0.8  # écart horizontal, en hauteur de texte, entre deux cellules


def charger_dataset(chemin: Path) -> dict[tuple, float]:
    """{(société, exercice, poste, document, page): valeur} du dataset extrait."""
    with chemin.open(encoding="utf-8", newline="") as fichier:
        return {(l["societe"], int(l["exercice"]), l["poste"], l["document_source"],
                 int(l["page"])): float(l["valeur"]) for l in csv.DictReader(fichier)}


def valeur_de(dataset: dict, societe: str, libelle: str, document: str, page: int) -> float | None:
    """Valeur extraite pour une source « poste exercice » ; None si elle n'est pas dans le dataset."""
    poste, _, exercice = libelle.strip().rpartition(" ")
    return dataset.get((societe, int(exercice), poste, document, page)) if exercice.isdigit() else None


def _valeur_ecrite(mots: list[dict]) -> float | None:
    texte = " ".join(m["text"] for m in mots)
    if not NOMBRE.fullmatch(texte):
        return None
    return float(re.sub(r"[()\s\-–−]", "", texte).replace(",", "."))


def _colles(a: dict, b: dict) -> bool:
    return b["x0"] - a["x1"] < ECART_CELLULE * (a["bottom"] - a["top"])


def _prolonge(ligne: list[dict], debut: int, fin: int) -> bool:
    """Vrai si le groupe n'est qu'un morceau d'un nombre plus long (« 1 401 » dans « 1 401 699 »)."""
    apres = fin < len(ligne) and _colles(ligne[fin - 1], ligne[fin])         and re.fullmatch(r"\d{3}(?:[.,]\d+)?\)?", ligne[fin]["text"])
    avant = debut > 0 and _colles(ligne[debut - 1], ligne[debut])         and re.search(r"\d$", ligne[debut - 1]["text"])
    return bool(apres or avant)


def emplacements(chemin: Path, page: int, valeur: float) -> tuple[tuple[float, float], list[tuple]]:
    """((largeur, hauteur) de la page, rectangles (x0, haut, x1, bas) où le chiffre est écrit).

    Le nombre est imprimé en plusieurs mots (« 1 », « 401 », « 699 ») : on regroupe
    les mots voisins d'une même ligne. Le signe n'est pas comparé (parenthèses, tiret).
    """
    with pdfplumber.open(chemin) as pdf:
        feuille = pdf.pages[page - 1]
        taille = (float(feuille.width), float(feuille.height))
        mots = extract_words(dedoublonner(feuille.chars))
    lignes: list[list[dict]] = []
    for mot in sorted(mots, key=lambda m: (m["top"], m["x0"])):
        if lignes and abs(mot["top"] - lignes[-1][0]["top"]) < 3:
            lignes[-1].append(mot)
        else:
            lignes.append([mot])
    trouves = []
    for ligne in lignes:
        ligne.sort(key=lambda m: m["x0"])
        i = 0
        while i < len(ligne):
            for fin in range(min(len(ligne), i + 4), i, -1):  # le plus long d'abord
                groupe = ligne[i:fin]
                collee = all(b["x0"] - a["x1"] < ECART_CELLULE * (a["bottom"] - a["top"])
                             for a, b in zip(groupe, groupe[1:]))
                ecrite = _valeur_ecrite(groupe) if collee else None
                if (ecrite is not None and abs(abs(ecrite) - abs(valeur)) < 1e-6
                        and not _prolonge(ligne, i, fin)):
                    trouves.append((min(m["x0"] for m in groupe), min(m["top"] for m in groupe),
                                    max(m["x1"] for m in groupe), max(m["bottom"] for m in groupe)))
                    i = fin - 1
                    break
            i += 1
    return taille, trouves


def image_page_surlignee(document: str, page: int, valeurs: tuple[float, ...],
                         racine: Path = RAPPORTS) -> tuple[bytes, dict[float, int]]:
    """Page en PNG avec les valeurs entourées ; {valeur : nombre d'occurrences surlignées}."""
    base = image_page(document, page, racine)
    comptes: dict[float, int] = {}
    # image RGB et dessin RGBA : le jaune est mélangé, le chiffre reste lisible
    image = Image.open(io.BytesIO(base)).convert("RGB")
    calque = ImageDraw.Draw(image, "RGBA")
    for valeur in dict.fromkeys(valeurs):
        try:
            taille, zones = emplacements(racine / document, page, valeur)
        except Exception:  # lecture du texte impossible : la page reste affichée sans surlignage
            comptes[valeur] = 0
            continue
        facteur = image.width / taille[0]
        for x0, haut, x1, bas in zones:
            calque.rectangle([x0 * facteur - 3, haut * facteur - 2, x1 * facteur + 3, bas * facteur + 2],
                             fill=(255, 225, 0, 110), outline=(0, 0, 0, 255), width=2)
        comptes[valeur] = len(zones)
    sortie = io.BytesIO()
    image.save(sortie, format="PNG")
    return sortie.getvalue(), comptes
