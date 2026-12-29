#!/usr/bin/env bash
# Demande à l'API de recharger le modèle champion (après promotion ou retour arrière).
#   bash scripts/reload_model.sh [URL_DE_BASE]        (par défaut : https://localhost)
set -euo pipefail

BASE="${1:-https://localhost}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
set -a; . "$ROOT/.env"; set +a

TOKEN="$(curl -sk -X POST "$BASE/api/v1/auth/token" \
  --data-urlencode "username=$ADMIN_USERNAME" --data-urlencode "password=$ADMIN_PASSWORD" \
  | python3 -c 'import sys, json; print(json.load(sys.stdin)["access_token"])')"
curl -sk -X POST "$BASE/api/v1/admin/reload" -H "Authorization: Bearer $TOKEN" | python3 -m json.tool
