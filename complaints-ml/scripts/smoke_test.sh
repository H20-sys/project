#!/usr/bin/env bash
# Test de fumée de la stack déployée : sondes, connexion, prédiction, contrôles de sécurité.
#   bash scripts/smoke_test.sh [URL_DE_BASE]          (par défaut : https://localhost)
# Identifiants lus dans .env (USER_USERNAME, USER_PASSWORD).
# Code de sortie 0 si tout est vert ; sinon le premier contrôle en échec est affiché.
set -euo pipefail

BASE="${1:-https://localhost}"
API="$BASE/api"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -f "$ROOT/.env" ]; then
  set -a; . "$ROOT/.env"; set +a
fi
: "${USER_USERNAME:?USER_USERNAME manquant}" "${USER_PASSWORD:?USER_PASSWORD manquant}"
CURL=(curl -sk --max-time 15)
# python3 sous Linux ; sous Windows (Git Bash), python3 est souvent un raccourci du Microsoft Store qui ne fait rien.
PYTHON=python3
"$PYTHON" -c "" >/dev/null 2>&1 || PYTHON=python
FAIL=0

check() {  # check <libellé> <code attendu> <code obtenu>
  if [ "$2" = "$3" ]; then echo "OK    $1 ($3)"; else echo "ÉCHEC $1 : attendu $2, obtenu $3"; FAIL=1; fi
}

code() { "${CURL[@]}" -o /dev/null -w '%{http_code}' "$@"; }

# Attente de la disponibilité du modèle (jusqu'à 2 minutes)
for _ in $(seq 1 24); do
  [ "$(code "$API/ready")" = "200" ] && break
  sleep 5
done

check "GET /health" 200 "$(code "$API/health")"
check "GET /ready (modèle chargé)" 200 "$(code "$API/ready")"
check "Interface Streamlit" 200 "$(code "$BASE/")"
check "Swagger UI /api/docs" 200 "$(code "$API/docs")"
check "HTTP redirigé vers HTTPS" 301 "$(code "${BASE/https:/http:}/")"
check "Prédiction sans jeton" 401 "$(code -X POST "$API/v1/predict" -H 'Content-Type: application/json' -d '{"text":"My credit card was charged twice for one purchase."}')"

TOKEN="$("${CURL[@]}" -X POST "$API/v1/auth/token" \
  --data-urlencode "username=$USER_USERNAME" --data-urlencode "password=$USER_PASSWORD" \
  | "$PYTHON" -c 'import sys, json; sys.stdout.write(json.load(sys.stdin).get("access_token", ""))')"
if [ -z "$TOKEN" ]; then echo "ÉCHEC connexion : pas de jeton"; exit 1; fi
echo "OK    connexion (jeton obtenu)"

RESPONSE="$("${CURL[@]}" -X POST "$API/v1/predict" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"text":"The debt collector keeps calling me at work about a debt I already paid."}')"
LABEL="$(echo "$RESPONSE" | "$PYTHON" -c 'import sys, json; d = json.load(sys.stdin); sys.stdout.write(d["label"] if len(d["top3"]) == 3 else "")')"
check "Prédiction (recouvrement)" debt_collection "$LABEL"
check "Texte trop court" 422 "$(code -X POST "$API/v1/predict" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"text":"short"}')"
check "Route admin avec rôle user" 403 "$(code -X POST "$API/v1/admin/reload" -H "Authorization: Bearer $TOKEN")"

exit $FAIL
