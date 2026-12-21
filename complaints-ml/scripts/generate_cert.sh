#!/usr/bin/env sh
# Certificat auto-signé pour nginx (sans nom de domaine). Avec un domaine, préférer Let's Encrypt :
# voir docs/deploiement.md, étape 7.
#   sh scripts/generate_cert.sh [nom_d_hote]      (par défaut : localhost)
set -eu

HOST="${1:-localhost}"
DIR="$(cd "$(dirname "$0")/.." && pwd)/docker/nginx/certs"
mkdir -p "$DIR"

if command -v openssl >/dev/null 2>&1; then
  OPENSSL="openssl"
  OUT="$DIR"
else
  # Pas d'openssl sur l'hôte (Windows) : on utilise un conteneur.
  OPENSSL="docker run --rm -v $DIR:/certs alpine/openssl"
  OUT="/certs"
fi

$OPENSSL req -x509 -nodes -newkey rsa:2048 -days 365 \
  -keyout "$OUT/privkey.pem" -out "$OUT/fullchain.pem" \
  -subj "/CN=$HOST" -addext "subjectAltName=DNS:$HOST,DNS:localhost,IP:127.0.0.1"

chmod 644 "$DIR/fullchain.pem" "$DIR/privkey.pem" 2>/dev/null || true
echo "Certificat auto-signé créé dans $DIR pour $HOST (valable 365 jours)."
