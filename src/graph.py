"""Graphe LangGraph : du dataset à la note comparative.

    collecter -> parser -> indexer -> charger -> controler -> rediger -> verifier -> analyser -> controler_analyse -> assembler
                   |            ^          |          ^               |
                   v            +----------+          +---------------+
                 alerte <------------------+   (erreurs : 3 essais au plus par boucle)

L'échec de l'analyse de texte n'annule pas la note : après 3 essais, seuls les
constats vérifiés sont gardés et une alerte détaille les autres.

Usage : python -m src.graph --exercice 2025
Les nœuds appellent des fonctions testées ; aucune logique métier ici.
"""

import argparse
import sys
from pathlib import Path
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from src.agents import analyste, collecteur, index, llm, stabilite
from src.agents.faits import Fait, construire_faits
from src.agents.note import assembler
from src.agents.passages import Passage
from src.agents.redacteur import construire_consigne
from src.agents.verificateur import verifier_note
from src.agents.verificateur_texte import Constat, verifier_analyse
from src.banque import extracteur, tableau_ratios
from src.banque.coherence import verifier_tout
from src.banque.tableau_ratios import calculer_tableau, citer, lire_donnees
from src.schemas import LigneFinanciere

ESSAIS_MAX = 3


class Etat(TypedDict, total=False):
    exercice: int
    societes: list[str]  # comparaison limitée à celles-ci ; toutes si absent
    lignes: list[LigneFinanciere]
    faits: list[Fait]
    manquants: list[str]
    brouillon: str
    erreurs: list[str]
    essais: int
    note: str
    panne: bool  # LLM injoignable : pas de nouvel essai
    # analyse de texte, par société
    passages: dict[str, dict[str, Passage]]
    reponses: dict[str, str]
    analyses: dict[str, list[Constat]]
    partiels: dict[str, list[Constat]]  # constats valides d'une réponse rejetée
    erreurs_analyse: dict[str, list[str]]
    essais_analyse: int
    alertes: list[str]


def construire_graphe(
    generer: Callable[[str, int], str] = llm.generer,
    lire: Callable[[], list[LigneFinanciere]] = lire_donnees,
    chercher: analyste.Recherche | None = None,
    lire_rapports: analyste.Lecture | None = None,
    themes_repris: Callable[[str, int], dict] | None = None,
    collecter: Callable[[], list[str]] | None = None,
    parser: Callable[[], list[str]] | None = None,
    indexer: Callable[[], None] | None = None,
):
    """Graphe compilé ; les fonctions sont remplaçables pour les tests.

    Sans `chercher`, la note est produite sans analyse de texte.
    """

    # préparation : sans fonction fournie, l'étape ne fait rien
    def etape_collecter(etat: Etat) -> Etat:
        return {"erreurs": collecter() if collecter else [], "essais": 0, "alertes": []}

    def etape_parser(etat: Etat) -> Etat:
        return {"erreurs": parser() if parser else []}

    def etape_indexer(etat: Etat) -> Etat:
        try:
            if indexer:
                indexer()
        except Exception as erreur:  # la note chiffrée reste possible
            return {"alertes": etat["alertes"] + [f"indexation : {erreur}"]}
        return {}

    def charger(etat: Etat) -> Etat:
        choisies = etat.get("societes")
        lignes = [l for l in lire() if not choisies or l.societe in choisies]
        return {"lignes": lignes, "erreurs": [], "essais": 0, "brouillon": "",
                "passages": {}, "reponses": {}, "analyses": {}, "partiels": {}, "erreurs_analyse": {},
                "essais_analyse": 0}

    def controler(etat: Etat) -> Etat:
        ecarts = verifier_tout(etat["lignes"])
        if ecarts:
            return {"erreurs": ecarts}
        ratios = [
            {"societe": r.societe, "exercice": r.exercice, "ratio": r.ratio,
             "valeur": r.valeur, "sources": citer(r)}
            for r in calculer_tableau(etat["lignes"])
        ]
        faits, manquants = construire_faits(ratios, etat["exercice"])
        if not any(f.exercice == etat["exercice"] for f in faits):
            return {"erreurs": [f"aucune donnée pour l'exercice {etat['exercice']}"]}
        return {"faits": faits, "manquants": manquants}

    def rediger(etat: Etat) -> Etat:
        consigne = construire_consigne(
            etat["faits"], etat["exercice"], etat["erreurs"], etat["brouillon"])
        essai = etat["essais"] + 1
        try:
            return {"brouillon": generer(consigne, essai), "essais": essai}
        except llm.ErreurLLM as erreur:
            return {"panne": True, "essais": essai, "erreurs": [f"LLM : {erreur}"]}

    def verifier(etat: Etat) -> Etat:
        return {"erreurs": verifier_note(etat["brouillon"], etat["faits"], etat["exercice"])}

    def a_analyser(etat: Etat) -> list[str]:
        societes = {f.societe for f in etat["faits"] if f.exercice == etat["exercice"]}
        return sorted(societes - set(etat["analyses"]))

    def analyser(etat: Etat) -> Etat:
        passages = dict(etat["passages"])
        reponses, alertes = {}, list(etat["alertes"])
        essai = etat["essais_analyse"] + 1
        for societe in a_analyser(etat):
            try:
                if societe not in passages:
                    passages[societe] = chercher(societe, etat["exercice"])
                annees = {p.exercice for p in passages[societe].values()}
                if annees != {etat["exercice"] - 1, etat["exercice"]}:
                    continue  # rien à comparer : inutile d'interroger le LLM
                consigne = analyste.construire_consigne(
                    societe, etat["exercice"], passages[societe],
                    etat["erreurs_analyse"].get(societe), etat["reponses"].get(societe, ""))
                reponses[societe] = generer(consigne, essai)
            except Exception as erreur:  # index illisible, LLM injoignable...
                alertes.append(f"analyse de {societe} : {erreur}")
        return {"passages": passages, "reponses": reponses,
                "essais_analyse": essai, "alertes": alertes}

    def controler_analyse(etat: Etat) -> Etat:
        analyses, erreurs = dict(etat["analyses"]), {}
        partiels = dict(etat["partiels"])
        for societe, reponse in etat["reponses"].items():
            rapports = lire_rapports(societe, etat["exercice"]) if lire_rapports else None
            constats, problemes = verifier_analyse(
                reponse, etat["passages"][societe], etat["exercice"], rapports)
            if problemes:
                erreurs[societe] = problemes
                if len(constats) > len(partiels.get(societe, [])):
                    partiels[societe] = constats
            else:
                analyses[societe] = constats
        return {"analyses": analyses, "partiels": partiels, "erreurs_analyse": erreurs}

    def finaliser(etat: Etat) -> Etat:
        alertes = list(etat["alertes"])
        analyses, repris = None, {}
        if chercher:
            analyses = dict(etat["analyses"])
            for societe in a_analyser(etat):
                if societe in etat["partiels"]:
                    analyses[societe] = etat["partiels"][societe]
                    probleme = "constats rejetés et écartés"
                else:
                    probleme = "aucun constat vérifié"
                details = " ; ".join(etat["erreurs_analyse"].get(societe, []))
                alertes.append(f"analyse de {societe}, {probleme}"
                               + (f" : {details}" if details else ""))
            if themes_repris:
                for societe in {f.societe for f in etat["faits"]}:
                    try:
                        repris[societe] = themes_repris(societe, etat["exercice"])
                    except Exception as erreur:  # index illisible
                        alertes.append(f"comparaison de texte de {societe} : {erreur}")
        return {"alertes": alertes, "note": assembler(
            etat["brouillon"], etat["faits"], etat["exercice"], etat["manquants"],
            analyses, repris)}

    def alerter(etat: Etat) -> Etat:
        return {"note": ""}  # les erreurs restent dans l'état

    def apres_controle(etat: Etat) -> str:
        return "alerte" if etat["erreurs"] else "rediger"

    def apres_redaction(etat: Etat) -> str:
        return "alerte" if etat.get("panne") else "verifier"

    def apres_verification(etat: Etat) -> str:
        if not etat["erreurs"]:
            return "analyser" if chercher else "assembler"
        return "rediger" if etat["essais"] < ESSAIS_MAX else "alerte"

    def apres_analyse(etat: Etat) -> str:
        recommencer = etat["erreurs_analyse"] and etat["essais_analyse"] < ESSAIS_MAX
        return "analyser" if recommencer else "assembler"

    graphe = StateGraph(Etat)
    graphe.add_node("collecter", etape_collecter)
    graphe.add_node("parser", etape_parser)
    graphe.add_node("indexer", etape_indexer)
    graphe.add_node("charger", charger)
    graphe.add_node("controler", controler)
    graphe.add_node("rediger", rediger)
    graphe.add_node("verifier", verifier)
    graphe.add_node("analyser", analyser)
    graphe.add_node("controler_analyse", controler_analyse)
    graphe.add_node("assembler", finaliser)
    graphe.add_node("alerte", alerter)
    graphe.add_edge(START, "collecter")
    # un rapport manquant ou illisible arrête tout : pas de note partielle en silence
    graphe.add_conditional_edges(
        "collecter", lambda e: "alerte" if e["erreurs"] else "parser", ["parser", "alerte"])
    graphe.add_conditional_edges(
        "parser", lambda e: "alerte" if e["erreurs"] else "indexer", ["indexer", "alerte"])
    graphe.add_edge("indexer", "charger")
    graphe.add_edge("charger", "controler")
    graphe.add_conditional_edges("controler", apres_controle, ["rediger", "alerte"])
    graphe.add_conditional_edges("rediger", apres_redaction, ["verifier", "alerte"])
    graphe.add_conditional_edges("verifier", apres_verification,
                                 ["analyser", "assembler", "rediger", "alerte"])
    graphe.add_edge("analyser", "controler_analyse")
    graphe.add_conditional_edges("controler_analyse", apres_analyse,
                                 ["analyser", "assembler"])
    graphe.add_edge("assembler", END)
    graphe.add_edge("alerte", END)
    return graphe.compile()


def parser_banques() -> list[str]:
    """Extraction des PDF (avec cache) puis tableau des ratios ; retourne les échecs."""
    echecs = extracteur.main()
    if not echecs:
        tableau_ratios.main()
    return echecs


def preparation() -> dict:
    """Fonctions réelles du graphe complet, des adresses à la note."""
    return {"chercher": analyste.retrouver, "lire_rapports": analyste.lire_rapports,
            "themes_repris": stabilite.themes_repris, "collecter": collecteur.lancer,
            "parser": parser_banques, "indexer": index.main}


def main() -> None:
    analyseur = argparse.ArgumentParser(description="Note comparative des banques")
    analyseur.add_argument("--exercice", type=int, default=2025)
    exercice = analyseur.parse_args().exercice

    sys.stdout.reconfigure(encoding="utf-8")
    etat = construire_graphe(**preparation()).invoke({"exercice": exercice})
    if not etat["note"]:
        print(f"ALERTE : aucune note produite (essais : {etat['essais']})")
        for erreur in etat["erreurs"]:
            print(" -", erreur)
        sys.exit(1)
    sortie = Path(f"data/processed/note_banque_{exercice}.md")
    sortie.write_text(etat["note"], encoding="utf-8")
    print(f"Note écrite dans {sortie} (essais : rédaction {etat['essais']}, "
          f"analyse {etat['essais_analyse']})")
    for alerte in etat["alertes"]:
        print("ALERTE :", alerte)


if __name__ == "__main__":
    main()
