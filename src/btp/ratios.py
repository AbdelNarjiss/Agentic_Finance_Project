from typing import Optional


def _div(numerateur: float, denominateur: float) -> Optional[float]:
    """Division sécurisée : retourne None si le dénominateur est nul."""
    if denominateur == 0:
        return None
    return numerateur / denominateur


def croissance_ca(ca_n: float, ca_n_moins_1: float) -> Optional[float]:
    """Croissance du chiffre d'affaires (en proportion, ex: 0.20 pour +20%)."""
    return _div(ca_n - ca_n_moins_1, ca_n_moins_1)


def marge_ebitda(ebitda: float, ca: float) -> Optional[float]:
    """Marge d'EBITDA (en proportion)."""
    return _div(ebitda, ca)


def marge_exploitation(resultat_exploitation: float, ca: float) -> Optional[float]:
    """Marge d'exploitation / opérationnelle (en proportion)."""
    return _div(resultat_exploitation, ca)


def marge_nette(resultat_net: float, ca: float) -> Optional[float]:
    """Marge nette (en proportion)."""
    return _div(resultat_net, ca)


def dette_nette(dettes_financieres: float, tresorerie: float) -> float:
    """Dette nette = Dettes financières - Trésorerie."""
    return dettes_financieres - tresorerie


def dette_nette_sur_ebitda(dettes_financieres: float, tresorerie: float, ebitda: float) -> Optional[float]:
    """Ratio Dette nette / EBITDA (en multiple / nombre d'années)."""
    return _div(dette_nette(dettes_financieres, tresorerie), ebitda)


def gearing(dettes_financieres: float, tresorerie: float, capitaux_propres: float) -> Optional[float]:
    """Gearing = Dette nette / Capitaux propres (en proportion)."""
    return _div(dette_nette(dettes_financieres, tresorerie), capitaux_propres)


def bfr_jours_ca(
    creances_clients: float,
    stocks: float,
    dettes_fournisseurs: float,
    ca: float,
) -> dict[str, Optional[float]]:
    """
    Besoin en fonds de roulement en jours de CA + ses 3 composantes :
    délai clients (DSO), rotation des stocks (DIO), délai fournisseurs (DPO).
    """
    if ca == 0:
        return {"delai_clients_j": None, "rotation_stocks_j": None, "delai_fournisseurs_j": None, "bfr_jours_ca": None}

    dso = (creances_clients / ca) * 365
    dio = (stocks / ca) * 365
    dpo = (dettes_fournisseurs / ca) * 365
    bfr_j = dso + dio - dpo

    return {
        "delai_clients_j": dso,
        "rotation_stocks_j": dio,
        "delai_fournisseurs_j": dpo,
        "bfr_jours_ca": bfr_j,
    }


def roe(resultat_net: float, capitaux_propres: float) -> Optional[float]:
    """ROE = Résultat net / Capitaux propres (en proportion)."""
    return _div(resultat_net, capitaux_propres)


def carnet_sur_ca(carnet_de_commandes: Optional[float], ca: float) -> Optional[float]:
    """Carnet de commandes / CA (en années de visibilité), si publié."""
    if carnet_de_commandes is None:
        return None
    return _div(carnet_de_commandes, ca)