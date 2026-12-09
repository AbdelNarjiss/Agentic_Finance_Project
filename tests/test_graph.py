"""Parcours du graphe avec un faux LLM."""

import json

from src.agents.llm import ErreurLLM
from src.agents.passages import Passage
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


EXTRAIT = "Le comité des risques suit le risque de crédit de la banque."
ANALYSE = json.dumps([{
    "theme": "credit", "constat": "Le suivi du risque de crédit reste confié au comité.",
    "preuves": [{"id": "P1", "citation": EXTRAIT}, {"id": "P2", "citation": EXTRAIT}]}])


def chercher(societe, exercice):
    return {f"P{i}": Passage(societe, annee, f"CIH/{annee}.pdf", 7, EXTRAIT)
            for i, annee in enumerate((exercice - 1, exercice), 1)}


def lancer_avec_analyse(reponses):
    suite = iter(reponses)
    graphe = construire_graphe(lambda c, e: next(suite), donnees, chercher)
    return graphe.invoke({"exercice": 2025})


def test_analyse_rejetee_puis_acceptee():
    etat = lancer_avec_analyse([BON, "pas du JSON", ANALYSE])
    assert etat["essais_analyse"] == 2 and etat["alertes"] == []
    assert "[CIH/2024.pdf p.7]" in etat["note"]


def test_analyse_en_echec_la_note_sort_quand_meme():
    etat = lancer_avec_analyse([BON] + ["[]"] * ESSAIS_MAX)
    assert etat["essais_analyse"] == ESSAIS_MAX
    assert "Analyse de texte non disponible." in etat["note"]
    assert etat["note"].rstrip().endswith("pas un conseil en investissement.")
    assert etat["alertes"]


def test_constats_valides_gardes_apres_trois_essais():
    melange = json.dumps(json.loads(ANALYSE) + [{
        "theme": "climat", "constat": "Le climat est suivi.", "preuves": []}])
    etat = lancer_avec_analyse([BON] + [melange] * ESSAIS_MAX)
    assert etat["essais_analyse"] == ESSAIS_MAX
    assert "reste confié au comité" in etat["note"]
    assert "Le climat est suivi." not in etat["note"]
    assert "écartés" in etat["alertes"][0]


def test_rapport_manquant_arrete_avant_tout():
    suite = []
    graphe = construire_graphe(lambda c, e: suite.append(c), donnees,
                               collecter=lambda: ["CIH/2025.pdf : 3 échecs"],
                               parser=lambda: suite.append("parser"))
    etat = graphe.invoke({"exercice": 2025})
    assert suite == [] and etat["note"] == ""
    assert etat["erreurs"] == ["CIH/2025.pdf : 3 échecs"]


def test_ordre_de_la_preparation_et_indexation_en_panne():
    suite = []

    def indexer():
        suite.append("indexer")
        raise RuntimeError("modèle absent")

    graphe = construire_graphe(
        lambda c, e: BON, donnees,
        collecter=lambda: suite.append("collecter") or [],
        parser=lambda: suite.append("parser") or [], indexer=indexer)
    etat = graphe.invoke({"exercice": 2025})
    assert suite == ["collecter", "parser", "indexer"]
    assert etat["note"] and etat["alertes"] == ["indexation : modèle absent"]


def test_comparaison_limitee_aux_societes_choisies():
    autres = [l.model_copy(update={"societe": "Crédit du Maroc"}) for l in donnees()]
    graphe = construire_graphe(lambda c, e: BON, lambda: donnees() + autres)
    etat = graphe.invoke({"exercice": 2025, "societes": ["CIH Bank"]})
    assert {l.societe for l in etat["lignes"]} == {"CIH Bank"}
    assert etat["note"] and "CDM" not in etat["note"]
