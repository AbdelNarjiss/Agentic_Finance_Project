"""Parcours du graphe avec un faux LLM."""

from src.agents.llm import ErreurLLM
from src.graph import ESSAIS_MAX, construire_graphe
from src.schemas import LigneFinanciere

BON = ("La CIH affiche un ROE de {roe_cih_2025}.")
MAUVAIS = "La CIH affiche un ROE de 10."


def donnees(passif=500.0):
    montants = {
        "total_actif": 500, "total_passif": passif, "creances_clientele": 80,
        "depots_clientele": 100, "capitaux_propres": 100, "produit_net_bancaire": 110,
        "cout_du_risque": -4, "resultat_net": 10,
    }
    return [
        LigneFinanciere(
            societe="CIH Bank", secteur="banque", exercice=exercice, etat="bilan",
            poste=poste, valeur=valeur, unite="milliers_MAD",
            document_source="CIH/2025.pdf", page=24,
        )
        for exercice in (2025, 2024)
        for poste, valeur in montants.items()
    ]


def lancer(reponses, lignes=None):
    appels = []

    def faux(consigne, essai):
        appels.append(consigne)
        reponse = reponses[len(appels) - 1]
        if isinstance(reponse, Exception):
            raise reponse
        return reponse

    graphe = construire_graphe(faux, lambda: lignes or donnees())
    return graphe.invoke({"exercice": 2025}), appels


def test_succes_du_premier_coup():
    etat, appels = lancer([BON])
    assert len(appels) == 1
    assert "10,0 %" in etat["note"]


def test_rejet_puis_correction():
    etat, appels = lancer([MAUVAIS, BON])
    assert len(appels) == 2
    assert "REJETE" in appels[1]
    assert etat["note"]


def test_trois_echecs_puis_alerte():
    etat, appels = lancer([MAUVAIS] * ESSAIS_MAX)
    assert len(appels) == ESSAIS_MAX
    assert etat["note"] == ""
    assert etat["erreurs"]


def test_ecart_de_coherence_sans_appel_au_llm():
    etat, appels = lancer([BON], donnees(passif=499.0))
    assert appels == []
    assert etat["note"] == ""
    assert etat["erreurs"]


def test_llm_indisponible():
    etat, appels = lancer([ErreurLLM("quota dépassé")])
    assert len(appels) == 1 and etat["essais"] == 1
    assert etat["erreurs"] == ["LLM : quota dépassé"]
    assert etat["note"] == ""
