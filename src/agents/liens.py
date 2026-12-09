"""Liens vers les rapports publiés sur l'AMMC, ajoutés par le code après vérification."""

import re
from pathlib import Path

from src.agents.collecteur import lire_sources

# « CIH/2025.pdf p.24, p.25 »
CITATION = re.compile(r"([\w./-]+\.pdf) p\.(\d+)((?:, p\.\d+)*)")


def adresses_par_document(sources: Path, rapports: Path) -> dict[str, str]:
    """{document cité dans la note : adresse du rapport}."""
    return {Path(s.fichier).relative_to(rapports).as_posix(): s.url
            for s in lire_sources(sources)}


def lier_citations(texte: str, liens: dict[str, str], modele: str) -> str:
    """Transforme chaque page citée en lien ; `modele` reçoit {texte} et {url}."""
    def remplacer(trouve: re.Match) -> str:
        document, premiere, suite = trouve.groups()
        if document not in liens:
            return trouve[0]
        pages = [(f"{document} p.{premiere}", premiere)]
        pages += [(f"p.{p}", p) for p in re.findall(r"\d+", suite)]
        return ", ".join(modele.format(texte=t, url=f"{liens[document]}#page={p}")
                         for t, p in pages)

    return CITATION.sub(remplacer, texte)


def lier_note(markdown: str, liens: dict[str, str]) -> str:
    """Note Markdown avec pages cliquables et liste des rapports cités."""
    cites = [d for d in liens if re.search(rf"(?<![\w/]){re.escape(d)} p\.", markdown)]
    note = lier_citations(markdown.rstrip(), liens, "[{texte}]({url})")
    if not cites:
        return note + "\n"
    corps, _, avertissement = note.rpartition("\n\n")
    liste = "\n".join(f"- [{document}]({liens[document]})" for document in cites)
    return f"{corps}\n\n## Rapports sur le site de l'AMMC\n\n{liste}\n\n{avertissement}\n"
