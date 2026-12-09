"""Ce qui distingue les deux secteurs. La comparaison se fait toujours par secteur."""

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from src.banque import extracteur, tableau_ratios
from src.banque.coherence import verifier_tout
from src.btp import dataset
from src.btp import tableau_ratios as ratios_btp
from src.btp.coherence import verifier_coherence_dataset
from src.schemas import LigneFinanciere


@dataclass(frozen=True)
class Secteur:
    cle: str
    libelle: str               # affiché dans l'interface
    pluriel: str               # « note comparative des ... »
    singulier: str             # « chaque ... » dans la consigne du rédacteur
    societes: dict[str, str]   # dossier des rapports -> nom de la société
    donnees: Path
    ratios: Path
    rapports: Path
    sources: Path              # adresses des rapports sur l'AMMC
    controler: Callable[[list[LigneFinanciere]], list[str]]
    calculer: Callable[[list[LigneFinanciere]], list]
    parser: Callable[[], list[str]]  # extraction puis tableau des ratios
    # (société concernée ou None, texte) : écrit par nous, jamais par le LLM
    precautions: tuple[tuple[str | None, str], ...] = ()


def _controler_btp(lignes: list[LigneFinanciere]) -> list[str]:
    return [f"{e['societe']} {e['exercice']} : {e['message']}"
            for e in verifier_coherence_dataset(lignes)]


def _parser_banque() -> list[str]:
    echecs = extracteur.main()
    if not echecs:
        tableau_ratios.main()
    return echecs


def _parser_btp() -> list[str]:
    return dataset.main() or ratios_btp.main()


SECTEURS = {
    "banque": Secteur(
        cle="banque", libelle="Banques", pluriel="banques", singulier="banque",
        societes=extracteur.SOCIETES, donnees=tableau_ratios.DONNEES,
        ratios=tableau_ratios.SORTIE, rapports=Path("data/raw/banque"),
        sources=Path("data/sources_banque.md"),
        controler=verifier_tout, calculer=tableau_ratios.calculer_tableau,
        parser=_parser_banque,
    ),
    "btp": Secteur(
        cle="btp", libelle="Matériaux et construction",
        pluriel="sociétés de matériaux et de construction", singulier="société",
        societes=dataset.SOCIETES, donnees=ratios_btp.DONNEES, ratios=ratios_btp.SORTIE,
        rapports=Path("data/raw/btp"), sources=Path("data/sources_btp.md"), controler=_controler_btp, calculer=ratios_btp.calculer,
        parser=_parser_btp,
        precautions=(
            (None, "L'EBITDA publié est repris quand il existe ; sinon il est calculé : "
                   "résultat d'exploitation courant plus dotations d'exploitation."),
            (None, "Le BFR en jours rapporte aussi les dettes fournisseurs au chiffre "
                   "d'affaires, et non aux achats."),
            ("TGCC", "TGCC est une entreprise de construction, les autres sociétés du secteur "
                     "sont des cimentiers : les marges et le BFR ne sont pas directement "
                     "comparables."),
            ("Ciments du Maroc", "Le rapport 2025 de Ciments du Maroc publie aussi des comptes "
                                 "proforma après des entrées dans le périmètre ; cette note "
                                 "utilise les comptes publiés, dont les variations incluent ces "
                                 "entrées [cimar/Cimar_RFA_2025.pdf p.61]."),
        ),
    ),
}
