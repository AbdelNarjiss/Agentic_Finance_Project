"""Rédacteur : construit la consigne envoyée au LLM."""

from src.agents.faits import Fait, classements, evolutions, noms

CONSIGNE = """Tu rédiges en français le commentaire d'une note comparative de banques \
cotées à Casablanca, exercice {exercice}.

REGLES OBLIGATOIRES
1. N'écris AUCUN chiffre, pourcentage ou montant. Pour citer une valeur, écris sa \
balise entre accolades, par exemple {{{exemple}}}. Le programme la remplacera.
2. N'utilise que les balises de la liste. Les seuls nombres permis sont les années \
{exercice} et {precedent}.
3. Chaque phrase contenant une balise doit nommer la banque et le ratio concernés \
(avec le libellé de la liste). Pour une balise de {precedent}, écris aussi {precedent}.
4. Cite au moins une valeur {exercice} pour chaque banque.
5. Appuie-toi uniquement sur les classements et évolutions fournis. N'invente aucune \
cause ni explication.
6. Aucun conseil d'investissement.
7. Trois à cinq paragraphes courts, en texte simple : pas de titre, pas de liste, \
pas de gras.

VALEURS (balise : banque, ratio, exercice, valeur pour ton information)
{valeurs}

CLASSEMENTS {exercice} (de la valeur la plus haute à la plus basse)
{classements}

EVOLUTIONS de {precedent} à {exercice}
{evolutions}
"""


def construire_consigne(faits: list[Fait], exercice: int,
                        erreurs: list[str] | None = None, brouillon: str = "") -> str:
    valeurs = "\n".join(
        f"{{{f.cle}}} : {noms(f.societe)[0]}, {f.libelle}, {f.exercice}, {f.affichage}"
        for f in faits
    )
    consigne = CONSIGNE.format(
        exercice=exercice,
        precedent=exercice - 1,
        exemple=faits[0].cle,
        valeurs=valeurs,
        classements="\n".join(classements(faits, exercice)),
        evolutions="\n".join(evolutions(faits, exercice)),
    )
    if erreurs:
        consigne += ("\nTON TEXTE PRECEDENT A ETE REJETE\n" + brouillon
                     + "\n\nCorrige ces erreurs :\n- " + "\n- ".join(erreurs) + "\n")
    return consigne
