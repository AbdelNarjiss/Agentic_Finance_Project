import pytest

from src.banque.echantillon import ecrire, precision, tirer

LIGNES = [
    {"societe": "CIH Bank", "exercice": str(annee), "poste": poste,
     "document_source": "CIH/2025.pdf", "page": "24"}
    for annee in (2025, 2024)
    for poste in ("total_actif", "total_passif", "capitaux_propres")
]


def test_tirage_reproductible_sans_doublon():
    premier = tirer(LIGNES, 4)
    assert premier == tirer(LIGNES, 4)
    assert len({(r["exercice"], r["poste"]) for r in premier}) == 4


def test_tirage_indique_la_colonne():
    for ligne in tirer(LIGNES, 6):
        assert ligne["colonne"] == ("N" if ligne["exercice"] == "2025" else "N-1")
        assert ligne["verdict"] == ""


def test_tirage_equilibre():
    lignes = [
        {"societe": banque, "exercice": str(annee), "poste": poste,
         "document_source": f"{banque}/2025.pdf", "page": "1"}
        for banque in ("A", "B", "C")
        for annee in (2025, 2024)
        for poste in ("p1", "p2", "p3", "p4")
    ]
    tirage = tirer(lignes, 6)
    assert sorted(r["societe"] for r in tirage) == ["A", "A", "B", "B", "C", "C"]
    assert {r["poste"] for r in tirage} == {"p1", "p2", "p3", "p4"}
    assert {r["colonne"] for r in tirage} == {"N", "N-1"}


def test_precision():
    assert precision(["bon", "Bon ", "faux", "bon"]) == 0.75


@pytest.mark.parametrize("verdicts", [[], ["bon", ""], ["oui"]])
def test_precision_refuse_un_verdict_manquant(verdicts):
    with pytest.raises(ValueError):
        precision(verdicts)


def test_n_ecrase_pas_un_fichier_rempli(tmp_path):
    sortie = tmp_path / "echantillon.csv"
    sortie.write_text("mes verdicts", encoding="utf-8")
    with pytest.raises(SystemExit):
        ecrire(4, sortie=sortie)
    assert sortie.read_text(encoding="utf-8") == "mes verdicts"
