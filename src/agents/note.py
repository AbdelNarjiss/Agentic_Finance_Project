"""Assemblage de la note finale : valeurs et sources insérées par le code."""

from src.agents.faits import RATIOS, Fait, noms
from src.agents.verificateur import BALISE

AVERTISSEMENT = "Analyse informative, pas un conseil en investissement."


def remplacer(brouillon: str, faits: list[Fait]) -> str:
    """Chaque balise devient « valeur [document page] »."""
    par_cle = {f.cle: f for f in faits}
    return BALISE.sub(
        lambda m: f"{par_cle[m[1]].affichage} [{par_cle[m[1]].citation}]", brouillon)


def tableau(faits: list[Fait], exercice: int) -> str:
    """Tableau comparatif de l'exercice, généré sans LLM."""
    courants = {(f.ratio, f.societe): f for f in faits if f.exercice == exercice}
    societes = sorted({societe for _, societe in courants})
    lignes = [
        "| Ratio | " + " | ".join(noms(s)[0] for s in societes) + " |",
        "|---" * (len(societes) + 1) + "|",
    ]
    for ratio, (libelle, *_) in RATIOS.items():
        if any((ratio, s) in courants for s in societes):
            cellules = [courants[ratio, s].affichage if (ratio, s) in courants else "n.d."
                        for s in societes]
            lignes.append(f"| {libelle} | " + " | ".join(cellules) + " |")
    return "\n".join(lignes)


def sources(faits: list[Fait], exercice: int) -> str:
    return "\n".join(
        f"- {noms(f.societe)[0]}, {f.libelle} : {f.citation}"
        for f in faits if f.exercice == exercice
    )


def assembler(brouillon: str, faits: list[Fait], exercice: int,
              manquants: list[str] | None = None) -> str:
    """Note complète au format Markdown, terminée par l'avertissement."""
    parties = [
        f"# Note comparative des banques, exercice {exercice}",
        "## Ratios",
        tableau(faits, exercice),
        "## Commentaire",
        remplacer(brouillon.strip(), faits),
        "## Sources",
        sources(faits, exercice),
    ]
    if manquants:
        parties += ["## Données manquantes", "\n".join(f"- {m}" for m in manquants)]
    parties.append(AVERTISSEMENT)
    return "\n\n".join(parties) + "\n"
