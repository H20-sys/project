#!/usr/bin/env bash
# Restauration d'une sauvegarde produite par scripts/backup.sh.
#   bash scripts/restore.sh backups/AAAAMMJJ-HHMMSS
# Arrête l'API et MLflow pendant la restauration, puis redémarre la stack.
set -euo pipefail

SRC="${1:?usage : restore.sh <dossier de sauvegarde>}"
SRC="$(cd "$SRC" && pwd)"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE=(docker compose -f "$ROOT/docker-compose.prod.yml")
PROJECT="complaints-ml"
set -a; . "$ROOT/.env"; set +a

"${COMPOSE[@]}" stop api ui mlflow

echo "Base PostgreSQL"
gunzip -c "$SRC/postgres.sql.gz" | "${COMPOSE[@]}" exec -T postgres psql -q -U "${POSTGRES_USER:-mlflow}" -d "${POSTGRES_DB:-mlflow}"

for volume in mlartifacts feedback; do
  if [ -f "$SRC/${volume}.tar.gz" ]; then
    echo "Volume $volume"
    docker run --rm -v "${PROJECT}_${volume}:/data" -v "$SRC:/backup:ro" alpine:3.22 \
      sh -c "rm -rf /data/* && tar xzf /backup/${volume}.tar.gz -C /data && chown -R 10001:10001 /data"
  fi
done

"${COMPOSE[@]}" up -d
echo "Restauration terminée depuis $SRC"
