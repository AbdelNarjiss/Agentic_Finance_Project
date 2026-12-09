"""Rédacteur : construit la consigne envoyée au LLM."""

from src.agents.faits import Fait, classements, evolutions, noms

CONSIGNE = """Tu rédiges en français le commentaire d'une note comparative de {pluriel} \
cotées à Casablanca, exercice {exercice}.

REGLES OBLIGATOIRES
1. N'écris AUCUN chiffre, pourcentage ou montant. Pour citer une valeur, écris sa \
balise entre accolades, par exemple {{{exemple}}}. Le programme la remplacera.
2. N'utilise que les balises de la liste. Les seuls nombres permis sont les années \
{exercice} et {precedent}.
3. Chaque phrase contenant une balise doit nommer la {singulier} et le ratio concernés \
(avec le libellé de la liste). Pour une balise de {precedent}, écris aussi {precedent}.
4. Cite au moins une valeur {exercice} pour chaque {singulier}.
5. Appuie-toi uniquement sur les classements et évolutions fournis. N'invente aucune \
cause ni explication.
6. Aucun conseil d'investissement.
7. Trois à cinq paragraphes courts, en texte simple : pas de titre, pas de liste, \
pas de gras.

VALEURS (balise : {singulier}, ratio, exercice, valeur pour ton information)
{valeurs}

CLASSEMENTS {exercice} (de la valeur la plus haute à la plus basse)
{classements}

EVOLUTIONS de {precedent} à {exercice}
{evolutions}
"""


# comparaison entre sociétés sur le seul exercice N
CONSIGNE_SEUL = """
COMPARAISON SUR LE SEUL EXERCICE {exercice}
Compare les {pluriel} entre elles. Ne mentionne pas {precedent} et n'emploie aucun terme \
d'évolution (hausse, baisse, progression, recul, amélioration).
"""


# une seule société, deux exercices : évolution dans le temps, aucune comparaison entre sociétés
CONSIGNE_UNIQUE = """Tu rédiges en français le commentaire d'une analyse de {societe}, \
société cotée à Casablanca, entre l'exercice {precedent} et l'exercice {exercice}.

REGLES OBLIGATOIRES
1. N'écris AUCUN chiffre, pourcentage ou montant. Pour citer une valeur, écris sa \
balise entre accolades, par exemple {{{exemple}}}. Le programme la remplacera.
2. N'utilise que les balises de la liste. Les seuls nombres permis sont les années \
{exercice} et {precedent}.
3. Chaque phrase contenant une balise doit nommer la {singulier} et le ratio concernés \
(avec le libellé de la liste). Pour une balise de {precedent}, écris aussi {precedent}.
4. Cite au moins une valeur {exercice} et une valeur {precedent}.
5. Appuie-toi uniquement sur les évolutions fournies. N'invente aucune cause ni \
explication.
6. Ne compare pas à d'autres sociétés, au secteur ni à une moyenne. N'emploie aucun \
classement (meilleur, pire, devant, derrière).
7. Aucun conseil d'investissement.
8. Trois à cinq paragraphes courts, en texte simple : pas de titre, pas de liste, \
pas de gras.

VALEURS (balise : {singulier}, ratio, exercice, valeur pour ton information)
{valeurs}

EVOLUTIONS de {precedent} à {exercice}
{evolutions}
"""


def construire_consigne(faits: list[Fait], exercice: int,
                        erreurs: list[str] | None = None, brouillon: str = "",
                        pluriel: str = "banques", singulier: str = "banque",
                        seul: bool = False, unique: bool = False) -> str:
    valeurs = "\n".join(
        f"{{{f.cle}}} : {noms(f.societe)[0]}, {f.libelle}, {f.exercice}, {f.affichage}"
        for f in faits
    )
    if unique:
        consigne = CONSIGNE_UNIQUE.format(
            societe=noms(faits[0].societe)[0], singulier=singulier, exercice=exercice,
            precedent=exercice - 1, exemple=faits[0].cle, valeurs=valeurs,
            evolutions="\n".join(evolutions(faits, exercice)))
        if erreurs:
            consigne += ("\nTON TEXTE PRECEDENT A ETE REJETE\n" + brouillon
                         + "\n\nCorrige ces erreurs :\n- " + "\n- ".join(erreurs) + "\n")
        return consigne
    consigne = CONSIGNE.format(
        exercice=exercice,
        pluriel=pluriel,
        singulier=singulier,
        precedent=exercice - 1,
        exemple=faits[0].cle,
        valeurs=valeurs,
        classements="\n".join(classements(faits, exercice)),
        evolutions="\n".join(evolutions(faits, exercice)),
    )
    if seul:
        consigne = consigne.split("\nEVOLUTIONS de ")[0] + CONSIGNE_SEUL.format(
            exercice=exercice, precedent=exercice - 1, pluriel=pluriel)
        consigne = consigne.replace(
            f"les années {exercice} et {exercice - 1}.", f"l'année {exercice}.")
        consigne = consigne.replace(
            f" Pour une balise de {exercice - 1}, écris aussi {exercice - 1}.", "")
    if erreurs:
        consigne += ("\nTON TEXTE PRECEDENT A ETE REJETE\n" + brouillon
                     + "\n\nCorrige ces erreurs :\n- " + "\n- ".join(erreurs) + "\n")
    return consigne
