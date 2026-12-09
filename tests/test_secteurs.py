"""Le même graphe et le même export pour le secteur BTP."""

from app.export_pdf import exporter
from src.graph import construire_graphe
from src.schemas import LigneFinanciere
from src.agents.liens import adresses_par_document, lier_note
from src.secteurs import SECTEURS
from tests.test_app import pages_du_pdf

BON = "TGCC affiche un ROE de {roe_tgcc_2025}."


def donnees():
    montants = {"chiffre_affaires": 730, "ebitda": 146, "resultat_net": 73,
                "capitaux_propres": 365, "dettes_financieres": 100, "tresorerie": 27,
                "creances_clients": 200, "stocks": 100, "dettes_fournisseurs": 100,
                "total_actif": 900, "total_passif": 900}
    return [LigneFinanciere(societe="TGCC", secteur="btp", exercice=exercice, etat="bilan",
                            poste=poste, valeur=valeur, unite="milliers_MAD",
                            document_source="tgcc/TGCC_RFA_2025.pdf", page=96)
            for exercice in (2025, 2024) for poste, valeur in montants.items()]


def test_note_btp_avec_precautions_des_seules_societes_presentes():
    consignes = []
    graphe = construire_graphe(lambda c, e: consignes.append(c) or BON, donnees, secteur="btp")
    note = graphe.invoke({"exercice": 2025})["note"]
    assert "sociétés de matériaux et de construction" in consignes[0]
    assert note.startswith("# Note comparative des sociétés de matériaux et de construction")
    assert "BFR en jours de CA | 100 jours" in note
    assert "TGCC est une entreprise de construction" in note
    assert "proforma" not in note  # Ciments du Maroc n'est pas comparée ici
    texte = " ".join(pages_du_pdf(exporter(note)))
    assert "TGCC est une entreprise de construction" in texte
    assert "EBITDA / chiffre d'affaires" in texte and "PNB précédent" not in texte


def test_comparaison_sur_le_seul_exercice():
    reponses = iter(["TGCC affiche un ROE en hausse de {roe_tgcc_2025}.", BON])
    consignes = []
    graphe = construire_graphe(
        lambda c, e: consignes.append(c) or next(reponses), donnees,
        chercher=lambda s, a: 1 / 0, secteur="btp")  # l'analyse de texte ne doit pas tourner
    etat = graphe.invoke({"exercice": 2025, "seul": True})
    assert "EVOLUTIONS" not in consignes[0] and "_2024}" not in consignes[0]
    assert "croissance_ca" not in consignes[0]
    assert "évolution évoquée" in consignes[1]  # « en hausse » rejeté
    assert etat["alertes"] == []
    assert "uniquement" in etat["note"]
    assert "croissance du chiffre" not in etat["note"] and "discours" not in etat["note"]
    texte = " ".join(pages_du_pdf(exporter(etat["note"])))
    assert "4. Limites" in texte and "analyse des risques" not in texte


def test_adresses_ammc_de_chaque_rapport():
    for profil in SECTEURS.values():
        liens = adresses_par_document(profil.sources, profil.rapports)
        assert len(liens) == 6
        assert all(u.startswith("https://www.ammc.ma/") for u in liens.values())


def test_pages_citees_cliquables():
    liens = {"x/A_2025.pdf": "https://exemple.test/a.pdf"}
    note = "Voir [x/A_2025.pdf p.3, p.7] et [y/B.pdf p.1].\n\nPas un conseil."
    resultat = lier_note(note, liens)
    assert "[x/A_2025.pdf p.3](https://exemple.test/a.pdf#page=3)" in resultat
    assert "[p.7](https://exemple.test/a.pdf#page=7)" in resultat
    assert "[y/B.pdf p.1]" in resultat
    assert resultat.rstrip().endswith("Pas un conseil.")
    contenu = exporter("# Note 2025\n\n## Sources des ratios\n\n- A, ROE : x/A_2025.pdf p.3", liens=liens)
    assert b"https://exemple.test/a.pdf#page=3" in contenu
