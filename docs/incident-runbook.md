# example-app — Incident Runbook (1 page)

**Audience:** you on the Live VPS (SSH) (`/var/www/example-app`). Goal: see → contain → recover in **<15 min**.

---

## 0. First 60 seconds

Do not run `pm2` as root. That starts root's PM2 daemon and can create a second copy of the app and workers. Become `example-app` first:

```bash
sudo -u example-app -i
cd /var/www/example-app
pm2 status
curl -sf http://127.0.0.1:8000/health || echo HEALTH_FAIL
pm2 logs example-app --lines 80 --nostream
```

Check Ops Guard email / Telegram (`OPS_ALERT_EMAIL` / devops bot).

---

## 1. App / health down

| Symptom | Action |
|---------|--------|
| `/health` ≠ 200 | `pm2 logs example-app --lines 100` → fix `.env` / DB / Redis |
| After deploy | `APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh` (checkout that SHA, pre-migrate backup, safe migrate, reload) |
| Backup override | On that same command: `ALLOW_DEPLOY_WITHOUT_BACKUP=true` or `SKIP_DEPLOY_BACKUP=true`, plus non-empty `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601). Missing, invalid, or past expiry stops deploy. |
| Dirty git blocks checkout | `git restore` **tracked** files only, then the same `APPROVED_SHA` command (see `docs/cursorrules-live-ops.md`) |
| nginx 502 | `sudo nginx -t && sudo systemctl reload nginx`; confirm Gunicorn on `:8000` |

**Kill switch (AI pause):** Admin → System Control, or Redis `GLOBAL_API_PAUSE=true`.

---

## 2. Webhooks silent / Meta replies stuck

1. Confirm `worker-fast` is online (`pm2 status`).
2. Dead-letter: Redis list `webhook_dead_letter` (Beat alerts every 5 min if depth ≥ 1).
3. Meta queue: Head AI / `meta_orchestrator` depth; wait for `meta-global-queue-drain`.
4. Signature / verify: live `.env` `VERIFY_TOKEN` + `META_APP_SECRET` match Meta Console.

---

## 3. AI cost spike

- Alert: Celery Beat `ops_ai_daily_cost_check` (hourly) when spend ≥ `AI_DAILY_COST_USD_THRESHOLD` (default **$25**).
- Contain: pause system (kill switch) or tighten Feature Control matrix → **Publish Live**.
- Inspect top workspaces in the alert body; check OmniAds / Studio / chat loops.

---

## 4. Admin compromise suspicion

- Failed privileged login → Ops alert `Admin login FAILED` + row in `admin_audit_logs`.
- Success login also alerts (`Admin login success`) — confirm IP is yours.
- Rotate admin password; review recent `admin_audit_logs` for `feature_matrix_publish` / `wallet_manual_fund`.
- Rate limits (defaults): login IP **8/min**, email **5/min**, admin POST **20/min**.

### Admin TOTP (2FA)

Privileged logins (`is_admin`, `main_admin`, and the platform-master flag) require an authenticator code after password: `/login` seeds `session['totp_pending']` (300 s) → `/login/totp` verifies → only then is the session created. Unenrolled admins are forced through `/totp/setup` at login; that enrollment completes the pending login. Verified time-steps are claimed in Redis (`admin_totp:used:<uid>:<counter>`, 90 s) so a sniffed code cannot be replayed; 5 bad codes in 300 s (`admin_totp:fail:<uid>`) voids the pending login — re-enter password to retry.

- Device lost → **email recovery** link on `/login/totp` (account-email OTP, 10 min, max 5 tries) **or** owner SSH: `python scripts/disable_admin_totp.py --email <admin> --reason "…"` (audit row + forced alert).
- Alerts: `Admin TOTP enrolled` · `Admin TOTP disabled (self)` · `Admin TOTP DISABLED via email recovery` · `Admin TOTP disabled via CLI script` · `Admin TOTP recovery OTP sent` — every disable/recovery is forced-alerted; `admin_totp_*` rows land in `admin_audit_logs`.
- Recovery hinges on the account mailbox — treat admin-mailbox compromise as admin compromise.

---

## 5. Data loss / bad migration

Ops deputy (human, not second dev): the ops-deputy runbook (reference deployment doc — not shipped): L1 check-only, L2 throwaway restore with owner.

1. **Do not** panic-write to live DB.
2. Latest dump: `backups/db/example_app_*.sql.gz` and/or R2 `BACKUP_R2_PREFIX`.
3. Verify: `python scripts/restore_drill.py --check-only`
4. Full drill (throwaway DB only): `python scripts/restore_drill.py`  
   Never restore into the live DB name (`RESTORE_DRILL_DB` must differ from `DATABASE_URL`).
5. Production restore: stop writers → restore to **new** DB → swap connection after smoke test → redeploy with `APPROVED_SHA` set to that release.

Daily backup cron: `15 3 * * *` → `scripts/backup_database.sh` (VPS timezone **Europe/Berlin** = 03:15 CEST/CET, not Asia/Dhaka).  
Monthly drill suggestion: `0 4 1 * *` → `scripts/restore_drill.sh --check-only` (or full restore on staging).

### RPO / RTO (owner)

| | Target |
|--|--------|
| **RPO** | ≤ 24h daily backup (03:15 Europe/Berlin) + pre-deploy dump from `redeploy.sh` |
| **RTO** | Restore to throwaway DB (`RESTORE_DRILL_DB`) first; never restore into live DB name |
| **Retention** | `BACKUP_RETAIN_DAYS` (default 7) local + R2 `BACKUP_R2_PREFIX` |
| **Quarterly** | Full throwaway restore — see commented cron in `install_ops_crontab.sh` |

```bash
python scripts/diagnose_celery_worker_fast.py
python scripts/restore_drill.py --check-only
# Full throwaway (never live dbname):
python scripts/restore_drill.py
```

---

## 6. Payment stuck / manual closure (EPS)

**Do not** credit via ad-hoc SQL or `flask shell`. Use the admin resolve CLI after deploy.

```bash
source venv/bin/activate && export FLASK_APP=wsgi.py
cd /var/www/example-app

# Read-only first
python scripts/admin_payment_resolve.py inspect --txn MRN-2-...
python scripts/admin_payment_resolve.py list-pending --limit 20

# Dry-run (default — no DB write)
python scripts/admin_payment_resolve.py abandon --txn MRN-2-... --actor you@example.com
python scripts/admin_payment_resolve.py settle --txn MRN-2-... --actor you@example.com

# Apply + close Payment_Gateway anomaly tickets for that txn
python scripts/admin_payment_resolve.py abandon --txn MRN-2-... --apply --resolve-anomalies --actor you@example.com
```

| EPS signal | example-app action |
|------------|----------------|
| `SUCCESS` / `COMPLETED` / `APPROVED` / `VALID` with exact amount and exact merchant id | **settle** (credits wallet/plan once) |
| Explicit fail/cancel | **abandon** → `payment_failed` (no credit) |
| `Initialize`, blank, or **404** inside the automatic window | leave `pending_recharge`; reconciliation retries, then manual review |
| `manual_review` after that window | inspect again; **abandon** only when a fresh verify is still not ok |
| Already `payment_failed` or fulfilled | idempotent / **already_closed** |

A provider lookup can be blank or 404 before a later merchant-id Success. Do not treat that first miss as a failed payment. Never **settle** unless the fresh EPS verify is ok, the amount is present and exact, and the merchant id is present and exact. `--apply` requires `--actor` to be an existing admin account email. After abandon/settle, matching Payment_Gateway tickets close when fulfillment commits, or when `--resolve-anomalies` is passed.

**Close-out (post-deploy):**

| Step | Command / action |
|------|------------------|
| EPS queue empty | `list-pending` → `items: []` is OK |
| Legacy pre-MRN stuck rows | `list-legacy-pending` then `abandon-legacy --id N` (dry-run) → `--apply` |
| Closed txn tickets | Admin **Mark Resolved** or `abandon --apply --resolve-anomalies` on MRN |
| Ops cert | `bash scripts/verify_ops_foundation.sh` → FAIL=0 |

---

## 7. Celery / Redis / PM2

| Issue | Check |
|-------|-------|
| Tasks not running | `pm2 restart worker-fast worker-heavy-ai` |
| Redis blocked historically | Code uses **SCAN** not `KEYS` (`head_security_service`) |
| Beat missing | Ensure one Beat process from `ecosystem.config.js` / PM2 |
| Process stopped | Ops alert from `scripts/check_pm2_heartbeat.py` (cron `*/5`) |
| Two gunicorn masters / `:8000` bind race | Never start gunicorn manually while PM2 owns `:8000` — use `pm2 restart example-app`; if a stray master is running, kill that PID then `pm2 reload example-app` (seen 2026-10-18, two masters ~5s apart) |

```bash
./scripts/check_pm2_heartbeat.sh   # should print ok:true
pm2 status
```

---

## 8. Woo orders — courier status frozen / "tracking not imported"

Symptom: OMS card shows `Woo: <status>` with "tracking not imported"; courier-portal updates never reach the dashboard; worker-fast `Open shipments poll scanned=N` does not include those rows.

1. **Poll health first** — `pm2 logs worker-fast` should show `scanned=… synced=…` every 10 min. If other rows sync, the pipe is fine and the stuck rows lack `tracking_id`/`courier_name` (`iter_open_consignment_orders` only polls rows that have both, non-terminal).
2. **Merchant booked via a courier Woo plugin** (SteadFast **or Pathao**) → merchant installs **example-app Woo Courier Bridge** (`scripts/wp/example-app-woo-courier-bridge.php`): download `example-app-woo-courier-bridge.zip` from the Courier & Pixel Healing page (or `GET /downloads/example-app-woo-bridge/plugin` — extensionless on purpose: live nginx denies URIs ending in `.zip`, so the old `.zip` URL 403s at the edge) → WP Admin → Plugins → Add New → Upload Plugin → Activate — **no file-manager access needed**. Works for every merchant's own Woo host (one-time per store); future versions surface as a normal WP Admin update banner. Verify `GET /wp-json/example-app/v1/bridge` (with ck/cs auth) reports the version, and `GET /wp-json/wc/v3/orders/{id}` shows the consignment key in `meta_data` → merchant re-seeds those orders from the Woo tab (Add to OMS) → poll picks them up ≤10 min.
3. **Parcels booked directly in the courier portal** (no Woo plugin meta) cannot be bridged — re-book via OMS, or on the OMS order card use **Enter tracking ID** (Steadfast/Pathao + consignment ID). Manual entry also unlocks `Woo: <status>` locked cards, runs one best-effort sync on save, and the 10-min open-shipments poll keeps status fresh.
4. `stdf_delivery_status` and Pathao status keys refresh OMS status on re-seed even when the consignment id stays hidden; terminal OMS rows are never moved by courier meta (same rule as the poll).
5. If the card shows a Tracking ID with a terminal status (Delivered/Returned/Cancelled), the poll stopped by design — the row is already in sync.

Bridge detection chip (healing page): the resync beat caches the probe under `woo_bridge_probe:{user_id}` — detected version pins 24h; a miss re-checks on the next beat (30 min TTL) so a fresh install shows "Detected" quickly. The page itself never calls the merchant host.

---

## 8a. Meta order signals (CAPI) — dedup, test code, additive events

- **Dedup:** each (order, outcome) or (lead, stage) is claimed once via Redis NX `capi_order_signal:{id}:{status}` / `capi_lead_signal:{id}:{status}` (TTL 30d, fail-closed — Redis down means no send, not a double send). `event_id` is deterministic (`oms-order-*`, `service-lead-*`), so Meta-side retries dedupe too. These namespaced ids can never collide with events the merchant's own site pixel sends.
- **Test Event Code:** `meta_capi_test_event_code` rides only the **Send test event** button (`POST /api/oms/capi_test_event` — still requires a saved code, `no_test_code` 400). Real order/lead signals never carry it, so a stale saved code can no longer push production outcomes into Events Manager's Test tab.
- **Additive events (service mode):** `Lead` / `Contact` / `Schedule` are Meta *standard* names — if the merchant's own site pixel fires the same names for the same action, Meta counts both (no dedup, no overwrite). example-app payloads carry `custom_data.example_app_source` (`example_app_oms` / `example_app_service_lead`) so the merchant can split them in reporting. Product-mode names (`OrderDelivered` etc.) are custom and cannot collide.

---

## Contacts / env (live only — never commit)

| Var | Role |
|-----|------|
| `OPS_ALERT_EMAIL` / `MAIL_ADMIN_EMAIL` | Deduped ops mail |
| `OPS_ALERT_DEDUP_SECONDS` | Default 300 |
| `AI_DAILY_COST_USD_THRESHOLD` | Default 25 |
| `DEVOPS_BOT_TOKEN` + `DEVOPS_CHAT_ID` | Optional Telegram |
| `OPS_READINESS_TOKEN` | Internal `GET /internal/ops/readiness` (header `X-Ops-Token`) |

More deploy detail: `docs/cursorrules-live-ops.md` (live Cursor rules). Deploy/ops-readiness internals are reference-deployment docs — not shipped.
