"""Export PDF et lecture des résultats pour l'interface."""

from concurrent.futures import ThreadPoolExecutor

import pypdfium2 as pdfium
import pytest

from app.donnees import PageIllisible, image_page, sources_de, tableau_comparatif
from app.export_pdf import exporter, renvois, titre_de_paragraphe

NOTE = """# Note comparative des banques, exercice 2025

## Ratios

| Ratio | BCP | CIH |
|---|---|---|
| ROE | 9,7 % | 11,4 % |

## Commentaire

Le ROE de CIH atteint 11,4 % [CIH/2025.pdf p.24] et celui de BCP 9,7 % [BCP/2025.pdf p.30].

## Évolution du discours sur les risques (2024 à 2025)

Analyse limitée aux passages retrouvés.

### CIH

- **Risque de liquidité.** L’évolution reste « stable » <à vérifier>.
  - 2024 : « Un comité est tenu. » [CIH/2024.pdf p.89]

**Marché :** les passages examinés décrivent le même dispositif.

## Sources des ratios

- CIH, ROE : CIH/2025.pdf p.24

Analyse informative, pas un conseil en investissement.
"""


def pages_du_pdf(contenu: bytes) -> list[str]:
    pdf = pdfium.PdfDocument(contenu)
    return [" ".join(pdf[i].get_textpage().get_text_range().split()) for i in range(len(pdf))]


def test_rapport_structure_en_chapitres():
    pages = pages_du_pdf(exporter(NOTE, [("CIH Bank", 2025, "https://exemple.test/c.pdf")]))
    assert "Sociétés : BCP, CIH" in pages[0]
    for titre in ("Sommaire", "1. Objet et méthode", "3.1 ROE", "4.1 CIH", "5. Limites",
                  "Annexe A", "Annexe B"):
        assert titre in pages[1], titre
    texte = " ".join(pages)
    for attendu in ("L’évolution reste « stable » <à vérifier>", "[CIH/2024.pdf p.89]",
                    "[1] CIH/2025.pdf p.24", "[2] BCP/2025.pdf p.30", "11,4 %",
                    "https://exemple.test/c.pdf", "pas un conseil en investissement."):
        assert attendu in texte, attendu
    assert "**" not in texte and "##" not in texte and "|---" not in texte


def test_renvois_numerotes_sans_doublon():
    references: list[str] = []
    texte = renvois("a [X/1.pdf p.2] b [X/1.pdf p.3] c [X/1.pdf p.2]", references)
    assert references == ["X/1.pdf p.2", "X/1.pdf p.3"]
    assert texte.count("<super>[1]</super>") == 2


def test_intertitre_deduit_des_ratios():
    assert titre_de_paragraphe("Le ROE puis le ROA progressent.") == "ROE et ROA"
    assert titre_de_paragraphe("Rien de particulier.") == "Observations"


def test_sources_d_un_ratio():
    texte = "resultat_net 2025 : CIH/2025.pdf p.25 | capitaux_propres 2025 : CIH/2025.pdf p.24"
    assert sources_de(texte) == [("resultat_net 2025", "CIH/2025.pdf", 25),
                                 ("capitaux_propres 2025", "CIH/2025.pdf", 24)]


def test_tableau_comparatif():
    lignes = [{"societe": "CIH Bank", "exercice": "2025", "ratio": "roe", "valeur": "0.114"},
              {"societe": "CIH Bank", "exercice": "2024", "ratio": "roe", "valeur": "0.2"}]
    assert tableau_comparatif(lignes, 2025) == [{"Ratio": "ROE", "CIH": "11,4 %"}]


def test_page_absente_ou_illisible(tmp_path):
    with pytest.raises(PageIllisible, match="pas sur cette machine"):
        image_page("CIH/2025.pdf", 1, tmp_path)
    (tmp_path / "abime.pdf").write_bytes(b"ceci n'est pas un PDF")
    with pytest.raises(PageIllisible, match="Impossible d'afficher"):
        image_page("abime.pdf", 1, tmp_path)


def test_pages_demandees_en_meme_temps(tmp_path):
    (tmp_path / "a.pdf").write_bytes(exporter(NOTE))
    with pytest.raises(PageIllisible, match="n'existe pas"):
        image_page("a.pdf", 99, tmp_path)
    with ThreadPoolExecutor(8) as fils:
        images = list(fils.map(lambda i: image_page("a.pdf", 1 + i % 3, tmp_path), range(24)))
    assert all(image[1:4] == b"PNG" for image in images)
