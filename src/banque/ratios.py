"""Ratios bancaires : fonctions pures.

Chaque ratio est une proportion (0.12 = 12 %). None si le dénominateur est nul.
Les deux montants doivent être exprimés dans la même unité.
"""


def _diviser(numerateur: float, denominateur: float) -> float | None:
    return None if denominateur == 0 else numerateur / denominateur


def credits_sur_depots(creances: float, depots: float) -> float | None:
    """Part des dépôts de la clientèle prêtée à la clientèle."""
    return _diviser(creances, depots)


def cout_du_risque_sur_creances(cout_du_risque: float, creances: float) -> float | None:
    """Coût du risque rapporté aux créances sur la clientèle.

    Le coût du risque est publié en négatif (une charge) : le signe est inversé,
    un résultat positif est donc une charge et un résultat négatif une reprise.
    """
    return _diviser(-cout_du_risque, creances)


def roe(resultat_net: float, capitaux_propres: float) -> float | None:
    """Rentabilité des capitaux propres de fin d'exercice."""
    return _diviser(resultat_net, capitaux_propres)


def roa(resultat_net: float, total_actif: float) -> float | None:
    """Rentabilité du total actif de fin d'exercice."""
    return _diviser(resultat_net, total_actif)


def croissance_pnb(pnb: float, pnb_precedent: float) -> float | None:
    """Variation du produit net bancaire par rapport à l'exercice précédent."""
    return _diviser(pnb - pnb_precedent, pnb_precedent)
