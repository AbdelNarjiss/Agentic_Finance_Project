# Guide des captures d'écran pour le rapport et la présentation

Objectif : produire toutes les images du rapport et de la présentation avec les mêmes réglages,
pour qu'elles soient cohérentes. Les images vont dans `docs/captures/` (à créer).

## Réglages communs

- Navigateur en **plein écran, fenêtre de 1280 × 800 environ**, zoom à 100 %.
- Un seul `streamlit run app/main.py` ouvert (sinon risque de mémoire insuffisante).
- Lancer d'abord **chaque analyse une fois** pour remplir les caches ; refaire ensuite la
  capture quand tout s'affiche vite.
- Format PNG, nom `NN_sujet.png` (par exemple `03_vue_ensemble_banque.png`).
- Ne pas afficher la clé Gemini, le fichier `.env` ni les chemins personnels.

## Liste des captures

| N° | Nom du fichier | Quoi capturer | Comment l'obtenir | Où l'utiliser |
|---|---|---|---|---|
| 01 | `01_menu.png` | Écran de départ | Lancer l'application | Rapport §8, PPT 11 |
| 02 | `02_traitement.png` | Suivi du traitement, étapes en cours et validées | Cliquer sur « Lancer l'analyse » et capturer pendant l'exécution (vider les caches pour que ça dure) | Rapport §8, PPT 5 |
| 03 | `03_vue_ensemble_banque.png` | Vue d'ensemble, banques | Banques, trois sociétés, « Vue d'ensemble » | Rapport §8, PPT 11 |
| 04 | `04_vue_ensemble_btp.png` | Vue d'ensemble, BTP | Matériaux et construction, trois sociétés | Rapport §8 |
| 05 | `05_note.png` | Note : tableau et commentaire cité | Menu « Note comparative » | Rapport §7 et §9, PPT 8 |
| 06 | `06_risques.png` | Section « Évolution du discours sur les risques » | Note, faire défiler | Rapport §7, PPT 9 |
| 07 | `07_preuve.png` | Page du rapport avec le chiffre entouré | « Preuves », choisir un ratio, activer « Voir la page » | Rapport §6 et §8, PPT 6 |
| 08 | `08_fiche.png` | Fiche d'une société | Menu « Fiches » | Rapport §8, PPT 11 |
| 09 | `09_graphiques.png` | Graphiques par ratio | Menu « Graphiques » | Rapport §8 |
| 10 | `10_mode_une_societe.png` | Analyse d'une société entre 2024 et 2025 | Type d'analyse « Une société », CIH Bank | Rapport §8, PPT 11 |
| 11 | `11_mode_2025_seul.png` | Mode 2025 uniquement | Type d'analyse « sur 2025 uniquement » | Rapport §8 |
| 12 | `12_pdf_page_titre.png` | Page de titre du PDF exporté | « Télécharger le rapport PDF » puis ouvrir | Rapport §8 |
| 13 | `13_pdf_tableau_graphiques.png` | Tableau de synthèse et graphiques du PDF | Même PDF, page 3 ou 4 | Rapport §8 |
| 14 | `14_alerte.png` | Une alerte affichée (exemple de non-invention) | Cas réel d'alerte, par exemple analyse de risques indisponible | Rapport §7 et §10 |

## Schémas à dessiner (pas des captures)

- **Pipeline** (rapport §4, PPT 5) : collecteur, parseur, contrôleur, ratios, analyste,
  rédacteur, vérificateur, note, avec les boucles de reprise. Partir du schéma du README.
- **Code ou LLM** (PPT 3) : trois blocs « code », « LLM », « vérificateur ».
- **Rejet puis correction du vérificateur** (rapport §7, PPT 8) : brouillon rejeté, erreur
  renvoyée, brouillon corrigé. Pour un cas réel, relancer une analyse avec le cache vidé et
  relever un rejet dans la sortie de `python -m src.graph`.

## Chiffres à relever pour le rapport (avec la commande)

| Chiffre | Commande ou fichier |
|---|---|
| Nombre de tests | `python -m pytest -q` |
| Lignes du dataset banque | `(Get-Content data/processed/banque.csv).Count - 1` |
| Lignes du dataset BTP | `(Get-Content data/processed/btp.csv).Count - 1` |
| Nombre de ratios calculés | `ratios_banque.csv`, `ratios_btp.csv` |
| Durée d'une analyse | chronométrer une analyse complète avec le cache vidé |
| Nombre d'essais du rédacteur | affiché en fin de `python -m src.graph` |

Ne citer dans le rapport que des chiffres relevés avec ces commandes.
