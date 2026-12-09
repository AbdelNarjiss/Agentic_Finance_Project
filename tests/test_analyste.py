"""Passages, recherche et vérification de l'analyse de texte (sans réseau)."""

import json

from src.agents import analyste, index
from src.agents.faits import Fait
from src.agents.note import section_risques
from src.agents.passages import Passage, decouper, est_un_tableau, nettoyer
from src.agents.stabilite import reference_si_repris
from src.agents.verificateur_texte import verifier_analyse

ANCIEN = "La banque suit le risque de crédit au moyen d’un comité trimestriel dédié."
NOUVEAU = "La banque suit le risque de crédit au moyen d’un comité mensuel et d’un score."
PASSAGES = {
    "P1": Passage("CIH Bank", 2024, "CIH/2024.pdf", 12, ANCIEN),
    "P2": Passage("CIH Bank", 2025, "CIH/2025.pdf", 17, NOUVEAU),
}


def reponse(constat="Le suivi du risque de crédit devient plus fréquent en 2025.",
            preuves=(("P1", ANCIEN), ("P2", NOUVEAU)), theme="credit"):
    return json.dumps([{"theme": theme, "constat": constat,
                        "preuves": [{"id": i, "citation": c} for i, c in preuves]}])


def erreurs(texte):
    return verifier_analyse(texte, PASSAGES, 2025)[1]


def test_nettoyer_recolle_les_mots_coupes():
    assert nettoyer("risque￾\r\nrentabilité  du\nGroupe") == "risquerentabilité du Groupe"


def test_page_de_chiffres_reconnue():
    assert est_un_tableau("PNB 12 345 678 11 222 333")
    assert not est_un_tableau("Le comité des risques se réunit chaque trimestre de 2025.")


def test_decouper_respecte_la_taille_et_les_phrases():
    texte = " ".join(["Cette phrase décrit le dispositif de contrôle des risques."] * 60)
    morceaux = decouper(texte, 500)
    assert len(morceaux) > 1
    assert all(len(m) <= 500 and m.endswith(".") for m in morceaux)


def test_decouper_coupe_une_phrase_sans_ponctuation():
    morceaux = decouper("risque " * 300, 500)
    assert morceaux and all(len(m) <= 500 for m in morceaux)


def test_recherche_filtree_par_societe_et_exercice(tmp_path):
    collection = index.ouvrir(tmp_path)
    for i, (societe, exercice) in enumerate([("A", 2025), ("A", 2024), ("B", 2025)]):
        collection.add(ids=[str(i)], documents=[f"texte {i}"], embeddings=[[1.0, 0.0]],
                       metadatas=[{"societe": societe, "exercice": exercice, "page": i,
                                   "document": "x.pdf"}])
    trouves = index.chercher("q", "A", 2025, collection, encodeur=lambda t: [[1.0, 0.0]])
    assert [p.texte for p in trouves] == ["texte 0"]


def test_retrouver_numerote_sans_doublon():
    def chercher(question, societe, annee, collection, nombre):
        return [PASSAGES["P1" if annee == 2024 else "P2"]]

    assert analyste.retrouver("CIH Bank", 2025, object(), chercher) == PASSAGES


def test_reponse_valide():
    constats, problemes = verifier_analyse(f"```json\n{reponse()}\n```", PASSAGES, 2025)
    assert problemes == []
    assert [(p.exercice, p.page) for p in constats[0].preuves] == [(2024, 12), (2025, 17)]


def test_apostrophe_droite_acceptee():
    droite = NOUVEAU.replace("’", "'")
    assert erreurs(reponse(preuves=(("P1", ANCIEN), ("P2", droite)))) == []


def test_citation_inventee():
    faux = "La banque a créé un comité hebdomadaire du risque de crédit."
    assert any("introuvable" in e for e in erreurs(reponse(preuves=(("P1", ANCIEN), ("P2", faux)))))


def test_passage_inconnu_et_annee_manquante():
    problemes = erreurs(reponse(preuves=(("P2", NOUVEAU), ("P7", ANCIEN))))
    assert any("inconnu" in e for e in problemes)
    assert any("une preuve valide de 2024" in e for e in problemes)


def test_chiffre_conseil_et_absence_refuses():
    for constat in ("Le comité se réunit 12 fois.", "Nous recommandons ce titre.",
                    "Le score a disparu.", "Ce sujet n'est plus mentionné."):
        assert erreurs(reponse(constat=constat)), constat


def test_reponse_illisible_ou_vide():
    assert erreurs("voici mon analyse")
    assert erreurs("[]") == ["aucun constat"]
    assert erreurs(reponse(theme="immobilier"))


def test_phrase_presente_dans_les_deux_rapports_refusee():
    repris = {2024: ANCIEN, 2025: f"• {NOUVEAU} > {ANCIEN}"}
    problemes = verifier_analyse(reponse(), PASSAGES, 2025, repris)[1]
    assert any("les deux rapports" in e for e in problemes)
    distincts = {2024: ANCIEN, 2025: NOUVEAU}
    assert verifier_analyse(reponse(), PASSAGES, 2025, distincts)[1] == []


def test_rapports_reconstitues_dans_l_ordre(tmp_path):
    collection = index.ouvrir(tmp_path)
    for rang, exercice in [(10, 2025), (2, 2025), (0, 2024)]:
        collection.add(ids=[f"abc-{rang}"], documents=[f"morceau {rang}"],
                       embeddings=[[1.0, 0.0]],
                       metadatas=[{"societe": "A", "exercice": exercice}])
    assert analyste.lire_rapports("A", 2025, collection) == {
        2024: "morceau 0", 2025: "morceau 2 morceau 10"}


STABLE = "Le comité de gestion actif-passif approuve chaque année la stratégie de liquidité."
AJOUT = "Un nouveau dispositif de stress est désormais appliqué à toutes les filiales."


def passage(exercice, texte, page=19):
    return Passage("CIH Bank", exercice, f"CIH/{exercice}.pdf", page, texte)


def test_texte_repris_avec_sa_reference():
    reference = reference_si_repris([passage(2025, STABLE, 18)], [passage(2024, STABLE)])
    assert (reference.exercice, reference.page, reference.citation) == (2024, 19, STABLE)


def test_texte_majoritairement_different_sans_synthese():
    nouveaux = [passage(2025, f"{STABLE} {AJOUT}")]
    assert reference_si_repris(nouveaux, [passage(2024, STABLE)]) is None
    assert reference_si_repris([], [passage(2024, STABLE)]) is None


def test_section_avec_theme_repris():
    fait = Fait.__new__(Fait)
    object.__setattr__(fait, "societe", "CIH Bank")
    object.__setattr__(fait, "exercice", 2025)
    reference = reference_si_repris([passage(2025, STABLE)], [passage(2024, STABLE)])
    texte = section_risques({}, [fait], 2025,
                            {"CIH Bank": {"liquidite": reference, "marche": reference}})
    assert "**Liquidité et marché :** les passages examinés décrivent le même dispositif" in texte
    assert "[CIH/2024.pdf p.19]" in texte
    assert ("**Risque climatique :** le texte diffère de celui de 2024, "
            "mais aucune évolution n'a pu être vérifiée.") in texte
    assert "**Risque de liquidité :** le texte diffère" not in texte
