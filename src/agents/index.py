"""Index vectoriel local : Chroma et embeddings multilingual-e5-small.

Usage : python -m src.agents.index
Lit data/raw/<secteur>/<societe>/*<annee>.pdf. Un PDF déjà indexé n'est pas retraité.
Toute recherche est filtrée par société et exercice avant la comparaison de sens.
"""

import hashlib
import sys
from functools import lru_cache
from pathlib import Path
from typing import Callable

from src.agents.passages import Passage, extraire_passages

MODELE = "intfloat/multilingual-e5-small"
DOSSIER = Path("data/processed/cache/chroma")

Encodeur = Callable[[list[str]], list[list[float]]]


@lru_cache(maxsize=1)
def _modele():
    from sentence_transformers import SentenceTransformer  # import lent

    try:  # copie locale d'abord : pas de dépendance au réseau en démonstration
        return SentenceTransformer(MODELE, device="cpu", local_files_only=True)
    except OSError:  # tout premier lancement : téléchargement
        return SentenceTransformer(MODELE, device="cpu")


def encoder(textes: list[str]) -> list[list[float]]:
    return _modele().encode(textes, normalize_embeddings=True).tolist()


def ouvrir(dossier: Path = DOSSIER):
    import chromadb
    from chromadb.config import Settings

    client = chromadb.PersistentClient(
        path=str(dossier), settings=Settings(anonymized_telemetry=False))
    return client.get_or_create_collection(
        "passages", metadata={"hnsw:space": "cosine"}, embedding_function=None)


def indexer(chemin: Path, societe: str, collection, encodeur: Encodeur = encoder) -> int:
    """Ajoute les passages du rapport ; 0 si ce fichier est déjà indexé."""
    empreinte = hashlib.sha256(chemin.read_bytes()).hexdigest()[:16]
    if collection.get(where={"empreinte": empreinte}, limit=1)["ids"]:
        return 0
    passages = extraire_passages(chemin, societe)
    if not passages:
        return 0
    collection.add(
        ids=[f"{empreinte}-{i}" for i in range(len(passages))],
        documents=[p.texte for p in passages],
        # e5 distingue les textes indexés (« passage: ») des questions (« query: »)
        embeddings=encodeur([f"passage: {p.texte}" for p in passages]),
        metadatas=[{"societe": p.societe, "exercice": p.exercice, "page": p.page,
                    "document": p.document, "empreinte": empreinte} for p in passages],
    )
    return len(passages)


def chercher(question: str, societe: str, exercice: int, collection,
             nombre: int = 3, encodeur: Encodeur = encoder) -> list[Passage]:
    """Passages les plus proches de la question, pour une société et une année."""
    resultat = collection.query(
        query_embeddings=encodeur([f"query: {question}"]),
        n_results=nombre,
        where={"$and": [{"societe": societe}, {"exercice": exercice}]},
    )
    return [
        Passage(m["societe"], m["exercice"], m["document"], m["page"], texte)
        for texte, m in zip(resultat["documents"][0], resultat["metadatas"][0])
    ]


def main(racine: Path = Path("data/raw/banque"),
         societes: dict[str, str] | None = None) -> None:
    if societes is None:
        from src.banque.extracteur import SOCIETES as societes

    sys.stdout.reconfigure(encoding="utf-8")
    collection = ouvrir()
    for chemin in sorted(racine.glob("*/*.pdf")):
        societe = societes.get(chemin.parent.name, chemin.parent.name)
        ajoutes = indexer(chemin, societe, collection)
        print(f"{chemin.parent.name}/{chemin.name} : {ajoutes} passages ajoutés")
    print(f"{collection.count()} passages dans l'index")


if __name__ == "__main__":
    main()
