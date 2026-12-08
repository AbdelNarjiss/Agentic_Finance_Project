"""Interface Streamlit. Usage : streamlit run app/main.py

Trois écrans : choix des banques, suivi du traitement, résultats.
Aucune logique métier ici : le graphe produit la note, l'interface l'affiche.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.chdir(Path(__file__).resolve().parents[1])  # les chemins du projet sont relatifs

import streamlit as st

from app.donnees import (PageIllisible, image_page, lire_ratios, sources_de,
                         tableau_comparatif)
from app.export_pdf import exporter
from src.agents.collecteur import lire_sources
from src.agents.faits import RATIOS, formater, noms
from src.banque.extracteur import SOCIETES

EXERCICE = 2025  # seul exercice dont les deux rapports (N et N-1) sont collectés
ETAPES = {
    "collecter": "Collecte des rapports",
    "parser": "Extraction des chiffres",
    "indexer": "Indexation du texte",
    "charger": "Chargement du dataset",
    "controler": "Contrôle de cohérence",
    "rediger": "Rédaction (LLM)",
    "verifier": "Vérification de la note",
    "analyser": "Analyse des risques (LLM)",
    "controler_analyse": "Vérification des citations",
    "assembler": "Assemblage de la note",
}


@st.cache_data(show_spinner=False)
def page_en_image(document: str, page: int) -> bytes:
    return image_page(document, page)  # une erreur n'est pas mise en cache


def rapports_disponibles(societe: str) -> int:
    return sum(1 for s in lire_sources()
               if s.societe == societe and Path(s.fichier).exists())


def aller(ecran: str, **valeurs) -> None:
    st.session_state.update(ecran=ecran, **valeurs)
    st.rerun()


def ecran_menu() -> None:
    st.title("Comparatif des banques cotées à Casablanca")
    st.write("Choisissez les banques à comparer. Les chiffres sont extraits des rapports "
             "publics et calculés par du code.")
    st.subheader("1. Banques")
    colonnes = st.columns(len(SOCIETES))
    choix = []
    for colonne, societe in zip(colonnes, SOCIETES.values()):
        with colonne.container(border=True):
            if st.checkbox(societe, value=True, key=f"banque_{societe}"):
                choix.append(societe)
            attendus = sum(1 for s in lire_sources() if s.societe == societe)
            st.caption(f"{rapports_disponibles(societe)} rapport(s) sur {attendus} présents")
    st.subheader("2. Exercice")
    st.selectbox("Exercice analysé", [EXERCICE], label_visibility="collapsed")
    st.caption(f"Comparé à l'exercice {EXERCICE - 1}. Les rapports manquants sont "
               "téléchargés depuis l'AMMC au lancement.")
    if len(choix) < 2:
        st.warning("Une comparaison demande au moins deux banques.")
    if st.button("Lancer l'analyse", type="primary", disabled=len(choix) < 2):
        aller("traitement", societes=choix)
    st.caption("Analyse informative, pas un conseil en investissement.")


def resume(noeud: str, resultat: dict) -> str:
    """Complément affiché à côté d'une étape terminée."""
    if noeud == "charger":
        return f"{len(resultat['lignes'])} valeurs sourcées"
    if noeud == "rediger":
        return f"essai {resultat['essais']}"
    if noeud == "analyser":
        return f"essai {resultat['essais_analyse']}"
    if noeud == "controler_analyse":
        rejets = len(resultat["erreurs_analyse"])
        return f"{rejets} réponse(s) rejetée(s)" if rejets else "citations vérifiées"
    if noeud == "verifier" and resultat["erreurs"]:
        return f"rejetée : {len(resultat['erreurs'])} erreur(s)"
    return "échec" if resultat.get("erreurs") else ""


def ecran_traitement() -> None:
    st.title("Analyse en cours")
    st.write(", ".join(st.session_state["societes"]))
    barre = st.progress(0.0, text="Chargement des bibliothèques…")
    zones = {noeud: st.empty() for noeud in ETAPES}
    details: dict[str, str] = {}

    def afficher(noeud: str, symbole: str, complement: str = "") -> None:
        suite = f" : {complement}" if complement else ""
        zones[noeud].markdown(f"{symbole} &nbsp; {ETAPES[noeud]}{suite}")

    for noeud in ETAPES:
        afficher(noeud, "○")

    etat: dict = {}
    try:
        from src.graph import construire_graphe, preparation  # import lent

        graphe = construire_graphe(**preparation())
        entree = {"exercice": EXERCICE, "societes": st.session_state["societes"]}
        rang = list(ETAPES)
        avancement = 0
        for evenement in graphe.stream(entree, stream_mode="tasks"):
            noeud = evenement["name"]
            if noeud not in ETAPES:
                continue
            if "result" not in evenement:  # l'étape commence
                avancement = max(avancement, rang.index(noeud))
                barre.progress(avancement / len(rang), text=f"{ETAPES[noeud]}…")
                afficher(noeud, "⏳", details.get(noeud, ""))
                continue
            resultat = dict(evenement["result"] or {})
            etat.update(resultat)
            details[noeud] = resume(noeud, resultat)
            rejet = noeud in ("verifier", "controler_analyse") and "rej" in details[noeud]
            echec = noeud in ("collecter", "parser", "controler") and resultat.get("erreurs")
            afficher(noeud, "✗" if echec else "↻" if rejet else "✓", details[noeud])
    except Exception as erreur:  # panne imprévue : l'expliquer plutôt que planter
        st.error(f"Traitement interrompu : {erreur}")
        if st.button("Retour au menu"):
            aller("menu")
        return

    if not etat.get("note"):
        barre.progress(1.0, text="Aucune note produite")
        for message in etat.get("erreurs", []):
            st.error(message)
        if st.button("Retour au menu"):
            aller("menu")
        return
    if len(st.session_state["societes"]) == len(SOCIETES):
        # la note de référence du dépôt n'est réécrite que pour la comparaison complète
        Path(f"data/processed/note_banque_{EXERCICE}.md").write_text(
            etat["note"], encoding="utf-8")
    aller("resultat", note=etat["note"], alertes=etat.get("alertes", []))


def onglet_note() -> None:
    note = st.session_state["note"]
    adresses = [(s.societe, s.exercice, s.url) for s in lire_sources()
                if s.societe in st.session_state["societes"]]
    with st.container(horizontal=True):
        st.download_button("Télécharger le rapport PDF", exporter(note, adresses),
                           f"note_banques_{EXERCICE}.pdf", "application/pdf", type="primary")
        st.download_button("Télécharger le Markdown", note,
                           f"note_banques_{EXERCICE}.md", "text/markdown")
    st.markdown(note)


def onglet_sources() -> None:
    courantes = [l for l in lire_ratios() if int(l["exercice"]) == EXERCICE
                 and l["societe"] in st.session_state["societes"]]
    st.table(tableau_comparatif(courantes, EXERCICE))
    st.subheader("Vérifier un chiffre")
    gauche, droite = st.columns(2)
    societe = gauche.selectbox("Banque", sorted({l["societe"] for l in courantes}),
                               format_func=lambda s: noms(s)[0])
    ratio = droite.selectbox(
        "Ratio", [l["ratio"] for l in courantes if l["societe"] == societe],
        format_func=lambda r: RATIOS[r][0])
    ligne = next(l for l in courantes if l["societe"] == societe and l["ratio"] == ratio)
    st.metric(f"{RATIOS[ratio][0]}, {noms(societe)[0]} {EXERCICE}",
              formater(float(ligne["valeur"]), ratio) if ligne["valeur"] else "n.d.")
    sources = sources_de(ligne["sources"])
    for libelle, document, page in sources:
        st.write(f"- `{libelle}` : {document}, page {page}")
    for document, page in dict.fromkeys((d, p) for _, d, p in sources):
        # l'image n'est dessinée que sur demande
        if st.toggle(f"Voir la page {page} de {document}", key=f"voir_{document}_{page}"):
            try:
                with st.spinner("Préparation de la page…"):
                    st.image(page_en_image(document, page))
            except PageIllisible as erreur:
                st.warning(str(erreur))


def ecran_resultat() -> None:
    st.title("Résultats")
    st.write(f"Exercice **{EXERCICE}** : " + ", ".join(st.session_state["societes"]))
    if st.button("← Nouvelle analyse"):
        aller("menu")
    for alerte in st.session_state.get("alertes", []):
        st.warning(alerte)
    note, sources = st.tabs(["Note comparative", "Ratios et sources"])
    with note:
        onglet_note()
    with sources:
        onglet_sources()


def main() -> None:
    st.set_page_config(page_title="Comparatif des banques cotées", layout="centered")
    ecrans = {"menu": ecran_menu, "traitement": ecran_traitement, "resultat": ecran_resultat}
    ecrans[st.session_state.get("ecran", "menu")]()


main()
