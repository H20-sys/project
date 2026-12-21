#!/usr/bin/env bash
# Demande à l'API de recharger le modèle champion (après promotion ou retour arrière).
#   bash scripts/reload_model.sh [URL_DE_BASE]        (par défaut : https://localhost)
set -euo pipefail

BASE="${1:-https://localhost}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
set -a; . "$ROOT/.env"; set +a
# python3 sous Linux ; sous Windows (Git Bash), python3 est souvent un raccourci du Microsoft Store qui ne fait rien.
PYTHON=python3
"$PYTHON" -c "" >/dev/null 2>&1 || PYTHON=python

TOKEN="$(curl -sk -X POST "$BASE/api/v1/auth/token" \
  --data-urlencode "username=$ADMIN_USERNAME" --data-urlencode "password=$ADMIN_PASSWORD" \
  | "$PYTHON" -c 'import sys, json; sys.stdout.write(json.load(sys.stdin)["access_token"])')"
curl -sk -X POST "$BASE/api/v1/admin/reload" -H "Authorization: Bearer $TOKEN" | "$PYTHON" -m json.tool
