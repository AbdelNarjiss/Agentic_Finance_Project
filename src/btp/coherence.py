from typing import Any
from src.schemas import LigneFinanciere


def _resultat(nom_regle: str, valeur_a: float, valeur_b: float, tolerance: float = 1e-2) -> dict[str, Any]:
    """Compare deux valeurs avec une tolérance d'arrondi comptable."""
    ecart = round(valeur_a - valeur_b, 4)
    if abs(ecart) <= tolerance:
        return {"regle": nom_regle, "statut": "OK", "ecart": 0.0, "message": "Cohérent"}
    return {
        "regle": nom_regle,
        "statut": "ERREUR",
        "ecart": ecart,
        "message": f"Écart détecté sur {nom_regle} : {valeur_a} vs {valeur_b} (écart = {ecart})",
    }


def verifier_actif_egal_passif(total_actif: float, total_passif: float, tolerance: float = 1.0) -> dict[str, Any]:
    """Règle 1 : Total actif = Total passif."""
    return _resultat("actif_egal_passif", total_actif, total_passif, tolerance)


def verifier_somme_postes(postes: list[float], total_declare: float, nom: str = "bilan", tolerance: float = 1.0) -> dict[str, Any]:
    """Règle 2 : Somme des postes de l'actif = Total actif (idem pour le passif)."""
    return _resultat(f"somme_postes_{nom}", sum(postes), total_declare, tolerance)


def verifier_ca_segments(segments_ca: list[float], ca_total: float, tolerance: float = 1.0) -> dict[str, Any]:
    """Règle 3 : Chiffre d'affaires par segment ou par pays = CA total."""
    return _resultat("ca_segments_egal_total", sum(segments_ca), ca_total, tolerance)


def verifier_variation_tresorerie(
    treso_debut: float,
    flux_exploitation: float,
    flux_investissement: float,
    flux_financement: float,
    treso_fin: float,
    incidence_change: float = 0.0,
    tolerance: float = 1.0,
) -> dict[str, Any]:
    """Règle 4 : Trésorerie fin = Trésorerie début + Flux (expl + inv + fin) + change."""
    treso_calculee = treso_debut + flux_exploitation + flux_investissement + flux_financement + incidence_change
    return _resultat("equation_tresorerie", treso_calculee, treso_fin, tolerance)


def verifier_resultat_net_cpc_flux(rn_cpc: float, rn_flux: float, tolerance: float = 1.0) -> dict[str, Any]:
    """Règle 5 : Résultat net du CPC = Résultat net du tableau des flux."""
    return _resultat("resultat_net_cpc_egal_flux", rn_cpc, rn_flux, tolerance)


def verifier_coherence_inter_rapports(
    valeur_n_rapport_precedent: float,
    valeur_n_moins_1_rapport_courant: float,
    nom_poste: str = "poste",
    tolerance: float = 1.0,
) -> dict[str, Any]:
    """Règle 6 : Le N-1 d'un rapport = le N du rapport précédent (sinon alerte)."""
    return _resultat(
        f"coherence_inter_rapports_{nom_poste}",
        valeur_n_rapport_precedent,
        valeur_n_moins_1_rapport_courant,
        tolerance,
    )
def verifier_coherence_dataset(lignes: list[LigneFinanciere], tolerance: float = 1.0) -> list[dict[str, Any]]:
    """
    Applique les règles de cohérence BTP sur un dataset complet (list[LigneFinanciere]).
    Retourne uniquement la liste des écarts détectés (vide si tout est cohérent).
    """
    ecarts: list[dict[str, Any]] = []

    def noter(resultat: dict[str, Any], societe: str, exercice: int) -> None:
        if resultat["statut"] == "ERREUR":
            resultat.update({"societe": societe, "exercice": exercice})
            ecarts.append(resultat)

    # Un exercice figure dans deux rapports : on regroupe aussi par document.
    rapports: dict[tuple[str, int, str], dict[str, float]] = {}
    for ligne in lignes:
        if ligne.secteur == "btp":
            cle = (ligne.societe, ligne.exercice, ligne.document_source)
            rapports.setdefault(cle, {})[ligne.poste] = ligne.valeur

    premiers: dict[tuple[str, int], dict[str, float]] = {}
    for (societe, exercice, _), postes in sorted(rapports.items()):
        # Règle 1 : Total Actif == Total Passif
        if "total_actif" in postes and "total_passif" in postes:
            noter(verifier_actif_egal_passif(postes["total_actif"], postes["total_passif"], tolerance),
                  societe, exercice)
        # Règle 6 : le même exercice lu dans deux rapports doit donner la même valeur
        reference = premiers.setdefault((societe, exercice), postes)
        if reference is not postes:
            for poste in sorted(reference.keys() & postes.keys()):
                noter(verifier_coherence_inter_rapports(reference[poste], postes[poste], poste, tolerance),
                      societe, exercice)

    return ecarts
