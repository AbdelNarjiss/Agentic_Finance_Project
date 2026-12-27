# Structure de la présentation (PPT)

**Durée :** 30 minutes par groupe : 20 minutes de présentation (démonstration comprise), puis
10 minutes de discussion avec l'encadrant.
**Style :** sobre, noir sur blanc, un message par diapositive, peu de texte, beaucoup de
schémas et de captures. Une seule couleur d'accent maximum.

---

## Minutage (20 minutes)

| Diapositives | Contenu | Durée |
|---|---|---|
| 1 à 4 | Titre, problème, idée, périmètre | 3 min 30 |
| 5 | Architecture | 2 min |
| 6 et 7 | Extraction et ratios | 2 min 30 |
| 8 | Rédacteur et vérificateur | 2 min |
| 9 | Analyse de texte (RAG) | 1 min 30 |
| 10 | Démonstration | 5 min |
| 11 à 15 | Modes, résultats, limites, perspectives, conclusion | 3 min 30 |
| **Total** | | **20 min** |

---

## Diapositives

### 1. Titre
Titre : « Analyse et synthèse comparative de rapports financiers ». Sujet n°36, noms (Ali Ouarrirh, Abdelkarim Narjiss), master IA (FSBM), date. Une phrase : « Une note comparative de sociétés
cotées, où chaque chiffre est vérifiable. »

### 2. Le problème
- Rapports financiers publics de 80 à 225 pages, difficiles à comparer.
- Un LLM seul peut inventer des chiffres.
- **Question :** comment obtenir une note fiable ?
*Visuel : deux colonnes « rapport brut » et « note attendue ».*

### 3. Notre idée en une phrase
**Le LLM ne produit jamais un chiffre.** Le code extrait, contrôle et calcule ; le LLM lit du
texte et rédige ; un vérificateur contrôle la note.
*Visuel : trois blocs « code », « LLM », « vérificateur ».*

### 4. Périmètre
3 banques (BCP, CDM, CIH Bank), 3 sociétés de matériaux et de construction (Ciments du Maroc,
LafargeHolcim Maroc, TGCC), exercices 2024 et 2025, comptes consolidés.
*Visuel : tableau des 6 sociétés et 12 rapports.*

### 5. Architecture
Schéma du pipeline : collecteur, parseur, contrôleur, ratios, analyste de texte, rédacteur,
vérificateur, note et PDF, avec les boucles de reprise et l'alerte à l'humain.
*Visuel : le schéma de `src/graph.py`, redessiné proprement.*

### 6. Des chiffres extraits, pas devinés
- Extraction ligne par ligne avec pdfplumber ; table de correspondance des libellés.
- Pièges : colonnes décalées, nombres avec espaces, parenthèses négatives, texte caché.
- Contrôles comptables : actif égal au passif, N-1 recoupé entre rapports.
*Visuel : une page de rapport avec le chiffre extrait entouré.*

### 7. Des ratios calculés par du code
- 5 ratios banque, 6 ratios BTP, fonctions pures testées.
- Chaque ratio garde ses sources (document et page).
*Visuel : tableau des ratios avec formule.*

### 8. Rédacteur et vérificateur
- Le rédacteur écrit des balises (`{roe_cih_2025}`), jamais un chiffre.
- Le vérificateur rejette : chiffre hors balise, société non nommée, conseil d'investissement.
- Jusqu'à 3 essais, puis alerte.
*Visuel : un brouillon rejeté, l'erreur renvoyée, puis le brouillon corrigé.*

### 9. Analyse de texte (RAG)
Comparaison du discours sur les risques entre 2024 et 2025, avec citation vérifiée dans le
rapport. Cinq thèmes : crédit, liquidité, marché, opérationnel, climat.
*Visuel : deux extraits côte à côte, 2024 et 2025.*

### 10. Démonstration (vidéo ou en direct)
Voir le scénario ci-dessous.

### 11. Trois modes d'analyse
Plusieurs sociétés avec évolution, plusieurs sociétés sur 2025 seul, une société entre ses
deux exercices. Fiche société en une page.
*Visuel : captures des trois modes.*

### 12. Résultats et fiabilité
- 197 tests automatiques.
- 0 écart de cohérence sur le dataset BTP (156 lignes), N-1 recoupé entre rapports.
- Contrôles comptables bloquants : pas de note si le dataset a un écart.
  **N'afficher que des chiffres réellement mesurés ; ne pas parler de taux de précision.**
*Visuel : trois chiffres en grand.*

### 13. Limites assumées
- Analyse de risques BTP faible pour la liquidité et le marché.
- Pas de LLM vision en secours.
- 6 sociétés, 2 exercices, dépendance au quota de l'API.
- La vérification porte sur les chiffres, pas sur la justesse des phrases qualitatives.

### 14. Perspectives
Plus de sociétés et d'exercices, vision en secours, validation humaine, scénarios de
sensibilité. Pas de prévision de cours ni de conseil : « analyse informative, pas un conseil en
investissement ».

### 15. Conclusion et questions
Une phrase de synthèse, puis « Merci, questions ».

---

## Scénario de démonstration (5 minutes)

À préparer et **pré-lancer la veille** pour que les réponses du LLM soient en cache et que la
démo ne dépende pas du quota.

1. Menu : choisir « Banques », « plusieurs sociétés avec évolution », lancer l'analyse.
2. Suivi du traitement : étapes qui passent au vert, valeurs sourcées.
3. Vue d'ensemble : classement par ratio.
4. Note : lire une phrase, cliquer sur une citation, voir la page du rapport avec le chiffre
   entouré.
5. Fiche société : chiffres clés, variations, points de vigilance.
6. Changer de mode : une société entre ses deux exercices (CIH Bank).
7. Télécharger le PDF et l'ouvrir.

**Plan B si l'API tombe :** vidéo enregistrée, ou notes déjà générées dans `data/processed/`.

## Questions probables du jury (préparer les réponses)

- Comment êtes-vous sûrs que le LLM n'invente pas un chiffre ? (balises, vérificateur, tests)
- Comment contrôlez-vous l'extraction ? (règles de cohérence, N-1 recoupé entre rapports, alerte
  à l'humain ; pas de taux de précision mesuré, le dire franchement)
- Que se passe-t-il si une page est illisible ? (alerte à l'humain, pas de valeur devinée)
- Pourquoi comparer par secteur ? (ratios non comparables entre banques et industrie)
- Pourquoi pas de prévision de cours ? (pas de données de cours, règle « pas de conseil »)
- Que feriez-vous avec plus de temps ? (voir perspectives)

## Répartition de l'oral (proposition)

| Diapositives | Qui | Durée |
|---|---|---|
| 1 à 4 | Abdo | 3 min 30 |
| 5 | Ali | 2 min |
| 6 et 7 | Abdo | 2 min 30 |
| 8 et 9 | Ali | 3 min 30 |
| 10 (démonstration) | Ali | 5 min |
| 11 à 15 | Abdo | 3 min 30 |

Total : Abdo 9 min 30, Ali 10 min 30.

## Échéancier

- **26 décembre :** diapositives complètes, images et captures intégrées.
- **27 décembre, avant 18:00 :** répétition chronométrée (20 minutes), vérification des chiffres
  affichés, analyses de la démonstration pré-lancées.
- **27 décembre, 23:00 :** dépôt (dernier délai ; viser 21:00 pour garder une marge).
