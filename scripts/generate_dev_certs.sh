#!/usr/bin/env bash
# Generate a self-signed TLS certificate for the prototype proxy (not committed).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CERT_DIR="$ROOT/deploy/certs"
mkdir -p "$CERT_DIR"
if [[ -f "$CERT_DIR/cert.pem" && -f "$CERT_DIR/key.pem" ]]; then
  echo "Certificates already exist in $CERT_DIR"
  exit 0
fi
openssl req -x509 -newkey rsa:2048 \
  -keyout "$CERT_DIR/key.pem" \
  -out "$CERT_DIR/cert.pem" \
  -days 365 -nodes \
  -subj "/CN=localhost"
chmod 600 "$CERT_DIR/key.pem" "$CERT_DIR/cert.pem"
echo "Wrote $CERT_DIR/cert.pem and key.pem"
