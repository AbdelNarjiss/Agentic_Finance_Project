from typing import Literal, Union
from pydantic import BaseModel, Field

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

PosteBanque = Literal[
    "produit_net_bancaire",
    "cout_du_risque",
    "resultat_net",
    "credits_clientele",
    "depots_clients",
    "capitaux_propres",
    "total_actif",
    "total_passif",
]


class LigneFinanciere(BaseModel):
    """Représente 1 chiffre financier extrait et validé (format long)."""

    societe: str = Field(..., description="Nom de la société cotée")
    secteur: Literal["btp", "banque"] = Field(..., description="Secteur obligatoire")
    exercice: int = Field(..., ge=2000, le=2030, description="Année fiscale")
    periode: Literal["annuel", "semestriel"] = "annuel"
    etat: Literal["bilan", "compte_de_resultat", "flux_tresorerie", "annexe"]
    poste: Union[PosteBTP, PosteBanque]
    valeur: float = Field(..., description="Valeur numérique nettoyée")
    unite: Literal["MAD", "milliers_MAD", "millions_MAD"]
    document_source: str = Field(..., description="Nom du fichier PDF source")
    page: int = Field(..., ge=1, description="Numéro de page PDF (commence à 1)")