# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** G2 · **Membres :** Hiba Chefchaouni Moussaoui · **Date :** 01/12/2026

---

## 1. Mise en place (dans `TP/TP7`)

**Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?**

Le fichier de configuration de l'intégration continue se trouve à la racine du dépôt GitHub, dans :

```
.github/workflows/ci.yml
```

Le projet MaintAI se trouve dans le dossier `TP/TP7`. Le paramètre `working-directory` permet d'exécuter les commandes de la CI dans ce dossier.

**Dernière ligne de `python -m pytest` après la mise en place :**

```
================== 8 failed, 42 passed, 6 warnings in 49.02s ===================
```

Ce résultat initial montre que certaines fonctionnalités de l'intégration continue et de la surveillance nécessitent encore des corrections.

## 2. Sprint 1 : le fichier ci.yml

**Notre fichier `ci.yml` (les deux jobs) :**

```yaml
# Intégration continue de MaintAI (TP7).
# GitHub ne lit ce fichier qu'à la racine du dépôt : .github/workflows/ci.yml
# À chaque push sur main et à chaque pull request : lint, entraînement, tests, image Docker.
# À chaque tag v* (v0.5.0, v0.5.1...) : l'image est en plus publiée sur ghcr.io.

name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: TP/TP7

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: TP/TP7/requirements.txt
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
            TP/TP7/models/
            TP/TP7/data/sensors.csv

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

**Le premier run de la pull request :**

| Question | Réponse |
|---|---|
| Lien du run (onglet Actions) | https://github.com/H20-sys/project/actions/runs/46708541903 |
| Durée | 1 min 35 s |
| Étape en échec | `Run python -m pytest` |
| Étapes et job « skipped » | L'envoi de l'artefact `maintai-modele` et le job `image` |
| Tests en échec (journal de l'étape rouge) | Tests de surveillance dans `tests/test_monitoring.py`, concernant la journalisation des requêtes, les statistiques de l'API, l'enregistrement des prédictions et la détection de dérive. |

Les cinq tests de surveillance identifiés lors des essais sont :

- `test_each_request_is_logged_with_its_status_and_duration`
- `test_stats_count_requests_and_server_errors`
- `test_each_prediction_is_written_to_the_log`
- `test_hotter_machines_drift_on_temperature_only`
- `test_drift_command_exit_code`

Le job `image` n'est pas exécuté, car il dépend du job `test` grâce à l'instruction `needs: test`.

**Piège. Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?**

L'onglet Actions ne détecte pas le workflow du TP7 et aucune exécution de celui-ci n'est déclenchée automatiquement. GitHub Actions recherche les fichiers de workflow uniquement dans le dossier `.github/workflows/` situé à la racine du dépôt.

Il est donc nécessaire de déplacer le fichier `ci.yml` à cet emplacement et de préciser le dossier de travail `TP/TP7`.

**Pourquoi ne faut-il pas fusionner une pull request rouge ?**

Une pull request rouge indique qu'au moins une vérification automatique a échoué. La fusion pourrait introduire des erreurs ou des régressions dans la branche principale et rendre l'application instable.

Il faut corriger les erreurs, relancer la CI et attendre que toutes les vérifications réussissent avant de fusionner la pull request.

---

## 3. Sprint 2 : surveiller

La surveillance a été mise en place à travers la journalisation des requêtes HTTP, le calcul des statistiques de l'API, l'enregistrement des prédictions et la détection de dérive des données.

**Trois lignes de `docker compose logs api` :**

```
api-1  | INFO:     172.23.0.1:50640 - "GET /health HTTP/1.1" 200 OK
api-1  | INFO:     172.23.0.1:50640 - "GET /stats HTTP/1.1" 200 OK
api-1  | 2026-12-01 21:21:42,479 INFO GET /stats 200 1.5 ms
```

**Réponse de `GET /stats` après nos essais :**

```json
{
  "requests": 1,
  "errors": 0,
  "mean_latency_ms": 2.8,
  "by_status": {
    "200": 1
  }
}
```

Ces statistiques permettent de connaître le nombre de requêtes reçues, le nombre d'erreurs, la latence moyenne et la répartition des codes de statut HTTP.

**Résultats de la simulation et de la détection de dérive :**

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| Normaux | `python -m maintai.simulate --key ...` | temperature_c : 0.02 ; vibration_mm_s : 0.06 ; load_pct : 0.02 ; runtime_hours : 0.12. Aucune dérive. | 0 |
| Puis plus chauds | `python -m maintai.simulate --key ... --hotter 15 --seed 2` | temperature_c : 0.76 (DÉRIVE) ; vibration_mm_s : 0.03 ; load_pct : 0.04 ; runtime_hours : 0.13. | 1 |

Les 50 relevés normaux ont généré 10 alertes, sans détection de dérive. Les 50 relevés plus chauds ont généré 19 alertes.

Après l'envoi des relevés plus chauds, les 100 relevés cumulés sont comparés aux 5 000 relevés d'entraînement. La température présente un écart normalisé de 0.76, supérieur au seuil de 0.5. Une dérive est donc détectée uniquement sur la variable `temperature_c`.

Les autres variables restent sous le seuil de détection.

Le code de sortie 0 indique l'absence de dérive, tandis que le code de sortie 1 indique qu'une dérive a été détectée.

**Le run de la pull request après le Sprint 2 :**

- Lien : https://github.com/H20-sys/project/actions/runs/46711852418
- Durée totale : 2 min 43 s.
- Durée du job `test` : 1 min 34 s.
- Résultat : Success.
- Les jobs `test` et `image` ont réussi.

Résultat de pytest :

```
======================= 50 passed, 4 warnings in 12.80s ========================
```

Après l'implémentation des fonctionnalités de surveillance, les 50 tests passent avec succès. La CI est verte et la pull request peut être fusionnée.

---

## 4. Sprint 3 : publier et déployer

**Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :**

```
Image publiée : ghcr.io/h20-sys/maintai:v0.5.0
```

La publication est déclenchée par la création et l'envoi du tag Git `v0.5.0`.

```bash
git tag v0.5.0
git push origin v0.5.0
```

Lien du workflow de publication :

https://github.com/H20-sys/project/actions/runs/46751588360

**Adaptation des conditions de déploiement :**

En l'absence d'un deuxième ordinateur physique, le déploiement a été réalisé sur un runner Ubuntu de GitHub Actions.

Un workflow supplémentaire, `.github/workflows/deploy.yml`, a été créé afin de reproduire le déploiement sur un environnement distant. Il télécharge les artefacts de la CI, récupère l'image publiée sur GitHub Container Registry et démarre les services avec Docker Compose.

Un client Docker distinct permet également de simuler l'envoi de relevés vers l'API.

Cette adaptation permet de vérifier le fonctionnement du déploiement, la surveillance, la mise à jour et le rollback, sans reproduire intégralement un test entre deux ordinateurs physiques sur un réseau local.

**Sur la machine de déploiement :**

- Membre responsable : Hiba.
- Machine utilisée : runner Ubuntu de GitHub Actions.
- Image : `ghcr.io/h20-sys/maintai:v0.5.0`.

**Sortie de `docker compose ps` :**

Extrait obtenu après le retour à la version initiale :

```
NAME           IMAGE                              SERVICE   STATUS
deploy-api-1   ghcr.io/h20-sys/maintai:v0.5.0      api       Up 3 seconds
deploy-ui-1    ghcr.io/h20-sys/maintai:v0.5.0      ui        Up 3 seconds
```

Ports exposés :

```
API :       0.0.0.0:8000->8000/tcp
Streamlit : 0.0.0.0:8501->8501/tcp
```

Les deux conteneurs sont démarrés correctement.

**Essais de fonctionnement :**

Les vérifications HTTP sont effectuées depuis le runner GitHub Actions et la simulation des relevés depuis un client Docker distinct.

| Essai | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://localhost:8000/health` | `{"status":"ok","model_loaded":true}` |
| Interface Streamlit | `http://localhost:8501` | Service opérationnel, vérification de disponibilité : `ok`. |
| `simulate --url ... --hotter 15` | API du conteneur de déploiement, port 8000 | 50 relevés chauds reçus et enregistrés. Dérive détectée sur la température. |

L'API et Streamlit sont accessibles depuis l'environnement de test. Le modèle est correctement chargé.

**Statistiques de l'API sur la machine de déploiement :**

```json
{
  "requests": 2,
  "errors": 0,
  "mean_latency_ms": 0.8,
  "by_status": {
    "200": 2
  }
}
```

**Sortie de `docker compose exec api python -m maintai.drift` sur la machine de déploiement :**

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.54  DÉRIVE
  vibration_mm_s   écart  0.01  ok
  load_pct         écart  0.06  ok
  runtime_hours    écart  0.14  ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
Code de sortie : 1
```

**Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au Sprint 2, pour des relevés aussi chauds ?**

Au Sprint 2, la détection de dérive est effectuée sur un ensemble de 100 relevés comprenant 50 relevés normaux et 50 relevés plus chauds.

La présence des relevés normaux atténue l'augmentation de la moyenne de la température. L'écart normalisé obtenu est de 0.76.

Au Sprint 3, les 50 relevés analysés sont uniquement des relevés plus chauds. La moyenne de la température est donc davantage éloignée de celle des données d'entraînement, ce qui explique un écart normalisé plus important de 1.54.

Dans les deux cas, l'écart dépasse le seuil de 0.5 et la dérive est correctement détectée.

**Mise à jour puis retour arrière :**

Une nouvelle version de MaintAI a été créée en modifiant la version dans `maintai/__init__.py` :

```python
__version__ = "0.5.1"
```

Une pull request a été ouverte, vérifiée par la CI, puis fusionnée dans la branche principale.

Lien de la pull request de mise à jour :

https://github.com/H20-sys/project/pull/6

Le tag `v0.5.1` a ensuite été créé et envoyé vers GitHub.

```bash
git tag v0.5.1
git push origin v0.5.1
```

La CI de publication de la version `v0.5.1` s'est terminée avec succès en 2 min 42 s.

La nouvelle image publiée est :

```
ghcr.io/h20-sys/maintai:v0.5.1
```

La mise à jour est réalisée en modifiant la variable `MAINTAI_IMAGE` dans le fichier `.env`, puis en récupérant l'image correspondante et en redémarrant les services avec Docker Compose.

Le rollback utilise le même principe en revenant à l'image précédente.

| Étape | Valeur de `MAINTAI_IMAGE` | Version API (métadonnées OpenAPI utilisées par `/docs`) | Durée |
|---|---|---|---|
| Version 1 | `ghcr.io/h20-sys/maintai:v0.5.0` | 0.5.0 | Durée individuelle non relevée |
| Version 2 | `ghcr.io/h20-sys/maintai:v0.5.1` | 0.5.1 | 19 secondes |
| Retour arrière | `ghcr.io/h20-sys/maintai:v0.5.0` | 0.5.0 | 4 secondes |

Après la mise à jour vers la version 0.5.1 :

```
{"status":"ok","model_loaded":true}
Version API : 0.5.1
Duree de mise a jour : 19 secondes
```

Après le rollback vers la version 0.5.0 :

```
{"status":"ok","model_loaded":true}
Version API : 0.5.0
Duree du rollback : 4 secondes
```

Les deux conteneurs sont opérationnels après chaque changement de version.

Le workflow complet de déploiement, de surveillance, de mise à jour et de rollback s'est terminé avec succès en 58 secondes.

Lien du run :

https://github.com/H20-sys/project/actions/runs/46977482240

**Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est pas ?**

Pour déployer MaintAI, la machine cible doit disposer de :

- Docker et Docker Compose.
- Une connexion permettant de récupérer l'image depuis GitHub Container Registry.
- Une autorisation d'accès au registre si l'image est privée.
- Le fichier `deploy/compose.yaml`.
- Un fichier `.env` contenant la référence de l'image et la configuration de l'application.
- Le dossier `models/` contenant le modèle entraîné.
- Le dossier `data/` contenant les données de référence nécessaires à la surveillance.
- Un dossier `logs/` accessible en écriture pour conserver les journaux.

Il n'est pas nécessaire d'installer Python, les bibliothèques de machine learning, FastAPI, Streamlit ou MLflow directement sur la machine cible. Les dépendances nécessaires à l'exécution sont intégrées dans l'image Docker.

Il n'est pas non plus nécessaire de disposer du code source complet du projet ni de réentraîner le modèle sur la machine de déploiement.

Dans notre expérimentation, le runner récupère le dépôt pour accéder aux fichiers de déploiement, mais le service MaintAI est exécuté à partir de l'image publiée, sans reconstruction locale de celle-ci.

---

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | Sur une machine locale, un serveur Docker et des runners GitHub Actions. | Sur un cluster Kubernetes local ou dans le cloud. | Sur la plateforme cloud Microsoft Azure. |
| Ce qu'il faut installer ou payer | Python, MLflow, DVC et Docker pour le développement. Docker pour le déploiement. Coûts éventuels des runners, du stockage et du serveur. | Kubernetes, les composants Kubeflow, les ressources de calcul, le stockage et l'administration du cluster. | Un abonnement Azure et un workspace. Facturation des ressources de calcul, du stockage et des services utilisés. |
| Suivi des expériences | MLflow enregistre les paramètres, les métriques et les artefacts. DVC permet de versionner les données et les modèles. | Kubeflow Pipelines suit les exécutions, les expériences et leurs artefacts. MLflow peut également être intégré. | Suivi des expériences, métriques, artefacts et modèles avec notamment l'intégration de MLflow. |
| Pipeline d'entraînement planifié | GitHub Actions avec un déclencheur `schedule`, éventuellement associé à DVC. | Kubeflow Pipelines permet de construire et de planifier des pipelines orchestrés sur Kubernetes. | Pipelines Azure ML et tâches planifiées sur des ressources de calcul gérées. |
| Mise en service du modèle | API FastAPI et interface Streamlit dans des conteneurs Docker. | Déploiement de modèles avec des composants tels que KServe sur Kubernetes. | Managed Online Endpoints ou Batch Endpoints pour l'inférence. |
| Surveillance | Logs, endpoint `/stats`, contrôle de santé `/health` et détection de dérive personnalisée. | Surveillance des composants Kubernetes et des modèles avec des outils complémentaires. | Surveillance des endpoints et des modèles avec Azure Monitor et les fonctionnalités de model monitoring. |
| Quand ça vaut la complexité | Projets de petite ou moyenne taille, prototypes et équipes disposant de ressources limitées. | Nombreux modèles, pipelines complexes, entraînements distribués et équipes disposant de compétences Kubernetes. | Entreprises recherchant des services cloud gérés, une infrastructure évolutive, une gouvernance centralisée et une intégration avec Azure. |

**Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?**

Pour MaintAI, nous recommandons de conserver la chaîne actuelle composée de MLflow, DVC, Docker et GitHub Actions.

Cette architecture est adaptée à la taille du projet, relativement simple à maintenir et suffisante pour assurer le suivi des expériences, la reproductibilité, l'intégration continue, le déploiement et la surveillance du modèle.

L'utilisation de Kubeflow deviendrait pertinente si le projet évoluait vers plusieurs modèles, des pipelines complexes, des entraînements distribués sur plusieurs GPU ou des besoins importants d'orchestration et de mise à l'échelle.

Azure ML serait une alternative intéressante dans un contexte professionnel nécessitant une infrastructure cloud gérée, une disponibilité élevée, une gestion centralisée des ressources et une intégration avec les autres services Azure.

À ce stade, ces deux solutions introduiraient une complexité et des coûts supplémentaires qui ne sont pas indispensables pour MaintAI.

---

## 6. Décision : l'ADR 006

Le fichier de décision architecturale se trouve dans :

```
TP/TP7/docs/adr/006-deploiement.md
```

**Résumé en deux phrases :**

L'image Docker de MaintAI est construite automatiquement par GitHub Actions et publiée sur GitHub Container Registry lors de la création d'un tag de version, tandis que le modèle entraîné et les données de référence sont récupérés depuis l'artefact `maintai-modele` de la CI puis montés dans les conteneurs Docker.

Le déploiement est effectué avec Docker Compose et le retour à une version précédente consiste à modifier la variable `MAINTAI_IMAGE` dans le fichier `.env` pour sélectionner l'ancienne image, puis à redémarrer les services sans réentraîner le modèle, à condition que les artefacts restent compatibles.

---

## 7. Questions de compréhension

### 1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?

L'intégration continue vérifie automatiquement que les dépendances peuvent être installées, que le package est correctement installé, que le code respecte les règles de qualité définies par Ruff, que les données peuvent être générées, que le modèle peut être entraîné, que les tests automatisés réussissent et que l'image Docker peut être construite.

Elle ne garantit cependant pas l'absence totale de bugs, la qualité des prédictions sur toutes les données réelles, la disponibilité permanente du service, l'absence de dérive en production ou la sécurité complète de l'application.

Ces aspects nécessitent des tests complémentaires et une surveillance continue après le déploiement.

### 2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?

La publication uniquement lors de la création d'un tag `v*` permet d'associer chaque image Docker à une version identifiable de l'application.

Cela évite de publier une nouvelle image à chaque modification mineure, limite l'utilisation inutile du registre et facilite la traçabilité des versions.

Il devient également possible de déployer une version précise ou de revenir à une version précédente en cas de problème.

Par exemple :

```
ghcr.io/h20-sys/maintai:v0.5.0
ghcr.io/h20-sys/maintai:v0.5.1
```

### 3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?

L'authentification auprès de GitHub Container Registry utilise le secret `GITHUB_TOKEN`, généré automatiquement par GitHub Actions pour l'exécution du workflow.

Ce jeton temporaire est accessible avec :

```yaml
${{ secrets.GITHUB_TOKEN }}
```

Le job `image` dispose des permissions nécessaires :

```yaml
permissions:
  contents: read
  packages: write
```

Le jeton est transmis à Docker avec l'option `--password-stdin`, ce qui évite d'inscrire directement un mot de passe dans le fichier de configuration.

### 4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?

Les trois niveaux de surveillance sont :

- La surveillance de la disponibilité : elle vérifie que l'API fonctionne et que le modèle est chargé, notamment avec `/health`.
- La surveillance opérationnelle : elle analyse les requêtes, les erreurs HTTP, la latence et les journaux, notamment avec `/stats`.
- La surveillance du modèle et des données : elle analyse la distribution des données, les prédictions et les éventuelles dérives.

C'est le troisième niveau qui peut signaler un problème lié à la qualité du modèle ou à l'évolution des données, même si l'API reste disponible et répond correctement.

Dans MaintAI, la commande `python -m maintai.drift` permet de détecter un changement de distribution des variables d'entrée.

Cependant, la détection de dérive ne prouve pas à elle seule que les prédictions sont fausses. Pour mesurer réellement la dégradation des performances du modèle, il faut disposer de résultats réels ou de labels permettant de comparer les prédictions à la vérité terrain.

---

## 8. Le rendu Git

- **Lien de la pull request principale du TP7 :** https://github.com/H20-sys/project/pull/5
- **Lien de la pull request de mise à jour vers v0.5.1 :** https://github.com/H20-sys/project/pull/6
- **Lien de la pull request de mise à jour et rollback :** https://github.com/H20-sys/project/pull/7
- **La CI est verte sur la pull request :** Oui.
- **Le tag `tp7` existe sur GitHub :** Non, à créer après la finalisation du compte rendu.
- **`git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ?** Non.

Les fichiers sensibles et les fichiers générés automatiquement sont exclus du versionnement. Les modèles et les données produits par la CI sont transmis sous forme d'artefacts.

Les versions `v0.5.0` et `v0.5.1` ont été créées et publiées sur GitHub.

---

## 9. Ce qui reste flou

