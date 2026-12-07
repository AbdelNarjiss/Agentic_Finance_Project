from src.btp.coherence import (
    verifier_actif_egal_passif,
    verifier_ca_segments,
    verifier_coherence_inter_rapports,
    verifier_resultat_net_cpc_flux,
    verifier_somme_postes,
    verifier_variation_tresorerie,
)


def test_actif_egal_passif():
    assert verifier_actif_egal_passif(1000.0, 1000.0)["statut"] == "OK"
    res = verifier_actif_egal_passif(1000.0, 950.0)
    assert res["statut"] == "ERREUR"
    assert res["ecart"] == 50.0


def test_somme_postes():
    assert verifier_somme_postes([400.0, 600.0], 1000.0, nom="actif")["statut"] == "OK"
    assert verifier_somme_postes([400.0, 500.0], 1000.0, nom="actif")["statut"] == "ERREUR"


def test_ca_segments():
    assert verifier_ca_segments([300.0, 700.0], 1000.0)["statut"] == "OK"
    assert verifier_ca_segments([300.0, 600.0], 1000.0)["statut"] == "ERREUR"


def test_variation_tresorerie():
    # Exemple réel basé sur la logique des flux : 483 + 1737 - 2541 + 2337 = 2016
    assert verifier_variation_tresorerie(483.0, 1737.0, -2541.0, 2337.0, 2016.0)["statut"] == "OK"
    assert verifier_variation_tresorerie(483.0, 1737.0, -2541.0, 2337.0, 1500.0)["statut"] == "ERREUR"


def test_resultat_net_cpc_flux():
    assert verifier_resultat_net_cpc_flux(952.0, 952.0)["statut"] == "OK"
    assert verifier_resultat_net_cpc_flux(952.0, 900.0)["statut"] == "ERREUR"


def test_coherence_inter_rapports():
    assert verifier_coherence_inter_rapports(521.8, 521.8, "resultat_net")["statut"] == "OK"
    assert verifier_coherence_inter_rapports(521.8, 500.0, "resultat_net")["statut"] == "ERREUR"