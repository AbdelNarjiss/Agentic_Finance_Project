import pytest

from src.banque.tableau_ratios import DEFINITIONS, calculer_tableau, citer
from src.schemas import LigneFinanciere


def ligne(poste, valeur, exercice=2025, document="CIH/2025.pdf", unite="milliers_MAD"):
    return LigneFinanciere(
        societe="CIH Bank", secteur="banque", exercice=exercice, etat="bilan",
        poste=poste, valeur=valeur, unite=unite, document_source=document, page=24,
    )


def par_nom(tableau, exercice=2025):
    return {r.ratio: r for r in tableau if r.exercice == exercice}


def rapport_complet():
    return [
        ligne("produit_net_bancaire", 110),
        ligne("produit_net_bancaire", 100, exercice=2024),
        ligne("creances_clientele", 80),
        ligne("depots_clientele", 100),
        ligne("cout_du_risque", -4),
        ligne("resultat_net", 10),
        ligne("capitaux_propres", 100),
        ligne("total_actif", 500),
    ]


def test_valeurs_calculees():
    tableau = par_nom(calculer_tableau(rapport_complet()))
    attendu = {"croissance_pnb": 0.1, "credits_sur_depots": 0.8,
               "cout_du_risque_sur_creances": 0.05, "roe": 0.1, "roa": 0.02}
    assert set(tableau) == set(attendu) == set(DEFINITIONS)
    for nom, valeur in attendu.items():
        assert tableau[nom].valeur == pytest.approx(valeur)


def test_chaque_ratio_cite_ses_sources():
    roe = par_nom(calculer_tableau(rapport_complet()))["roe"]
    assert [s.poste for s in roe.sources] == ["resultat_net", "capitaux_propres"]
    assert "CIH/2025.pdf p.24" in citer(roe)


def test_les_chiffres_viennent_du_rapport_de_l_exercice():
    ancien = ligne("produit_net_bancaire", 50, exercice=2024, document="CIH/2024.pdf")
    tableau = calculer_tableau(rapport_complet() + [ancien])
    croissance = par_nom(tableau)["croissance_pnb"]
    assert croissance.valeur == pytest.approx(0.1)
    assert {s.document_source for s in croissance.sources} == {"CIH/2025.pdf"}


def test_poste_manquant_pas_de_valeur_inventee():
    lignes = [l for l in rapport_complet() if l.poste != "capitaux_propres"]
    roe = par_nom(calculer_tableau(lignes))["roe"]
    assert roe.valeur is None
    assert roe.manquants == ("capitaux_propres 2025",)


def test_unites_melangees_refusees():
    lignes = [ligne("creances_clientele", 80),
              ligne("depots_clientele", 100, unite="millions_MAD")]
    with pytest.raises(ValueError):
        calculer_tableau(lignes)
