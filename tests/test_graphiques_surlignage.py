"""Graphiques comparatifs et chiffres surlignés sur la page citée."""

import io

from PIL import Image
from reportlab.pdfgen import canvas

from app.donnees import emplacements, image_page_surlignee, valeur_de
from app.export_pdf import exporter, graphiques_du_tableau
from app.graphiques import series
from tests.test_app import NOTE, pages_du_pdf


def pdf_de_test(chemin):
    toile = canvas.Canvas(str(chemin))
    toile.setFont("Helvetica", 9)
    toile.drawString(60, 700, "Chiffre d'affaires")
    toile.drawString(300, 700, "1 401 699")
    toile.drawString(400, 700, "934 954")
    toile.drawString(60, 680, "Charges de personnel")
    toile.drawString(300, 680, "(382 678)")
    toile.drawString(300, 600, "1 401 699 et ailleurs")
    toile.save()


def test_chiffre_retrouve_sur_la_page(tmp_path):
    pdf_de_test(tmp_path / "t.pdf")
    taille, zones = emplacements(tmp_path / "t.pdf", 1, 1401699.0)
    assert len(zones) == 2 and taille[0] > 500  # écrit deux fois sur la page
    assert all(x1 > x0 and bas > haut for x0, haut, x1, bas in zones)
    assert len(emplacements(tmp_path / "t.pdf", 1, -382678.0)[1]) == 1  # signe ignoré
    assert emplacements(tmp_path / "t.pdf", 1, 1401.0)[1] == []  # pas de faux positif partiel
    assert emplacements(tmp_path / "t.pdf", 1, 934954.0 + 1)[1] == []


def test_page_surlignee_et_comptes(tmp_path):
    pdf_de_test(tmp_path / "t.pdf")
    image, comptes = image_page_surlignee("t.pdf", 1, (1401699.0, 42.0), tmp_path)
    assert comptes == {1401699.0: 2, 42.0: 0}
    pixels = Image.open(io.BytesIO(image)).convert("RGB")
    assert any(p[0] > 200 and p[1] > 180 and p[2] < 140 for p in pixels.getdata())  # jaune


def test_valeur_de_la_source():
    dataset = {("CIH Bank", 2025, "resultat_net", "CIH/2025.pdf", 25): 1234.0}
    assert valeur_de(dataset, "CIH Bank", "resultat_net 2025", "CIH/2025.pdf", 25) == 1234.0
    assert valeur_de(dataset, "CIH Bank", "resultat_net 2024", "CIH/2025.pdf", 25) is None


LIGNES = [
    {"societe": "CIH Bank", "exercice": "2025", "ratio": "roe", "valeur": "0.114"},
    {"societe": "CIH Bank", "exercice": "2024", "ratio": "roe", "valeur": "0.1"},
    {"societe": "Crédit du Maroc", "exercice": "2025", "ratio": "roe", "valeur": "0.2"},
    {"societe": "CIH Bank", "exercice": "2025", "ratio": "roa", "valeur": ""},
]


def test_series_avec_et_sans_exercice_precedent():
    complet = series(LIGNES, 2025, avec_precedent=True)
    assert [g["ratio"] for g in complet] == ["roe"]  # roa sans valeur : pas de graphique
    assert complet[0]["annees"] == [2024, 2025]
    assert round(complet[0]["valeurs"]["CIH"][2025], 1) == 11.4
    seul = series(LIGNES, 2025, avec_precedent=False)
    assert seul[0]["annees"] == [2025] and 2024 not in seul[0]["valeurs"]["CIH"]


def test_graphiques_du_rapport_pdf():
    cellules = [["Ratio", "BCP", "CIH"], ["ROE", "9,7 %", "11,4 %"], ["ROA", "n.d.", "1,2 %"]]
    assert len(graphiques_du_tableau(cellules)) == 2
    assert "2.3 Graphiques" in " ".join(pages_du_pdf(exporter(NOTE)))
