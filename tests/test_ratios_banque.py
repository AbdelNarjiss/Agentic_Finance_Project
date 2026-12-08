import pytest

from src.banque.ratios import (
    cout_du_risque_sur_creances,
    credits_sur_depots,
    croissance_pnb,
    roa,
    roe,
)


@pytest.mark.parametrize("ratio, entrees, attendu", [
    (credits_sur_depots, (80, 100), 0.8),
    (credits_sur_depots, (120, 100), 1.2),
    (cout_du_risque_sur_creances, (-2, 100), 0.02),   # charge
    (cout_du_risque_sur_creances, (2, 100), -0.02),   # reprise nette
    (roe, (10, 100), 0.1),
    (roe, (-10, 100), -0.1),                          # perte
    (roa, (5, 500), 0.01),
    (croissance_pnb, (110, 100), 0.1),
    (croissance_pnb, (90, 100), -0.1),
])
def test_ratio(ratio, entrees, attendu):
    assert ratio(*entrees) == pytest.approx(attendu)


@pytest.mark.parametrize("ratio", [
    credits_sur_depots, cout_du_risque_sur_creances, roe, roa, croissance_pnb,
])
def test_denominateur_nul(ratio):
    assert ratio(50, 0) is None
