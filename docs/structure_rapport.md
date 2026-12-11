# Structure du rapport

Sujet n°36 : note comparative de sociétés cotées à la Bourse de Casablanca, produite par un
système d'agents à partir de rapports financiers publics. À rendre le 12 décembre 2026.

**Longueur visée :** 20 à 25 pages hors annexes. Style sobre, noir sur blanc, schémas simples.
**Règle d'écriture :** chaque chiffre cité dans le rapport vient du dépôt (dataset, tests,
notes générées). Ne rien inventer ; ce qui n'est pas mesuré est écrit « non mesuré ».

Les cases `[à compléter]` sont des éléments que seul le binôme peut fournir.

---

## Page de garde et résumé (1 page)

- Titre, sujet n°36, noms, encadrant, master IA (FSBM), date.
- Résumé de 10 lignes : problème, approche (le LLM ne produit aucun chiffre), résultat
  (6 sociétés, 2 secteurs, note vérifiée et sourcée), limites.
- Mots-clés : agents LLM, RAG, extraction de PDF, vérification, bourse de Casablanca.

## 1. Introduction (1,5 page)

- **Contexte :** les rapports financiers sont publics mais longs (200 à 300 pages) et
  difficiles à comparer.
- **Problème :** comment produire une note comparative fiable, alors qu'un LLM peut inventer
  des chiffres ?
- **Objectif :** une note avec chiffres vérifiables et citations (document et page).
- **Périmètre :** 3 banques (BCP, CDM, CIH Bank) et 3 sociétés de matériaux et de construction
  (Ciments du Maroc, LafargeHolcim Maroc, TGCC), exercices 2024 et 2025, comptes consolidés.
  Pas de promotion immobilière.
- **Plan du rapport.**

## 2. Cadrage et choix techniques (1,5 page)

- Agents LLM et orchestration (LangGraph), RAG pour le texte, extraction de tableaux PDF.
- Pourquoi deux outils : chiffres en dataset structuré (jamais de RAG), texte en RAG.
- Tableau des choix : pdfplumber, Pydantic, LangGraph, Gemini, Chroma avec
  multilingual-e5-small, Streamlit, reportlab. Une ligne de justification chacun.
- Pas de revue de littérature longue : 3 ou 4 références suffisent `[à compléter]`.

## 3. Données et sources (2 pages)

- **Corpus :** 12 rapports financiers annuels publiés sur le site de l'AMMC, 2 par société.
  Tableau : société, secteur, rapport, nombre de pages, lien AMMC.
  Source : `data/sources_banque.md`, `data/sources_btp.md`.
- **Schéma commun d'une ligne** (société, secteur, exercice, état, poste, valeur, unité,
  document, page). Source : `src/schemas.py`.
- **Règles de données :** unité toujours stockée, comptes consolidés uniquement, une source par
  chiffre.
- **Conventions propres à chaque secteur** (tableau) :
  - banque : PNB, coût du risque, créances et dépôts clientèle ;
  - BTP : résultat net et capitaux propres de l'ensemble consolidé, EBITDA publié sinon calculé
    (résultat d'exploitation courant plus dotations), dettes financières avec découverts,
    trésorerie hors titres de placement. Source : `src/btp/dataset.py`, `src/secteurs.py`.
- Taille du dataset final : banque `[à compléter]` lignes, BTP 156 lignes
  (`data/processed/`).

## 4. Architecture du système (2,5 pages)

- **Schéma du pipeline** (à dessiner) :
  collecteur → parseur → indexeur → chargement → contrôleur → rédacteur → vérificateur →
  analyste de texte → assemblage, avec les boucles de reprise (3 essais) et l'alerte à
  l'humain. Source : `src/graph.py`.
- **Tableau « code ou LLM »** pour chaque étape (voir CLAUDE.md) : le code fait les chiffres,
  les contrôles et les vérifications ; le LLM lit du texte et rédige.
- **Les 7 règles non négociables** et comment chacune est appliquée.
- **Abstraction par secteur** : un profil par secteur, comparaison toujours au sein d'un
  secteur. Source : `src/secteurs.py`.
- **Cache et reproductibilité** : PDF traités une fois, réponses du LLM mises en cache.

## 5. Extraction et contrôle de cohérence (3 pages)

- **Extraction :** pdfplumber, lecture ligne par ligne, dédoublonnage des caractères, pages
  paysage, table de correspondance libellé vers poste. Sources : `src/banque/extracteur.py`,
  `src/btp/extracteur.py`.
- **Pièges rencontrés** (une phrase et un exemple chacun) : colonnes décalées, nombres avec
  espaces, parenthèses négatives, texte caché dans une page (Cimar p.61), comptes proforma,
  unités.
- **Règles de cohérence** (tableau : règle, exemple, résultat) : actif égal au passif, somme des
  postes, N-1 d'un rapport égal au N du rapport précédent (0 écart relevé sur le BTP).
  Sources : `src/banque/coherence.py`, `src/btp/coherence.py`.
- **Qualité de l'extraction :** elle est contrôlée par les règles de cohérence ci-dessus (écarts
  signalés, rapports recoupés entre eux), pas par un taux de précision. **Ne pas annoncer un
  taux de précision : il n'a pas été mesuré.**

## 6. Ratios (2 pages)

- **Tableau des ratios** : nom, formule, secteur, interprétation neutre.
  - banque : croissance du PNB, crédits sur dépôts, coût du risque sur créances, ROE, ROA ;
  - BTP : croissance du chiffre d'affaires, marge d'EBITDA, marge nette, ROE, gearing, BFR en
    jours de chiffre d'affaires.
- **Principe :** fonctions pures testées sur des valeurs calculables à la main.
- **Convention :** les chiffres d'un ratio de l'exercice N viennent du rapport N.
- **Précautions de lecture** propres aux secteurs (TGCC est un constructeur, Cimar publie des
  comptes proforma). Source : `src/secteurs.py`.
- Un exemple détaillé, de la page du rapport au ratio affiché `[capture]`.

## 7. Les agents LLM (3 pages)

- **Rédacteur :** il reçoit des balises (par exemple `{roe_cih_2025}`), jamais de chiffres à
  écrire ; consignes, classements et évolutions calculés par le code.
- **Vérificateur :** règles en code (balise inconnue, chiffre hors balise, société non nommée,
  formulation de conseil, comparaison interdite en mode « une société »). Boucle de 3 essais.
- **Analyste de texte (RAG) :** indexation par société et exercice, recherche sémantique
  filtrée, comparaison de passages entre 2024 et 2025, vérification que chaque citation existe
  dans le rapport. Cinq thèmes : crédit, liquidité, marché, opérationnel, climat.
- **Gestion des pannes :** alerte plutôt qu'invention, note partielle explicite.
- **Exemple de rejet puis correction** par le vérificateur `[capture d'un cas réel]`.

## 8. Interface et export (2 pages)

- **Trois modes d'analyse :** plusieurs sociétés avec évolution, plusieurs sociétés sur
  l'exercice 2025 seul, une société entre ses deux exercices.
- **Écrans :** menu, suivi du traitement en direct, résultats (vue d'ensemble, fiches, note,
  graphiques, preuves) `[captures]`.
- **Traçabilité visible :** chaque chiffre renvoie à sa page, avec lien vers le rapport sur
  l'AMMC, et le chiffre est entouré sur la page.
- **Export PDF** sobre, noir sur blanc, avec sommaire, graphiques et références.

## 9. Évaluation et résultats (3 pages)

- **Tests automatiques :** 192 tests (extraction, cohérence, ratios, agents, graphe, interface).
- **Notes produites :** extraits de la note banque 2025 et de la note BTP 2025
  (`data/processed/note_banque_2025.md`, `note_btp_2025.md`).
- **Qualité de l'extraction :** contrôles de cohérence, voir section 5.
- **Comportement du vérificateur :** nombre de rejets et de corrections sur des exécutions
  réelles `[à relever dans les journaux]`.
- **Coût et durée :** durée d'une analyse, nombre d'appels au LLM `[à mesurer]`.
- **Démonstration :** scénario de la vidéo (voir le plan du PPT).

## 10. Limites et perspectives (1,5 page)

Limites à écrire franchement :
- analyse de risques BTP faible pour la liquidité et le marché (texte comptable générique) ;
- pas de LLM vision en secours pour les pages illisibles ;
- 6 sociétés, 2 exercices, comptes consolidés uniquement ;
- dépendance au quota de l'API du LLM ;
- la vérification porte sur les chiffres et leur attribution, pas sur la justesse des phrases
  qualitatives.

Perspectives : plus de sociétés et d'exercices, vision en secours, validation humaine d'une
valeur, scénarios de sensibilité calculés. **Pas de prévision de cours ni de conseil** : le
projet n'a pas de données de cours, et sa règle est « analyse informative, pas un conseil en
investissement ».

## 11. Conclusion (0,5 page)

- Ce qui a été construit, ce qui est démontré, ce qui reste.

## Annexes

- A. Dictionnaire des postes et table de correspondance des libellés.
- B. Liste des règles de cohérence et des règles du vérificateur.
- C. Une note complète générée.
- D. Répartition du travail : banque et parties communes (agents, graphe, interface, PDF) ;
  BTP (extraction initiale) `[à compléter par le binôme]`.
- E. Références et liens des rapports AMMC.

---

## Qui fait quoi (proposition)

| Section | Rédaction | Éléments fournis par |
|---|---|---|
| 1, 2, 10, 11 | Abdo | Ali relit |
| 3, 5 (partie BTP), 6 (BTP) | Abdo | dépôt (`src/btp`, `data/`) |
| 4, 7, 8 | Ali | schémas et captures de l'interface |
| 5 (partie banque), 6 (banque) | Ali | dépôt (`src/banque`) |
| 9 | à deux | mesures du dépôt |

## Échéancier

- **11 décembre, avant la soirée :** premier jet complet de toutes les sections.
- **11 décembre, soirée :** relecture croisée, captures finales, vérification des chiffres cités.
- **12 décembre :** remise.
