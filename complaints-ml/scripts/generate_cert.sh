#!/usr/bin/env sh
# Certificat auto-signé pour nginx (sans nom de domaine). Avec un domaine, préférer Let's Encrypt :
# voir docs/deploiement.md, étape 7.
#   sh scripts/generate_cert.sh [nom_d_hote]      (par défaut : localhost)
set -eu

HOST="${1:-localhost}"
DIR="$(cd "$(dirname "$0")/.." && pwd)/docker/nginx/certs"
mkdir -p "$DIR"

# Git Bash (Windows) convertit un argument commençant par « / » en chemin Windows :
# « /CN=localhost » deviendrait « C:/Program Files/Git/CN=localhost ». « //CN=... » est laissé tel quel (« /CN=... »).
SUBJ="/CN=$HOST"
case "$(uname -s)" in
  MINGW* | MSYS* | CYGWIN*) SUBJ="/$SUBJ" ;;
esac

openssl_cmd() {
  if command -v openssl >/dev/null 2>&1; then
    openssl "$@"
  else
    # Pas d'openssl sur l'hôte : on utilise un conteneur.
    docker run --rm -v "$DIR:/certs" alpine/openssl "$@"
  fi
}
if command -v openssl >/dev/null 2>&1; then OUT="$DIR"; else OUT="/certs"; fi

openssl_cmd req -x509 -nodes -newkey rsa:2048 -days 365 \
  -keyout "$OUT/privkey.pem" -out "$OUT/fullchain.pem" \
  -subj "$SUBJ" -addext "subjectAltName=DNS:$HOST,DNS:localhost,IP:127.0.0.1"

chmod 644 "$DIR/fullchain.pem" "$DIR/privkey.pem" 2>/dev/null || true
echo "Certificat auto-signé créé dans $DIR pour $HOST (valable 365 jours)."
