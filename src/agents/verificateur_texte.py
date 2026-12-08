"""Contrôle en code de la réponse de l'analyste de texte.

Il garantit que chaque citation existe mot pour mot, pour la bonne société et les
bonnes années, et qu'elle ne figure pas aussi dans le rapport de l'autre année.
Il ne juge pas la justesse de l'interprétation, et une phrase reprise avec un seul
mot modifié passe pour nouvelle.
"""

import json
import re
from dataclasses import dataclass

from src.agents.analyste import THEMES
from src.agents.faits import simplifier
from src.agents.passages import Passage
from src.agents.verificateur import CONSEIL, QUANTITES

CITATION_MIN, CITATION_MAX = 30, 300
ABSENCE = re.compile(
    r"\b(dispar\w+|absen\w+|abandon\w+|supprim\w+)\b|\bplus (mentionn|evoqu|abord|cit)\w*"
    r"|\bne (figure|apparait) plus\b")


@dataclass(frozen=True)
class Preuve:
    citation: str
    exercice: int
    document: str
    page: int


@dataclass(frozen=True)
class Constat:
    theme: str
    texte: str
    preuves: tuple[Preuve, ...]


def _comparable(texte: str) -> str:
    """Ignore la casse, la forme des apostrophes et les espaces."""
    return " ".join(texte.replace("’", "'").lower().split())


def _lettres(texte: str) -> str:
    """Lettres et chiffres seuls : puces et ponctuation changent d'un rapport à l'autre."""
    return re.sub(r"\W", "", texte.lower())


def lire_json(reponse: str) -> list:
    """Liste JSON de la réponse, avec ou sans bloc de code autour."""
    contenu = re.sub(r"^```(json)?|```$", "", reponse.strip(), flags=re.MULTILINE)
    donnees = json.loads(contenu)
    if not isinstance(donnees, list):
        raise ValueError("une liste est attendue")
    return donnees


def verifier_analyse(reponse: str, passages: dict[str, Passage], exercice: int,
                     rapports: dict[int, str] | None = None
                     ) -> tuple[list[Constat], list[str]]:
    """(constats, erreurs) ; seuls les constats sans erreur sont retournés.

    `rapports` : texte complet de chaque exercice, pour écarter les phrases reprises.
    """
    rapports = {annee: _lettres(texte) for annee, texte in (rapports or {}).items()}
    try:
        elements = lire_json(reponse)
    except ValueError as erreur:
        return [], [f"réponse illisible, JSON attendu ({erreur})"]
    if not elements:
        return [], ["aucun constat"]

    constats, erreurs, vus = [], [], set()
    for element in elements:
        if not isinstance(element, dict):
            erreurs.append("élément qui n'est pas un objet")
            continue
        avant = len(erreurs)
        theme, texte = element.get("theme"), element.get("constat")
        if theme not in THEMES or theme in vus:
            erreurs.append(f"thème inconnu ou répété : {theme}")
            continue
        vus.add(theme)
        if not isinstance(texte, str) or not texte.strip():
            erreurs.append(f"{theme} : constat vide")
            continue

        sans_annees = re.sub(rf"\b({exercice - 1}|{exercice})\b", " ", texte)
        if re.search(r"\d", sans_annees):
            erreurs.append(f"{theme} : chiffre dans le constat")
        for motif, probleme in ((QUANTITES, "quantité"), (CONSEIL, "conseil"),
                                (ABSENCE, "affirmation d'absence")):
            trouve = motif.search(simplifier(sans_annees))
            if trouve:
                erreurs.append(f"{theme} : {probleme} « {trouve.group(0)} »")

        preuves = []
        for preuve in element.get("preuves") or []:
            cle = preuve.get("id") if isinstance(preuve, dict) else None
            passage = passages.get(cle) if isinstance(cle, str) else None
            if passage is None:
                erreurs.append(f"{theme} : passage inconnu {cle}")
                continue
            citation = str(preuve.get("citation", "")).strip()
            if not CITATION_MIN <= len(citation) <= CITATION_MAX:
                erreurs.append(f"{theme} : citation de {cle} trop courte ou trop longue")
            elif _comparable(citation) not in _comparable(passage.texte):
                erreurs.append(f"{theme} : citation introuvable dans {cle}")
            elif any(_lettres(citation) in texte_rapport
                     for annee, texte_rapport in rapports.items()
                     if annee != passage.exercice):
                erreurs.append(f"{theme} : la citation de {cle} figure dans les deux "
                               "rapports, elle ne montre aucun changement")
            else:
                preuves.append(Preuve(citation, passage.exercice,
                                      passage.document, passage.page))
        if {p.exercice for p in preuves} != {exercice - 1, exercice}:
            erreurs.append(f"{theme} : il faut une preuve valide de {exercice - 1} "
                           f"et une de {exercice}")
        if len(erreurs) == avant:
            constats.append(Constat(theme, texte.strip(),
                                    tuple(sorted(preuves, key=lambda p: p.exercice))))
    return constats, erreurs
