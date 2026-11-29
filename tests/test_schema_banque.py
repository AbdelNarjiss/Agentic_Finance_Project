import pytest
from pydantic import ValidationError

from src.schemas import LigneFinanciere


def ligne(**surcharge):
    """Ligne bancaire valide par défaut ; on change seulement ce qu'on teste."""
    base = dict(
        societe="Attijariwafa Bank", secteur="banque", exercice=2024,
        etat="compte_de_resultat", poste="produit_net_bancaire",
        valeur=1234.5, unite="millions_MAD",
        document_source="rapport_financier_2024.pdf", page=42,
    )
    base.update(surcharge)
    return LigneFinanciere(**base)


@pytest.mark.parametrize("poste", [
    "produit_net_bancaire", "cout_du_risque", "creances_clientele",
    "depots_clientele", "creances_en_souffrance", "resultat_net",
    "capitaux_propres", "total_actif", "ratio_solvabilite",
])
def test_tous_les_postes_banque_acceptes(poste):
    assert ligne(poste=poste).poste == poste


def test_poste_inconnu_rejete():
    with pytest.raises(ValidationError):
        ligne(poste="bidon")


def test_page_zero_rejetee():
    with pytest.raises(ValidationError):
        ligne(page=0)


def test_unite_invalide_rejetee():
    with pytest.raises(ValidationError):
        ligne(unite="euros")

def test_secteur_obligatoire():
    with pytest.raises(ValidationError) as erreur:
        LigneFinanciere(
            societe="Attijariwafa Bank", exercice=2024,
            etat="compte_de_resultat", poste="produit_net_bancaire",
            valeur=1234.5, unite="millions_MAD",
            document_source="2024.pdf", page=42,
        )
    assert erreur.value.errors()[0]["loc"] == ("secteur",)