"""Assemblage de la note finale : valeurs et sources insérées par le code."""

from src.agents.analyste import THEMES
from src.agents.faits import RATIOS, Fait, noms
from src.agents.verificateur import BALISE
from src.agents.verificateur_texte import Constat, Preuve

AVERTISSEMENT = "Analyse informative, pas un conseil en investissement."
THEMES_COURTS = {"credit": "crédit", "liquidite": "liquidité", "marche": "marché",
                 "operationnel": "risque opérationnel", "climat": "climat"}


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


def tableau_unique(faits: list[Fait], exercice: int) -> str:
    """Une société : valeurs N-1 et N côte à côte, sens de la variation calculé par le code."""
    valeurs = {(f.ratio, f.exercice): f for f in faits}
    lignes = [f"| Ratio | {exercice - 1} | {exercice} | Variation |", "|---|---|---|---|"]
    for ratio, (libelle, *_) in RATIOS.items():
        avant, apres = valeurs.get((ratio, exercice - 1)), valeurs.get((ratio, exercice))
        if not (avant or apres):
            continue
        if avant and apres:
            sens = ("stable" if avant.affichage == apres.affichage
                    else "en hausse" if apres.valeur > avant.valeur else "en baisse")
        else:
            sens = "n.d."
        lignes.append(f"| {libelle} | {avant.affichage if avant else 'n.d.'} | "
                      f"{apres.affichage if apres else 'n.d.'} | {sens} |")
    return "\n".join(lignes)


def sources(faits: list[Fait], exercice: int, tous: bool = False) -> str:
    return "\n".join(
        f"- {noms(f.societe)[0]}, {f.libelle}{f' {f.exercice}' if tous else ''} : {f.citation}"
        for f in faits if tous or f.exercice == exercice
    )


def enumerer(mots: list[str]) -> str:
    texte = " et ".join(filter(None, [", ".join(mots[:-1]), mots[-1]]))
    return texte[0].upper() + texte[1:]


def citer_preuve(libelle: str, preuve: Preuve) -> str:
    return f"  - {libelle} : « {preuve.citation} » [{preuve.document} p.{preuve.page}]"


def section_risques(analyses: dict[str, list[Constat]], faits: list[Fait], exercice: int,
                    repris: dict[str, dict[str, Preuve]] | None = None) -> str:
    """Par société : constats cités, puis thèmes au discours repris de N-1."""
    parties = [
        f"## Évolution du discours sur les risques ({exercice - 1} à {exercice})",
        "Analyse limitée aux passages retrouvés par la recherche ; elle porte sur le "
        "texte des rapports, pas sur les pratiques des sociétés.",
    ]
    for societe in sorted({f.societe for f in faits if f.exercice == exercice}):
        parties.append(f"### {noms(societe)[0]}")
        constats = analyses.get(societe, [])
        stables = {theme: preuve for theme, preuve in (repris or {}).get(societe, {}).items()
                   if theme not in {c.theme for c in constats}}
        if not constats:
            parties.append("Aucune évolution vérifiée par l'analyse de texte." if stables
                           else "Analyse de texte non disponible.")
        for constat in constats:
            preuves = "\n".join(citer_preuve(str(p.exercice), p) for p in constat.preuves)
            parties.append(f"- **{THEMES[constat.theme][0]}.** {constat.texte}\n{preuves}")
        if stables:
            titre = enumerer([THEMES_COURTS[t] for t in THEMES if t in stables])
            references = "\n".join(
                citer_preuve(f"{THEMES_COURTS[t].capitalize()}, référence {exercice - 1}",
                             stables[t]) for t in THEMES if t in stables)
            parties.append(
                f"**{titre} :** les passages examinés décrivent le même dispositif qu'en "
                f"{exercice - 1}, sans évolution notable relevée.\n\n{references}")
        # thèmes ni cités ni repris : le dire, pour qu'ils ne paraissent pas oubliés
        if societe in (repris or {}) and (constats or stables):
            for theme, (libelle, _) in THEMES.items():
                if theme not in stables and theme not in {c.theme for c in constats}:
                    parties.append(
                        f"**{libelle} :** le texte diffère de celui de {exercice - 1}, "
                        "mais aucune évolution n'a pu être vérifiée.")
    return "\n\n".join(parties)


def assembler(brouillon: str, faits: list[Fait], exercice: int,
              manquants: list[str] | None = None,
              analyses: dict[str, list[Constat]] | None = None,
              repris: dict[str, dict[str, Preuve]] | None = None,
              pluriel: str = "banques", precautions: tuple = (),
              seul: bool = False, unique: bool = False) -> str:
    """Note complète au format Markdown, terminée par l'avertissement."""
    if unique:
        titre = [f"# Analyse de {noms(faits[0].societe)[0]}, exercices {exercice - 1} "
                 f"et {exercice}"]
    else:
        titre = [f"# Note comparative des {pluriel}, exercice {exercice}"]
    parties = [
        *titre,
        *([f"Comparaison entre sociétés sur l'exercice {exercice} uniquement, sans "
           f"comparaison avec {exercice - 1}."] if seul else []),
        "## Ratios",
        tableau_unique(faits, exercice) if unique else tableau(faits, exercice),
        "## Commentaire",
        remplacer(brouillon.strip(), faits),
    ]
    if analyses is not None:
        parties.append(section_risques(analyses, faits, exercice, repris))
    presentes = {f.societe for f in faits}
    utiles = [texte for societe, texte in precautions if societe is None or societe in presentes]
    if utiles:
        parties += ["## Précautions de lecture", "\n".join(f"- {t}" for t in utiles)]
    parties += ["## Sources des ratios", sources(faits, exercice, tous=unique)]
    if manquants:
        parties += ["## Données manquantes", "\n".join(f"- {m}" for m in manquants)]
    parties.append(AVERTISSEMENT)
    return "\n\n".join(parties) + "\n"
