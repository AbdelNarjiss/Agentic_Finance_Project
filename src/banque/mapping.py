"""Nettoyage du texte des PDF et correspondance libellé -> poste bancaire."""

import re
import unicodedata

# Libellés des états consolidés IFRS, après simplifier(). La correspondance est
# exacte pour ne pas confondre « Capitaux propres » avec ses sous-lignes.
LIBELLES: dict[str, dict[str, str]] = {
    "bilan": {
        "total_actif": r"total( actif| de l'actif)?( ifrs)?",
        "total_passif": r"total( passif| du passif)?( ifrs)?",
        "creances_clientele": r"prets et creances sur la clientele, ?au cout amorti",
        "depots_clientele": r"dettes envers la clientele",
        "capitaux_propres": r"capitaux propres",
    },
    "compte_de_resultat": {
        "produit_net_bancaire": r"produit net bancaire",
        "cout_du_risque": r"cout du risque( de credit)?",
        "resultat_net": r"resultat net",
    },
}

# Postes lus sur la dernière ligne qui correspond : au CDM, l'actif et le passif
# finissent tous deux par « TOTAL », et le passif vient en second.
DERNIERE_OCCURRENCE = {"total_passif"}

MONTANT = re.compile(r"-?\d{1,3}( \d{3})*(,\d+)?")


def simplifier(texte: str) -> str:
    """Minuscules, sans accents, apostrophes et espaces uniformisés."""
    texte = unicodedata.normalize("NFKD", texte.lower().replace("’", "'"))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(texte.split())


def nettoyer_nombre(cellule: str) -> float | None:
    """'1 234,5' -> 1234.5 ; '(1 234)' -> -1234.0 ; autre chose -> None."""
    texte = " ".join(cellule.split())
    if texte.startswith("(") and texte.endswith(")"):
        texte = "-" + texte[1:-1].strip()
    if texte.startswith("- "):
        texte = "-" + texte[2:]
    if not MONTANT.fullmatch(texte):
        return None
    return float(texte.replace(" ", "").replace(",", "."))


def detecter_unite(texte: str) -> str | None:
    """Unité annoncée sur la page ; None si absente ou contradictoire."""
    texte = simplifier(texte)
    unites = set()
    if re.search(r"en milliers|\bkdh\b|\bkmad\b", texte):
        unites.add("milliers_MAD")
    if re.search(r"en millions|\bmdhs?\b|\bmmad\b", texte):
        unites.add("millions_MAD")
    return unites.pop() if len(unites) == 1 else None


def detecter_exercice(texte: str) -> int | None:
    """Année la plus récente parmi les en-têtes de colonnes et de titres."""
    texte = simplifier(texte)
    annees = [int(a) for a in re.findall(r"(?:31/12/|31 decembre )(20\d\d)", texte)]
    annees += [int(a) for a in re.findall(r"\b(20\d\d) dec\b", texte)]
    annees += [2000 + int(a) for a in re.findall(r"\bdec[.-] ?(\d\d)\b", texte)]
    return max(annees) if annees else None


def trouver_valeurs(lignes: list[list[str]], motif: str,
                    dernier: bool = False) -> tuple[float, float] | None:
    """Libellé égal à `motif` suivi d'exactement deux montants (N, N-1).

    Retourne la première ligne qui convient, ou la dernière si `dernier`.
    Une ligne à plus de deux montants (information sectorielle, par exemple)
    est ignorée.
    """
    trouve = None
    for cellules in lignes:
        for i, cellule in enumerate(cellules):
            if not re.fullmatch(motif, simplifier(cellule)):
                continue
            suite = cellules[i + 1:]
            # colonne « Notes » : 3.5 ou 3.5/3.11
            if suite and re.fullmatch(r"\d[.,]\d+(/\d[.,]\d+)*", suite[0]):
                suite = suite[1:]
            montants = []
            for valeur in suite:
                nombre = nettoyer_nombre(valeur)
                if nombre is None:
                    break
                montants.append(nombre)
            if len(montants) == 2:
                trouve = (montants[0], montants[1])
                if not dernier:
                    return trouve
    return trouve
