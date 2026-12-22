# 4. Architecture technique

## 4.1 Vue d'ensemble

Le système sépare strictement **l'entraînement**, qui produit et publie des modèles, du **service**, qui
ne fait que prédire. Le registre MLflow est le seul point de contact entre les deux : l'API charge la version
portant l'alias `champion`.

```mermaid
flowchart TB
    subgraph Entrainement [Entraînement : job ponctuel]
      DVC[(Remote DVC<br/>données)] --> P[Pipeline DVC<br/>ingest, clean, split, train, evaluate]
      P --> Q{Porte de qualité}
    end
    subgraph Service [Service : stack Docker Compose]
      N[Nginx<br/>TLS, en-têtes] --> UI[Streamlit]
      N -->|/api| API[FastAPI]
      UI -->|JWT| API
      MLF[MLflow<br/>suivi et registre] --> PG[(PostgreSQL)]
      MLF --> ART[(Artefacts<br/>modèles)]
    end
    P -->|runs, versions| MLF
    Q -->|alias champion| MLF
    API -->|charge le champion| MLF
    Agent((Agent)) -->|HTTPS| N
```

## 4.2 Composants

| Composant | Technologie | Rôle | Image |
|---|---|---|---|
| Reverse proxy | Nginx 1.29 (non privilégié) | Seul point d'entrée : HTTPS, redirection HTTP, en-têtes de sécurité, routage `/` et `/api/` | `nginxinc/nginx-unprivileged:1.29-alpine` |
| Interface | Streamlit 1.68 | Connexion, classification unitaire et par fichier, page modèle | `docker/ui.Dockerfile` |
| API | FastAPI 0.168, Uvicorn | Authentification, autorisation, validation, prédiction, journaux | `docker/api.Dockerfile` |
| Suivi et registre | MLflow 3.19 | Runs, métriques, artefacts, versions et alias des modèles | `docker/mlflow.Dockerfile` |
| Base | PostgreSQL 16 | Métadonnées MLflow | `postgres:16.11-alpine` |
| Entraînement | scikit-learn 1.9, DVC 3.67 | Pipeline reproductible, lancé à la demande (profil `train`) | `docker/train.Dockerfile` |

## 4.3 Choix structurants

**Le modèle embarque son prétraitement.** Le nettoyage du texte est une étape du pipeline scikit-learn
(`TfidfVectorizer(preprocessor=clean_text)`). L'API ne réimplémente rien : impossible d'avoir un
prétraitement différent entre l'entraînement et la production (*training-serving skew*).

**Le service ne s'entraîne jamais.** L'API charge un modèle déjà évalué et promu. Un changement de modèle
passe par le registre (promotion ou retour arrière) puis `POST /v1/admin/reload`, sans redémarrage ni
interruption.

**L'API démarre sans modèle.** Si le registre est injoignable, l'API démarre quand même : `/health` répond
(le processus vit) mais `/ready` répond 503 et les prédictions sont refusées proprement. Les sondes
distinguent ainsi « vivant » et « prêt ».

**Contrat d'API d'abord.** Le contrat OpenAPI v0 et un modèle factice existaient dès le jour 1 : l'interface
(D) et les tests de sécurité (C) ont avancé sans attendre le vrai modèle (A).

**Format de modèle sûr.** Le modèle est sérialisé au format skops, qui refuse au chargement tout type non
déclaré, contrairement à pickle (chapitre 6).

## 4.4 Réseaux et exposition

| Réseau | Services | Accès à Internet |
|---|---|---|
| `frontend` | Nginx, Streamlit, API | Oui (Nginx publie 80 et 443) |
| `backend` | API, MLflow, PostgreSQL | **Non** en production (`internal: true`) |
| `outbound` | Job d'entraînement | Oui, pour `dvc pull` |

Seul Nginx publie des ports. En développement, l'API (8000), l'interface (8501) et MLflow (5000) sont aussi
exposés, mais uniquement sur `127.0.0.1`.

## 4.5 Arborescence du dépôt

Le projet est le dossier `complaints-ml/` du dépôt des TP de la classe (H20-sys/project).

```
project/
├── TP/             travaux pratiques de la classe
├── .github/        workflows complaints-ml-*.yml, modèles d'issue et de pull request du projet
└── complaints-ml/
    ├── src/            données, nettoyage, entraînement, évaluation, qualité, registre (A, B)
    ├── api/            API FastAPI (C)
    ├── ui/             interface Streamlit (D)
    ├── tests/          unit, model, mlops, api, ui, integration, load
    ├── docker/         Dockerfiles et configuration Nginx (E)
    ├── scripts/        secrets, certificats, smoke test, sauvegarde, configuration GitHub
    ├── docs/           documentation, rapport, décisions d'architecture
    ├── data/           brut (DVC), intermédiaire, traité, cas de référence
    └── dvc.yaml  params.yaml  docker-compose.yml  docker-compose.prod.yml
```

**À compléter (E)** : capture de `docker compose ps` avec tous les services `healthy`.
