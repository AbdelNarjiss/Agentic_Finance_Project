"""Collecteur testé avec un faux téléchargement : aucun accès réseau."""

from pathlib import Path

import pytest

from src.agents import collecteur
from src.agents.collecteur import (ESSAIS_MAX, Source, collecter, lire_sources,
                                    listes_a_collecter)

PDF = b"%PDF-1.7 contenu"
SOURCE = Source("CIH Bank", 2025, "data/raw/banque/CIH/2025.pdf", len(PDF),
                "https://exemple.test/cih.pdf")


def lancer(tmp_path, reponses, sources=(SOURCE,)):
    appels = []

    def faux(url):
        appels.append(url)
        reponse = reponses[len(appels) - 1]
        if isinstance(reponse, Exception):
            raise reponse
        return reponse

    nouveaux, alertes = collecter(list(sources), tmp_path, faux, lambda s: None)
    return nouveaux, alertes, appels


def test_telecharge_puis_ne_recommence_pas(tmp_path):
    nouveaux, alertes, _ = lancer(tmp_path, [PDF])
    assert nouveaux == [SOURCE.fichier] and alertes == []
    assert (tmp_path / SOURCE.fichier).read_bytes() == PDF
    assert lancer(tmp_path, []) == ([], [], [])


def test_nouvel_essai_apres_une_erreur_reseau(tmp_path):
    nouveaux, alertes, appels = lancer(tmp_path, [OSError("coupure"), PDF])
    assert nouveaux and not alertes and len(appels) == 2


@pytest.mark.parametrize("reponse", [b"<html>erreur</html>", PDF[:-3]])
def test_trois_echecs_puis_alerte_sans_fichier(tmp_path, reponse):
    nouveaux, alertes, appels = lancer(tmp_path, [reponse] * ESSAIS_MAX)
    assert nouveaux == [] and len(appels) == ESSAIS_MAX
    assert "3 échecs" in alertes[0]
    assert not (tmp_path / SOURCE.fichier).exists()


def test_fichier_different_jamais_ecrase(tmp_path):
    chemin = tmp_path / SOURCE.fichier
    chemin.parent.mkdir(parents=True)
    chemin.write_bytes(b"%PDF autre")
    nouveaux, alertes, appels = lancer(tmp_path, [])
    assert appels == [] and nouveaux == [] and alertes
    assert chemin.read_bytes() == b"%PDF autre"


def test_liste_des_sources_du_projet():
    sources = lire_sources()
    assert len(sources) == 6
    assert {s.exercice for s in sources} == {2024, 2025}
    assert sources[0].taille == 6519646 and sources[0].url.startswith("https://www.ammc.ma/")


def test_chemin_hors_du_dossier_refuse(tmp_path):
    liste = tmp_path / "s.md"
    liste.write_text("| A | 2025 | data/raw/../../x.pdf | 1 | https://x.test/a |", "utf-8")
    with pytest.raises(ValueError):
        lire_sources(liste)


def test_listes_par_secteur():
    assert [l.name for l in listes_a_collecter()] == ["sources_banque.md"]  # défaut : banques
    assert [l.name for l in listes_a_collecter("btp")] == ["sources_btp.md"]
    assert [l.name for l in listes_a_collecter("tous")] == ["sources_banque.md", "sources_btp.md"]
    with pytest.raises(ValueError):
        listes_a_collecter("immobilier")


def test_ligne_de_commande_collecte_le_secteur_demande(monkeypatch):
    listes = []
    monkeypatch.setattr(collecteur, "lancer", lambda liste: listes.append(liste.name) or [])
    assert collecteur.main([]) == 0 and listes == ["sources_banque.md"]
    listes.clear()
    assert collecteur.main(["--secteur", "tous"]) == 0
    assert listes == ["sources_banque.md", "sources_btp.md"]
    monkeypatch.setattr(collecteur, "lancer", lambda liste: ["rapport manquant"])
    assert collecteur.main(["--secteur", "btp"]) == 1  # une alerte donne un code d'erreur


def test_lancer_ne_telecharge_que_les_societes_choisies(monkeypatch):
    liste = Path("data/sources_btp.md")
    demandees = []
    monkeypatch.setattr(collecteur, "collecter",
                        lambda sources: demandees.append([s.fichier for s in sources]) or ([], []))
    assert collecteur.lancer(liste, ["TGCC"]) == []
    assert len(demandees[0]) == 2 and all("tgcc" in f for f in demandees[0])  # 2024 et 2025
    collecteur.lancer(liste)  # sans choix : les six rapports
    assert len(demandees[1]) == 6


def test_societe_absente_de_la_liste_donne_une_alerte(monkeypatch):
    monkeypatch.setattr(collecteur, "collecter", lambda sources: ([], []))
    alertes = collecteur.lancer(Path("data/sources_btp.md"), ["CIH Bank"])
    assert alertes == ["CIH Bank : aucun rapport dans sources_btp.md"]
