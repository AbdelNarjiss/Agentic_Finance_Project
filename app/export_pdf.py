"""Export de la note en rapport PDF : page de titre, sommaire, chapitres, annexes.

Sobre, noir sur blanc. Le contenu vient de la note produite par le graphe ; rien
n'y est ajouté hormis la présentation de la méthode, ses limites et les adresses
des rapports. Dans le commentaire, chaque source devient un renvoi numéroté.
"""

import io
import re
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

from src.agents.faits import RATIOS, simplifier

LARGEUR = A4[0] - 4.4 * cm
CORPS = ParagraphStyle("corps", fontName="Times-Roman", fontSize=10.5, leading=15,
                       spaceAfter=8, alignment=4)  # justifié
CHAPITRE = ParagraphStyle("chapitre", CORPS, fontName="Helvetica-Bold", fontSize=15,
                          leading=19, spaceBefore=6, spaceAfter=14, alignment=0,
                          keepWithNext=True)
SECTION = ParagraphStyle("section", CHAPITRE, fontSize=11.5, leading=15, spaceBefore=10,
                         spaceAfter=7)
THEME = ParagraphStyle("theme", SECTION, fontName="Helvetica-BoldOblique", fontSize=10,
                       spaceBefore=6, spaceAfter=4)
CITATION = ParagraphStyle("citation", CORPS, fontName="Times-Italic", fontSize=9.5,
                          leading=12.5, leftIndent=18, rightIndent=10, spaceAfter=5)
PUCE = ParagraphStyle("puce", CORPS, leftIndent=14, bulletIndent=3, spaceAfter=4,
                      alignment=0)  # non justifié : les adresses seraient étirées
NOTE = ParagraphStyle("note", CORPS, fontSize=8.5, leading=11, spaceAfter=1, alignment=0)
CELLULE = ParagraphStyle("cellule", CORPS, fontSize=9.5, leading=12, spaceAfter=0, alignment=0)
TITRE = ParagraphStyle("titre", CHAPITRE, fontSize=24, leading=30)
SOUS_TITRE = ParagraphStyle("sous_titre", CORPS, fontName="Helvetica", fontSize=12,
                            leading=18, alignment=0)

DEFINITIONS = {
    "croissance_pnb": "(PNB de l'exercice - PNB précédent) / PNB précédent",
    "credits_sur_depots": "créances sur la clientèle / dettes envers la clientèle",
    "cout_du_risque_sur_creances": "charge du coût du risque / créances sur la clientèle",
    "roe": "résultat net (intérêts minoritaires inclus) / capitaux propres de fin d'exercice",
    "roa": "résultat net (intérêts minoritaires inclus) / total de l'actif de fin d'exercice",
}
SOURCE = re.compile(r"\s*\[([^\[\]]*\.pdf[^\[\]]*)\]")


def _texte(ligne: str) -> str:
    """Texte sûr pour reportlab : caractères des polices standard, gras conservé."""
    ligne = ligne.replace(" ", " ").replace(" ", " ")
    ligne = ligne.encode("cp1252", "replace").decode("cp1252")
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(ligne))


def decouper_note(markdown: str) -> dict[str, list[str]]:
    """{titre de partie '## ' : lignes non vides} ; '' pour l'en-tête."""
    parties: dict[str, list[str]] = {"": []}
    courante = ""
    for ligne in markdown.splitlines():
        if ligne.startswith("## "):
            courante = ligne[3:].strip()
            parties[courante] = []
        elif ligne.strip():
            parties[courante].append(ligne)
    return parties


def _partie(parties: dict[str, list[str]], debut: str) -> list[str]:
    return next((lignes for titre, lignes in parties.items() if titre.startswith(debut)), [])


def renvois(paragraphe: str, references: list[str]) -> str:
    """Remplace chaque '[document page]' par un numéro en exposant."""
    def numero(trouve: re.Match) -> str:
        if trouve[1] not in references:
            references.append(trouve[1])
        return f"\x00{references.index(trouve[1]) + 1}\x01"

    texte = _texte(SOURCE.sub(numero, paragraphe))
    return texte.replace("\x00", "<super>[").replace("\x01", "]</super>")


def titre_de_paragraphe(paragraphe: str) -> str:
    """Intertitre déduit des ratios dont le paragraphe parle."""
    texte = simplifier(SOURCE.sub(" ", paragraphe))
    presents = [libelle for libelle, _, _, mots in RATIOS.values()
                if any(re.search(rf"(?<!\w){re.escape(simplifier(m))}(?!\w)", texte)
                       for m in mots)]
    if not presents:
        return "Observations"
    titre = " et ".join(filter(None, [", ".join(presents[:-1]), presents[-1]]))
    return titre[0].upper() + titre[1:]


def _grille(cellules: list[list[str]], largeurs: list[float]) -> Table:
    tableau = Table([[Paragraph(_texte(c), CELLULE) for c in rang] for rang in cellules],
                    colWidths=largeurs, repeatRows=1)
    tableau.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 1, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
        ("LINEBELOW", (0, -1), (-1, -1), 1, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tableau


class _Rapport(BaseDocTemplate):
    """Document qui alimente le sommaire et numérote les pages."""

    def __init__(self, sortie, titre: str):
        super().__init__(sortie, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                         topMargin=2.2 * cm, bottomMargin=2 * cm, title=titre)
        cadre = Frame(self.leftMargin, self.bottomMargin, self.width, self.height)
        self.addPageTemplates(PageTemplate("page", [cadre], onPageEnd=self._pied))
        self.titre = titre

    def _pied(self, toile, _document) -> None:
        if toile.getPageNumber() == 1:
            return
        toile.setFont("Helvetica", 8)
        toile.drawString(self.leftMargin, A4[1] - 1.3 * cm, self.titre)
        toile.line(self.leftMargin, A4[1] - 1.45 * cm, A4[0] - self.rightMargin,
                   A4[1] - 1.45 * cm)
        toile.drawCentredString(A4[0] / 2, 1.1 * cm, str(toile.getPageNumber()))

    def afterFlowable(self, element) -> None:
        niveau = {"chapitre": 0, "section": 1}.get(
            element.style.name if isinstance(element, Paragraph) else "")
        if niveau is not None:
            self.notify("TOCEntry", (niveau, element.getPlainText(), self.page))


def _page_de_titre(titre: str, societes: list[str]) -> list:
    return [
        Spacer(1, 6 * cm),
        Paragraph(_texte(titre), TITRE),
        Paragraph(_texte("Sociétés : " + ", ".join(societes)), SOUS_TITRE),
        Paragraph(f"Document généré le {date.today():%d/%m/%Y}", SOUS_TITRE),
        Spacer(1, 7 * cm),
        Paragraph("Établi à partir des rapports financiers publics des sociétés. "
                  "Analyse informative, pas un conseil en investissement.", SOUS_TITRE),
        PageBreak(),
    ]


def _sommaire() -> list:
    table = TableOfContents()
    table.levelStyles = [
        ParagraphStyle("t0", CELLULE, fontName="Helvetica-Bold", spaceBefore=8),
        ParagraphStyle("t1", CELLULE, leftIndent=18, spaceBefore=3),
    ]
    return [Paragraph("Sommaire", ParagraphStyle("hors_sommaire", CHAPITRE)), table, PageBreak()]


def _risques(lignes: list[str]) -> tuple[list, str]:
    """Chapitre des risques : une section par société, citations en retrait."""
    elements, introduction, numero = [], "", 0
    for ligne in lignes:
        if ligne.startswith("### "):
            numero += 1
            elements.append(Paragraph(_texte(f"4.{numero} {ligne[4:]}"), SECTION))
        elif ligne.startswith("  - "):
            elements.append(Paragraph(_texte(ligne[4:]), CITATION))
        elif constat := re.match(r"- \*\*(.+?)\.?\*\*\s*(.*)", ligne):
            elements += [Paragraph(_texte(constat[1]), THEME), Paragraph(_texte(constat[2]), CORPS)]
        elif synthese := re.match(r"\*\*(.+?) :\*\*\s*(.*)", ligne):
            suite = synthese[2][:1].upper() + synthese[2][1:]
            elements += [Paragraph(_texte(synthese[1]), THEME), Paragraph(_texte(suite), CORPS)]
        elif numero:
            elements.append(Paragraph(_texte(ligne), CORPS))
        else:
            introduction += ligne + " "
    return elements, introduction.strip()


def exporter(markdown: str, adresses: list[tuple[str, int, str]] | None = None) -> bytes:
    """PDF de la note. `adresses` : (société, exercice, adresse) des rapports."""
    parties = decouper_note(markdown)
    entete = _partie(parties, "")
    titre = next((l[2:] for l in entete if l.startswith("# ")), "Note comparative")

    cellules = [[c.strip() for c in l.strip().strip("|").split("|")]
                for l in _partie(parties, "Ratios")
                if l.startswith("|") and not re.fullmatch(r"[|\-: ]+", l.strip())]
    societes = cellules[0][1:] if cellules else []
    exercice = re.search(r"\d{4}", titre)

    elements = _page_de_titre(titre, societes) + _sommaire()
    elements += [
        Paragraph("1. Objet et méthode", CHAPITRE),
        Paragraph(_texte(
            f"Cette note compare {len(societes)} sociétés sur l'exercice "
            f"{exercice[0] if exercice else ''}, à partir de leurs rapports financiers publics "
            "en comptes consolidés."), CORPS),
        Paragraph("Les montants sont extraits des états financiers par un programme, contrôlés "
                  "par des règles comptables, puis les ratios sont calculés par du code. Le "
                  "modèle de langage commente et compare les textes ; il ne produit aucun "
                  "chiffre. Un vérificateur contrôle ses textes avant leur insertion.", CORPS),
    ]

    elements += [Paragraph("2. Ratios comparés", CHAPITRE),
                 Paragraph("2.1 Tableau de synthèse", SECTION)]
    if cellules:
        premiere = 6.8 * cm
        reste = (LARGEUR - premiere) / max(1, len(cellules[0]) - 1)
        elements.append(_grille(cellules, [premiere] + [reste] * (len(cellules[0]) - 1)))
    elements.append(Paragraph("2.2 Définitions", SECTION))
    elements += [Paragraph(_texte(f"**{RATIOS[cle][0]}** : {formule}."), PUCE, bulletText="•")
                 for cle, formule in DEFINITIONS.items()]

    elements.append(Paragraph("3. Analyse des ratios", CHAPITRE))
    references: list[str] = []
    for numero, paragraphe in enumerate(_partie(parties, "Commentaire"), 1):
        elements += [Paragraph(_texte(f"3.{numero} {titre_de_paragraphe(paragraphe)}"), SECTION),
                     Paragraph(renvois(paragraphe, references), CORPS)]
    if references:
        elements.append(Paragraph("Références du chapitre", THEME))
        elements += [Paragraph(_texte(f"[{i}] {r}"), NOTE) for i, r in enumerate(references, 1)]

    risques = _partie(parties, "Évolution")
    if risques:
        contenu, introduction = _risques(risques)
        elements += [PageBreak(), Paragraph("4. Évolution du discours sur les risques", CHAPITRE),
                     Paragraph(_texte(introduction), CORPS)] + contenu

    elements += [Paragraph("5. Limites", CHAPITRE)] + [
        Paragraph(_texte(limite), PUCE, bulletText="•") for limite in (
            "Les vérifications automatiques portent sur les chiffres, leurs sources et "
            "l'existence des citations, pas sur la justesse des interprétations.",
            "L'analyse des risques ne porte que sur les passages retrouvés par la recherche.",
            "Les ratios utilisent les valeurs de fin d'exercice, sans moyenne sur l'année.",
            "Les données de l'exercice précédent sont celles publiées dans les rapports.",
        )]

    elements += [PageBreak(), Paragraph("Annexe A. Sources des ratios", CHAPITRE)]
    rangs = [["Ratio", "Source (document et page)"]]
    rangs += [[m[1], m[2]] for l in _partie(parties, "Sources")
              if (m := re.match(r"- (.+?) : (.+)", l))]
    elements.append(_grille(rangs, [8.5 * cm, LARGEUR - 8.5 * cm]))
    manquantes = _partie(parties, "Données manquantes")
    if manquantes:
        elements.append(Paragraph("Données manquantes", SECTION))
        elements += [Paragraph(_texte(l.lstrip("- ")), PUCE, bulletText="•")
                     for l in manquantes if l.startswith("- ")]
    if adresses:
        elements.append(Paragraph("Annexe B. Rapports utilisés", CHAPITRE))
        elements += [Paragraph(_texte(f"{societe}, exercice {annee} : {url}"), PUCE,
                               bulletText="•") for societe, annee, url in adresses]
    elements += [Spacer(1, 16),
                 Paragraph("Analyse informative, pas un conseil en investissement.", THEME)]

    sortie = io.BytesIO()
    _Rapport(sortie, titre).multiBuild(elements)  # deux passes pour le sommaire
    return sortie.getvalue()
