#!/usr/bin/env bash
# Sauvegarde : base PostgreSQL de MLflow, artefacts MLflow (modèles) et corrections des agents.
#   bash scripts/backup.sh                    -> backups/AAAAMMJJ-HHMMSS/
# Restauration : bash scripts/restore.sh backups/AAAAMMJJ-HHMMSS
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE=(docker compose -f "$ROOT/docker-compose.prod.yml")
PROJECT="complaints-ml"
DEST="$ROOT/backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$DEST"
set -a; . "$ROOT/.env"; set +a

echo "1/3 Base PostgreSQL"
"${COMPOSE[@]}" exec -T postgres pg_dump -U "${POSTGRES_USER:-mlflow}" -d "${POSTGRES_DB:-mlflow}" --clean --if-exists \
  | gzip > "$DEST/postgres.sql.gz"

for volume in mlartifacts feedback; do
  echo "Volume $volume"
  docker run --rm -v "${PROJECT}_${volume}:/data:ro" -v "$DEST:/backup" alpine:3.22 \
    tar czf "/backup/${volume}.tar.gz" -C /data .
done

ls -lh "$DEST"
echo "Sauvegarde terminée : $DEST"
