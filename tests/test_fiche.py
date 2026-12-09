"""Fiche société : valeurs du bon rapport, rangs, constats écrits par le code."""

from app.fiche import (chiffres_cles, nombre, phrases, pourcentage, rangs, tableau_ratios,
                       vigilance)


def ligne(societe, exercice, poste, valeur, document, page=10):
    return {"societe": societe, "exercice": str(exercice), "poste": poste,
            "valeur": str(valeur), "unite": "milliers_MAD", "document_source": document,
            "page": str(page)}


def ratio(societe, exercice, nom, valeur):
    return {"societe": societe, "exercice": str(exercice), "ratio": nom,
            "valeur": str(valeur), "sources": f"x {exercice} : d/{exercice}.pdf p.1"}


DATASET = [
    ligne("A", 2025, "chiffre_affaires", 120, "a/A_2025.pdf"),
    ligne("A", 2024, "chiffre_affaires", 100, "a/A_2025.pdf", 11),  # N-1 du rapport 2025 : ignoré
    ligne("A", 2024, "chiffre_affaires", 90, "a/A_2024.pdf", 7),
]


def test_chaque_exercice_vient_de_son_propre_rapport():
    cle = chiffres_cles(DATASET, "btp", "A", 2025)[0]
    assert (cle["valeur"], cle["precedent"]) == (120.0, 90.0)
    assert cle["source"] == ("a/A_2025.pdf", 10) and cle["source_precedent"] == ("a/A_2024.pdf", 7)
    assert round(cle["variation"], 3) == 0.333 and cle["unite"] == "milliers de MAD"


def test_sans_exercice_precedent_pas_de_variation():
    cle = chiffres_cles(DATASET, "btp", "A", 2025, avec_precedent=False)[0]
    assert cle["precedent"] is None and cle["variation"] is None


def test_poste_absent_n_est_pas_invente():
    assert chiffres_cles(DATASET, "banque", "A", 2025) == []


def test_formats():
    assert nombre(1401699) == "1 401 699" and nombre(-5) == "−5"
    assert pourcentage(0.2444) == "+24,4 %" and pourcentage(-0.05) == "−5,0 %"


RATIOS = [ratio(s, a, "roe", v) for s, v in (("A", 0.30), ("B", 0.20), ("C", 0.10))
          for a in (2025,)] + [ratio("A", 2024, "roe", 0.25)]


def test_rangs_du_plus_eleve_au_plus_bas():
    r = rangs(RATIOS, ["A", "B", "C"], 2025)
    assert r["roe"] == {"A": (1, 3), "B": (2, 3), "C": (3, 3)}


def test_pas_de_rang_sous_trois_societes():
    assert rangs(RATIOS, ["A", "B"], 2025) == {}


def test_tableau_et_constats():
    r = rangs(RATIOS, ["A", "B", "C"], 2025)
    ligne_roe = tableau_ratios(RATIOS, "A", 2025, r)[0]
    assert (ligne_roe["precedent"], ligne_roe["valeur"], ligne_roe["rang"]) == (
        "25,0 %", "30,0 %", "1er sur 3")
    constats = phrases(RATIOS, "A", 2025, r)
    assert any("la plus élevée" in c and "ROE" in c for c in constats)
    assert any("Plus forte hausse entre 2024 et 2025 : ROE, +5,0 points." in c for c in constats)


def test_mode_exercice_seul_sans_variation_ni_valeur_precedente():
    r = rangs(RATIOS, ["A", "B", "C"], 2025)
    assert tableau_ratios(RATIOS, "A", 2025, r, avec_precedent=False)[0]["precedent"] is None
    assert not any("hausse" in c or "baisse" in c
                   for c in phrases(RATIOS, "A", 2025, r, avec_precedent=False))


def test_vigilance_de_la_societe_et_generale():
    notes = ((None, "générale"), ("A", "pour A"), ("B", "pour B"))
    assert vigilance(notes, "A") == ["générale", "pour A"]
