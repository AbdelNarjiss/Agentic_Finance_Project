import pytest

from src.banque.coherence import (
    POSTES_ATTENDUS,
    verifier_actif_egal_passif,
    verifier_completude,
    verifier_n_moins_1,
    verifier_ordres_de_grandeur,
    verifier_signes,
    verifier_tout,
    verifier_unite,
)
from src.schemas import LigneFinanciere


def ligne(poste, valeur, document="CIH/2025.pdf", unite="milliers_MAD"):
    return LigneFinanciere(
        societe="CIH Bank", secteur="banque", exercice=2024, etat="bilan",
        poste=poste, valeur=valeur, unite=unite,
        document_source=document, page=24,
    )


def test_totaux_egaux():
    assert verifier_actif_egal_passif([ligne("total_actif", 100), ligne("total_passif", 100)]) == []


def test_totaux_differents():
    assert len(verifier_actif_egal_passif([ligne("total_actif", 100), ligne("total_passif", 90)])) == 1


def test_total_manquant():
    assert len(verifier_actif_egal_passif([ligne("total_actif", 100)])) == 1


def test_n_moins_1_ok():
    lignes = [
        ligne("total_actif", 110, document="CIH/2024.pdf"),
        ligne("total_actif", 110),
    ]
    assert verifier_n_moins_1(lignes) == []


def test_n_moins_1_ko():
    lignes = [
        ligne("total_actif", 100, document="CIH/2024.pdf"),
        ligne("total_actif", 110),
    ]
    assert len(verifier_n_moins_1(lignes)) == 1


def test_completude_ok():
    lignes = [ligne(poste, 100) for poste in POSTES_ATTENDUS]
    assert verifier_completude(lignes) == []


def test_completude_ko():
    lignes = [ligne("total_actif", 100)]
    assert len(verifier_completude(lignes)) == 1


def test_unite_ok():
    assert verifier_unite([ligne("total_actif", 100), ligne("total_passif", 100)]) == []


def test_unite_melangee():
    lignes = [ligne("total_actif", 100), ligne("total_passif", 100, unite="millions_MAD")]
    assert len(verifier_unite(lignes)) == 1


def test_ordres_de_grandeur_ok():
    lignes = [ligne("total_actif", 100), ligne("creances_clientele", 60)]
    assert verifier_ordres_de_grandeur(lignes) == []


def test_ordres_de_grandeur_composante_trop_grande():
    lignes = [ligne("total_actif", 100), ligne("depots_clientele", 150)]
    assert len(verifier_ordres_de_grandeur(lignes)) == 1


def test_ordres_de_grandeur_sans_total():
    assert len(verifier_ordres_de_grandeur([ligne("capitaux_propres", 10)])) == 1


@pytest.mark.parametrize("poste, valeur, nombre_ecarts", [
    ("total_actif", 100, 0),
    ("total_actif", -100, 1),
    ("produit_net_bancaire", 0, 1),
    ("cout_du_risque", -5, 0),
    ("cout_du_risque", 0, 0),
    ("cout_du_risque", 5, 1),
    ("resultat_net", -5, 0),  # une perte est possible
])
def test_signes(poste, valeur, nombre_ecarts):
    assert len(verifier_signes([ligne(poste, valeur)])) == nombre_ecarts


def test_verifier_tout_cumule_les_ecarts():
    valeurs = {poste: 10 for poste in POSTES_ATTENDUS}
    valeurs.update(total_actif=100, total_passif=100, cout_du_risque=-5)
    lignes = [ligne(poste, v) for poste, v in valeurs.items()]
    assert verifier_tout(lignes) == []

    # un coût du risque positif et un total passif faux : deux règles réagissent
    valeurs.update(total_passif=90, cout_du_risque=5)
    assert len(verifier_tout([ligne(p, v) for p, v in valeurs.items()])) == 2
