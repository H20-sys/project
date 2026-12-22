# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** …  ·  **Membres :** KIMATH Elmer, …  ·  **Date :** 02/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP7.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP/TP7`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

`.github/workflows/ci.yml`, à la racine du dépôt `TP7-DevAPP`. Le projet est dans le dossier `TP7`.

Dernière ligne de `python -m pytest` après la mise en place :

```
8 failed, 42 passed
```

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :

```yaml
name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: TP7

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: TP7/requirements.txt
      - run: pip install -r requirements.txt
      - run: pip install -e .
      - run: ruff check maintai tests ui
      - run: python -m maintai.dataset
      - run: python -m maintai.train
      - run: python -m pytest
      - uses: actions/upload-artifact@v6
        with:
          name: maintai-modele
          path: |
            TP7/models/
            TP7/data/sensors.csv

  image:
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v5
      - run: docker build -t maintai:ci .
      - name: Publier l'image (tags v* seulement)
        if: startsWith(github.ref, 'refs/tags/v')
        run: |
          IMAGE=ghcr.io/${GITHUB_REPOSITORY_OWNER,,}/maintai:${GITHUB_REF_NAME}
          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u "${{ github.actor }}" --password-stdin
          docker tag maintai:ci "$IMAGE"
          docker push "$IMAGE"
          echo "Image publiée : $IMAGE"
```

Le premier run de la pull request :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | https://github.com/elmerk19/TP7-DevAPP/actions/runs/46699936852 |
| durée | 59 s |
| étape en échec | `ruff check maintai tests ui` |
| étapes et job « skipped » | le job `image` est ignoré (il a `needs: test`) ; les étapes après `ruff check` (dataset, train, pytest, upload-artifact) ne tournent pas |
| tests en échec (journal de l'étape rouge) | aucun test n'a tourné : ruff signale 2 erreurs RUF100 (`noqa` inutiles) dans `maintai/api/main.py`, lignes 5 et 15 |

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

L'onglet Actions montre « Premiers pas avec GitHub Actions » et aucun run. GitHub ne lit les workflows que dans `.github/workflows`, à la racine du dépôt.

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Le code de `main` doit toujours passer les tests. Un run rouge veut dire qu'une étape a échoué : le code est cassé et l'image n'est pas construite.

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` :

```
api-1  | INFO:     172.18.0.1:40826 - "POST /v1/predict HTTP/1.1" 200 OK
api-1  | 2026-12-01 23:27:53,822 INFO GET /stats 200 1.0 ms
api-1  | INFO:     172.18.0.1:40828 - "GET /stats HTTP/1.1" 200 OK
```

Réponse de `GET /stats` après vos essais :

```
{"requests":101,"errors":0,"mean_latency_ms":3.8,"by_status":{"200":101}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | « 0 relevés reçus : il en faut au moins 30 pour juger » | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | temperature_c : 0,76 DÉRIVE (vibration_mm_s 0,03 ; load_pct 0,04 ; runtime_hours 0,13 : ok) | 1 |

Le run de la pull request après le sprint 2 : https://github.com/elmerk19/TP7-DevAPP/actions/runs/46713582192 · (durée à lire dans l'onglet Actions) · vert, 50 tests passés.

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
ghcr.io/elmerk19/maintai:v0.5.0
```

Sur le PC de déploiement (Elmer, dans un Codespace), sortie de `docker compose ps` :

```
NAME           IMAGE                             COMMAND                  SERVICE   CREATED              STATUS              PORTS
deploy-api-1   ghcr.io/elmerk19/maintai:v0.5.0   "uvicorn maintai.api…"   api       About a minute ago   Up About a minute   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
deploy-ui-1    ghcr.io/elmerk19/maintai:v0.5.0   "python -m streamlit…"   ui        About a minute ago   Up About a minute   8000/tcp, 0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://localhost:8000/health` (même Codespace, pas d'autre PC) | `{"status":"ok","model_loaded":true}` |
| l'interface Streamlit | `http://localhost:8501` | (oui / non : la page s'ouvre) |
| `simulate --url ... --hotter 15` | `http://localhost:8000` | 50 relevés envoyés, 19 alertes, sans erreur 401 |

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
100 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  0.76   DÉRIVE
  vibration_mm_s   écart  0.03   ok
  load_pct         écart  0.04   ok
  runtime_hours    écart  0.13   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
code=1
```

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

Dans notre essai, l'écart est le même (0,76), car nous avons envoyé 50 relevés normaux puis 50 chauds dans le même journal : la moyenne est diluée par les relevés normaux. Sur un PC de déploiement dont le journal est neuf et ne reçoit que des relevés chauds, l'écart est plus grand.

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/elmerk19/maintai:v0.5.0` | 0.5.0 | (départ) |
| version 2 | `ghcr.io/elmerk19/maintai:v0.5.1` | 0.5.1 | (le `real` de `time`) |
| retour arrière | `ghcr.io/elmerk19/maintai:v0.5.0` | 0.5.0 | (le `real` de `time`) |

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Il faut Docker, `compose.yaml`, un `.env` (`MAINTAI_IMAGE` et la clé), et les dossiers `models/` et `data/` de l'artefact `maintai-modele`. Il n'y a ni Python, ni le code source.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | Un PC, Docker, GitHub Actions | Un cluster Kubernetes | Le cloud Azure, service géré |
| Ce qu'il faut installer ou payer | Gratuit, tout est dans le dépôt | Un cluster Kubernetes à installer et à faire tourner | Un compte Azure, payé à la minute de calcul |
| Suivi des expériences | MLflow | Intégré aux pipelines (suivi des runs) | Intégré (jobs et métriques) |
| Pipeline d'entraînement planifié | Non, lancé à la main ou par la CI | Oui, ré-entraînement planifié | Oui, jobs planifiés |
| Mise en service du modèle | Image Docker sur ghcr.io, `docker compose up` | Sur le cluster | Points de terminaison gérés |
| Surveillance | Journal, `/stats`, script de dérive | À mettre en place | Outils de surveillance disponibles |
| Quand ça vaut la complexité | Un projet simple, un modèle, une petite équipe | Beaucoup de modèles, gros volumes, GPU, plusieurs équipes | L'entreprise est déjà sur Azure et ne veut pas gérer de serveurs |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

Nous recommandons notre chaîne : elle est gratuite, simple, et suffit pour un seul modèle. Nous changerions d'avis avec beaucoup de modèles, de gros volumes, un besoin de GPU ou de ré-entraînement planifié (Kubeflow), ou si l'entreprise était déjà sur Azure (Azure ML).

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

Un tag `v*` déclenche la CI, qui publie l'image sur ghcr.io et garde le modèle dans l'artefact du même run ; le PC de déploiement ne reçoit que `compose.yaml`, un `.env`, `models/` et `data/`. Pour revenir en arrière, on remet l'ancien tag dans `MAINTAI_IMAGE`, puis on lance `docker compose up -d`.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie que le code s'installe, respecte le style (ruff), s'entraîne, passe les tests et se construit en image. Elle ne vérifie pas que le modèle reste bon en production, ni que les données reçues ressemblent à celles de l'entraînement.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Pour ne publier que des versions choisies et testées. Un simple push ne doit pas créer une image qui peut être mise en service.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   GitHub donne à chaque run un `GITHUB_TOKEN` temporaire, lu avec `secrets.GITHUB_TOKEN`. Il n'est jamais écrit dans le fichier.
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le niveau 3, la surveillance du modèle (la dérive). `/health` dit seulement que le service tourne.

## 8. Le rendu Git

- Lien de la pull request : https://github.com/elmerk19/TP7-DevAPP/pull/3
- La CI est verte sur la pull request : oui
- Le tag `tp7` existe sur GitHub : oui
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non (ils sont dans `.gitignore`)

## 9. Ce qui reste flou

Nous avons travaillé dans un Codespace. Nous n'avons donc pas pu tester l'API depuis un autre PC sur le Wi-Fi.