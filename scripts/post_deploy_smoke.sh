#!/usr/bin/env bash
# Post-deploy smoke — enterprise workflow §7 (HTTP subset only).
# Reference script for the example-app deployment shipped with this kit.
# Automatically invoked by redeploy after a successful PM2 reload. It is also
# safe to run manually for an additional HTTP-only verification.
#
#   bash scripts/post_deploy_smoke.sh
#   BASE_URL=http://127.0.0.1:8000 bash scripts/post_deploy_smoke.sh
#
# Exit 1 when /health is not HTTP 200, or when a matrix-version signal
# exists but is not an integer. Does not open a database connection; may
# source .env for BASE_URL / ops vars when not already exported.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Live: load ops vars from .env when not already exported (no secrets printed).
if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

BASE_URL="${BASE_URL:-http://127.0.0.1:8000}"
BASE_URL="${BASE_URL%/}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

fail() { echo "FAIL: $*" >&2; exit 1; }
ok() { echo "OK: $*"; }

if [[ -x "$ROOT/venv/bin/python" ]]; then
  SMOKE_PY="$ROOT/venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  SMOKE_PY="$(command -v python3)"
else
  SMOKE_PY="$(command -v python || true)"
fi

echo "== example-app post-deploy smoke =="
echo "BASE_URL=${BASE_URL}"
if [[ -n "${EXAMPLE_APP_RELEASE_ID:-}" ]]; then
  echo "EXAMPLE_APP_RELEASE_ID=${EXAMPLE_APP_RELEASE_ID}"
fi

HEALTH_BODY="${TMP_DIR}/health.body"
HEALTH_HDR="${TMP_DIR}/health.hdr"
HEALTH_CODE="$(curl -sS --max-time 20 -D "$HEALTH_HDR" -o "$HEALTH_BODY" -w '%{http_code}' \
  "${BASE_URL}/health" || true)"
if [[ "${HEALTH_CODE}" != "200" ]]; then
  fail "/health HTTP ${HEALTH_CODE:-000} (expected 200)"
fi
if ! grep -Eq '"status"[[:space:]]*:[[:space:]]*"healthy"' "$HEALTH_BODY"; then
  fail "/health HTTP 200 but status is not healthy"
fi
ok "/health 200 healthy"
if grep -Eiq 'traceback|exception|password|secret|token' "$HEALTH_BODY"; then
  fail "/health body must not leak exception or secret-like text"
fi

# Optional matrix version: response header if one is set, else the public API.
MATRIX_HEADER="$(grep -Ei '^(X-Matrix-Version|X-Feature-Matrix-Version|X-Feature-Control-Version):' \
  "$HEALTH_HDR" | head -n 1 || true)"
if [[ -n "${MATRIX_HEADER}" ]]; then
  VALUE="$(printf '%s' "$MATRIX_HEADER" | awk -F': *' '{print $2}' | tr -d '\r' | awk '{print $1}')"
  if [[ ! "${VALUE}" =~ ^[0-9]+$ ]]; then
    fail "matrix version header is not an integer (${MATRIX_HEADER})"
  fi
  ok "matrix version header ${VALUE}"
else
  MATRIX_BODY="${TMP_DIR}/matrix.body"
  MATRIX_CODE="$(curl -sS --max-time 20 -o "$MATRIX_BODY" -w '%{http_code}' \
    "${BASE_URL}/api/landing-plans?version_only=1" || true)"
  if [[ "${MATRIX_CODE}" == "404" ]]; then
    echo "SKIP: matrix version API not present (HTTP 404)"
  elif [[ "${MATRIX_CODE}" != "200" ]]; then
    fail "matrix version API HTTP ${MATRIX_CODE:-000} (expected 200 or 404)"
  elif ! grep -Eq '"matrix_version"[[:space:]]*:[[:space:]]*[0-9]+' "$MATRIX_BODY"; then
    fail "matrix version API HTTP 200 but matrix_version missing"
  else
    ok "matrix_version present"
  fi
fi

if [[ "${SKIP_PM2_SMOKE:-}" != "true" ]] && command -v pm2 >/dev/null 2>&1; then
  BEAT_COUNT="$(pm2 jlist 2>/dev/null | "$SMOKE_PY" -c "import json,sys; d=json.load(sys.stdin); print(sum(1 for p in d if (p or {}).get('name')=='celery-beat' and ((p or {}).get('pm2_env') or {}).get('status')=='online'))" 2>/dev/null || echo 0)"
  if [[ "${BEAT_COUNT}" != "1" ]]; then
    fail "expected exactly 1 online celery-beat in PM2 (found ${BEAT_COUNT:-0})"
  fi
  ok "PM2 celery-beat online (count=1)"
  for proc in example-app worker-fast worker-heavy-ai celery-beat; do
    ST="$(pm2 jlist 2>/dev/null | "$SMOKE_PY" -c "import json,sys; d=json.load(sys.stdin); print(next(((x.get('pm2_env')or{}).get('status','missing') for x in d if (x or {}).get('name')=='$proc'), 'missing'))" 2>/dev/null || echo missing)"
    if [[ "$ST" != "online" ]]; then
      fail "PM2 $proc status=$ST (expected online)"
    fi
  done
  ok "PM2 required processes online"
else
  echo "SKIP: PM2 smoke (pm2 missing or SKIP_PM2_SMOKE=true)"
fi

if [[ -n "${OPS_READINESS_TOKEN:-}" ]]; then
  READINESS_CODE="$(curl -sS --max-time 25 -o "${TMP_DIR}/readiness.body" -w '%{http_code}' \
    -H "X-Ops-Token: ${OPS_READINESS_TOKEN}" \
    "${BASE_URL}/internal/ops/readiness" || true)"
  if [[ "${READINESS_CODE}" != "200" ]]; then
    fail "internal readiness HTTP ${READINESS_CODE:-000} (expected 200 when token configured)"
  fi
  if ! grep -Eq '"ready"[[:space:]]*:[[:space:]]*true' "$TMP_DIR/readiness.body"; then
    fail "internal readiness HTTP 200 but ready is not true"
  fi
  ok "internal /internal/ops/readiness ready=true"
else
  echo "SKIP: OPS_READINESS_TOKEN unset — run: python scripts/setup_ops_readiness_token.py"
fi

if [[ -n "${VERIFY_TOKEN:-}" ]]; then
  CHALLENGE="example_app_smoke_$(date +%s)"
  WH_CODE="$(curl -sS --max-time 20 -o "${TMP_DIR}/webhook.body" -w '%{http_code}' \
    "${BASE_URL}/webhook?hub.mode=subscribe&hub.verify_token=${VERIFY_TOKEN}&hub.challenge=${CHALLENGE}" || true)"
  if [[ "${WH_CODE}" != "200" ]]; then
    fail "Meta webhook verify GET HTTP ${WH_CODE:-000} (expected 200)"
  fi
  if [[ "$(cat "${TMP_DIR}/webhook.body")" != "${CHALLENGE}" ]]; then
    fail "webhook verify challenge mismatch"
  fi
  ok "Meta webhook verify GET (hub.mode=subscribe)"
else
  echo "SKIP: VERIFY_TOKEN unset — webhook verify not checked"
fi

ADMIN_CODE="$(curl -sS --max-time 20 -o /dev/null -w '%{http_code}' "${BASE_URL}/admin" || true)"
if [[ "${ADMIN_CODE}" =~ ^(302|401|403)$ ]]; then
  ok "/admin gated (${ADMIN_CODE})"
elif [[ "${ADMIN_CODE}" == "200" ]]; then
  ok "/admin reachable (session may exist)"
else
  fail "/admin HTTP ${ADMIN_CODE:-000} (expected 302/401/403 or 200)"
fi

if [[ -f "$ROOT/static/js/example-app-socket.js" ]]; then
  if grep -Fq "transports: ['polling']" "$ROOT/static/js/example-app-socket.js" \
    && grep -Fq "upgrade: false" "$ROOT/static/js/example-app-socket.js"; then
    ok "Socket.IO client polling-only"
  else
    fail "example-app-socket.js must use polling-only transports (transports + upgrade: false)"
  fi
else
  echo "SKIP: static/js/example-app-socket.js not found"
fi

if [[ -n "$SMOKE_PY" ]] && command -v pm2 >/dev/null 2>&1; then
  if "$SMOKE_PY" "$ROOT/scripts/ops_smoke_celery_lanes.py"; then
    ok "Celery lane task registration"
  else
    fail "Celery lane smoke failed (see ops_smoke_celery_lanes.py)"
  fi
else
  echo "SKIP: Celery lane smoke (venv python or pm2 missing)"
fi

echo "Smoke OK"
