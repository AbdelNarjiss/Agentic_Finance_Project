from src.btp.ratios import (
    bfr_jours_ca,
    carnet_sur_ca,
    croissance_ca,
    dette_nette_sur_ebitda,
    gearing,
    marge_ebitda,
    marge_exploitation,
    marge_nette,
    roe,
)


def test_croissance_ca():
    assert croissance_ca(1200.0, 1000.0) == 20.0
    assert croissance_ca(1000.0, 0.0) is None


def test_marges():
    assert marge_ebitda(250.0, 1000.0) == 25.0
    assert marge_exploitation(150.0, 1000.0) == 15.0
    assert marge_nette(100.0, 1000.0) == 10.0


def test_dette_nette_et_gearing():
    # Dette nette = 500 - 100 = 400
    assert dette_nette_sur_ebitda(500.0, 100.0, 200.0) == 2.0
    assert gearing(500.0, 100.0, 800.0) == 50.0


def test_bfr_jours_ca():
    res = bfr_jours_ca(creances_clients=365.0, stocks=182.5, dettes_fournisseurs=365.0, ca=3650.0)
    assert res["delai_clients_j"] == 36.5
    assert res["rotation_stocks_j"] == 18.2 or res["rotation_stocks_j"] == 18.3
    assert res["delai_fournisseurs_j"] == 36.5


def test_roe():
    assert roe(150.0, 1000.0) == 15.0


def test_carnet_sur_ca():
    assert carnet_sur_ca(1500.0, 1000.0) == 1.5
    assert carnet_sur_ca(None, 1000.0) is None