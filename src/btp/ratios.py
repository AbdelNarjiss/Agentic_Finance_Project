from typing import Optional


def _div(numerateur: float, denominateur: float) -> Optional[float]:
    """Division sécurisée : retourne None si le dénominateur est nul."""
    if denominateur == 0:
        return None
    return numerateur / denominateur


def croissance_ca(ca_n: float, ca_n_moins_1: float) -> Optional[float]:
    """Croissance du chiffre d'affaires (en %)."""
    res = _div(ca_n - ca_n_moins_1, ca_n_moins_1)
    return round(res * 100, 2) if res is not None else None


def marge_ebitda(ebitda: float, ca: float) -> Optional[float]:
    """Marge d'EBITDA (en %)."""
    res = _div(ebitda, ca)
    return round(res * 100, 2) if res is not None else None


def marge_exploitation(resultat_exploitation: float, ca: float) -> Optional[float]:
    """Marge d'exploitation / opérationnelle (en %)."""
    res = _div(resultat_exploitation, ca)
    return round(res * 100, 2) if res is not None else None


def marge_nette(resultat_net: float, ca: float) -> Optional[float]:
    """Marge nette (en %)."""
    res = _div(resultat_net, ca)
    return round(res * 100, 2) if res is not None else None


def dette_nette(dettes_financieres: float, tresorerie: float) -> float:
    """Dette nette = Dettes financières - Trésorerie."""
    return round(dettes_financieres - tresorerie, 2)


def dette_nette_sur_ebitda(dettes_financieres: float, tresorerie: float, ebitda: float) -> Optional[float]:
    """Ratio Dette nette / EBITDA (en nombre d'années)."""
    res = _div(dette_nette(dettes_financieres, tresorerie), ebitda)
    return round(res, 2) if res is not None else None


def gearing(dettes_financieres: float, tresorerie: float, capitaux_propres: float) -> Optional[float]:
    """Gearing = Dette nette / Capitaux propres (en %)."""
    res = _div(dette_nette(dettes_financieres, tresorerie), capitaux_propres)
    return round(res * 100, 2) if res is not None else None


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

    dso = round((creances_clients / ca) * 365, 1)
    dio = round((stocks / ca) * 365, 1)
    dpo = round((dettes_fournisseurs / ca) * 365, 1)
    bfr_j = round(dso + dio - dpo, 1)

    return {
        "delai_clients_j": dso,
        "rotation_stocks_j": dio,
        "delai_fournisseurs_j": dpo,
        "bfr_jours_ca": bfr_j,
    }


def roe(resultat_net: float, capitaux_propres: float) -> Optional[float]:
    """ROE = Résultat net / Capitaux propres (en %)."""
    res = _div(resultat_net, capitaux_propres)
    return round(res * 100, 2) if res is not None else None


def carnet_sur_ca(carnet_de_commandes: Optional[float], ca: float) -> Optional[float]:
    """Carnet de commandes / CA (en années de visibilité), si publié."""
    if carnet_de_commandes is None:
        return None
    res = _div(carnet_de_commandes, ca)
    return round(res, 2) if res is not None else None