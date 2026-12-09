"""Collecteur testé avec un faux téléchargement : aucun accès réseau."""

import pytest

from src.agents.collecteur import ESSAIS_MAX, Source, collecter, lire_sources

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
