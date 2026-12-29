# Live VPS ops — example-app deployment (Cursor SSH)

Use this file when the workspace is **`/var/www/example-app`** (the VPS).  
Do **not** rewrite `.cursorrules` on live. Shared architecture stays in git; this doc is the live playbook.

If Cursor SSH is on live, tell it: *follow `docs/cursorrules-live-ops.md`.*

**Cursor on Live:** default **Plan** (or Ask) — not open-ended Agent writes. Use **two windows** (Local code vs Live terminal) when both are needed. Do not leave **unattended Agent** on Live with auto-approve for file edits. Owner short commands (`health`, `log`, `incident`, `redeploy`) → agent runs **allowlisted terminal only** as `example-app`; **fix** / **incident** → Evidence Pack + Local implement plan (never Live patch). Vocab: `.cursor/rules/aegis-short-command.mdc`. Skill: `.cursor/skills/aegis-live-incident/SKILL.md`.

---

## Live incident (terminal → Local fix plan)

Goal: Live Agent finds the issue from **current** status/logs, then hands a filled Evidence Pack + Local file list to the Local window. Code stays on `E:\example-app`.

### Allowlisted terminal (as `example-app`)

Cursor Live Agent shell is **default-deny** (`.cursor/hooks/before_shell.py`). Commands must match this list (or the hook denies). Prefer one-shot `sudo -u example-app pm2 …` from Agent (not bare `pm2`). Read-only pm2 only: `status` / `logs` / `describe` / `monit` — not `restart` / `reload` / `start` / `stop` / `delete`.

Runtime note (verified 2026-12-01): bare `pm2` is **denied** on Cursor, but on the **Devin** runtime `devin_adapter.py` auto-rewrites it to `sudo -u example-app pm2` instead of denying (`updatedInput`, commit `658d0912`). Both keep root's PM2 daemon unreachable — a bare-`pm2` success showing the example-app daemon is by-design, not a hook gap.

Hooks need `python` on PATH (same as Local `hooks.json`). If missing: `sudo ln -sf "$(command -v python3)" /usr/local/bin/python` (ops shim; not a tracked file).

```bash
sudo -u example-app -i
cd /var/www/example-app

# From Agent, use: sudo -u example-app pm2 …
pm2 status
pm2 describe example-app
pm2 logs example-app --lines 80 --nostream
pm2 logs worker-fast --lines 80 --nostream
pm2 logs worker-heavy-ai --lines 40 --nostream

curl -sf http://127.0.0.1:8000/health
curl -sf https://example-app.test/health

git status
git rev-parse HEAD
git log -1 --oneline

# only when diagnosing queues (do not paste REDIS/CELERY URLs into chat)
# celery -A app.celery_app inspect active
# celery -A app.celery_app inspect reserved
```

Also OK when the owner names them: `bash scripts/post_deploy_smoke.sh`, `bash scripts/verify_ops_foundation.sh`, `python scripts/diagnose_celery_worker_fast.py`, `git restore <tracked path>` for pull unblock, and `APPROVED_SHA=<full SHA> bash scripts/redeploy.sh` when the owner supplies the SHA (hook asks before redeploy).

### Denied on Live (Agent)

- Any edit to tracked files; `git add` / `commit` / `push`
- `flask db migrate` / bare `flask db upgrade`; ad-hoc SQL / `flask shell` payment patches
- `npm run build:css`; root-shell `pm2`
- Reading `.env` into chat; `@.env`; printing tokens/secrets

### Copy-paste — open Live Agent with this

```text
Live incident — terminal only.

Follow docs/cursorrules-live-ops.md § Live incident and .cursor/skills/aegis-live-incident/SKILL.md.
Path is /var/www/example-app. PROCEED=no for tracked writes.
Run allowlisted commands as sudo -u example-app only. Never root pm2. Never cat .env.
1) Capture current status (pm2, /health, relevant logs).
2) Fill a FULL Evidence Pack (docs/evidence-pack-template.md).
3) List Local files for the fix. Give NEXT CHAT copy-paste for Local proceed.
4) STOP — no Live patch, no commit, no redeploy unless I name APPROVED_SHA.
```

### After the pack

1. Paste the pack into a **Local** Cursor chat on `E:\example-app`.
2. Owner: `proceed local …` (one phase) → implement/test there.
3. `git push origin main` → Live redeploy with that SHA when ready.

---

## Golden rules

1. Live is **pull-only**. Never `git commit` on the VPS.
2. Never edit tracked files on live (`.cursorrules`, `requirements.txt`, app code, `scripts/redeploy.sh`, docs). That blocks `git pull`.
3. Run app/PM2/git as user **`example-app`**, not `root`. `pm2` from a root shell talks to root's own daemon and can start a **second copy** of `example-app` and the workers beside the `example-app` processes. Always `sudo -u example-app -i` (or `sudo -u example-app pm2 ...`) before any `pm2` or `redeploy.sh`.
4. Canonical deploy: `APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh`. Every Live run requires that full SHA.
5. Ignored runtime files are OK to leave: `broadcast_config.json`, `shop_limits_backup.json`, `venv/`, `celerybeat-schedule`, `app/static/`, `static/exports/`, `*.log`. Do not `git restore` those JSON files. Before pulling the commit that untracks them, copy both to `logs/ops/runtime-json/`.

Code, migrations, Tailwind CSS, and `.cursorrules` changes happen on **local** `E:\example-app` → `git push origin main` → then this script.

---

## Standard deploy

```bash
sudo -u example-app -i
cd /var/www/example-app
APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh
```

`redeploy.sh` fetches `origin/main`, refuses `APPROVED_SHA` unless that full commit is contained in the fetched main tip, checks it out, and stops when `HEAD` is a different commit. Then: pre-migrate backup → `pip install -r requirements.txt` → `python scripts/safe_db_upgrade.py` → `pm2 reload ecosystem.config.js --update-env` → `/health` → `bash scripts/post_deploy_smoke.sh`. If `/health` or smoke fails while the database Alembic revision is unchanged, the script checks out the previous SHA and reloads PM2. A changed revision stops for the manual runbook.

Pass the full 40-character SHA from `git rev-parse`. The script proves it is on the fetched main tip, then compares it to `git rev-parse HEAD`.

Never `git pull` then `pm2 restart` without this script — that can keep old code.

Backup override (the change packet records the same reason and until):

```bash
APPROVED_SHA=<full commit SHA on origin/main> \
ALLOW_DEPLOY_WITHOUT_BACKUP=true \
DEPLOY_EXCEPTION_REASON="<packet reason>" \
DEPLOY_EXCEPTION_UNTIL=2026-10-07T12:00:00Z \
bash scripts/redeploy.sh
```

`SKIP_DEPLOY_BACKUP=true` uses the same `DEPLOY_EXCEPTION_REASON` and future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601). Missing, invalid, or past expiry stops deploy. The script logs the reason and until.

---

## If `git pull` is blocked (dirty tracked files)

Restore **only GitHub-owned files**. Do not restore live runtime JSON unless you intend to lose VPS-side edits.

```bash
cd /var/www/example-app
git restore .cursorrules requirements.txt \
  <tracked paths named in the git error>
# add any other tracked path git names in the error

sed -i 's/\r$//' scripts/redeploy.sh
chmod +x scripts/redeploy.sh
APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh
```

If `./scripts/redeploy.sh` says **command not found**: use `APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh` (CRLF shebang or missing `+x`).

---

## Database (live only)

- DB: `example_app_db` · container: `example_app_pgvector_db` · user: `example_app_admin`
- **Never** `flask db upgrade` alone on production. Always `python scripts/safe_db_upgrade.py` (repairs bad `alembic_version` rows, then upgrades to head).
- Stuck EPS / pending recharge: use `python scripts/admin_payment_resolve.py` (inspect → dry-run → `--apply`); do not ad-hoc SQL or one-off `flask shell` payment patches.
- Do not run live migrate against local `example_app_local`.

### Postgres version + recreate recipe (pg16)

**Version floor:** `pgvector/pgvector:pg16` — rehearsal digest `sha256:0dd3149a06e4…` (2026-11-02, restore/alembic/data all green). Local + CI already run pg16; Live was the drifted node (`ankane/pgvector`, pg15.4, anonymous volume, pgvector 0.5.1). Keep all three aligned — image bumps go through this runbook only. Plan: reference deployment change `CHG-20261102-pg16-migration` (upstream archive — not shipped).

**Cutover (maintenance window, as `example-app`)** — same-port swap, no `.env` change:

1. Fresh backup + proof: `scripts/backup_database.sh` → `python scripts/restore_drill.py --check-only`
2. Drain: watch worker queues empty, then `pm2 stop example-app worker-fast worker-heavy-ai celery-beat`
3. Snapshot the old container's anonymous volume (or `docker commit` it) — rollback needs it
4. `docker stop example_app_pgvector_db` and **rename** (`docker rename example_app_pgvector_db example_app_pgvector_db_pg15`) — do not delete; it is the ≥7-day rollback copy
5. Recreate on the pinned image with a **named** volume:
   `docker run -d --name example_app_pgvector_db --restart unless-stopped -e POSTGRES_USER=example_app_admin -e POSTGRES_PASSWORD=<from .env> -e POSTGRES_DB=example_app_db -p 127.0.0.1:5432:5432 -v example_app_pgdata:/var/lib/postgresql/data pgvector/pgvector:pg16`
6. Restore the latest dump; then verify: `CREATE EXTENSION IF NOT EXISTS vector`; `SELECT extversion FROM pg_extension WHERE extname='vector'` → `0.8.7`; `alembic_version` = repo head at cutover (the repo head revision at cutover)
7. Row-count spot-check on `user` (**singular — `users` does not exist**), `user_wallets`, `payment_histories` vs the pre-stop snapshot
8. `pm2 start` the stack → `curl -sf http://127.0.0.1:8000/health` → login smoke → one AI inbox reply → **vector search smoke — mandatory** (pgvector 0.5.1→0.8.7 can change HNSW/recall behavior; this is the one axis the rehearsal could not prove)
9. Rollback if anything fails: stop the pg16 container → `docker rename`/start the old pg15 container on the same port → `pm2 start` — no writes were taken while the app was down

Parked rehearsal container `example_app_pg16_rehearsal` may still be on the box (stopped) — restart it for extra row-count evidence, or remove it during the next cleanup window.

---

## PM2

| Process | Role |
|---------|------|
| `example-app` | Gunicorn gthread, 1 worker × 12 threads, `127.0.0.1:8000` |
| `worker-fast` | `-n worker-fast@%h` · `-Q celery,default`, concurrency 4 |
| `worker-heavy-ai` | `-n worker-heavy-ai@%h` · `-Q ai_tasks`, concurrency 1 |
| `celery-beat` | Single Beat — schedules in `app/__init__.py` |

Run these only after `sudo -u example-app -i`. A root shell `pm2` is a different daemon and can duplicate the processes below.

```bash
pm2 status
pm2 logs example-app --lines 50
curl -sf http://127.0.0.1:8000/health
```

Health must be 200. nginx reverse-proxies `:8000`. Static should be `location /static/` (not Gunicorn). Reference: `deploy/nginx-example-app.conf` — sync manually, not via `redeploy.sh`.

---

## Live `.env` (do not commit)

Keep production values on the VPS only. Typical flags after Tailwind deploy: `USE_TAILWIND_BUILD=true`, `FLASK_ENV=production`.  
Sentry SDK is removed. Use **Ops Guard** instead: deduped email/Telegram via `MAIL_ADMIN_EMAIL` or `OPS_ALERT_EMAIL` (`OPS_ALERT_DEDUP_SECONDS=300`). Daily DB backup: `scripts/backup_database.sh` (cron). Monthly restore check: `scripts/restore_drill.sh --check-only`. **`redeploy.sh` aborts on backup failure.** Override with `ALLOW_DEPLOY_WITHOUT_BACKUP=true` or `SKIP_DEPLOY_BACKUP=true`, plus `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601). See Standard deploy. Internal readiness: `OPS_READINESS_TOKEN` (≥16 chars) — generate with `python scripts/setup_ops_readiness_token.py`. Worker diagnose: `python scripts/diagnose_celery_worker_fast.py`. Unused `SENTRY_*` in `.env` may be deleted. Incident playbook: `docs/incident-runbook.md`.

---

## Checklist after deploy

1. `bash scripts/post_deploy_smoke.sh` (local gunicorn `/health` → 200; matrix version when the public API or header exists)
2. `https://example-app.test/health` → 200
3. Dashboard layout (`tailwind.min.css`)
4. `/ai_ads_control` Socket dot Live (`upgrades: []`)
5. No continuous Socket.IO 400 loop in `pm2 logs`

## Ops foundation (one-time / after cron changes)

```bash
cd /var/www/example-app
bash scripts/install_ops_crontab.sh          # backup, heartbeat, restore drill, pip-audit
bash scripts/verify_ops_foundation.sh --with-backup --fire-alert
```

Confirm UptimeRobot (or similar) pings `https://example-app.test/health`. Then hand off to product work.

---

## What live Cursor must not do

- Edit `.cursorrules` or any other tracked file “to make live rules”
- `git add` / `git commit` / `git push` from `/var/www/example-app`
- `flask db migrate` on live
- `npm run build:css` on live (CSS is committed from local)

Local does the code. Live checks out the approved SHA and reloads.
