#!/usr/bin/env bash
# Nur Entwicklung: Keycloak und authentik starten, warten, Testkonten anlegen.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .ca/root.key ]; then
  mkdir -p .ca && chmod 700 .ca
  openssl ecparam -name prime256v1 -genkey -noout -out .ca/root.key
  openssl req -x509 -new -key .ca/root.key -sha256 -days 365 -out .ca/root.crt \
    -subj "/CN=JF-Manager dev-sso (nur lokal)" \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" 2>/dev/null
fi

if [ ! -f .ca/jf.env ]; then
  python3 - >.ca/jf.env <<'PY'
import base64, secrets
print("DJANGO_SECRET_KEY=" + secrets.token_urlsafe(50))
print("FIELD_ENCRYPTION_KEY=" + base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())
PY
fi

# --app: zusätzlich JF-Manager aus dem Arbeitsstand bauen und starten.
if [ "${1:-}" = "--app" ]; then
  (cd ../../frontend && { [ -d node_modules ] || npm ci --no-audit --no-fund; } && npm run build-only) >.ca/frontend.log 2>&1 \
    || { tail -20 .ca/frontend.log >&2; exit 1; }
  docker compose --profile app up -d --build
else
  docker compose up -d
fi

wait_for() { # Name, URL
  local host; host=$(printf '%s' "$2" | cut -d/ -f3)
  for _ in $(seq 1 150); do
    if curl -fsS -o /dev/null --max-time 5 --cacert .ca/root.crt --resolve "$host:443:127.0.0.1" "$2" 2>/dev/null; then
      echo "$1 bereit"; return 0
    fi
    sleep 2
  done
  echo "$1 antwortet nicht: docker compose -f dev/sso/compose.yml logs" >&2; return 1
}
wait_for Keycloak https://keycloak.localhost/realms/jf-dev/.well-known/openid-configuration
wait_for authentik https://authentik.localhost/-/health/ready/

# Bei jedem Start: Blueprint-Änderungen übernehmen, fehlende Konten ergänzen.
# Standard-Flows und Signaturschlüssel legt der Worker beim ersten Start erst nach und nach an.
for try in $(seq 1 30); do
  docker compose exec -T authentik-worker ak apply_blueprint custom/jf-dev.yaml >.ca/blueprint.log 2>&1 && break
  [ "$try" = 30 ] && { tail -20 .ca/blueprint.log >&2; exit 1; }
  sleep 4
done
docker compose exec -T -e JF_PASSWORD=nur-dev-passwort -e JF_OTP=JFDEVOTPSECRET012345 -e JF_USERS='[
  {"username":"ak.admin","otp":true,"groups":["jf-admin"]},
  {"username":"ak.jugendwart","otp":true,"groups":["jf-jugendwart","jf-wache1"]},
  {"username":"ak.betreuer","otp":false,"groups":["jf-wache1"]},
  {"username":"ak.inventar","otp":false,"groups":["jf-wache2"]}]' \
  authentik-worker ak shell -c "$(cat scripts/authentik_users.py)" >.ca/users.log 2>&1 \
  || { tail -5 .ca/users.log >&2; exit 1; }
wait_for "authentik-Anwendung" https://authentik.localhost/application/o/jf-manager/.well-known/openid-configuration
[ "${1:-}" != "--app" ] || wait_for JF-Manager https://jf.localhost/api/v1/auth/session/
