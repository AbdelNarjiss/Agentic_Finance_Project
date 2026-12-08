"""Rédacteur et vérificateur, sans aucun appel réseau."""

import pytest

from src.agents.faits import citation, classements, construire_faits, evolutions, formater
from src.agents.llm import ATTENTES, ErreurLLM, avec_relances, generer, lire_cle
from src.agents.note import AVERTISSEMENT, assembler
from src.agents.redacteur import construire_consigne
from src.agents.verificateur import verifier_note


def ligne(societe, exercice, valeur, ratio="roe"):
    return {"societe": societe, "exercice": exercice, "ratio": ratio, "valeur": valeur,
            "sources": f"resultat_net {exercice} : X/{exercice}.pdf p.25 | "
                       f"capitaux_propres {exercice} : X/{exercice}.pdf p.24"}


FAITS, _ = construire_faits(
    [ligne("CIH Bank", 2025, 0.114), ligne("CIH Bank", 2024, 0.1),
     ligne("Banque Centrale Populaire", 2025, 0.097)], 2025)

BON = "Le ROE de la CIH atteint {roe_cih_2025}. Celui de la BCP : ROE de {roe_bcp_2025}."


def test_formater_et_citer():
    assert formater(0.1137, "roe") == "11,4 %"
    assert formater(0.0102, "roa") == "1,02 %"
    assert citation("a : X/2025.pdf p.25 | b : X/2025.pdf p.24") == "X/2025.pdf p.24, p.25"


def test_classements_et_evolutions():
    assert classements(FAITS, 2025) == ["ROE : CIH > BCP"]
    assert evolutions(FAITS, 2025) == ["CIH, ROE : en hausse"]


def test_evolution_invisible_apres_arrondi_dite_stable():
    faits, _ = construire_faits(
        [ligne("CIH Bank", 2025, 0.1137), ligne("CIH Bank", 2024, 0.1141)], 2025)
    assert evolutions(faits, 2025) == ["CIH, ROE : stable"]


def test_valeur_sans_source_ecartee():
    faits, manquants = construire_faits([{**ligne("CIH Bank", 2025, 0.1), "sources": ""}], 2025)
    assert faits == [] and len(manquants) == 1


def test_brouillon_correct():
    assert verifier_note(BON, FAITS, 2025) == []


@pytest.mark.parametrize("brouillon, extrait", [
    ("", "texte vide"),
    (BON + " Il gagne {roe_inconnu}.", "balise inconnue"),
    (BON + " Le ROE dépasse 11,4.", "chiffres écrits hors balise"),
    (BON + " La hausse est de dix pour cent.", "quantité écrite hors balise"),
    (BON + " Nous recommandons ce titre.", "formulation de conseil"),
    ("Le ROE atteint {roe_cih_2025}. La BCP a un ROE de {roe_bcp_2025}.", "ne nomme pas CIH"),
    ("La CIH affiche {roe_cih_2025}. La BCP a un ROE de {roe_bcp_2025}.", "ne nomme pas le ratio"),
    (BON + " Le ROE de la CIH était de {roe_cih_2024}.", "doit mentionner 2024"),
    ("Le ROE de la CIH atteint {roe_cih_2025}.", "BCP : aucune valeur"),
])
def test_brouillon_rejete(brouillon, extrait):
    assert any(extrait in e for e in verifier_note(brouillon, FAITS, 2025))


def test_note_remplace_les_balises_et_finit_par_l_avertissement():
    note = assembler(BON, FAITS, 2025)
    assert "11,4 % [X/2025.pdf p.24, p.25]" in note
    assert "{" not in note
    assert note.strip().endswith(AVERTISSEMENT)


def test_consigne_rappelle_les_erreurs():
    consigne = construire_consigne(FAITS, 2025, ["balise inconnue : {x}"], "ancien texte")
    assert "{roe_cih_2025}" in consigne and "ancien texte" in consigne
    assert "balise inconnue : {x}" in consigne


def test_cache_llm_par_essai(tmp_path):
    appels = []

    def faux(consigne, modele):
        appels.append(consigne)
        return "réponse"

    generer("c", 1, tmp_path, faux)
    generer("c", 1, tmp_path, faux)
    generer("c", 2, tmp_path, faux)
    assert len(appels) == 2


def test_cle_lue_dans_env(tmp_path, monkeypatch):
    for nom in ("GEMINI_API_KEY", "Gemini_api_key"):
        monkeypatch.delenv(nom, raising=False)
    env = tmp_path / ".env"
    env.write_text('Gemini_api_key = "abc"\n', encoding="utf-8")
    assert lire_cle(env) == "abc"
    with pytest.raises(ErreurLLM):
        lire_cle(tmp_path / "absent")


class Surcharge(Exception):
    code = 503


def test_relance_apres_surcharge():
    reponses, attentes = [Surcharge(), "ok"], []

    def appel():
        reponse = reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse

    assert avec_relances(appel, attentes.append) == "ok"
    assert attentes == [ATTENTES[0]]


def test_relances_limitees():
    attentes = []

    def appel():
        raise Surcharge()

    with pytest.raises(Surcharge):
        avec_relances(appel, attentes.append)
    assert attentes == list(ATTENTES)
