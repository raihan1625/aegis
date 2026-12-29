#!/usr/bin/env bash
# Immutable release deploy — intended for Live VPS as user example-app.
# Reference script for the example-app deployment shipped with this kit;
# adapt pm2 names, DB, and EXAMPLE_APP_* env vars to your own deployment.
#
# Required:
#   APPROVED_SHA=<full git commit on origin/main to ship>
#   Fetch proves that SHA is contained in the fetched main tip before checkout.
#   requirements.txt is installed before migrate so new migrations can import new packages.
#
# Optional:
#   EXAMPLE_APP_RELEASE_ID=CHG-YYYYMMDD-slug  (auto-generated when unset)
#   EXAMPLE_APP_SKIP_RELEASE_PREFLIGHT=true   (local syntax checks only — not production)
#
# Backup override (change packet + future UTC expiry):
#   SKIP_DEPLOY_BACKUP=true  OR  ALLOW_DEPLOY_WITHOUT_BACKUP=true
#   DEPLOY_EXCEPTION_REASON=<non-empty>
#   DEPLOY_EXCEPTION_UNTIL=<UTC ISO-8601, e.g. 2026-10-07T12:00:00Z>
#
# Smoke or post-reload health failure: when the database alembic_version row did not
# change during this deploy, checks out the pre-deploy SHA and reloads PM2.
# A changed database revision stops for the manual runbook.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

fail() { echo "FAIL: $*" >&2; exit 1; }

LOG_DIR="$ROOT/logs/ops"
mkdir -p "$LOG_DIR" "$LOG_DIR/releases"
LOCK_FILE="$LOG_DIR/deploy.lock"
exec 200>"$LOCK_FILE"
if ! flock -n 200; then
  fail "Another deploy holds ${LOCK_FILE} (flock -n)"
fi

if [[ -f "$ROOT/venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT/venv/bin/activate"
fi
export FLASK_APP="${FLASK_APP:-wsgi.py}"

if [[ -x "$ROOT/venv/bin/python" ]]; then
  DEPLOY_PY="$ROOT/venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  DEPLOY_PY="$(command -v python3)"
else
  DEPLOY_PY="$(command -v python || true)"
fi
[[ -n "${DEPLOY_PY:-}" ]] || fail "python not found for release preflight"

_release_py() {
  "$DEPLOY_PY" - "$ROOT" "$@" <<'PY'
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

root = Path(sys.argv[1])
cmd = sys.argv[2]
load_dotenv(root / ".env")


def _dbname() -> str:
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        print("DATABASE_URL unset", file=sys.stderr)
        raise SystemExit(1)
    cleaned = url
    if "://" in cleaned:
        scheme, rest = cleaned.split("://", 1)
        base = scheme.split("+", 1)[0].lower()
        if base in ("postgresql", "postgres"):
            cleaned = f"postgresql://{rest}"
    parsed = urlparse(cleaned)
    return (parsed.path or "").lstrip("/") or ""


def _alembic_head() -> str:
    """Database revision only. Script-directory heads ignore whether migrate ran."""
    from sqlalchemy import create_engine, text

    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        print("DATABASE_URL unset", file=sys.stderr)
        raise SystemExit(1)
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            rows = list(
                conn.execute(text("SELECT version_num FROM alembic_version")).scalars()
            )
    finally:
        engine.dispose()
    if len(rows) != 1:
        print(f"expected one alembic_version row, found {rows!r}", file=sys.stderr)
        raise SystemExit(1)
    revision = rows[0]
    if not isinstance(revision, str) or not revision or any(ch.isspace() for ch in revision):
        print(f"expected one revision id, found {revision!r}", file=sys.stderr)
        raise SystemExit(1)
    return revision


def _exception_ok() -> None:
    reason = (os.environ.get("DEPLOY_EXCEPTION_REASON") or "").strip()
    until_raw = (os.environ.get("DEPLOY_EXCEPTION_UNTIL") or "").strip()
    if not reason:
        print("DEPLOY_EXCEPTION_REASON required for backup override", file=sys.stderr)
        raise SystemExit(1)
    if not until_raw:
        print("DEPLOY_EXCEPTION_UNTIL required for backup override", file=sys.stderr)
        raise SystemExit(1)
    try:
        until = datetime.fromisoformat(until_raw.replace("Z", "+00:00"))
    except ValueError:
        print(f"invalid DEPLOY_EXCEPTION_UNTIL: {until_raw!r}", file=sys.stderr)
        raise SystemExit(1)
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)
    if until <= datetime.now(timezone.utc):
        print(f"DEPLOY_EXCEPTION_UNTIL expired: {until_raw}", file=sys.stderr)
        raise SystemExit(2)


if cmd == "dbname":
    print(_dbname())
elif cmd == "alembic_head":
    print(_alembic_head())
elif cmd == "exception_ok":
    _exception_ok()
else:
    print(f"unknown cmd {cmd!r}", file=sys.stderr)
    raise SystemExit(1)
PY
}

preflight_release() {
  if [[ "${EXAMPLE_APP_SKIP_RELEASE_PREFLIGHT:-}" == "true" ]]; then
    if [[ "$ROOT" == "/var/www/example-app" ]]; then
      fail "EXAMPLE_APP_SKIP_RELEASE_PREFLIGHT is not allowed on Live"
    fi
    echo "WARN: EXAMPLE_APP_SKIP_RELEASE_PREFLIGHT=true (local syntax checks only)"
    return 0
  fi
  if [[ "$(id -u)" -eq 0 ]]; then
    fail "Run as user example-app, not root (root PM2 uses a separate daemon)"
  fi
  if [[ "$(whoami)" != "example-app" ]]; then
    fail "Deploy must run as user example-app (current: $(whoami))"
  fi
  if [[ "$ROOT" != "/var/www/example-app" ]]; then
    fail "Deploy ROOT must be /var/www/example-app (current: $ROOT)"
  fi
  [[ -f "$ROOT/.env" ]] || fail ".env missing under $ROOT"
  local dbname
  dbname="$(_release_py dbname)" || fail "Could not read DATABASE_URL database name"
  if [[ "$dbname" == "example_app_local" ]]; then
    fail "DATABASE_URL must not target example_app_local on Live deploy"
  fi
  if [[ "$dbname" == "example_app_restore_drill" ]]; then
    fail "DATABASE_URL must not target throwaway restore DB"
  fi
  if [[ "$dbname" != "example_app_db" ]]; then
    fail "DATABASE_URL dbname must be example_app_db (got: ${dbname})"
  fi
  echo "OK: preflight user=$(whoami) root=${ROOT} db=${dbname}"
}

assert_backup_exception() {
  if [[ "${SKIP_DEPLOY_BACKUP:-}" == "true" || "${ALLOW_DEPLOY_WITHOUT_BACKUP:-}" == "true" ]]; then
    _release_py exception_ok || fail "Backup override requires valid DEPLOY_EXCEPTION_REASON and future DEPLOY_EXCEPTION_UNTIL (UTC)"
    echo "AUDIT: backup override — reason=${DEPLOY_EXCEPTION_REASON:-<unset>} until=${DEPLOY_EXCEPTION_UNTIL:-<unset>}"
  fi
}

alembic_head() {
  local raw
  raw="$(_release_py alembic_head)" || return 1
  if [[ -z "$raw" || "$raw" == "None" || "$raw" == *$'\n'* || "$raw" =~ [[:space:]] ]]; then
    echo "Alembic head stdout must be one revision id, got: ${raw}" >&2
    return 1
  fi
  printf '%s\n' "$raw"
}

PREVIOUS_SHA="$(git rev-parse HEAD)"
APPROVED_SHA="${APPROVED_SHA:-}"
[[ -n "$APPROVED_SHA" ]] || fail "APPROVED_SHA is required (full commit SHA to deploy)"

SHORT_SHA="$(printf '%.12s' "$APPROVED_SHA")"
RELEASE_ID="${EXAMPLE_APP_RELEASE_ID:-REL-$(date -u +%Y%m%dT%H%M%SZ)-${SHORT_SHA}}"
export EXAMPLE_APP_RELEASE_ID="$RELEASE_ID"
RELEASE_LOG="$LOG_DIR/releases/${RELEASE_ID}.log"

echo "==> Immutable release ${RELEASE_ID}"
echo "    previous_sha=${PREVIOUS_SHA}"
echo "    approved_sha=${APPROVED_SHA}"
preflight_release

echo "==> Checkout approved SHA..."
git fetch origin main
if ! git rev-parse --verify --quiet "${APPROVED_SHA}^{commit}" >/dev/null; then
  fail "APPROVED_SHA is not a commit object: ${APPROVED_SHA}"
fi
APPROVED_FULL="$(git rev-parse --verify "${APPROVED_SHA}^{commit}")"
if [[ "$APPROVED_SHA" != "$APPROVED_FULL" ]]; then
  fail "APPROVED_SHA must be the full commit SHA (got ${APPROVED_SHA}, full is ${APPROVED_FULL})"
fi
FETCHED_MAIN="$(git rev-parse --verify 'FETCH_HEAD^{commit}')"
if ! git merge-base --is-ancestor "$APPROVED_SHA" "$FETCHED_MAIN"; then
  fail "APPROVED_SHA ${APPROVED_SHA} is not on origin/main (${FETCHED_MAIN})"
fi
echo "OK: APPROVED_SHA ${APPROVED_SHA} is on origin/main ${FETCHED_MAIN}"
git checkout --force "$APPROVED_SHA"
CHECKED="$(git rev-parse HEAD)"
if [[ "$CHECKED" != "$APPROVED_SHA" ]]; then
  fail "HEAD is ${CHECKED}, expected APPROVED_SHA=${APPROVED_SHA}"
fi
echo "OK: at approved SHA ${CHECKED}"

ALEMBIC_HEAD_BEFORE="$(alembic_head)" || fail "Could not read database Alembic revision before migrate"
echo "==> Database Alembic revision (before migrate): ${ALEMBIC_HEAD_BEFORE}"

DEPLOY_BACKUP_FILE=""
rollback_release() {
  local trigger="$1"
  local head_after="${2:-}"
  echo "ROLLBACK TRIGGER: ${trigger}" | tee -a "$RELEASE_LOG"
  if [[ -z "$head_after" ]]; then
    head_after="$(alembic_head || echo unknown)"
  fi
  if [[ "$ALEMBIC_HEAD_BEFORE" != "$head_after" ]]; then
    echo "ROLLBACK BLOCKED: database Alembic revision moved (${ALEMBIC_HEAD_BEFORE} -> ${head_after}) — manual runbook" | tee -a "$RELEASE_LOG"
    return 1
  fi
  if [[ -z "$PREVIOUS_SHA" || "$PREVIOUS_SHA" == "$APPROVED_SHA" ]]; then
    echo "ROLLBACK BLOCKED: no distinct previous SHA" | tee -a "$RELEASE_LOG"
    return 1
  fi
  echo "==> Rolling code back to ${PREVIOUS_SHA}..." | tee -a "$RELEASE_LOG"
  git checkout --force "$PREVIOUS_SHA"
  if [[ -f requirements.txt ]]; then
    pip install -r requirements.txt -q || true
  fi
  pm2 reload ecosystem.config.js --update-env
  pm2 save
  echo "ROLLBACK OK: code at $(git rev-parse HEAD); DB unchanged" | tee -a "$RELEASE_LOG"
  return 0
}

assert_backup_exception

echo "==> Pre-migrate DB backup..."
if [[ "${SKIP_DEPLOY_BACKUP:-}" == "true" ]]; then
  echo "SKIP_DEPLOY_BACKUP=true — skipping backup (emergency — documented on packet)"
elif [[ "${ALLOW_DEPLOY_WITHOUT_BACKUP:-}" == "true" ]]; then
  echo "ALLOW_DEPLOY_WITHOUT_BACKUP=true — skipping backup gate (audited override)"
else
  export DEPLOY_BACKUP_REQUIRE_R2=true
  if ./scripts/backup_database.sh; then
    BACKUP_DIR="${BACKUP_LOCAL_DIR:-$ROOT/backups/db}"
    DEPLOY_BACKUP_FILE="$(ls -t "${BACKUP_DIR}"/example_app_*.sql.gz 2>/dev/null | head -n 1 || true)"
    if [[ -z "$DEPLOY_BACKUP_FILE" || ! -f "$DEPLOY_BACKUP_FILE" ]]; then
      fail "Pre-migrate backup finished but no example_app_*.sql.gz found under ${BACKUP_DIR}"
    fi
    echo "==> Backup proof (gzip check-only, no throwaway restore)..."
    if ! "$DEPLOY_PY" "$ROOT/scripts/restore_drill.py" --check-only --file "$DEPLOY_BACKUP_FILE"; then
      fail "Backup proof failed for ${DEPLOY_BACKUP_FILE}"
    fi
    echo "OK: backup proof ${DEPLOY_BACKUP_FILE}"
  else
    fail "Pre-migrate backup FAILED — set ALLOW_DEPLOY_WITHOUT_BACKUP=true with packet exception to override"
  fi
fi

if [[ -f requirements.txt ]]; then
  echo "==> Python dependencies (before migrate)..."
  pip install -r requirements.txt -q
fi

echo "==> Database migrate (safe repair + upgrade)..."
python scripts/safe_db_upgrade.py

ALEMBIC_HEAD_AFTER="$(alembic_head)" || fail "Could not read database Alembic revision after migrate"
echo "==> Database Alembic revision (after migrate): ${ALEMBIC_HEAD_AFTER}"

echo "==> Feature matrix — merge missing registry keys..."
python scripts/seed_feature_matrix_keys.py

echo "==> Reloading ALL PM2 processes (web + Celery workers)..."
pm2 reload ecosystem.config.js --update-env
pm2 save

echo "==> Health check (local gunicorn)..."
sleep 3
HEALTH="$(curl -sf http://127.0.0.1:8000/health | head -c 400 || true)"
if [[ -z "${HEALTH}" ]]; then
  rollback_release "health_check_failed" "$ALEMBIC_HEAD_AFTER" || true
  fail "HEALTH CHECK FAILED — verify nginx proxy_pass http://127.0.0.1:8000;"
fi
echo "${HEALTH}"

echo ""
echo "==> Post-deploy HTTP smoke..."
if ! bash "${ROOT}/scripts/post_deploy_smoke.sh"; then
  rollback_release "post_deploy_smoke_failed" "$ALEMBIC_HEAD_AFTER" || true
  fail "Post-deploy smoke failed (see above)"
fi

echo ""
echo "==> Static sanity (nginx should serve /static/, not Gunicorn)..."
STATIC_HDR="$(curl -sI http://127.0.0.1/static/style.css 2>/dev/null | head -5 || true)"
if echo "${STATIC_HDR}" | grep -qi nginx; then
  echo "OK: static served by nginx"
elif [[ -n "${STATIC_HDR}" ]]; then
  echo "WARN: /static/ may still hit Gunicorn — sync deploy/nginx-example-app.conf"
else
  echo "SKIP: curl localhost/static (nginx not on this host or path differs)"
fi

{
  echo "release_id=${RELEASE_ID}"
  echo "approved_sha=${APPROVED_SHA}"
  echo "previous_sha=${PREVIOUS_SHA}"
  echo "alembic_head_before=${ALEMBIC_HEAD_BEFORE}"
  echo "alembic_head_after=${ALEMBIC_HEAD_AFTER}"
  echo "backup_file=${DEPLOY_BACKUP_FILE:-skipped}"
  echo "finished_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
} >> "$RELEASE_LOG"

echo ""
echo "Deploy OK — release ${RELEASE_ID}"
echo "  pm2 logs example-app --lines 0"
echo "  Look for: [DEBUG-4e8e67] wsgi app ready"
echo ""
echo "Manual (not in this script):"
echo "  nginx sync  → sudo ./scripts/sync-nginx.sh"
echo "  UFW         → one-time on VPS (not here)"
echo "  swap 2GB    → sudo ./scripts/setup-swap.sh  (one-time)"
echo "  Uptime monitor → https://example-app.test/health"
echo "  Post-deploy smoke → automatically run above; manual: bash scripts/post_deploy_smoke.sh"
echo "  Daily DB backup cron → 15 3 * * * (Europe/Berlin) cd $ROOT && ./scripts/backup_database.sh"
echo "  PM2 heartbeat cron   → */5 * * * * cd $ROOT && ./scripts/check_pm2_heartbeat.sh"
echo "  Monthly pip-audit    → 0 5 1 * * cd $ROOT && ./scripts/pip_audit_monthly.sh"
echo "  Ops alerts → MAIL_ADMIN_EMAIL / OPS_ALERT_EMAIL (deduped; Sentry disabled)"
echo "  Immutable release: APPROVED_SHA required; backup override needs DEPLOY_EXCEPTION_* + future DEPLOY_EXCEPTION_UNTIL"
echo "  Smoke/health failure with unchanged Alembic head → git checkout previous SHA + pm2 reload"
