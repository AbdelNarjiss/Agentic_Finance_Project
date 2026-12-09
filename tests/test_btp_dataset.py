from src.btp.coherence import verifier_coherence_dataset
from src.btp.dataset import BLOCS, annonce_exercice, composer, lire_bloc
from src.schemas import LigneFinanciere


def ligne(libelle, *valeurs):
    return {"libelle_brut": libelle, "valeurs": list(valeurs)}


def test_composer_additionne_les_lignes_d_une_recette():
    lignes = {"dettes financieres non courantes": (100.0, 80.0),
              "dettes financieres courantes": (20.0, 10.0)}
    assert composer(BLOCS["passif"]["dettes_financieres"], lignes) == (120.0, 90.0)


def test_composer_prend_la_valeur_absolue_des_dotations():
    lignes = {"resultat d'exploitation": (200.0, 150.0), "dotations d'exploitation": (-30.0, -20.0)}
    assert composer(BLOCS["resultat"]["ebitda"], lignes) == (230.0, 170.0)


def test_composer_refuse_une_recette_incomplete():
    lignes = {"dettes financieres non courantes": (100.0, 80.0)}
    assert composer(BLOCS["passif"]["dettes_financieres"], lignes) is None


def test_actif_et_passif_separes_quand_le_libelle_se_repete():
    page = [ligne("Stocks", 5.0, 4.0), ligne("Clients et comptes rattachés", 6.0, 5.0),
            ligne("TRÉSORERIE", 9.0, 8.0), ligne("TOTAL ACTIF", 20.0, 17.0),
            ligne("TOTAL CAPITAUX PROPRES", 10.0, 9.0), ligne("Dettes et emprunts", 1.0, 1.0),
            ligne("DETTES ET EMPRUNTS", 3.0, 2.0), ligne("Fournisseurs et comptes rattachés", 4.0, 4.0),
            ligne("TRÉSORERIE", 3.0, 2.0), ligne("TOTAL PASSIF", 20.0, 17.0)]
    assert lire_bloc("actif", page)["tresorerie"] == (9.0, 8.0)
    # sous-total des dettes (3) + trésorerie passive (3)
    assert lire_bloc("passif", page)["dettes_financieres"] == (6.0, 4.0)


def test_bloc_incomplet_non_retenu():
    assert lire_bloc("actif", [ligne("TOTAL ACTIF", 20.0, 17.0)]) is None


def test_annonce_exercice():
    assert annonce_exercice("ACTIF 31-déc-25 31-déc-24", 2025)
    assert annonce_exercice("A u 31 décembre 2025", 2025)
    assert not annonce_exercice("Au 31 décembre 2024", 2025)


def test_ecart_entre_deux_rapports_du_meme_exercice():
    commun = dict(societe="X", secteur="btp", exercice=2024, etat="bilan", poste="stocks",
                  unite="milliers_MAD", page=1)
    lignes = [LigneFinanciere(**commun, valeur=10.0, document_source="2024.pdf"),
              LigneFinanciere(**commun, valeur=15.0, document_source="2025.pdf")]
    ecarts = verifier_coherence_dataset(lignes)
    assert [e["regle"] for e in ecarts] == ["coherence_inter_rapports_stocks"]
