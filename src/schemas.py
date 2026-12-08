from typing import Literal
from pydantic import BaseModel, Field

# Liste stricte des postes BTP normalisés (contrat de données)
PosteBTP = Literal[
    "chiffre_affaires",
    "ebitda",
    "resultat_exploitation",
    "resultat_net",
    "stocks",
    "creances_clients",
    "dettes_fournisseurs",
    "tresorerie",
    "dettes_financieres",
    "capitaux_propres",
    "total_actif",
    "total_passif",
    "investissements",
    "avances_clients",
    "carnet_de_commandes",
]

# Liste stricte des postes bancaires normalisés
PosteBanque = Literal[
    "produit_net_bancaire",
    "cout_du_risque",
    "creances_clientele",
    "depots_clientele",
    "creances_en_souffrance",
    "resultat_net",
    "capitaux_propres",
    "total_actif",
    "total_passif",
    "ratio_solvabilite",
]


class LigneFinanciere(BaseModel):
    """Représente 1 chiffre financier extrait et validé (format long)."""

    societe: str = Field(..., description="Nom de la société (ex: TGCC, LafargeHolcim)")
    secteur: Literal["btp", "banque"]
    exercice: int = Field(..., ge=2000, le=2030, description="Année fiscale")
    periode: Literal["annuel", "semestriel"] = "annuel"
    etat: Literal["bilan", "compte_de_resultat", "flux_tresorerie", "annexe"]
    poste: PosteBTP | PosteBanque
    valeur: float = Field(..., description="Valeur numérique nettoyée")
    unite: Literal["MAD", "milliers_MAD", "millions_MAD"]
    document_source: str = Field(..., description="Nom du fichier PDF source")
    page: int = Field(..., ge=1, description="Numéro de page PDF (commence à 1)")