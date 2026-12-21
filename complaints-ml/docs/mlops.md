# MLOps — DVC, MLflow et intégration continue

Responsable : B (MLOps et chef de projet). Objectif : n'importe quel membre reproduit les mêmes métriques,
sait quel modèle tourne en production, avec quelles données et quel code, et peut revenir en arrière.

## Vue d'ensemble

```mermaid
flowchart LR
    subgraph DVC [Pipeline DVC : dvc repro]
      R[data/raw/complaints.csv<br/>suivi par DVC] --> I[ingest] --> C[clean] --> S[split] --> T[train] --> E[evaluate]
    end
    T -- "run : params, métriques,<br/>commit, version des données" --> M[(MLflow<br/>suivi)]
    E -- "version enregistrée<br/>alias challenger" --> REG[(Registre MLflow<br/>complaint-classifier)]
    REG -- "porte de qualité<br/>src.registry promote" --> CH[alias champion]
    CH -- "chargé au démarrage<br/>et par /v1/admin/reload" --> API[API FastAPI]
```

## Données : DVC

| Élément | Où |
|---|---|
| Pipeline (5 étapes, dépendances, sorties, métriques) | `dvc.yaml` |
| Tous les paramètres (graine, découpage, grille, seuils) | `params.yaml` |
| Empreintes de la dernière exécution | `dvc.lock` (versionné) |
| Données brutes (100 000 réclamations, 119 Mo) | `data/raw/complaints.csv.dvc` (le fichier est dans le remote) |
| Remote | `local` : dossier `complaints-ml-dvc-remote` placé à côté du dossier `project` (copie de secours sur la machine de B) ; à compléter par le remote partagé, voir ci-dessous |

### Commandes

```bash
dvc pull                       # récupère données et modèle de la dernière exécution
dvc repro                      # ne relance que les étapes dont le code, les données ou les paramètres ont changé
dvc dag                        # graphe des étapes
dvc metrics show               # métriques de la version courante
dvc params diff main           # paramètres modifiés par rapport à main
dvc metrics diff main          # effet sur les métriques
dvc push                       # partage données et modèle après une exécution
```

### Mettre en place le remote partagé

Le cahier des charges demande un remote fiable, avec une copie locale. Exemple avec DagsHub (gratuit,
compatible S3) ; Google Drive, S3 ou SSH fonctionnent de la même façon.

```bash
dvc remote add -d shared s3://dvc
dvc remote modify shared endpointurl https://dagshub.com/<organisation>/complaints-ml.s3
# identifiants : dans .dvc/config.local, qui n'est jamais versionné
dvc remote modify --local shared access_key_id <jeton>
dvc remote modify --local shared secret_access_key <jeton>
dvc push -r shared
dvc push -r local              # copie locale de secours
```

### Acquisition des données

```bash
python -m src.download                       # source réelle : instantané CFPB figé (voir docs/adr/001)
python -m src.download --source synthetic    # jeu synthétique (tests, CI)
dvc add data/raw/complaints.csv && dvc push
```

Le téléchargement vérifie l'empreinte SHA-256 de chaque fichier source, puis tire 100 000 réclamations avec
la graine 42, en plafonnant chaque classe à 25 % du total.

## Expériences : MLflow

Chaque entraînement crée un run MLflow lié à :

- le **commit Git** (tag `git_commit`) ;
- la **version des données** : empreinte DVC des données brutes (`data_version`) et MD5 du jeu
  d'entraînement (`train_md5`) ;
- tous les **paramètres** (`train.*`, meilleurs hyperparamètres) ;
- les **métriques** (F1 macro en validation croisée, validation et test, exactitude, latence p50/p95) ;
- les **artefacts** : modèle, matrice de confusion, métriques par classe, analyse des erreurs.

```bash
mlflow ui --backend-store-uri sqlite:///mlflow.db     # http://localhost:5000 (local)
python -m src.experiments                            # 12 configurations comparables
python -m src.experiments --sample 20000             # version rapide sur un sous-échantillon
```

En local, MLflow écrit dans `mlflow.db` (SQLite). Dans Docker, le serveur MLflow s'appuie sur PostgreSQL et
sert les artefacts (`--serve-artifacts`) : `MLFLOW_TRACKING_URI=http://mlflow:5000`.

### Format du modèle

Le modèle est enregistré au format **skops**, qui refuse tout type non déclaré au chargement, au contraire
de pickle qui exécute n'importe quel code. Seuls les types de scikit-learn et du projet (`src.*`) sont
admis, et l'entraînement s'arrête si le modèle en contient d'autres (`src.train.skops_trusted_types`).

Le vectoriseur stocke son vocabulaire en une seule chaîne (`src.features.CompactTfidfVectorizer`) : skops
sérialise un dictionnaire clé par clé, avec un coût super-linéaire (20 s pour 20 000 termes, plus d'une
heure estimée pour 200 000) ; sous forme de chaîne, il faut 0,4 s, avec des prédictions identiques.

## Registre et cycle de vie du modèle

| Alias | Signification | Posé par |
|---|---|---|
| `challenger` | Dernière version au-dessus du seuil minimal (F1 macro ≥ 0,75 en test) | `src.evaluate`, automatiquement |
| `champion` | Version servie par l'API | `src.registry promote`, après la porte de qualité |

### Porte de qualité (`python -m src.registry promote`)

Le challenger devient champion seulement si **toutes** les conditions sont vraies :

1. F1 macro en test ≥ 0,75 (seuil fixé au jalon J2 ; cible 0,82) ;
2. F1 macro **strictement supérieur** à celui du champion actuel ;
3. au moins 80 % de réussite sur les 50 cas de référence (`data/reference/golden_cases.csv`) ;
4. 100 % d'invariance : casse, espaces, ponctuation, URL et masques `XXXX` ne changent pas la prédiction ;
5. déterminisme : deux prédictions successives sont identiques.

La version promue garde la trace de son prédécesseur (tag `previous_champion`) et du résultat de la porte
(tag `quality_gate`).

```bash
python -m src.registry status                 # versions, alias, métriques
python -m src.registry promote                # challenger -> champion si la porte est franchie
python -m src.registry promote --version 4    # une version précise
python -m src.registry rollback               # champion -> version précédente
python -m src.registry rollback --to 2        # champion -> version 2
bash scripts/reload_model.sh                  # l'API recharge le champion, sans redémarrage
```

## Intégration continue : GitHub Actions

`.github/workflows/complaints-ml-ci.yml`, à la racine du dépôt des TP : GitHub ne lit les workflows qu'à cet
endroit. Il s'exécute dans `complaints-ml/`, à chaque push et pull request vers `main` et `develop` qui modifie
ce dossier (les TP de la classe ne le déclenchent pas) :

| Job | Contenu | Bloquant |
|---|---|---|
| `lint` | `ruff check`, `ruff format --check` | Oui |
| `test` | Tous les tests, couverture ≥ 80 % (`src`, `api`) ; pipeline complet sur données synthétiques | Oui |
| `security` | Bandit, pip-audit (chaque fichier de dépendances), Gitleaks (tout l'historique de `complaints-ml/`) | Oui |
| `images` | Construction des 4 images (cache GitHub), Trivy : 0 vulnérabilité critique ; rapport des hautes | Oui |
| `integration` | Stack de production complète, entraînement dans le job `train`, promotion, rechargement, smoke test, tests d'intégration à travers Nginx | Oui |

`.github/workflows/complaints-ml-load-test.yml` (déclenchement manuel) : stack complète puis Locust (20 utilisateurs
simultanés pendant 5 minutes par défaut, réglables) ; échec si p95 ≥ 300 ms ou si une erreur 5xx apparaît. Le rapport HTML est publié en artefact.

La CI utilise `params.ci.yaml` (`python scripts/ci_params.py`) : données synthétiques et grille réduite pour
tenir en quelques minutes, avec **les mêmes seuils de qualité** que `params.yaml`.

## Reproductibilité

- Toutes les sources d'aléa utilisent `seed` (`params.yaml`) : échantillonnage, découpage, validation
  croisée, modèles.
- Versions des dépendances épinglées (`requirements/*.txt`) ; images Docker sur des versions précises.
- Critère d'acceptation : `dvc repro` sur une machine vierge redonne les métriques à ± 0,01.

```bash
git clone <dépôt> && cd complaints-ml
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
dvc pull data/raw/complaints.csv.dvc
dvc repro --force
dvc metrics diff HEAD          # écart avec les métriques versionnées
```
