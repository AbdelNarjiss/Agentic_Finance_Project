"""Interface Streamlit. Usage : streamlit run app/main.py

Trois écrans : choix du secteur et des sociétés, suivi du traitement, résultats.
Aucune logique métier ici : le graphe produit la note, l'interface l'affiche.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.chdir(Path(__file__).resolve().parents[1])  # les chemins du projet sont relatifs

import re

import streamlit as st

import pandas as pd

from app.donnees import (PageIllisible, charger_dataset, image_page_surlignee, lire_ratios,
                         sources_de, tableau_comparatif, valeur_de)
from app.fiche import (RANG_MIN, chiffres_cles, lire_dataset, nombre, phrases, pourcentage,
                       rangs, tableau_ratios, vigilance)
from app.graphiques import series
from app.export_pdf import exporter
from src.agents.collecteur import lire_sources
from src.agents.faits import RATIOS, formater, noms
from src.agents.liens import adresses_par_document, lier_note
from src.secteurs import SECTEURS

MODES = {"evolution": "Plusieurs sociétés, avec l'évolution depuis l'année précédente",
         "seul": "Plusieurs sociétés, sur 2025 uniquement",
         "unique": "Une société, entre ses deux exercices"}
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
def page_en_image(secteur: str, document: str, page: int,
                  valeurs: tuple[float, ...]) -> tuple[bytes, dict[float, int]]:
    # une erreur n'est pas mise en cache
    return image_page_surlignee(document, page, valeurs, SECTEURS[secteur].rapports)


@st.cache_data(show_spinner=False)
def dataset(secteur: str) -> dict:
    return charger_dataset(SECTEURS[secteur].donnees)


def rapports_disponibles(secteur: str, dossier: str) -> int:
    return len(list((SECTEURS[secteur].rapports / dossier).glob("*.pdf")))


def liens_ammc(secteur: str) -> dict[str, str]:
    return adresses_par_document(SECTEURS[secteur].sources, SECTEURS[secteur].rapports)


def aller(ecran: str, **valeurs) -> None:
    st.session_state.update(ecran=ecran, **valeurs)
    st.rerun()


def ecran_menu() -> None:
    st.title("Comparatif des sociétés cotées à Casablanca")
    st.write("Choisissez un secteur puis les sociétés à comparer. Les chiffres sont extraits "
             "des rapports publics et calculés par du code.")
    st.subheader("1. Secteur")
    secteur = st.radio("Secteur", list(SECTEURS), horizontal=True, label_visibility="collapsed",
                       format_func=lambda s: SECTEURS[s].libelle)
    st.subheader("2. Type d'analyse")
    mode = st.radio(
        "Type d'analyse", list(MODES), label_visibility="collapsed", format_func=MODES.get)
    st.caption({"evolution": "Avec croissance, variations des ratios et évolution du discours.",
                "seul": "Sans croissance ni analyse de l'évolution des risques.",
                "unique": f"Évolution d'une société entre {EXERCICE - 1} et {EXERCICE}, "
                          "sans comparaison avec d'autres sociétés."}[mode])
    st.subheader("3. " + ("Société" if mode == "unique" else "Sociétés"))
    profil = SECTEURS[secteur]
    if mode == "unique":
        societe = st.radio("Société", list(profil.societes.values()), horizontal=True,
                           label_visibility="collapsed")
        choix = [societe]
        dossier = next(d for d, s in profil.societes.items() if s == societe)
        st.caption(f"{rapports_disponibles(secteur, dossier)} rapport(s) sur 2 présents")
    else:
        colonnes = st.columns(len(profil.societes))
        choix = []
        for colonne, (dossier, societe) in zip(colonnes, profil.societes.items()):
            with colonne.container(border=True):
                if st.checkbox(societe, value=True, key=f"societe_{societe}"):
                    choix.append(societe)
                st.caption(f"{rapports_disponibles(secteur, dossier)} rapport(s) sur 2 présents")
    st.subheader("4. Exercice")
    st.selectbox("Exercice analysé", [EXERCICE], label_visibility="collapsed")
    st.caption("Les rapports manquants sont téléchargés depuis l'AMMC au lancement.")
    if mode != "unique" and len(choix) < 2:
        st.warning("Une comparaison demande au moins deux sociétés.")
    pret = len(choix) >= (1 if mode == "unique" else 2)
    if st.button("Lancer l'analyse", type="primary", disabled=not pret):
        aller("traitement", secteur=secteur, societes=choix, seul=mode == "seul",
              unique=mode == "unique")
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
    secteur = st.session_state["secteur"]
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

        graphe = construire_graphe(**preparation(secteur))
        entree = {"exercice": EXERCICE, "societes": st.session_state["societes"],
                  "seul": st.session_state["seul"], "unique": st.session_state["unique"]}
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
    complete = len(st.session_state["societes"]) == len(SECTEURS[secteur].societes)
    if complete and not st.session_state["seul"] and not st.session_state["unique"]:
        # la note de référence du dépôt n'est réécrite que pour la comparaison complète
        Path(f"data/processed/note_{secteur}_{EXERCICE}.md").write_text(
            lier_note(etat["note"], liens_ammc(secteur)), encoding="utf-8")
    aller("resultat", note=etat["note"], alertes=etat.get("alertes", []))


def onglet_note() -> None:
    note, secteur = st.session_state["note"], st.session_state["secteur"]
    liens = liens_ammc(secteur)
    annees = {EXERCICE} if st.session_state["seul"] else {EXERCICE - 1, EXERCICE}
    adresses = [(s.societe, s.exercice, s.url) for s in lire_sources(SECTEURS[secteur].sources)
                if s.societe in st.session_state["societes"] and s.exercice in annees]
    avec_liens = lier_note(note, liens)
    nom = (f"note_{secteur}_{EXERCICE}"
           + ("_" + re.sub(r"[^a-z0-9]+", "_", st.session_state["societes"][0].lower())
              if st.session_state["unique"] else ""))
    with st.container(horizontal=True):
        st.download_button("Télécharger le rapport PDF", exporter(note, adresses, liens),
                           f"{nom}.pdf", "application/pdf", type="primary")
        st.download_button("Télécharger le Markdown", avec_liens,
                           f"{nom}.md", "text/markdown")
    st.markdown(avec_liens)


def legende_surlignage(valeurs: dict[str, float | None], comptes: dict[float, int]) -> str:
    """Dit ce qui est entouré sur la page, et pourquoi certaines valeurs ne le sont pas."""
    entourees = [f"{l} ({comptes[v]}×)" for l, v in valeurs.items() if v and comptes.get(v)]
    absentes = [l for l, v in valeurs.items() if not v or not comptes.get(v)]
    texte = "Surligné : " + ", ".join(entourees) + ". " if entourees else ""
    if absentes:
        texte += ("Non surligné : " + ", ".join(absentes) + " (valeur calculée à partir de "
                  "plusieurs lignes du rapport, ou absente de cette page). ")
    return texte + "Un même chiffre peut apparaître plusieurs fois sur la page."


def onglet_graphiques() -> None:
    secteur, seul = st.session_state["secteur"], st.session_state["seul"]
    lignes = [l for l in lire_ratios(SECTEURS[secteur].ratios)
              if l["societe"] in st.session_state["societes"]]
    graphiques = series(lignes, EXERCICE, avec_precedent=not seul)
    st.caption(f"Valeurs des ratios, exercice {EXERCICE}"
               + ("" if seul else f" (gris : {EXERCICE - 1}, noir : {EXERCICE})") + ".")
    tracer(graphiques, seul)


def tracer(graphiques: list[dict], seul: bool) -> None:
    """Un diagramme en barres par ratio, deux par ligne."""
    for rang in range(0, len(graphiques), 2):
        for colonne, graphique in zip(st.columns(2), graphiques[rang:rang + 2]):
            with colonne:
                st.markdown(f"**{graphique['titre']}** ({graphique['unite']})")
                tableau = pd.DataFrame(
                    {str(a): {s: v.get(a) for s, v in graphique["valeurs"].items()}
                     for a in graphique["annees"]})
                st.bar_chart(tableau, color=["#000000"] if seul else ["#b5b5b5", "#000000"],
                             height=220, stack=False)


def onglet_fiche() -> None:
    """Fiche d'une société : tout vient du dataset et des ratios, rien du LLM."""
    secteur, societes = st.session_state["secteur"], st.session_state["societes"]
    seul, unique = st.session_state["seul"], st.session_state["unique"]
    profil = SECTEURS[secteur]
    societe = st.selectbox("Société", societes, format_func=lambda s: noms(s)[0],
                           key="fiche_societe", label_visibility="collapsed")
    avec_precedent = not seul
    ratios = [l for l in lire_ratios(profil.ratios) if l["societe"] in societes]
    position = {} if unique else rangs(ratios, societes, EXERCICE)
    liens = liens_ammc(secteur)
    dossier = next(d for d, s in profil.societes.items() if s == societe)

    st.subheader(noms(societe)[0])
    st.caption(f"{profil.libelle} · exercice {EXERCICE}"
               + (f" comparé à {EXERCICE - 1}" if avec_precedent else ""))
    with st.container(horizontal=True):
        for document, adresse in liens.items():
            if document.startswith(f"{dossier}/"):
                st.link_button(f"Rapport {document[len(dossier) + 1:-4]} sur l'AMMC", adresse)

    cles = chiffres_cles(lire_dataset(profil.donnees), secteur, societe, EXERCICE, avec_precedent)
    for colonne, cle in zip(st.columns(len(cles) or 1), cles):
        with colonne.container(border=True):
            st.metric(cle["libelle"], nombre(cle["valeur"]),
                      pourcentage(cle["variation"]) if cle["variation"] is not None else None,
                      delta_color="off")
            document, page = cle["source"]
            st.caption(f"{cle['unite']} · " + (f"[{document} p.{page}]({liens[document]}#page={page})"
                                               if document in liens else f"{document} p.{page}"))
    constats = phrases(ratios, societe, EXERCICE, position, avec_precedent)
    if constats:
        st.markdown("\n".join(f"- {c}" for c in constats))

    st.markdown("**Ratios**")
    tableau = tableau_ratios(ratios, societe, EXERCICE, position, avec_precedent)
    colonnes = {"libelle": "Ratio", "precedent": str(EXERCICE - 1), "valeur": str(EXERCICE),
                "rang": "Rang (du plus élevé au plus bas)"}
    if not avec_precedent:
        colonnes.pop("precedent")
    if not position:
        colonnes.pop("rang")
    st.table(pd.DataFrame([{n: l[c] or "n.d." for c, n in colonnes.items()} for l in tableau]))
    if not position and not unique:
        st.caption(f"Pas de rang : il faut au moins {RANG_MIN} sociétés dans l'analyse.")

    st.markdown("**Évolution des ratios**" if avec_precedent else "**Ratios de l'exercice**")
    tracer(series([l for l in ratios if l["societe"] == societe], EXERCICE, avec_precedent),
           not avec_precedent)

    notes = vigilance(profil.precautions, societe)
    if notes:
        st.markdown("**Points de vigilance**")
        st.markdown("\n".join(f"- {n}" for n in notes))
    st.caption("Chiffres extraits des rapports publics et calculés par du code, sans LLM. "
               "Analyse informative, pas un conseil en investissement.")


def onglet_sources() -> None:
    secteur = st.session_state["secteur"]
    courantes = [l for l in lire_ratios(SECTEURS[secteur].ratios) if int(l["exercice"]) == EXERCICE
                 and l["societe"] in st.session_state["societes"]
                 and not (st.session_state["seul"] and l["ratio"].startswith("croissance_"))]
    st.table(tableau_comparatif(courantes, EXERCICE))
    st.subheader("Vérifier un chiffre")
    gauche, droite = st.columns(2)
    societe = gauche.selectbox("Société", sorted({l["societe"] for l in courantes}),
                               format_func=lambda s: noms(s)[0])
    ratio = droite.selectbox(
        "Ratio", [l["ratio"] for l in courantes if l["societe"] == societe],
        format_func=lambda r: RATIOS[r][0])
    ligne = next(l for l in courantes if l["societe"] == societe and l["ratio"] == ratio)
    st.metric(f"{RATIOS[ratio][0]}, {noms(societe)[0]} {EXERCICE}",
              formater(float(ligne["valeur"]), ratio) if ligne["valeur"] else "n.d.")
    sources = sources_de(ligne["sources"])
    liens = liens_ammc(secteur)
    for libelle, document, page in sources:
        cible = (f"[{document}, page {page}]({liens[document]}#page={page})"
                 if document in liens else f"{document}, page {page}")
        st.write(f"- `{libelle}` : {cible}")
    for document in dict.fromkeys(d for _, d, _ in sources):
        if document in liens:
            st.link_button(f"Ouvrir {document} sur le site de l'AMMC", liens[document])
    donnees = dataset(secteur)
    for document, page in dict.fromkeys((d, p) for _, d, p in sources):
        # l'image n'est dessinée que sur demande
        if st.toggle(f"Voir la page {page} de {document}", key=f"voir_{document}_{page}"):
            valeurs = {l: valeur_de(donnees, societe, l, document, page)
                       for l, d, p in sources if (d, p) == (document, page)}
            try:
                with st.spinner("Préparation de la page…"):
                    image, comptes = page_en_image(
                        secteur, document, page, tuple(v for v in valeurs.values() if v is not None))
                st.image(image)
                st.caption(legende_surlignage(valeurs, comptes))
            except PageIllisible as erreur:
                st.warning(str(erreur))


def ecran_resultat() -> None:
    st.title("Résultats")
    if st.session_state["unique"]:
        st.write(f"**{st.session_state['societes'][0]}** : exercices {EXERCICE - 1} et {EXERCICE}")
    else:
        st.write(f"Exercice **{EXERCICE}** : " + ", ".join(st.session_state["societes"])
                 + (" (sans comparaison avec l'année précédente)"
                    if st.session_state["seul"] else ""))
    if st.button("← Nouvelle analyse"):
        aller("menu")
    for alerte in st.session_state.get("alertes", []):
        st.warning(alerte)
    note, fiche, graphiques, sources = st.tabs(
        ["Analyse de la société" if st.session_state["unique"] else "Note comparative",
         "Fiche société", "Graphiques", "Ratios et sources"])
    with note:
        onglet_note()
    with fiche:
        onglet_fiche()
    with graphiques:
        onglet_graphiques()
    with sources:
        onglet_sources()


def main() -> None:
    st.set_page_config(page_title="Comparatif des sociétés cotées", layout="centered")
    ecrans = {"menu": ecran_menu, "traitement": ecran_traitement, "resultat": ecran_resultat}
    ecrans[st.session_state.get("ecran", "menu")]()


main()
