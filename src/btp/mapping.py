import re
import unicodedata
import warnings
from typing import Optional

# Table de correspondance EXACTE (minuscule, sans accent) -> poste normalisé
MAPPING_BTP: dict[str, str] = {
    # Compte de résultat (CPC)
    "chiffre d'affaires": "chiffre_affaires",
    "chiffre d affaires": "chiffre_affaires",
    "ca": "chiffre_affaires",
    "ventes de biens et services produits": "chiffre_affaires",
    "ebitda": "ebitda",
    "excedent brut d'exploitation": "ebitda",
    "ebe": "ebitda",
    "resultat operationnel avant amortissement": "ebitda",
    "resultat d'exploitation": "resultat_exploitation",
    "resultat operationnel": "resultat_exploitation",
    "resultat net": "resultat_net",
    "resultat net de l'exercice": "resultat_net",
    "resultat net consolide": "resultat_net",
    # Bilan
    "stocks": "stocks",
    "creances de l'actif circulant": "creances_clients",
    "clients et comptes rattaches": "creances_clients",
    "fournisseurs et comptes rattaches": "dettes_fournisseurs",
    "tresorerie": "tresorerie",
    "tresorerie actif": "tresorerie",
    "tresorerie et equivalents de tresorerie": "tresorerie",
    "dettes de financement": "dettes_financieres",
    "dettes financieres": "dettes_financieres",
    "dettes et emprunts": "dettes_financieres",
    "capitaux propres": "capitaux_propres",
    "total capitaux propres": "capitaux_propres",
    "total actif": "total_actif",
    "total general actif": "total_actif",
    "total passif": "total_passif",
    "total general passif": "total_passif",
    "avances et acomptes recus": "avances_clients",
    # Flux & Annexe
    "acquisitions d'immobilisations": "investissements",
    "investissements": "investissements",
    "carnet de commandes": "carnet_de_commandes",
}

_REGEX_DATE = re.compile(r"^\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}$")
_REGEX_MONTANT = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def _normaliser_texte(texte: str) -> str:
    """Met en minuscule, remplace les apostrophes courbes, enlève les accents et réduit les espaces."""
    texte = texte.lower().strip()
    texte = texte.replace("’", "'").replace("‘", "'")
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode("utf-8")
    return re.sub(r"\s+", " ", texte)


def normaliser_poste(libelle_brut: str) -> Optional[str]:
    """Traduit un libellé brut de PDF vers son poste BTP normalisé par correspondance EXACTE."""
    if not libelle_brut:
        return None
    cle = _normaliser_texte(libelle_brut)
    return MAPPING_BTP.get(cle)


def nettoyer_nombre(valeur_brute: str) -> Optional[float]:
    """
    Convertit une cellule financière texte en float.
    Rejette les dates (31/12/2025) et les textes contenant des lettres (Note 3.5).
    """
    if not valeur_brute:
        return None

    s = str(valeur_brute).strip()
    if s in ("-", "—", "–", "", "N/A", "n/a"):
        return None

    # Rejette les dates (ex: 31/12/2025, 31-12-2024)
    if _REGEX_DATE.match(s):
        return None

    # Rejette tout texte contenant des lettres (ex: "Note 3.5")
    if re.search(r"[a-zA-Z]", s):
        return None

    # Gestion des négatifs entre parenthèses : (1 250,50) -> -1250.5
    est_negatif = s.startswith("(") and s.endswith(")")
    if est_negatif:
        s = s[1:-1].strip()

    # Supprime espaces et remplace virgule décimale par point
    s = s.replace("\xa0", "").replace(" ", "").replace(",", ".")

    if not _REGEX_MONTANT.match(s):
        return None

    nombre = float(s)
    return -abs(nombre) if est_negatif else nombre


def detecter_unite(texte_page: str) -> Optional[str]:
    """Détecte l'unité mentionnée dans un tableau financier. Retourne None + alerte si absente."""
    t = _normaliser_texte(texte_page)
    if any(k in t for k in ("en millions", "millions de dirhams", "millions de mad", "millions mad", "millions de dh", "en mdh", "en m mad")):
        return "millions_MAD"
    if any(k in t for k in ("en milliers", "milliers de dirhams", "milliers de mad", "milliers mad", "milliers de dh", "en kdh", "en kmad")):
        return "milliers_MAD"
    if any(k in t for k in ("en dirhams", "en mad", "en dh")):
        return "MAD"

    warnings.warn("Unité financière non détectée sur la page.", UserWarning, stacklevel=2)
    return None