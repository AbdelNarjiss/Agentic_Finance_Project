import re
import unicodedata
from typing import Optional

# Table de correspondance : libellé nettoyé (minuscule, sans accent) -> poste normalisé
MAPPING_BTP: dict[str, str] = {
    # Compte de résultat (CPC)
    "chiffre d'affaires": "chiffre_affaires",
    "chiffre d affaires": "chiffre_affaires",
    "ca": "chiffre_affaires",
    "ventes de biens et services produits": "chiffre_affaires",
    "ebitda": "ebitda",
    "excedent brut d'exploitation": "ebitda",
    "ebe": "ebitda",
    "resultat d'exploitation": "resultat_exploitation",
    "resultat operationnel": "resultat_exploitation",
    "resultat net": "resultat_net",
    "resultat net part du groupe": "resultat_net",
    "resultat net de l'exercice": "resultat_net",
    # Bilan
    "stocks": "stocks",
    "creances de l'actif circulant": "creances_clients",
    "clients et comptes rattaches": "creances_clients",
    "fournisseurs et comptes rattaches": "dettes_fournisseurs",
    "tresorerie actif": "tresorerie",
    "tresorerie et equivalents de tresorerie": "tresorerie",
    "dettes de financement": "dettes_financieres",
    "dettes financieres": "dettes_financieres",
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


def _normaliser_texte(texte: str) -> str:
    """Met en minuscule, remplace les apostrophes courbes, enlève les accents et réduit les espaces."""
    texte = texte.lower().strip()
    texte = texte.replace("’", "'").replace("‘", "'")
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode("utf-8")
    return re.sub(r"\s+", " ", texte)


def normaliser_poste(libelle_brut: str) -> Optional[str]:
    """Traduit un libellé brut de PDF vers son poste BTP normalisé, ou None si inconnu."""
    if not libelle_brut:
        return None
    cle = _normaliser_texte(libelle_brut)

    # 1. Correspondance exacte
    if cle in MAPPING_BTP:
        return MAPPING_BTP[cle]

    # 2. Correspondance partielle (ex: "XIII RESULTAT NET (XI - XII)")
    for motif, poste_officiel in MAPPING_BTP.items():
        if motif in cle:
            return poste_officiel

    return None


def nettoyer_nombre(valeur_brute: str) -> Optional[float]:
    """
    Convertit une cellule financière texte en float.
    Exemples :
      "7 473 647 851,20" -> 7473647851.2
      "(1 250,50)"       -> -1250.5
      "-" ou ""          -> None
    """
    if not valeur_brute:
        return None

    s = str(valeur_brute).strip()
    if s in ("-", "—", "–", "", "N/A", "n/a"):
        return None

    # Gestion des négatifs entre parenthèses : (123,45) -> -123.45
    est_negatif = s.startswith("(") and s.endswith(")")
    if est_negatif:
        s = s[1:-1].strip()

    # Supprime espaces (y compris espaces insécables \xa0) et remplace la virgule par un point
    s = s.replace("\xa0", "").replace(" ", "").replace(",", ".")

    # Garde uniquement chiffres, signe moins et point décimal
    s = re.sub(r"[^0-9.\-]", "", s)
    if not s or s in ("-", "."):
        return None

    try:
        nombre = float(s)
        return -abs(nombre) if est_negatif else nombre
    except ValueError:
        return None


def detecter_unite(texte_page: str) -> str:
    """Détecte l'unité mentionnée en haut d'un tableau financier."""
    t = _normaliser_texte(texte_page)
    if "millions de dirhams" in t or "millions de mad" in t or "en mdh" in t or "en m mad" in t:
        return "millions_MAD"
    if "milliers de dirhams" in t or "milliers de mad" in t or "en kdh" in t or "en kmad" in t:
        return "milliers_MAD"
    return "MAD"