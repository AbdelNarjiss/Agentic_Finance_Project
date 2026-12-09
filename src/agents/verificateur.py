"""Vérificateur : contrôle en code le brouillon écrit par le LLM.

Il garantit les chiffres et leur attribution (société, ratio, exercice N-1).
Il ne juge pas la justesse des phrases qualitatives.
"""

import re

from src.agents.faits import RATIOS, Fait, noms, simplifier

BALISE = re.compile(r"\{([^{}]*)\}")
QUANTITES = re.compile(r"%|\b(pour ?cent|millions?|milliards?|doubl\w*|tripl\w*)\b")
CONSEIL = re.compile(r"\b(achet\w+|achat|vendre|vendez|recommand\w+|conseill\w+|investir|investissez)\b")

EVOLUTION = re.compile(r"\b(hausse|baisse|progress\w*|recul\w*|repli|evolu\w*|amelior\w*|augment\w*|diminu\w*)\b")


# une seule société : ni comparaison avec d'autres, ni classement
COMPARAISON = re.compile(r"\b(meilleur\w*|pire\w*|classement|devant|derriere|secteur\w*|"
                         r"concurren\w*|moyenne|pairs|autres (?:banques?|societes?))\b")


def _contient(phrase: str, mots: tuple[str, ...]) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(simplifier(m))}(?!\w)", phrase) for m in mots)


def verifier_note(brouillon: str, faits: list[Fait], exercice: int,
                  seul: bool = False, unique: bool = False) -> list[str]:
    """Liste des erreurs ; vide si le brouillon est acceptable."""
    if not brouillon.strip():
        return ["texte vide"]

    par_cle = {f.cle: f for f in faits}
    erreurs = []
    utilisees = BALISE.findall(brouillon)
    for cle in sorted(set(utilisees) - set(par_cle)):
        erreurs.append(f"balise inconnue : {{{cle}}}")

    reste = BALISE.sub(" ", brouillon)
    if "{" in reste or "}" in reste:
        erreurs.append("accolade sans balise complète")
    for annee in {f.exercice for f in faits}:
        reste = re.sub(rf"\b{annee}\b", " ", reste)
    chiffres = re.findall(r"\S*\d\S*", reste)
    if chiffres:
        erreurs.append(f"chiffres écrits hors balise : {', '.join(chiffres[:5])}")
    quantite = QUANTITES.search(simplifier(reste))
    if quantite:
        erreurs.append(f"quantité écrite hors balise : « {quantite.group(0)} »")
    conseil = CONSEIL.search(simplifier(reste))
    if conseil:
        erreurs.append(f"formulation de conseil : « {conseil.group(0)} »")

    evolution = EVOLUTION.search(simplifier(reste)) if seul else None
    if evolution:
        erreurs.append(f"évolution évoquée alors que seul {exercice} est comparé : "
                       f"« {evolution.group(0)} »")

    comparaison = COMPARAISON.search(simplifier(reste)) if unique else None
    if comparaison:
        erreurs.append(f"comparaison avec d'autres sociétés ou classement : "
                       f"« {comparaison.group(0)} »")

    for phrase in re.split(r"(?<=[.!?])\s+|\n+", brouillon):
        texte = simplifier(BALISE.sub(" ", phrase))
        for cle in BALISE.findall(phrase):
            fait = par_cle.get(cle)
            if fait is None:
                continue
            if not _contient(texte, noms(fait.societe)):
                erreurs.append(f"{{{cle}}} : la phrase ne nomme pas {noms(fait.societe)[0]}")
            if not _contient(texte, RATIOS[fait.ratio][3]):
                erreurs.append(f"{{{cle}}} : la phrase ne nomme pas le ratio « {fait.libelle} »")
            if fait.exercice != exercice and str(fait.exercice) not in texte:
                erreurs.append(f"{{{cle}}} : la phrase doit mentionner {fait.exercice}")

    citees = {par_cle[c].societe for c in utilisees
              if c in par_cle and par_cle[c].exercice == exercice}
    for societe in sorted({f.societe for f in faits if f.exercice == exercice} - citees):
        erreurs.append(f"{noms(societe)[0]} : aucune valeur {exercice} citée")
    if unique and not any(c in par_cle and par_cle[c].exercice == exercice - 1
                          for c in utilisees):
        erreurs.append(f"aucune valeur {exercice - 1} citée alors que l'analyse porte sur "
                       "l'évolution")
    return erreurs
