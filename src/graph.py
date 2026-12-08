"""Graphe LangGraph : du dataset à la note comparative.

    charger -> controler -> rediger -> verifier -> assembler
                   |            ^          |
                   v            +----------+  (erreurs, 3 essais au plus)
                 alerte <------------------+  (3 échecs)

Usage : python -m src.graph --exercice 2025
Les nœuds appellent des fonctions testées ; aucune logique métier ici.
"""

import argparse
import sys
from pathlib import Path
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from src.agents import llm
from src.agents.faits import Fait, construire_faits
from src.agents.note import assembler
from src.agents.redacteur import construire_consigne
from src.agents.verificateur import verifier_note
from src.banque.coherence import verifier_tout
from src.banque.tableau_ratios import calculer_tableau, citer, lire_donnees
from src.schemas import LigneFinanciere

ESSAIS_MAX = 3


class Etat(TypedDict, total=False):
    exercice: int
    lignes: list[LigneFinanciere]
    faits: list[Fait]
    manquants: list[str]
    brouillon: str
    erreurs: list[str]
    essais: int
    note: str
    panne: bool  # LLM injoignable : pas de nouvel essai


def construire_graphe(
    generer: Callable[[str, int], str] = llm.generer,
    lire: Callable[[], list[LigneFinanciere]] = lire_donnees,
):
    """Graphe compilé ; `generer` et `lire` sont remplaçables pour les tests."""

    def charger(etat: Etat) -> Etat:
        return {"lignes": lire(), "erreurs": [], "essais": 0, "brouillon": ""}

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

    def finaliser(etat: Etat) -> Etat:
        return {"note": assembler(
            etat["brouillon"], etat["faits"], etat["exercice"], etat["manquants"])}

    def alerter(etat: Etat) -> Etat:
        return {"note": ""}  # les erreurs restent dans l'état

    def apres_controle(etat: Etat) -> str:
        return "alerte" if etat["erreurs"] else "rediger"

    def apres_redaction(etat: Etat) -> str:
        return "alerte" if etat.get("panne") else "verifier"

    def apres_verification(etat: Etat) -> str:
        if not etat["erreurs"]:
            return "assembler"
        return "rediger" if etat["essais"] < ESSAIS_MAX else "alerte"

    graphe = StateGraph(Etat)
    graphe.add_node("charger", charger)
    graphe.add_node("controler", controler)
    graphe.add_node("rediger", rediger)
    graphe.add_node("verifier", verifier)
    graphe.add_node("assembler", finaliser)
    graphe.add_node("alerte", alerter)
    graphe.add_edge(START, "charger")
    graphe.add_edge("charger", "controler")
    graphe.add_conditional_edges("controler", apres_controle, ["rediger", "alerte"])
    graphe.add_conditional_edges("rediger", apres_redaction, ["verifier", "alerte"])
    graphe.add_conditional_edges("verifier", apres_verification,
                                 ["assembler", "rediger", "alerte"])
    graphe.add_edge("assembler", END)
    graphe.add_edge("alerte", END)
    return graphe.compile()


def main() -> None:
    analyseur = argparse.ArgumentParser(description="Note comparative des banques")
    analyseur.add_argument("--exercice", type=int, default=2025)
    exercice = analyseur.parse_args().exercice

    etat = construire_graphe().invoke({"exercice": exercice})
    if not etat["note"]:
        print(f"ALERTE : aucune note produite (essais : {etat['essais']})")
        for erreur in etat["erreurs"]:
            print(" -", erreur)
        sys.exit(1)
    sortie = Path(f"data/processed/note_banque_{exercice}.md")
    sortie.write_text(etat["note"], encoding="utf-8")
    print(f"Note écrite dans {sortie} (essais : {etat['essais']})")


if __name__ == "__main__":
    main()
