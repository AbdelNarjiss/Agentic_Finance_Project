"""Faits citables : une balise par valeur de ratio, avec affichage et source.

Entrée : des lignes aux colonnes societe, secteur, exercice, ratio, valeur,
sources (le format de data/processed/ratios_<secteur>.csv), donc communes aux
deux secteurs. Tout est calculé par le code, rien par le LLM.
"""

import re
import unicodedata
from dataclasses import dataclass

# ratio -> (libellé, format, décimales, mots qui désignent le ratio dans une phrase)
RATIOS: dict[str, tuple[str, str, int, tuple[str, ...]]] = {
    "croissance_pnb": ("croissance du PNB", "pourcent", 1,
                       ("pnb", "produit net bancaire")),
    "credits_sur_depots": ("ratio crédits sur dépôts", "pourcent", 1,
                           ("credits sur depots", "credits/depots")),
    "cout_du_risque_sur_creances": ("coût du risque rapporté aux créances", "pourcent", 2,
                                    ("cout du risque",)),
    "roe": ("ROE", "pourcent", 1, ("roe", "rentabilite des capitaux propres")),
    "roa": ("ROA", "pourcent", 2, ("roa", "rentabilite des actifs", "rentabilite de l'actif")),
    "croissance_ca": ("croissance du chiffre d'affaires", "pourcent", 1,
                      ("chiffre d'affaires", "croissance du ca")),
    "marge_ebitda": ("marge d'EBITDA", "pourcent", 1, ("marge d'ebitda", "marge ebitda")),
    "marge_nette": ("marge nette", "pourcent", 1, ("marge nette",)),
    "gearing": ("gearing (dette nette sur capitaux propres)", "pourcent", 1,
                ("gearing", "endettement net")),
    "bfr_jours_ca": ("BFR en jours de CA", "jours", 0,
                     ("bfr", "besoin en fonds de roulement")),
}

# noms sous lesquels une société peut être désignée dans le texte
ALIAS: dict[str, tuple[str, ...]] = {
    "Banque Centrale Populaire": ("BCP", "Banque Centrale Populaire"),
    "CIH Bank": ("CIH", "CIH Bank"),
    "Crédit du Maroc": ("CDM", "Crédit du Maroc"),
    "Ciments du Maroc": ("Ciments du Maroc", "Cimar"),
    "LafargeHolcim Maroc": ("LafargeHolcim", "LafargeHolcim Maroc"),
}


@dataclass(frozen=True)
class Fait:
    cle: str  # nom de la balise, sans les accolades
    societe: str
    ratio: str
    exercice: int
    valeur: float
    affichage: str
    citation: str

    @property
    def libelle(self) -> str:
        return RATIOS[self.ratio][0]


def simplifier(texte: str) -> str:
    """Minuscules, sans accents, apostrophes et espaces uniformisés."""
    texte = unicodedata.normalize("NFKD", texte.lower().replace("’", "'"))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(texte.split())


def noms(societe: str) -> tuple[str, ...]:
    return ALIAS.get(societe, (societe,))


def formater(valeur: float, ratio: str) -> str:
    """Proportion -> '11,4 %' ; jours et multiples pour les autres secteurs."""
    _, genre, decimales, _ = RATIOS[ratio]
    nombre = valeur * 100 if genre == "pourcent" else valeur
    suffixe = {"pourcent": " %", "jours": " jours", "multiple": " x"}[genre]
    return f"{nombre:.{decimales}f}".replace(".", ",") + suffixe


def citation(sources: str) -> str:
    """'... : CIH/2025.pdf p.25 | ...' -> 'CIH/2025.pdf p.24, p.25'."""
    pages: dict[str, set[int]] = {}
    for document, page in re.findall(r"(\S+\.pdf) p\.(\d+)", sources):
        pages.setdefault(document, set()).add(int(page))
    return " ; ".join(
        f"{document} " + ", ".join(f"p.{p}" for p in sorted(numeros))
        for document, numeros in pages.items()
    )


def construire_faits(lignes: list[dict], exercice: int) -> tuple[list[Fait], list[str]]:
    """Faits des exercices N et N-1, et liste des valeurs inutilisables."""
    faits, manquants = [], []
    for ligne in lignes:
        annee = int(ligne["exercice"])
        if annee not in (exercice, exercice - 1):
            continue
        societe, ratio = ligne["societe"], ligne["ratio"]
        source = citation(ligne["sources"])
        if ligne["valeur"] in (None, "") or not source:
            manquants.append(f"{societe} {annee} : {ratio} sans valeur ou sans source")
            continue
        court = re.sub(r"[^a-z0-9]+", "_", simplifier(noms(societe)[0]))
        valeur = float(ligne["valeur"])
        faits.append(Fait(f"{ratio}_{court}_{annee}", societe, ratio, annee, valeur,
                          formater(valeur, ratio), source))
    return faits, manquants


def classements(faits: list[Fait], exercice: int) -> list[str]:
    """Pour chaque ratio, les sociétés de la plus haute à la plus basse valeur."""
    resultat = []
    for ratio in RATIOS:
        groupe = sorted((f for f in faits if f.ratio == ratio and f.exercice == exercice),
                        key=lambda f: f.valeur, reverse=True)
        if len(groupe) > 1:
            ordre = " > ".join(noms(f.societe)[0] for f in groupe)
            resultat.append(f"{RATIOS[ratio][0]} : {ordre}")
    return resultat


def evolutions(faits: list[Fait], exercice: int) -> list[str]:
    """Sens de variation de chaque ratio entre N-1 et N.

    « stable » si les deux valeurs s'affichent pareil après arrondi.
    """
    valeurs = {(f.societe, f.ratio, f.exercice): f.valeur for f in faits}
    resultat = []
    for (societe, ratio, annee), valeur in valeurs.items():
        avant = valeurs.get((societe, ratio, exercice - 1))
        if annee != exercice or avant is None:
            continue
        if formater(valeur, ratio) == formater(avant, ratio):
            sens = "stable"
        else:
            sens = "en hausse" if valeur > avant else "en baisse"
        resultat.append(f"{noms(societe)[0]}, {RATIOS[ratio][0]} : {sens}")
    return resultat
