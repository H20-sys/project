# Équipe, rôles et branches de travail

Le cahier des charges prévoit 4 personnes sur 8 semaines. L'équipe compte **5 membres** et livre le
**28 décembre 2026** : le rôle « interface et déploiement » est séparé en deux (D et E).

> À compléter par l'équipe : noms et identifiants GitHub.

| Membre | Nom | GitHub | Rôle | Binôme (relecture) |
|---|---|---|---|---|
| A | _à compléter_ | `@...` | Data scientist et NLP, rédacteur en chef du rapport | B |
| B | _à compléter_ | `@...` | Ingénieur MLOps et chef de projet | A |
| C | _à compléter_ | `@...` | Développeur backend et sécurité | E |
| D | _à compléter_ | `@...` | Développeur interface (Streamlit) | C |
| E | _à compléter_ | `@...` | DevOps et qualité (Docker, Nginx, tests d'intégration et de charge) | D |

Le binôme relit les pull requests et remplace le membre absent.

## Branches par membre et par tâche

Chaque tâche a sa branche, partie de `develop`. Les 25 branches existent dans le dépôt ; le travail
initial y est déjà fusionné dans `develop`, et chaque membre continue sur ses branches (vraies données,
corrections, rapport).

### A — Données et modèle

| Branche | Tâche | Fichiers principaux |
|---|---|---|
| `feature/a-data-ingestion` | Acquisition des données, schéma, regroupement des classes | `src/download.py`, `src/ingest.py`, `src/schema.py`, `src/labels.py` |
| `feature/a-eda-preprocessing` | Analyse exploratoire, nettoyage, découpage 70/15/15 | `src/eda.py`, `src/cleaning.py`, `src/split.py` |
| `feature/a-model-training` | TF-IDF + régression logistique / LinearSVC, validation croisée, expériences | `src/features.py`, `src/train.py`, `src/experiments.py` |
| `feature/a-model-evaluation` | Évaluation, analyse des erreurs, porte de qualité, fiche modèle | `src/evaluate.py`, `src/quality.py`, `data/reference/golden_cases.csv` |
| `test/a-data-model` | Tests de données (pandera) et de modèle (50 cas de référence) | `tests/unit/`, `tests/model/` |

### B — MLOps et gestion de projet

| Branche | Tâche | Fichiers principaux |
|---|---|---|
| `feature/b-dvc-pipeline` | Pipeline DVC en 5 étapes, remote partagé | `dvc.yaml`, `params.yaml`, `src/pipeline.py` |
| `feature/b-mlflow-tracking` | Suivi MLflow : runs liés au commit et aux données | `src/tracking.py` |
| `feature/b-model-registry` | Registre : alias `champion` / `challenger`, promotion, retour arrière | `src/registry.py` |
| `feature/b-ci-pipeline` | GitHub Actions : lint, tests, scans, images, intégration | `.github/workflows/complaints-ml-*.yml` (racine) |
| `docs/b-mlops` | Documentation MLOps, décision sur les données, organisation GitHub | `docs/mlops.md`, `docs/adr/`, `scripts/github_setup.py` |

### C — Backend et sécurité

| Branche | Tâche | Fichiers principaux |
|---|---|---|
| `feature/c-api-contract` | Contrat OpenAPI v0 avec modèle factice | `api/schemas.py`, `api/dummy_model.py`, `docs/openapi.json` |
| `feature/c-fastapi` | Application FastAPI : routes, erreurs normalisées, journaux JSON, guide de l'API | `api/main.py`, `api/errors.py`, `api/middleware.py`, `docs/api.md` |
| `feature/c-jwt-security` | JWT 30 min, argon2, rôles, limitation de débit | `api/security.py`, `api/ratelimit.py` |
| `feature/c-model-serving` | Chargement du champion MLflow, rechargement à chaud | `api/model_service.py` |
| `test/c-api-security` | Tests 200 / 401 / 403 / 413 / 422 / 429, contrat, CORS | `tests/api/`, `docs/securite.md` |

### D — Interface

| Branche | Tâche | Fichiers principaux |
|---|---|---|
| `feature/d-streamlit` | Client de l'API et messages d'erreur en français | `ui/api_client.py` |
| `feature/d-login` | Application : connexion, navigation, déconnexion | `ui/app.py` |
| `feature/d-prediction` | Classification unitaire, probabilités, correction ; guide utilisateur | `docs/guide-utilisateur.md` |
| `feature/d-csv-import-export` | Import CSV, classification par lots, export | `ui/batch.py` |
| `test/d-interface` | Tests Streamlit AppTest, grille de recette | `tests/ui/`, `docs/recette.md` |

### E — DevOps et qualité

| Branche | Tâche | Fichiers principaux |
|---|---|---|
| `feature/e-dockerfiles` | Dockerfiles multi-étapes non root (api, ui, train, mlflow) | `docker/*.Dockerfile` |
| `feature/e-docker-compose` | Compose de développement et de production | `docker-compose.yml`, `docker-compose.prod.yml` |
| `feature/e-nginx-https` | Reverse proxy Nginx, HTTPS | `docker/nginx/nginx.conf`, `scripts/generate_cert.sh` |
| `test/e-integration-load` | Smoke test, tests d'intégration, Locust | `scripts/smoke_test.sh`, `tests/integration/`, `tests/load/` |
| `docs/e-deployment` | Procédure de déploiement, sauvegarde, restauration | `docs/deploiement.md`, `scripts/backup.sh` |

## Responsabilités (R : responsable, C : contribue)

| Livrable | A | B | C | D | E |
|---|---|---|---|---|---|
| Données, modèles, évaluation | R | C | | | |
| Pipeline DVC et MLflow | C | R | | | |
| CI GitHub Actions | | R | C | | C |
| API et documentation OpenAPI | | C | R | C | |
| Sécurité | | C | R | | C |
| Interface Streamlit | | | C | R | |
| Docker Compose et déploiement | | C | C | | R |
| Tests de données et de modèle | R | C | | | |
| Tests d'API et de sécurité | | | R | | C |
| Tests d'interface et recette | | | | R | C |
| Tests d'intégration et de charge | C | C | C | C | R |
| Rapport | R | C | C | C | C |
