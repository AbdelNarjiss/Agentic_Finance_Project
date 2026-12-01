"""Règles de cohérence banque : chaque règle retourne la liste des écarts."""

from src.schemas import LigneFinanciere
from src.banque.mapping import LIBELLES   
POSTES_ATTENDUS = {poste for libelles in LIBELLES.values() for poste in libelles}


def verifier_actif_egal_passif(lignes: list[LigneFinanciere]) -> list[str]:
    totaux: dict[tuple[str, int, str], dict[str, float]] = {}
    for l in lignes:
        if l.poste in ("total_actif", "total_passif"):
            cle = (l.societe, l.exercice, l.document_source)
            totaux.setdefault(cle, {})[l.poste] = l.valeur

    ecarts = []
    for (societe, exercice, document), valeurs in totaux.items():
        actif = valeurs.get("total_actif")
        passif = valeurs.get("total_passif")
        if actif is None or passif is None:
            ecarts.append(f"{societe} {exercice} ({document}) : un des deux totaux manque")
        elif actif != passif:
            ecarts.append(f"{societe} {exercice} ({document}) : actif {actif} ≠ passif {passif}")
    return ecarts

def verifier_n_moins_1(lignes: list[LigneFinanciere]) -> list[str]:
    # 1. ranger : {(societe, poste, exercice): {document: valeur}}
    groupes: dict[tuple[str, str, int], dict[str, float]] = {}
    for l in lignes:
        cle = (l.societe, l.poste, l.exercice)
        groupes.setdefault(cle, {})[l.document_source] = l.valeur

    # 2. comparer
    ecarts = []
    for (societe, poste, exercice), par_document in groupes.items():
        if len(set(par_document.values())) > 1:   # plus d'une valeur différente
            ecarts.append(f"{societe} {poste} {exercice} : valeurs différentes {par_document}")
    return ecarts


def verifier_completude(lignes: list[LigneFinanciere]) -> list[str]:
    # 1. ranger : {(document, exercice): {postes présents}}
    presents: dict[tuple[str, int], set[str]] = {}
    for l in lignes:
        presents.setdefault((l.document_source, l.exercice), set()).add(l.poste)

    # 2. chercher les manquants
    ecarts = []
    for (document, exercice), postes in presents.items():
        manquants = POSTES_ATTENDUS - postes
        if manquants:
            ecarts.append(f"{document} {exercice} : postes manquants {manquants}")
    return ecarts

def verifier_unite(lignes: list[LigneFinanciere]) -> list[str]:
    # 1. ranger : {societe: {unités rencontrées}}
    unites: dict[str, set[str]] = {}
    for l in lignes:
        unites.setdefault(l.societe, set()).add(l.unite)

    # 2. signaler les sociétés qui en ont plus d'une
    ecarts = []
    for societe, trouvees in unites.items():
        if len(trouvees) > 1:
            ecarts.append(f"{societe} : unités différentes {trouvees}")
    return ecarts


def verifier_ordres_de_grandeur(lignes: list[LigneFinanciere]) -> list[str]:
    """Une composante du bilan ne peut pas dépasser le total actif."""
    bilans: dict[tuple[str, int, str], dict[str, float]] = {}
    for l in lignes:
        cle = (l.societe, l.exercice, l.document_source)
        bilans.setdefault(cle, {})[l.poste] = l.valeur

    ecarts = []
    for (societe, exercice, document), valeurs in bilans.items():
        total = valeurs.get("total_actif")
        for poste in ("creances_clientele", "depots_clientele", "capitaux_propres"):
            if poste not in valeurs:
                continue
            if total is None:
                ecarts.append(f"{societe} {exercice} ({document}) : "
                              f"{poste} invérifiable, total_actif manquant")
            elif valeurs[poste] >= total:
                ecarts.append(f"{societe} {exercice} ({document}) : "
                              f"{poste} {valeurs[poste]} ≥ total_actif {total}")
    return ecarts


def verifier_signes(lignes: list[LigneFinanciere]) -> list[str]:
    """Totaux et PNB positifs ; un coût du risque positif est à vérifier."""
    ecarts = []
    for l in lignes:
        source = f"{l.societe} {l.exercice} ({l.document_source} p.{l.page})"
        if l.poste in ("total_actif", "total_passif", "produit_net_bancaire") and l.valeur <= 0:
            ecarts.append(f"{source} : {l.poste} devrait être positif ({l.valeur})")
        elif l.poste == "cout_du_risque" and l.valeur > 0:
            ecarts.append(f"{source} : coût du risque positif ({l.valeur}), "
                          "à vérifier (reprise nette possible)")
    return ecarts


REGLES = (
    verifier_actif_egal_passif,
    verifier_n_moins_1,
    verifier_completude,
    verifier_unite,
    verifier_ordres_de_grandeur,
    verifier_signes,
)


def verifier_tout(lignes: list[LigneFinanciere]) -> list[str]:
    """Écarts de toutes les règles."""
    return [ecart for regle in REGLES for ecart in regle(lignes)]
