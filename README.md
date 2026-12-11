# Note comparative de sociétés cotées à Casablanca

Projet de Master IA (FSBM), sujet n°36 : un système d'agents qui produit une **note comparative
de sociétés cotées à la Bourse de Casablanca** à partir de leurs rapports financiers publics
(PDF en français), avec des chiffres vérifiables et des citations (document et page).

> **Le LLM ne produit jamais un chiffre.** Les valeurs sont extraites des PDF, les ratios sont
> calculés par du code Python, et un vérificateur rejette toute note qui écrit un chiffre hors
> balise. Le LLM lit du texte, explique et rédige.

*Analyse informative, pas un conseil en investissement.*

## Ce que fait l'outil

- **Deux secteurs** : banques (BCP, Crédit du Maroc, CIH Bank) et matériaux et construction
  (Ciments du Maroc, LafargeHolcim Maroc, TGCC). Exercices 2024 et 2025, comptes consolidés.
  La comparaison se fait toujours au sein d'un secteur.
- **Trois modes d'analyse** : plusieurs sociétés avec l'évolution depuis 2024, plusieurs
  sociétés sur 2025 uniquement, une société entre ses deux exercices.
- **Une note** avec tableau des ratios, commentaire cité, évolution du discours sur les risques
  (2024 contre 2025), précautions de lecture et sources.
- **Une interface Streamlit** : vue d'ensemble, fiche société, note, graphiques, preuves (la
  page du rapport avec le chiffre cité entouré) et un export PDF sobre.

## Installation

Prérequis : **Windows, Python 3.10**, environ 8 Go de RAM et de la place pour les rapports
(environ 150 Mo) et le modèle d'embeddings.

```powershell
git clone https://github.com/AbdelNarjiss/Agentic_Finance_Project.git
cd Agentic_Finance_Project
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`pytest` est volontairement limité à une version inférieure à 8.4 (les versions plus récentes
plantent sur Python 3.10.0).

### Clé Gemini

La rédaction et l'analyse de texte appellent Gemini. Créez une clé gratuite dans Google AI
Studio, puis un fichier `.env` **à la racine** (il est ignoré par git, ne le commitez jamais) :

```
GEMINI_API_KEY=votre_cle
```

Variable facultative : `GEMINI_MODEL` (par défaut `gemini-3.5-flash`).

Le quota gratuit est limité : une erreur 429 veut dire qu'il faut attendre. Les réponses du LLM
sont **mises en cache** dans `data/processed/cache/llm/` (non versionné), donc une analyse déjà
lancée ne rappelle pas Gemini. Chaque personne démarre avec un cache vide.

### Rapports PDF

Les PDF ne sont pas dans le dépôt (`data/raw/` est ignoré). **Ils sont téléchargés
automatiquement** depuis le site de l'AMMC au lancement d'une analyse, d'après les adresses de
`data/sources_banque.md` et `data/sources_btp.md`, et **seulement pour les sociétés choisies**
(par exemple 2 rapports pour une société, 6 pour les trois d'un secteur). Pour télécharger tout
un secteur à l'avance :

```powershell
python -m src.agents.collecteur                  # banques (par défaut)
python -m src.agents.collecteur --secteur btp    # matériaux et construction
python -m src.agents.collecteur --secteur tous   # les deux
```

Un PDF déjà présent n'est jamais retéléchargé ni écrasé.

### Modèle d'embeddings

La première analyse de texte télécharge le modèle `multilingual-e5-small` depuis Hugging Face
(connexion nécessaire une seule fois). Ensuite, vous pouvez travailler hors ligne :

```powershell
$env:HF_HUB_OFFLINE = "1"
```

## Utilisation

Interface (le plus simple) :

```powershell
streamlit run app/main.py
```

Choisissez un secteur, un type d'analyse et les sociétés, puis « Lancer l'analyse ». La première
analyse d'un secteur prend quelques minutes (téléchargement, extraction, indexation, appels au
LLM) ; les suivantes sont rapides grâce aux caches.

En ligne de commande :

```powershell
python -m src.graph --exercice 2025                       # banques, comparaison avec 2024
python -m src.graph --exercice 2025 --secteur btp         # matériaux et construction
python -m src.graph --exercice 2025 --seul                # 2025 uniquement
python -m src.graph --exercice 2025 --societe "CIH Bank"  # une société, 2024 et 2025
```

Les notes sont écrites dans `data/processed/note_<secteur>_<exercice>.md`.

Étapes séparées, si besoin :

```powershell
python -m src.banque.extracteur       # extraction banque -> data/processed/banque.csv
python -m src.banque.tableau_ratios   # ratios banque -> ratios_banque.csv
python -m src.btp.dataset             # extraction BTP -> data/processed/btp.csv
python -m src.btp.tableau_ratios      # ratios BTP -> ratios_btp.csv
```

### Tests

```powershell
python -m pytest -q
```

Doit afficher **197 tests réussis** avant tout commit. Les tests n'appellent ni Gemini ni
internet.

## Problèmes fréquents

| Symptôme | Cause et remède |
|---|---|
| `os error 1455`, « fichier de pagination insuffisant » | Mémoire saturée au chargement du modèle d'embeddings. Fermez Docker Desktop et les applications lourdes, ne gardez qu'un seul `streamlit run`, relancez. |
| Erreur 429 de Gemini | Quota gratuit atteint. Attendez, ou utilisez une autre clé. |
| « Clé Gemini absente » | Fichier `.env` absent ou mal nommé : `GEMINI_API_KEY=...` à la racine. |
| Port 8501 occupé | Un autre Streamlit tourne. Arrêtez-le ou ajoutez `--server.port 8503`. |
| Analyse des risques « aucun constat vérifié » | Soit le modèle d'embeddings n'a pas pu se charger (voir 1455), soit le LLM a été rejeté trois fois : une alerte détaille la cause, la note chiffrée sort quand même. |

## Architecture

```
collecteur -> parseur -> indexeur -> chargement -> contrôleur -> rédacteur -> vérificateur
                                                        |               ^           |
                                                        v               +-- erreurs (3 essais)
                                                     alerte                         v
                                                              analyste de texte -> assemblage
```

| Étape | Nature | Fichiers |
|---|---|---|
| Collecteur | code | `src/agents/collecteur.py` |
| Parseur | pdfplumber, code | `src/banque/extracteur.py`, `src/btp/extracteur.py`, `src/btp/dataset.py` |
| Contrôleur de cohérence | **code déterministe** | `src/banque/coherence.py`, `src/btp/coherence.py` |
| Ratios | **code déterministe** | `src/banque/ratios.py`, `src/btp/ratios.py`, `tableau_ratios.py` |
| Analyste de texte | agent LLM et RAG (Chroma) | `src/agents/analyste.py`, `index.py`, `verificateur_texte.py` |
| Rédacteur | agent LLM | `src/agents/redacteur.py` |
| Vérificateur | code | `src/agents/verificateur.py` |
| Note finale | code | `src/agents/note.py` |
| Graphe LangGraph | orchestration | `src/graph.py` |
| Profils par secteur | configuration | `src/secteurs.py` |

Deux types de données, deux outils : les **chiffres** vont dans un dataset structuré (requêtes
exactes, jamais de RAG) ; le **texte** (risques, rapport de gestion) passe par le RAG, filtré
par société et exercice.

## Structure du dépôt

```
app/             interface Streamlit (main.py), thème, fiche société, graphiques, export PDF
src/             pipeline : agents, extraction banque et BTP, graphe, schéma commun
tests/           pytest
data/raw/        rapports PDF (téléchargés, non versionnés)
data/processed/  datasets (banque.csv, btp.csv), ratios, notes générées, caches (non versionnés)
docs/            plan du rapport et de la présentation, guide des captures
notebooks/       test de faisabilité de l'extraction PDF
```

## Règles du projet

1. Le LLM ne produit jamais un chiffre.
2. Chaque chiffre a une source (`document_source` et `page`).
3. L'unité est toujours stockée ; comptes consolidés uniquement.
4. Le schéma de données (`src/schemas.py`) ne change qu'avec validation de l'équipe.
5. Documents publics uniquement.
6. Toute note finit par : « Analyse informative, pas un conseil en investissement. »
7. Une extraction qui échoue après 3 essais alerte l'humain au lieu de deviner.

## Limites connues

- Analyse de risques BTP faible pour la liquidité et le marché (texte comptable générique).
- Pas de LLM vision en secours pour les pages illisibles.
- 6 sociétés et 2 exercices ; comptes consolidés uniquement.
- La vérification contrôle les chiffres et leur attribution, pas la justesse des phrases
  qualitatives.
- Les comptes proforma de Ciments du Maroc (2025) ne sont pas utilisés : ce sont les comptes
  publiés.

## Travailler en équipe

- `main` est stable ; **aucun commit direct dessus**. Une branche par fonctionnalité, une pull
  request, fusion en « Squash and merge ».
- Avant de modifier un fichier commun (schéma, graphe, interface), faites `git fetch` et
  comparez avec `main`.
- Ne commitez jamais `.env`, `CLAUDE.md`, les PDF ni les caches.
- Une analyse sur quelques sociétés seulement réécrit `data/processed/*.csv` avec ces sociétés :
  ne commitez pas ces fichiers modifiés (`git restore data/processed`).

## Rapport et présentation

Livrables à rendre le **12 décembre 2026**. Tout ce qu'il faut pour les préparer est dans `docs/` :

| Document | Contenu |
|---|---|
| [docs/structure_rapport.md](docs/structure_rapport.md) | Plan du rapport : 11 chapitres, annexes, sources dans le dépôt, éléments à compléter, répartition et échéancier |
| [docs/structure_ppt.md](docs/structure_ppt.md) | Plan de la présentation : 15 diapositives, scénario de démonstration, questions probables du jury, répartition de l'oral |
| [docs/guide_captures.md](docs/guide_captures.md) | Liste des 14 captures d'écran et des 3 schémas, réglages communs, chiffres à relever avec la commande pour chacun |

Règles d'écriture : ne citer que des chiffres relevés dans le dépôt (tests, datasets, notes
générées), écrire « non mesuré » pour le reste, et ne jamais annoncer de taux de précision de
l'extraction (il n'a pas été mesuré). Les cases `[à compléter]` des plans sont à remplir par le
binôme.

Avant de faire les captures et la démonstration : lancer une fois chaque analyse montrée (pour
remplir les caches), fermer Docker et les applications lourdes, et n'avoir qu'un seul
`streamlit run`.
