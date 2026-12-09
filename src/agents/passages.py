"""Texte narratif d'un rapport, découpé en passages citables (commun aux secteurs).

Les pages composées surtout de tableaux sont écartées : les chiffres passent par
le dataset, jamais par la recherche de texte.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium

TAILLE_MAX = 1200     # caractères, sous la limite de lecture du modèle d'embeddings
TAILLE_MIN = 200      # en dessous : titres, légendes, pieds de page
PART_CHIFFRES_MAX = 0.15


@dataclass(frozen=True)
class Passage:
    societe: str
    exercice: int
    document: str  # ex. CIH/2025.pdf
    page: int      # page du PDF, à partir de 1
    texte: str


def nettoyer(texte: str) -> str:
    """Recolle les mots coupés en fin de ligne et met le texte sur une ligne."""
    texte = re.sub(r"[￾­]\s*", "", texte)
    return re.sub(r"\s+", " ", texte).strip()


def est_un_tableau(texte: str) -> bool:
    caracteres = [c for c in texte if not c.isspace()]
    if not caracteres:
        return False
    return sum(c.isdigit() for c in caracteres) / len(caracteres) > PART_CHIFFRES_MAX


def decouper(texte: str, taille: int = TAILLE_MAX) -> list[str]:
    """Passages d'au plus `taille` caractères, coupés entre deux phrases."""
    morceaux, courant = [], ""
    for phrase in re.split(r"(?<=[.!?;])\s+", texte):
        while len(phrase) > taille:  # phrase sans ponctuation (liste, colonne)
            coupe = phrase.rfind(" ", 0, taille)
            coupe = coupe if coupe > 0 else taille
            morceaux += [courant, phrase[:coupe]]
            courant, phrase = "", phrase[coupe:].strip()
        if courant and len(courant) + 1 + len(phrase) > taille:
            morceaux.append(courant)
            courant = ""
        courant = f"{courant} {phrase}".strip()
    morceaux.append(courant)
    return [m for m in morceaux if len(m) >= TAILLE_MIN]


def extraire_passages(chemin: Path, societe: str) -> list[Passage]:
    """Passages d'un rapport rangé sous <societe>/, dont le nom finit par l'année."""
    exercice = int(chemin.stem[-4:])
    document = f"{chemin.parent.name}/{chemin.name}"
    passages = []
    pdf = pdfium.PdfDocument(chemin)
    try:
        for numero in range(len(pdf)):
            texte = pdf[numero].get_textpage().get_text_range()
            if est_un_tableau(texte):
                continue
            passages += [Passage(societe, exercice, document, numero + 1, morceau)
                         for morceau in decouper(nettoyer(texte))]
    finally:
        pdf.close()
    return passages
