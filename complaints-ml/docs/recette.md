# Grille de recette

Le projet est accepté lorsque tous les critères du cahier des charges (§ 14) sont vérifiés, **avec une
preuve** jointe au rapport (capture, rapport de CI ou de test). L'équipe coche au fil des revues de jalon.

- **Version recettée** : `complaints-ml-v1.0.0`, commit `________`
- **Date** : ____ / 12 / 2026
- **Testeur extérieur** (interface et déploiement) : ______________________

## Critères d'acceptation

| # | Domaine | Critère | Comment le vérifier | Preuve | OK |
|---|---|---|---|---|---|
| 1 | Modèle | F1 macro au-dessus du seuil fixé au jalon J2 (0,75 ; cible 0,82) sur le jeu de test ; modèle sous l'alias `champion` | `dvc metrics show` ; `python -m src.registry status` | `reports/metrics.json`, capture du registre MLflow | ☐ |
| 2 | API | Toutes les routes répondent conformément à `openapi.json` ; Swagger UI accessible | `pytest tests/api/test_openapi_contract.py` ; ouvrir `/api/docs` | Rapport de CI, capture Swagger | ☐ |
| 3 | Sécurité | Sans jeton : 401 ; rôle insuffisant : 403 ; au-delà de 60 requêtes/min : 429 | `pytest tests/api/test_auth_security.py` ; `scripts/smoke_test.sh` | Rapport de CI, sortie du smoke test | ☐ |
| 4 | Interface | Un testeur extérieur réussit : connexion, classification, import CSV, export | Parcours ci-dessous | Grille signée, captures | ☐ |
| 5 | DVC | `dvc repro` sur une machine vierge redonne les métriques à ± 0,01 | Clone neuf, `dvc pull`, `dvc repro --force`, `dvc metrics diff` | Sortie de `dvc metrics diff` | ☐ |
| 6 | MLflow | Au moins 10 runs comparables, modèle versionné, retour arrière d'alias démontré | Interface MLflow ; `python -m src.registry rollback` puis `status` | Capture de la comparaison des runs, sortie de `rollback` | ☐ |
| 7 | Docker | `docker compose up` démarre toute la stack, healthchecks verts | `docker compose -f docker-compose.prod.yml up -d --wait` puis `ps` | Capture de `docker compose ps` | ☐ |
| 8 | CI | Pipeline vert sur la branche principale : lint, tests, build, scans | Onglet Actions de GitHub | Capture du pipeline sur `main` | ☐ |
| 9 | Tests | Couverture ≥ 80 % ; test de charge avec p95 < 300 ms et 0 erreur 5xx | `pytest --cov` ; workflow « Test de charge » (Locust) | Rapport de couverture, rapport Locust HTML | ☐ |
| 10 | Déploiement | Une personne extérieure déploie en 30 minutes ou moins avec la seule procédure ; retour arrière en moins de 10 minutes | Chronométrer [deploiement.md](deploiement.md) sur une machine neuve | Fiche ci-dessous, chronométrée | ☐ |
| 11 | Rapport | 30 à 40 pages, tous les chapitres, résultats chiffrés reproductibles | Relecture croisée | PDF | ☐ |
| 12 | Soutenance | Démonstration en direct et vidéo de secours prêtes | Répétition à J5 − 1 | Vidéo | ☐ |

## Parcours de l'interface (critère 4)

À dérouler par une personne qui n'a pas développé l'interface, sans aide, avec le
[guide utilisateur](guide-utilisateur.md).

| Étape | Action | Résultat attendu | OK | Remarque |
|---|---|---|---|---|
| 1 | Ouvrir l'application | Écran de connexion | ☐ | |
| 2 | Se connecter avec un mauvais mot de passe | Message d'erreur clair, pas de plantage | ☐ | |
| 3 | Se connecter avec le compte `agent` | Page « Classer une réclamation » | ☐ | |
| 4 | Classer un texte de moins de 10 caractères | Message « entre 10 et 5 000 caractères » | ☐ | |
| 5 | Classer : *I was charged twice on my credit card and the bank refuses to refund me.* | Classe « Carte de crédit ou prépayée », confiance et 3 classes affichées | ☐ | |
| 6 | Signaler une mauvaise classe | Message de confirmation | ☐ | |
| 7 | Page « Import CSV » : déposer `data/reference/golden_cases.csv`, colonne `text` | Aperçu du fichier, choix de la colonne | ☐ | |
| 8 | Classer le fichier | Barre de progression, tableau avec `classe`, `classe_fr`, `confiance`, graphique | ☐ | |
| 9 | Exporter en CSV | Fichier `reclamations_classees.csv` téléchargé et lisible dans un tableur | ☐ | |
| 10 | Page « Modèle » | Version, date d'entraînement, F1 macro, classes | ☐ | |
| 11 | Se déconnecter | Retour à l'écran de connexion | ☐ | |
| 12 | Se connecter avec le compte `admin` | Même parcours possible | ☐ | |

## Déploiement par une personne extérieure (critère 10)

| Mesure | Valeur |
|---|---|
| Machine (système, processeurs, mémoire) | |
| Heure de début (étape 1) | |
| Heure de fin (smoke test vert, étape 9) | |
| **Durée du déploiement** (objectif ≤ 30 min, hors téléchargement des données et entraînement) | |
| Durée du retour arrière du modèle (objectif < 10 min) | |
| Points de la procédure peu clairs (à corriger dans `deploiement.md`) | |

## Signatures

| Rôle | Nom | Date | Signature |
|---|---|---|---|
| Testeur extérieur | | | |
| Chef de projet (B) | | | |
| Responsable interface (D) | | | |
| Responsable déploiement (E) | | | |
