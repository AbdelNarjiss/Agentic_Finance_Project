import pytest
from pydantic import ValidationError
from src.schemas import LigneFinanciere
from src.btp.mapping import detecter_unite, nettoyer_nombre, normaliser_poste


def test_schema_valide():
    ligne = LigneFinanciere(
        societe="TGCC",
        secteur="btp",
        exercice=2025,
        periode="annuel",
        etat="compte_de_resultat",
        poste="chiffre_affaires",
        valeur=7473647851.20,
        unite="MAD",
        document_source="2025.pdf",
        page=156,
    )
    assert ligne.valeur == 7473647851.20


def test_schema_rejette_poste_inconnu():
    with pytest.raises(ValidationError):
        LigneFinanciere(
            societe="TGCC",
            secteur="btp",
            exercice=2025,
            etat="compte_de_resultat",
            poste="poste_inexistant",
            valeur=100.0,
            unite="MAD",
            document_source="2025.pdf",
            page=10,
        )


def test_nettoyer_nombre():
    assert nettoyer_nombre("7 473 647 851,20") == 7473647851.2
    assert nettoyer_nombre("(1 250,50)") == -1250.5
    assert nettoyer_nombre("-") is None
    assert nettoyer_nombre("31/12/2025") is None
    assert nettoyer_nombre("Note 3.5") is None


def test_normaliser_poste():
    assert normaliser_poste("Chiffre d’affaires") == "chiffre_affaires"
    assert normaliser_poste("CA") == "chiffre_affaires"
    assert normaliser_poste("Ecarts de conversion") is None
    assert normaliser_poste("Total actif circulant") is None


def test_detecter_unite():
    assert detecter_unite("Compte de résultat (en millions de MAD)") == "millions_MAD"
    assert detecter_unite("Bilan (en milliers de DH)") == "milliers_MAD"
    assert detecter_unite("Bilan (en milliers MAD)") == "milliers_MAD"
    assert detecter_unite("Compte de produits et charges (En dirhams)") == "MAD"
    with pytest.warns(UserWarning):
        assert detecter_unite("Texte sans unité") is None