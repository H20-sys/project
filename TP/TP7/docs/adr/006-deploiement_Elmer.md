# ADR 006 : Déploiement de MaintAI

## Contexte
Le PC de déploiement n'a ni Python ni le code. Il faut une version testée, remplaçable par la précédente en une minute.

## Décision
- Un tag `v*` déclenche la CI. Si les tests sont verts, l'image est publiée sur ghcr.io.
- Le modèle vient de l'artefact `maintai-modele` du même run.
- Le PC de déploiement a seulement `compose.yaml`, un `.env`, `models/` et `data/`.
- La version qui tourne est la ligne `MAINTAI_IMAGE` du `.env`.

## Retour arrière
On remet l'ancien tag dans `MAINTAI_IMAGE`, puis `docker compose up -d`. Cela prend environ 7 secondes.

## Ce que ce choix coûte
- Nous dépendons de GitHub (Actions et ghcr.io).
- Le paquet doit être public, sinon `docker pull` répond « unauthorized ».
- Le modèle est copié à la main depuis l'artefact.
- Rien n'est déployé automatiquement.
