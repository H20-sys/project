# Procédure de déploiement

Responsable : E (DevOps et qualité). Cible : un serveur Linux avec Docker, sans dépendre de la machine d'un
membre de l'équipe. La procédure a été écrite pour être suivie par quelqu'un d'extérieur à l'équipe.

## Architecture déployée

```mermaid
flowchart LR
    U[Navigateur] -- HTTPS 443 --> N[Nginx<br/>TLS, en-têtes]
    N -- "/" --> S[Streamlit<br/>ui:8501]
    N -- "/api/" --> A[FastAPI<br/>api:8000]
    S -- "HTTP interne + JWT" --> A
    A -- "alias champion" --> M[MLflow<br/>mlflow:5000]
    M --> P[(PostgreSQL<br/>registre)]
    M --> V[(Volume<br/>mlartifacts)]
    T[Job train<br/>DVC + MLflow] -.-> M
    subgraph frontend [réseau frontend]
      N
      S
    end
    subgraph backend [réseau backend, interne]
      A
      M
      P
      V
    end
```

Seul Nginx publie des ports (80 et 443). L'API, MLflow et PostgreSQL sont sur le réseau `backend`, interne
et sans accès à Internet.

## Les 10 étapes

Les étapes suivent le cahier des charges (§ 9) : prérequis, code, configuration, HTTPS, démarrage, modèle,
vérification et exploitation ; la mise à jour et le retour arrière sont décrits dans
[Opérations courantes](#opérations-courantes). Objectif : une personne extérieure déploie en 30 minutes ou
moins.

### 1. Préparer le serveur

- Linux 64 bits, 2 vCPU, 4 Go de mémoire et 20 Go de disque au minimum.
- Docker Engine 24 ou plus, avec le plugin Compose v2 (`docker compose version`).
- Ports 80 et 443 ouverts ; Python 3 et `git` installés.

### 2. Récupérer le code

```bash
git clone https://github.com/H20-sys/project.git
cd project/complaints-ml          # le projet est un dossier du dépôt des TP
git checkout complaints-ml-v1.0.0  # toujours déployer une version taguée
```

### 3. Générer les secrets

```bash
python3 scripts/generate_env.py --prod
```

Le script crée `.env` à partir de `.env.example` : clé JWT, mots de passe des comptes `admin` et `agent`, et
mot de passe PostgreSQL. **Les mots de passe des comptes sont affichés une seule fois** : les transmettre aux
utilisateurs par un canal sûr. Le fichier `.env` ne quitte jamais le serveur (`chmod 600 .env`).

Adapter dans `.env` : `CORS_ORIGINS=https://<nom-de-domaine>`.

### 4. Installer le certificat TLS

**Sans nom de domaine** (démonstration, réseau interne), certificat autosigné :

```bash
sh scripts/generate_cert.sh <nom-ou-ip-du-serveur>
```

**Avec un nom de domaine**, Let's Encrypt : démarrer d'abord avec un certificat autosigné (étape 5), puis :

```bash
docker run --rm -v complaints-ml_certbot-www:/var/www/certbot \
  -v "$PWD/certbot:/etc/letsencrypt" certbot/certbot certonly \
  --webroot -w /var/www/certbot -d <nom-de-domaine> --agree-tos -m <adresse-de-contact> -n
cp certbot/live/<nom-de-domaine>/fullchain.pem docker/nginx/certs/fullchain.pem
cp certbot/live/<nom-de-domaine>/privkey.pem docker/nginx/certs/privkey.pem
docker compose -f docker-compose.prod.yml restart nginx
```

### 5. Construire et démarrer la stack

```bash
docker compose -f docker-compose.prod.yml up -d --build --wait
docker compose -f docker-compose.prod.yml ps
```

Tous les services doivent être `healthy`. L'API démarre sans modèle : `/ready` répond 503 tant qu'aucun
modèle n'est promu (étapes 6 à 8).

### 6. Récupérer les données

Avec le remote DVC partagé de l'équipe (configurer ses identifiants au préalable, voir
[mlops.md](mlops.md)) :

```bash
export UID GID=$(id -g)
docker compose -f docker-compose.prod.yml --profile train run --rm train dvc pull data/raw/complaints.csv.dvc
```

Sans accès au remote, le même échantillon est reconstruit depuis la source publique (révision et empreintes
épinglées) : `... run --rm train python -m src.download`. `dvc status` confirme ensuite que le fichier est
identique à celui de l'équipe.

### 7. Entraîner, évaluer et promouvoir le modèle

```bash
docker compose -f docker-compose.prod.yml --profile train run --rm train \
  sh -c "dvc repro --force && python -m src.registry promote"
```

Le job entraîne le modèle, l'évalue, l'enregistre dans le registre MLflow du serveur (alias `challenger`),
puis la porte de qualité le promeut `champion` : F1 macro au-dessus du seuil et du champion actuel,
50 cas de référence, invariance, déterminisme. Durée : environ 5 minutes avec 4 processeurs.

### 8. Charger le modèle dans l'API

```bash
bash scripts/reload_model.sh https://<nom-de-domaine>
```

### 9. Vérifier

```bash
bash scripts/smoke_test.sh https://<nom-de-domaine>
```

Le test vérifie les sondes, la connexion, une prédiction, et les refus 401, 403 et 422. Ouvrir ensuite
`https://<nom-de-domaine>/` dans un navigateur, se connecter avec le compte `agent` et classer une
réclamation.

### 10. Planifier les sauvegardes

```bash
bash scripts/backup.sh       # -> backups/AAAAMMJJ-HHMMSS/
crontab -e                   # 0 2 * * * cd /chemin/complaints-ml && bash scripts/backup.sh
```

La sauvegarde couvre la base du registre MLflow, les artefacts (modèles) et les corrections des agents.
Copier régulièrement `backups/` hors du serveur.

## Opérations courantes

### Mettre à jour l'application

```bash
git fetch --tags && git checkout v1.1.0
docker compose -f docker-compose.prod.yml up -d --build --wait
bash scripts/smoke_test.sh https://<nom-de-domaine>
```

### Déployer un nouveau modèle

Refaire les étapes 7 à 9. Si la porte de qualité refuse le modèle, le champion actuel reste en service.

### Revenir au modèle précédent

```bash
docker compose -f docker-compose.prod.yml --profile train run --rm train python -m src.registry status
docker compose -f docker-compose.prod.yml --profile train run --rm train python -m src.registry rollback
bash scripts/reload_model.sh https://<nom-de-domaine>
```

`rollback` sans argument remet la version notée `previous_champion` ; `rollback --to 3` choisit une
version précise. L'API sert l'ancien modèle dès le rechargement, sans redémarrage (moins d'une minute).

### Revenir à la version précédente de l'application

```bash
git checkout complaints-ml-v1.0.0         # tag précédent du projet
IMAGE_TAG=1.0.0 docker compose -f docker-compose.prod.yml up -d --build --wait
bash scripts/smoke_test.sh https://<nom-de-domaine>
```

Durée visée : moins de 10 minutes (critère d'acceptation).

### Restaurer une sauvegarde

```bash
bash scripts/restore.sh backups/AAAAMMJJ-HHMMSS
bash scripts/reload_model.sh https://<nom-de-domaine>
```

### Consulter les journaux

```bash
docker compose -f docker-compose.prod.yml logs -f api      # journaux JSON, un objet par ligne
docker compose -f docker-compose.prod.yml logs api | grep <request_id>
```

## Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| L'API ne démarre pas : « JWT_SECRET_KEY manquant ou trop court » | `.env` absent ou incomplet | `python3 scripts/generate_env.py --prod` |
| `/ready` répond 503 | Aucun modèle `champion` dans le registre | Étapes 7 et 8 ; `python -m src.registry status` |
| La porte de qualité refuse le modèle | F1 sous le seuil ou pas meilleur que le champion | Lire `reports/metrics.json` et la sortie de `promote` ; ne pas forcer |
| Le navigateur signale un certificat non valide | Certificat autosigné | Normal sans domaine ; sinon Let's Encrypt (étape 4) |
| 502 Bad Gateway | L'API ou l'interface ne répond pas encore | `docker compose ... ps` ; attendre l'état `healthy` ; lire les journaux |
| L'interface affiche « Service indisponible » | API arrêtée ou modèle non chargé | Vérifier `/api/ready` |
| 429 en démonstration | Plus de 60 requêtes par minute | Attendre `Retry-After` secondes ; ajuster `RATE_LIMIT_PER_MINUTE` |
| `permission denied` sur `data/` ou `models/` dans le job train | UID différent dans le conteneur | `export UID GID=$(id -g)` avant `docker compose run` |
| MLflow ne démarre pas après une restauration | Droits sur le volume | `restore.sh` remet les droits ; relancer `docker compose up -d` |

## Développement local

```bash
python scripts/generate_env.py         # APP_ENV=dev, MODEL_SOURCE=mlflow
sh scripts/generate_cert.sh
docker compose up -d --build --wait    # API sur 127.0.0.1:8000, interface sur 127.0.0.1:8501, MLflow sur 127.0.0.1:5000
docker compose --profile train run --rm train sh -c "dvc repro --force && python -m src.registry promote"
bash scripts/reload_model.sh https://localhost
```

Sans Docker : `MODEL_SOURCE=local uvicorn api.main:app --reload` (modèle lu dans `models/`), puis
`API_URL=http://localhost:8000 streamlit run ui/app.py`.
