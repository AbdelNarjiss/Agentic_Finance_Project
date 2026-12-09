from src.btp.tableau_ratios import calculer
from src.schemas import LigneFinanciere


def ligne(poste, exercice, valeur, page=1):
    return LigneFinanciere(societe="X", secteur="btp", exercice=exercice, etat="bilan",
                           poste=poste, valeur=valeur, unite="milliers_MAD",
                           document_source="x/X_RFA_2025.pdf", page=page)


def test_ratios_btp_avec_sources():
    valeurs = {"chiffre_affaires": 730, "ebitda": 146, "resultat_net": 73,
               "capitaux_propres": 365, "dettes_financieres": 100, "tresorerie": 27,
               "creances_clients": 200, "stocks": 100, "dettes_fournisseurs": 100}
    lignes = [ligne(p, 2025, v) for p, v in valeurs.items()]
    lignes.append(ligne("chiffre_affaires", 2024, 584, page=7))
    tableau = {r.ratio: r for r in calculer(lignes)}
    assert {n: round(r.valeur, 4) for n, r in tableau.items()} == {
        "croissance_ca": 0.25, "marge_ebitda": 0.2, "marge_nette": 0.1, "roe": 0.2,
        "gearing": 0.2, "bfr_jours_ca": 100.0,
    }
    assert [s.page for s in tableau["croissance_ca"].sources] == [1, 7]


def test_poste_absent_signale_sans_valeur():
    tableau = {r.ratio: r for r in calculer([ligne("ebitda", 2025, 10)])}
    assert tableau["marge_ebitda"].valeur is None
    assert tableau["marge_ebitda"].manquants == ("chiffre_affaires 2025",)
