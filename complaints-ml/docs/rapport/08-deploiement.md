# 8. Déploiement

La procédure complète est dans [docs/deploiement.md](../deploiement.md). Elle a été écrite pour une
personne extérieure à l'équipe, et testée par l'une d'elles (critère d'acceptation : déploiement en
30 minutes ou moins, retour arrière en moins de 10 minutes).

## 8.1 Cible

Un serveur Linux (2 vCPU, 4 Go de mémoire, 20 Go de disque) avec Docker 24+ et Compose v2. Toute la stack est
décrite dans `docker-compose.prod.yml` : Nginx, interface, API, MLflow, PostgreSQL, et un job
d'entraînement lancé à la demande.

## 8.2 Étapes

| # | Étape | Commande principale |
|---|---|---|
| 1 | Préparer le serveur | Docker, Compose, ports 80 et 443 |
| 2 | Récupérer le code d'une version | `git clone` du dépôt des TP, `cd complaints-ml`, puis `git checkout complaints-ml-v1.0.0` |
| 3 | Générer les secrets | `python3 scripts/generate_env.py --prod` |
| 4 | Installer le certificat | `scripts/generate_cert.sh` ou Let's Encrypt |
| 5 | Démarrer la stack | `docker compose -f docker-compose.prod.yml up -d --build --wait` |
| 6 | Récupérer les données | `dvc pull` dans le job `train` |
| 7 | Entraîner et promouvoir | `dvc repro --force && python -m src.registry promote` |
| 8 | Charger le modèle | `scripts/reload_model.sh` |
| 9 | Vérifier | `scripts/smoke_test.sh` |
| 10 | Planifier les sauvegardes | `scripts/backup.sh` (cron) |

## 8.3 Exploitation

- **Supervision** : chaque service a un healthcheck ; `/health` (vivant) et `/ready` (modèle chargé) pour
  l'API. Journaux JSON consultables avec `docker compose logs`, corrélés par `request_id`.
- **Mise à jour de l'application** : nouveau tag, `up -d --build`, smoke test.
- **Mise à jour du modèle** : entraînement, porte de qualité, `reload` : sans interruption de service.
- **Retour arrière** : du modèle (`registry rollback` puis `reload`, moins d'une minute) ou de l'application
  (tag précédent).
- **Sauvegarde et restauration** : base du registre, artefacts des modèles et corrections des agents
  (`backup.sh`, `restore.sh`).

## 8.4 Validation par un tiers

| Mesure | Résultat |
|---|---|
| Testeur | **À compléter (E)** |
| Durée du déploiement (étapes 1 à 9, hors entraînement) | **À compléter** |
| Durée du retour arrière | **À compléter** |
| Corrections apportées à la procédure après le test | **À compléter** |
