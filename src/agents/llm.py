"""Appel à Gemini, avec cache. La clé est lue dans .env et n'est jamais affichée."""

import hashlib
import os
import time
from pathlib import Path
from typing import Callable

MODELE_PAR_DEFAUT = "gemini-3.5-flash"
CACHE = Path("data/processed/cache/llm")
# attentes (secondes) avant de relancer un appel refusé temporairement
ATTENTES = (5, 20, 60)


class ErreurLLM(Exception):
    """Clé absente ou appel impossible."""


def lire_cle(env: Path = Path(".env")) -> str:
    """Clé GEMINI_API_KEY (casse indifférente), dans l'environnement ou .env."""
    for nom, valeur in os.environ.items():
        if nom.lower() == "gemini_api_key" and valeur:
            return valeur
    if env.exists():
        for ligne in env.read_text(encoding="utf-8-sig").splitlines():
            nom, separateur, valeur = ligne.partition("=")
            if separateur and nom.strip().lower() == "gemini_api_key":
                return valeur.strip().strip("\"'")
    raise ErreurLLM("clé Gemini absente : ajouter GEMINI_API_KEY=... dans .env")


def _appeler_gemini(consigne: str, modele: str) -> str:
    from google import genai  # import tardif : les tests n'en ont pas besoin

    cle = lire_cle()
    client = genai.Client(api_key=cle)
    try:
        reponse = avec_relances(
            lambda: client.models.generate_content(model=modele, contents=consigne))
    except Exception as erreur:  # réseau, quota, modèle indisponible...
        raise ErreurLLM(str(erreur).replace(cle, "***")[:300]) from None
    return reponse.text or ""


def avec_relances(appel: Callable, attendre: Callable[[float], None] = time.sleep):
    """Relance un appel refusé pour surcharge (503) ou débit (429)."""
    for attente in ATTENTES:
        try:
            return appel()
        except Exception as erreur:
            if getattr(erreur, "code", None) not in (429, 503):
                raise
            attendre(attente)
    return appel()


def generer(consigne: str, essai: int, cache: Path = CACHE,
            appeler: Callable[[str, str], str] = _appeler_gemini) -> str:
    """Réponse du modèle ; la même demande n'est jamais envoyée deux fois.

    Le numéro d'essai fait partie de la clé de cache : un nouvel essai
    interroge réellement le modèle.
    """
    modele = os.environ.get("GEMINI_MODEL", MODELE_PAR_DEFAUT)
    empreinte = hashlib.sha256(f"{modele}\n{essai}\n{consigne}".encode()).hexdigest()
    fichier = cache / f"{empreinte}.txt"
    if fichier.exists():
        return fichier.read_text(encoding="utf-8")
    reponse = appeler(consigne, modele)
    if reponse.strip():
        cache.mkdir(parents=True, exist_ok=True)
        fichier.write_text(reponse, encoding="utf-8")
    return reponse
