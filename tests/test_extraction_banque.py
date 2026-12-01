"""Tests de l'extraction banque sur de petits exemples (aucun PDF requis)."""

import pytest

from src.banque import extracteur
from src.banque.extracteur import (
    dedoublonner,
    est_candidate,
    extraire_avec_cache,
    regrouper,
)
from src.banque.mapping import (
    LIBELLES,
    detecter_exercice,
    detecter_unite,
    nettoyer_nombre,
    trouver_valeurs,
)
from src.schemas import LigneFinanciere


@pytest.mark.parametrize("cellule, attendu", [
    ("1 234", 1234.0),
    ("1 234,5", 1234.5),
    ("(1 234)", -1234.0),
    ("- 1 234", -1234.0),
    ("-", None),
    ("3.5", None),
    ("Total", None),
])
def test_nettoyer_nombre(cellule, attendu):
    assert nettoyer_nombre(cellule) == attendu


@pytest.mark.parametrize("texte, attendu", [
    ("(En milliers de DH)", "milliers_MAD"),
    ("Montants en millions de dirhams", "millions_MAD"),
    ("Bilan consolidé", None),
    ("en milliers de DH, soit 3 MDH", None),
])
def test_detecter_unite(texte, attendu):
    assert detecter_unite(texte) == attendu


@pytest.mark.parametrize("texte", [
    "31/12/2025 31/12/2024",
    "au 31 décembre 2025",
    "2025 déc. 2024 déc.",
    "déc-25 déc-24",
])
def test_detecter_exercice(texte):
    assert detecter_exercice(texte) == 2025


def test_trouver_valeurs_saute_la_colonne_notes():
    lignes = [["Produit net bancaire", "3.5/3.11", "5 000", "4 000"]]
    motif = LIBELLES["compte_de_resultat"]["produit_net_bancaire"]
    assert trouver_valeurs(lignes, motif) == (5000.0, 4000.0)


def test_trouver_valeurs_ignore_sous_ligne_et_ligne_sectorielle():
    lignes = [
        ["Capitaux propres part du groupe", "9", "8"],
        ["Capitaux propres", "1", "2", "3"],
        ["Capitaux propres", "100", "90"],
    ]
    motif = LIBELLES["bilan"]["capitaux_propres"]
    assert trouver_valeurs(lignes, motif) == (100.0, 90.0)


def test_trouver_valeurs_derniere_occurrence():
    lignes = [["TOTAL", "100", "90"], ["TOTAL", "200", "180"]]
    assert trouver_valeurs(lignes, "total") == (100.0, 90.0)
    assert trouver_valeurs(lignes, "total", dernier=True) == (200.0, 180.0)


def test_est_candidate_exige_tous_les_libelles():
    libelles = LIBELLES["compte_de_resultat"]
    complet = "PRODUIT NET BANCAIRE\r\nCoût du risque\r\nRésultat net"
    assert est_candidate(complet, libelles)
    assert not est_candidate("Produit net bancaire", libelles)


def _lettre(texte, x0, top=10.0):
    return {"text": texte, "x0": x0, "top": top, "fontname": "F"}


def test_dedoublonner_retire_le_faux_gras():
    lettres = [_lettre("B", 10.0), _lettre("B", 10.4), _lettre("B", 18.0),
               _lettre("B", 10.0, top=30.0), _lettre("C", 10.0)]
    assert dedoublonner(lettres) == [lettres[0], *lettres[2:]]


def test_regrouper_separe_les_cellules_par_l_ecart():
    def mot(texte, x0, x1, top):
        return {"text": texte, "x0": x0, "x1": x1, "top": top, "bottom": top + 10}

    mots = [mot("net", 33, 50, 100), mot("Résultat", 0, 30, 100),
            mot("1", 200, 205, 101), mot("234", 208, 225, 101),
            mot("Total", 0, 25, 120)]
    assert regrouper(mots) == [["Résultat net", "1 234"], ["Total"]]


def test_cache_evite_de_retraiter_le_pdf(tmp_path, monkeypatch):
    pdf = tmp_path / "CIH" / "2025.pdf"
    pdf.parent.mkdir()
    pdf.write_bytes(b"contenu")
    appels = []

    def faux(chemin):
        appels.append(chemin)
        return [LigneFinanciere(
            societe="CIH Bank", secteur="banque", exercice=2025, etat="bilan",
            poste="total_actif", valeur=1.0, unite="milliers_MAD",
            document_source="CIH/2025.pdf", page=24,
        )]

    monkeypatch.setattr(extracteur, "extraire_rapport", faux)
    premier = extraire_avec_cache(pdf, tmp_path / "cache")
    assert extraire_avec_cache(pdf, tmp_path / "cache") == premier
    assert len(appels) == 1

    pdf.write_bytes(b"autre contenu")
    extraire_avec_cache(pdf, tmp_path / "cache")
    assert len(appels) == 2
