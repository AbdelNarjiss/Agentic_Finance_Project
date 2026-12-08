"""Thèmes dont le texte est en grande partie repris de N-1, mesuré sans LLM.

La mesure porte sur les passages retrouvés par la recherche, pas sur tout le
rapport, et sur le discours de la société, pas sur ses pratiques.
"""

import re

from src.agents.analyste import PASSAGES_PAR_THEME, THEMES
from src.agents.passages import Passage
from src.agents.verificateur_texte import CITATION_MAX, Preuve, _lettres

PHRASE_MIN = 40        # caractères : en dessous, titres et débris de mise en page
REFERENCE_MIN = 60
PART_REPRISE = 0.5     # au-delà : thème « en grande partie repris »


def reference_si_repris(nouveaux: list[Passage], anciens: list[Passage]) -> Preuve | None:
    """Phrase de référence de N-1 si la majorité des phrases de N en sont reprises."""
    textes = [(_lettres(p.texte), p) for p in anciens]
    total, reprises = 0, []
    for passage in nouveaux:
        for phrase in re.split(r"(?<=[.!?;])\s+", passage.texte):
            if len(phrase) < PHRASE_MIN:
                continue
            total += 1
            origine = next((p for texte, p in textes if _lettres(phrase) in texte), None)
            if origine:
                reprises.append((phrase, origine))
    if not total or len(reprises) / total <= PART_REPRISE:
        return None
    citables = [c for c in reprises if REFERENCE_MIN <= len(c[0]) <= CITATION_MAX]
    if not citables:
        return None  # pas de référence à montrer : on n'affirme rien
    phrase, origine = max(citables, key=lambda c: len(c[0]))
    return Preuve(phrase, origine.exercice, origine.document, origine.page)


def themes_repris(societe: str, exercice: int, collection=None,
                  chercher=None) -> dict[str, Preuve]:
    """{thème: référence N-1} pour les thèmes dont le discours est repris."""
    from src.agents import index

    collection = collection or index.ouvrir()
    chercher = chercher or index.chercher
    ancien = collection.get(
        where={"$and": [{"societe": societe}, {"exercice": exercice - 1}]})
    anciens = [Passage(m["societe"], m["exercice"], m["document"], m["page"], texte)
               for texte, m in zip(ancien["documents"], ancien["metadatas"])]
    anciens.sort(key=lambda p: p.page)
    repris = {}
    for theme, (_, question) in THEMES.items():
        nouveaux = chercher(question, societe, exercice, collection,
                            nombre=PASSAGES_PAR_THEME)
        reference = reference_si_repris(nouveaux, anciens)
        if reference:
            repris[theme] = reference
    return repris
