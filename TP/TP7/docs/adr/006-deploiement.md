# ADR 006 — Déploiement de MaintAI

## Statut

Accepté.

## Contexte

MaintAI doit pouvoir être déployé sur une autre machine sans installer Python, les dépendances du projet ou le code source.

Le déploiement doit être reproductible, versionné et permettre un retour rapide à une version précédente.

## Décision

Nous utilisons GitHub Actions, GitHub Container Registry (GHCR) et Docker Compose.

- GitHub Actions exécute les tests, entraîne le modèle et génère les artefacts.
- L'image Docker est publiée sur GHCR lors de la création d'un tag `v*`.
- Le modèle et les données sont récupérés depuis l'artefact `maintai-modele`.
- Docker Compose démarre l'API FastAPI et l'interface Streamlit.
- Les modèles et les données sont montés dans les conteneurs à l'aide de volumes.
- La configuration est externalisée dans un fichier `.env` non versionné.

La mise à jour et le rollback reposent sur la modification de la variable `MAINTAI_IMAGE` dans le fichier `.env`, suivie de la commande `docker compose up -d`.

## Justification

Cette solution garantit la reproductibilité du déploiement, sépare le modèle de l'image applicative et facilite la gestion des versions.

Elle évite également l'installation d'une infrastructure complexe comme Kubernetes.

## Conséquences

- Déploiement simplifié avec Docker.
- Traçabilité des versions grâce aux tags Git.
- Possibilité de revenir à une version précédente.
- Surveillance des requêtes, des erreurs et de la dérive des données.
- Dépendance à GitHub Actions et à GHCR pour la distribution des images.

## Adaptation expérimentale

En l'absence d'un deuxième ordinateur physique, le déploiement distant est testé sur un runner Ubuntu de GitHub Actions, avec un client Docker distinct. Cette adaptation permet de vérifier le fonctionnement du déploiement sans reproduire intégralement un test entre deux ordinateurs sur un réseau local.