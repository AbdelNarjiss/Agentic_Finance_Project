from pathlib import Path
from typing import Any
import pdfplumber
from pdfplumber.utils import extract_text, extract_words

from src.banque.extracteur import dedoublonner, regrouper
from src.btp.mapping import detecter_unite, nettoyer_nombre, normaliser_poste


def reconstruire_lignes(liste_mots: list[dict]) -> str:
    """Regroupe les mots par ligne (même coordonnée top) et garde les sauts de ligne."""
    lignes: dict[int, list[dict]] = {}
    for m in liste_mots:
        y = round(m["top"] / 3)
        lignes.setdefault(y, []).append(m)

    texte_lignes = []
    for y in sorted(lignes.keys()):
        mots_ligne = sorted(lignes[y], key=lambda m: m["x0"])
        texte_lignes.append(" ".join(m["text"] for m in mots_ligne))

    return "\n".join(texte_lignes)


def extraire_texte_page(
    chemin_fichier: str | Path,
    numero_page: int,
    marge_haut: float = 0.055,
    marge_bas: float = 0.93,
) -> str:
    """
    Voie TEXTE (pour le RAG) : extrait le texte propre sans header/footer.
    numero_page commence à 1 (comme dans le PDF).
    """
    with pdfplumber.open(chemin_fichier) as pdf:
        page = pdf.pages[numero_page - 1]
        mots = page.extract_words()

        mots = [
            m for m in mots
            if (page.height * marge_haut) < m["top"] < (page.height * marge_bas)
        ]

        if page.width > page.height:
            milieu = page.width / 2
            mots_gauche = [m for m in mots if m["x0"] < milieu]
            mots_droite = [m for m in mots if m["x0"] >= milieu]
            return reconstruire_lignes(mots_gauche) + "\n\n" + reconstruire_lignes(mots_droite)
        return reconstruire_lignes(mots)


def extraire_tableau(chemin_pdf: str | Path, numero_page: int,
                     police: str | None = None) -> dict[str, Any]:
    """
    Voie TABLEAUX (pour le dataset Pydantic) : extrait les chiffres d'une page.
    Gère automatiquement les doubles-pages (Paysage) : chaque moitié est une zone.

    Lecture ligne par ligne (extract_tables séparait les libellés de leurs montants
    sur les rapports sans traits verticaux), après retrait des lettres imprimées
    deux fois au même endroit.

    `police` limite les lignes à une police : certains PDF gardent un calque caché
    sous le tableau visible. Le texte et l'unité restent ceux de la page entière.
    """
    chemin_pdf = Path(chemin_pdf)
    with pdfplumber.open(chemin_pdf) as pdf:
        if numero_page < 1 or numero_page > len(pdf.pages):
            raise ValueError(f"Page {numero_page} hors limites (1..{len(pdf.pages)}).")

        page = pdf.pages[numero_page - 1]
        caracteres = dedoublonner(page.chars)
        texte_page = extract_text(caracteres) or ""
        unite = detecter_unite(texte_page)

        polices = sorted({c["fontname"] for c in caracteres})
        if police:
            caracteres = [c for c in caracteres if c["fontname"] == police]
        mots = extract_words(caracteres)
        if page.width > page.height:
            milieu = page.width / 2
            zones = [[m for m in mots if m["x0"] < milieu], [m for m in mots if m["x0"] >= milieu]]
        else:
            zones = [mots]

        lignes_propres = []
        for numero_zone, mots_zone in enumerate(zones):
            for cellules in regrouper(mots_zone):
                libelle = cellules[0]
                lignes_propres.append(
                    {
                        "zone": numero_zone,
                        "libelle_brut": libelle,
                        "poste": normaliser_poste(libelle),
                        "valeurs": [nettoyer_nombre(c) for c in cellules[1:]],
                    }
                )

        return {
            "document_source": chemin_pdf.name,
            "page": numero_page,
            "unite": unite,
            "texte": texte_page,
            "polices": polices,
            "lignes": lignes_propres,
        }
