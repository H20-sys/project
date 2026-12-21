# Classification de réclamations clients

Service qui classe automatiquement les réclamations de consommateurs (texte libre, en anglais) dans
**7 catégories de produits financiers** : modèle TF-IDF entraîné sur la base publique du CFPB, API REST
sécurisée, interface web, pipeline reproductible et déploiement Docker.

Projet EMSI — équipe de 5, livraison le 28 décembre 2026. Voir le [cahier des charges adapté](docs/planning.md).

| Résultat (jeu de test : 14 159 réclamations jamais vues) | Valeur |
|---|---|
| F1 macro | **0,830** (cible du cahier des charges : 0,82) |
| Exactitude | 0,840 |
| Latence d'une prédiction (p50 / p95) | 4,0 ms / 5,0 ms |
| Tests | 159 réussis, couverture 98 % |

## Architecture

```mermaid
flowchart LR
    U[Agent] -- HTTPS --> N[Nginx]
    N --> S[Streamlit<br/>interface]
    N -- /api --> A[FastAPI<br/>JWT, rôles, limites]
    S --> A
    A -- alias champion --> M[MLflow<br/>registre]
    M --> P[(PostgreSQL)]
    D[DVC<br/>données + pipeline] --> T[Entraînement] --> M
```

| Dossier | Contenu | Responsable |
|---|---|---|
| `src/` | Données, nettoyage, entraînement, évaluation, porte de qualité, registre | A, B |
| `api/` | API FastAPI : authentification JWT, rôles, limitation de débit, journaux JSON | C |
| `ui/` | Interface Streamlit : connexion, classification, import/export CSV | D |
| `docker/`, `docker-compose*.yml` | Images, stack de développement et de production, Nginx HTTPS | E |
| `tests/` | Tests unitaires, données, modèle, API, sécurité, interface, intégration, charge | Tous |
| `../.github/workflows/complaints-ml-*.yml` | CI (à la racine du dépôt) : lint, tests, couverture, scans de sécurité, images, intégration | B |
| `docs/` | Documentation, rapport, décisions d'architecture | Tous |

## Démarrage rapide

Prérequis : Python 3.11, Git ; Docker 24+ pour la stack complète.

Le projet est le dossier `complaints-ml/` du dépôt des TP [H20-sys/project](https://github.com/H20-sys/project).

```bash
git clone https://github.com/H20-sys/project.git && cd project/complaints-ml
python -m venv .venv
.venv\Scripts\activate                     # Windows ; Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
```

### Reproduire le modèle

```bash
dvc pull                                   # données et modèle de l'équipe
dvc repro                                  # ingestion -> nettoyage -> découpage -> entraînement -> évaluation
dvc metrics show
python -m src.registry promote             # porte de qualité, puis alias champion
```

Sans accès au remote DVC : `python -m src.download` reconstruit le même échantillon depuis la source
publique ; `python -m src.download --source synthetic` produit un jeu synthétique en quelques secondes.

### Lancer l'API et l'interface sans Docker

```bash
python scripts/generate_env.py             # crée .env avec des secrets aléatoires (affiche les mots de passe)
MODEL_SOURCE=local uvicorn api.main:app --reload          # http://localhost:8000/docs
streamlit run ui/app.py                                   # http://localhost:8501
```

### Lancer toute la stack avec Docker

```bash
python scripts/generate_env.py && sh scripts/generate_cert.sh
docker compose up -d --build --wait
docker compose --profile train run --rm train sh -c "dvc repro --force && python -m src.registry promote"
bash scripts/reload_model.sh && bash scripts/smoke_test.sh
```

Interface : https://localhost — API : https://localhost/api/docs — MLflow : http://localhost:5000

## Tests et qualité

```bash
pytest                                     # tous les tests, couverture ≥ 80 % exigée
pytest -m "not slow"                       # sans les tests MLflow les plus longs
ruff check src api ui tests scripts && ruff format --check src api ui tests scripts
```

## Documentation

| Document | Pour qui |
|---|---|
| [Guide utilisateur](docs/guide-utilisateur.md) | Agents du service client |
| [Guide de l'API](docs/api.md) et [contrat OpenAPI](docs/openapi.json) | Développeurs intégrant l'API |
| [Procédure de déploiement](docs/deploiement.md) | Exploitants |
| [MLOps : DVC, MLflow, CI](docs/mlops.md) | Équipe |
| [Fiche modèle](docs/fiche-modele.md) | Tous |
| [Sécurité et OWASP](docs/securite.md) | Équipe, évaluateurs |
| [Équipe, rôles et branches](docs/equipe.md) · [Planning](docs/planning.md) · [Contribuer](CONTRIBUTING.md) | Équipe |
| [Grille de recette](docs/recette.md) | Évaluateurs |
| [Rapport](docs/rapport/) | Évaluateurs |
| [Décisions d'architecture](docs/adr/) | Équipe |

## Données

Réclamations du Consumer Financial Protection Bureau (domaine public), via un instantané figé et vérifié par
empreinte : le CFPB ne publie plus les narratifs depuis août 2026 ([ADR 001](docs/adr/001-source-des-donnees.md)).
Les narratifs sont anonymisés à la source (`XXXX`).
