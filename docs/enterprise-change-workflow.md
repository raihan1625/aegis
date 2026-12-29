# Enterprise Change Workflow — example-app deployment

**Scope:** Every feature, bug fix, security change, and ops-impacting deploy.  
**Machines:** Code on **Local** `E:\example-app` → `git push origin main` → **Live** `/var/www/example-app` → `APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh` only. A backup override on that run needs non-empty `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601).

Related: [evidence-pack-template.md](./evidence-pack-template.md) · [domain-ownership.md](./domain-ownership.md) · [cursorrules-live-ops.md](./cursorrules-live-ops.md) · [system-feature-control-workflow.md](./system-feature-control-workflow.md) · [incident-runbook.md](./incident-runbook.md) · [agent-ops risk register](./ops/agent-ops-risk-register.md) · repo root `.cursorrules`

---

## 1. Golden pipeline

| Step | Where | Action |
|------|--------|--------|
| Discover | Live (or owner paste) | pm2, `/health`, logs, Redis/Celery depth, user-visible symptom |
| Plan | Chat / doc | Scope, modules, regression surface, security impact |
| Confirm | Project owner | Change packet (§3) — explicit **proceed** for one phase |
| Implement | **Local only** | Minimal diff, Feature Control gates, no shop-specific hardcode |
| Test | Local | pytest, migrate on `example_app_local`, security review when needed |
| Ship | Live | `sudo -u example-app` → `APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh`. Backup override: non-empty `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601). |
| Verify | Live + prod URL | Health, critical flows, no Socket.IO 400 loop |
| Close | Local doc / ticket | Note matrix publish, migration phase, rollback path |

```mermaid
flowchart LR
  A[Live evidence] --> B[Plan + owner confirm]
  B --> C[Local fix]
  C --> D[Test + migrate]
  D --> E[git push main]
  E --> F[Live APPROVED_SHA redeploy]
  F --> G[Verify checklist]
  G --> H[Close + doc note]
```

**Agent rule:** Live = analysis and ops only (no tracked edits). Local = implementation when owner confirms.

---

## 2. Pre-change checklist

### A. Regression and legacy logic

Before coding (Plan mode or Evidence Pack):

1. **Blast radius** — routes, services, Celery tasks, models, admin matrix keys touched.
2. **Related flows** — grep/read same domain (webhook dedupe, wallet lock, quota increment, OMS variants, Studio pipeline, payment intents, etc.).
3. **Invariants** (must stay true):
   - Plan/limit → `feature_control_service.py` + Admin **Publish Live**
   - Heavy AI → `ai_tasks`; webhooks/mail → `default` / `celery`
   - Meta message dedupe → Redis lock
   - DB → scoped session, commit/rollback, close in `finally`
   - Socket.IO → polling-only; realtime pages only (`/notifications`, `/whatsapp_marketing`, `/ai_ads_control`)
4. **Regression test plan** (show owner) — old path + new path; at least 2–3 conceptual shop scenarios (variants, categories, custom plan) — **no merchant-specific hardcode**.
   CI: `.github/workflows/pytest.yml` installs `requirements-dev.txt` (that file includes `requirements.txt`), runs the quality gates in `tests/conftest.py` against `.github/quality-baseline.json`, then `pytest tests/` with JUnit and coverage evidence. Push to `main` and pull requests. No GitHub secrets and no live database. `coverage.floor_percent` is enforced (Local-measured floor; never raise to hide regressions).
   **Actions red ≠ Live broken:** `scripts/redeploy.sh` does not wait on GitHub Actions. A green Live `/health` can coexist with a red Actions run (often an early **Ruff** ratchet fail before pytest). Before `git push origin main`, Local must run the same Ruff baseline checks CI runs (`check_ruff_lint` / `check_ruff_format` via `tests/conftest.py`) — see `.cursor/rules/aegis-short-command.mdc` Pre-push checklist. Do not treat “owner OK on full pytest noise” as a waiver for new Ruff keys.

### B. Flexible business — no hardcode

Thousands of shops; variant/VSKU/Vtype differ per workspace.

| Allowed | Forbidden |
|---------|-----------|
| Matrix JSONB, admin settings, per-workspace config | User ID / shop name / SKU one-offs in code |
| Generic rules from DB (variant attributes, product types) | per-SKU / per-user style exceptions (reference deployment policy — not shipped) |
| Feature keys + quotas from **published** matrix | `PLAN_LIMITS` in templates/routes |
| Configurable enums from DB or admin | `if shop == 'x'` in hot paths |

New gate/limit: register in Feature Control → admin draft → **Publish Live** → Redis invalidate. Do not bypass publish with code-only deploy.

### C. Security gate (owner explicit yes)

Without owner **yes**, agent must not:

- Weaken auth/session/CORS/cookie policy
- Add admin bypass, remove rate limits, skip webhook signatures
- Paste secrets or `.env`; point Local tools at live DB `example_app_db`
- Major security-related dependency bumps without review
- “Quick hotfix” on Live tracked files

**Routine ops (no extra approval):** pm2 status/logs, `curl /health`, `git status`, tracked `git restore` (pull unblock), `APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh` (backup override only with non-empty `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL`, UTC ISO-8601), documented verify scripts — per `docs/cursorrules-live-ops.md`.

**Elevated domains** (§3.3) need a named approver on the change packet before any Local edit, including a one-file diff.

Every meaningful change: short threat sketch (who gains what), least privilege, audit where admin/wallet; Local review path; Live cron `scripts/pip_audit_monthly.sh` per ops setup.

---

## 3. Change packet (owner confirmation)

The agent stops until this packet is filled and the owner replies **proceed** / `kor` / `ha` for **one named phase**. One change is one packet. Architecture, schema shape, and production release stay written on the packet for a human approver.

Copy-paste blocks: [evidence-pack-template.md](./evidence-pack-template.md). Domain seats: [domain-ownership.md](./domain-ownership.md).

Execution source is `.cursor/rules/` (`aegis-enterprise-change.mdc`, `aegis-agent-security.mdc`, `aegis-short-command.mdc`). `.agent.md` only points at those files and this playbook.

### 3.1 Change ID

`CHG-YYYYMMDD-<slug>` — local date plus a few lowercase words. One id per packet. An external tracker is optional.

### 3.2 Size class

Size is blast radius. A session label such as `proceed local P2` is a separate axis: it limits which paths that chat may edit.

| Class | When | Packet |
|-------|------|--------|
| **S** | One module. No schema, queue, payment, or auth change. | Short block, when the domain is not elevated |
| **M** | Several files in one domain. No schema. | Full block |
| **L** | Cross-domain, schema, Celery task name/queue/retry, or Feature Control matrix | Full block and a named approver |
| **XL** | Release model, auth, payment idempotency, irreversible migration, or splitting a service | Full block, a named approver, and an explicit security yes |

Moving an invariant in §2.A.3 puts the change in the matching elevated domain and requires the full block.

### 3.3 Elevated domains

These use the **full** packet and a **named approver** even when the diff is one file:

payment · auth · migration · Celery name/queue/retry · Feature Control · security · `scripts/redeploy.sh`

Person names are assigned by the owner in [domain-ownership.md](./domain-ownership.md). The agent leaves a seat blank.

**Invariant test (v2.1):** an elevated diff must declare the protected invariant on the packet (`Invariants:` ≠ `none`) and land ≥1 test pinned to it — declared before implementation, so the test can't encode the implementation's own wrong assumption (self-verification gap, CHG-20261213). The approver reviews per the domain checklist in [domain-ownership.md](./domain-ownership.md) § Elevated review checklist.

### 3.4 Packet fields

| Field | Content |
|-------|---------|
| **Change ID** | `CHG-YYYYMMDD-<slug>` |
| **Class** | S / M / L / XL |
| **Elevated** | `no`, or the domain name |
| **Owner** | who asked |
| **Approver** | required for elevated, L, and XL; otherwise the owner **proceed** |
| **Change** | 1–2 sentences |
| **Symptom / signal / layer** | user-visible fact, log or code signal, layer |
| **Hypothesis / disproof** | one primary cause; what was ruled out |
| **Touches** | Local file list only |
| **Invariants touched** | which §2.A.3 invariants move, or `none` |
| **Acceptance** | observable done condition |
| **Verification artifact** | command, test id, or diff path that proves acceptance |
| **Risk scenarios** | 3 things that could break, and how we test each |
| **Security** | new input surface or privilege change |
| **Deploy** | code only / migration / matrix publish / nginx manual |
| **Rollback trigger** | observation that causes revert, and the revert action |
| **Exception** | `none`, or reason plus `DEPLOY_EXCEPTION_UNTIL` (UTC) |

Class **S** outside an elevated domain uses the short block in the template (those fields, without a separate approver). Every other change uses the full block.

No **proceed** → no Local implementation.

### 3.5 Deploy exception expiry (contract)

`scripts/redeploy.sh` fails closed when the pre-migrate backup fails. Gzip proof is `restore_drill.py --check-only`. Requirements install before migrate. Smoke or `/health` failure checks out the previous SHA and reloads PM2 when the database Alembic revision is unchanged. A changed revision stops for the manual runbook.

- **Approved SHA** — every Live run requires `APPROVED_SHA` (full commit on `origin/main`). The script fetches `origin/main`, fails unless that SHA is contained in the fetched main tip, checks out that SHA, and fails if `HEAD` does not match. Requirements are installed before migrate.
- **Backup override** — `ALLOW_DEPLOY_WITHOUT_BACKUP=true` or `SKIP_DEPLOY_BACKUP=true` is accepted only with a non-empty `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601, e.g. `2026-10-07T12:00:00Z`). Missing, invalid, or passed expiry stops deploy. The script logs the reason and until values.
- **Packet** — `Exception` other than `none` must carry the same reason and `DEPLOY_EXCEPTION_UNTIL` that will be passed on the Live command line.

---

## 4. Single-server phased deploy (Contabo)

These numbers are the Live ship sequence. They are separate from a chat's `proceed local P…` path scope and from size class S/M/L/XL.

One server: Gunicorn, Celery×2, Beat, Redis, Postgres Docker, nginx. Large changes are phased.

| Phase | What | Live action |
|-------|------|-------------|
| 0 | Backup mindset | Daily backups; bad migrate → runbook §5; no panic writes on Live |
| 1 | Code only, no schema | `APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh` → health + smoke. Backup override: non-empty `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601). |
| 2 | DB migration | Same script (`safe_db_upgrade.py`); owner window; one critical read/write |
| 3 | Matrix/limits | Admin **Publish Live** (not code deploy alone) |
| 4 | Heavy Celery change | Off-peak; watch `worker-heavy-ai` queue depth |
| 5 | nginx/static | Sync `deploy/nginx-example-app.conf` manually — not in `redeploy.sh` |

Future multi-server: same phases; drain queues and set `EXAMPLE_APP_READ_ONLY` when splitting app vs workers. Steps: reference deployment doc `scale-single-to-multi-server` (upstream — not shipped). Keep Local code stateless (Redis/DB as truth).

---

## 5. Evidence Pack (Live → Local handoff)

Start every bug or feature from [evidence-pack-template.md](./evidence-pack-template.md). That file is the only copy-paste form.

- Class **S**, domain not elevated: short block.
- Class **M / L / XL**, or any elevated domain: full block (§3.4), including change ID, approver, acceptance, verification artifact, rollback trigger, and exception expiry.

Discovery may fill symptom, signal, layer, hypothesis, and disproof first (`check`, `pack`, `dekho`). The same packet is complete before `proceed`. Local files only — Live gets no tracked patch.

**Short owner prompts:** Owner may type `check`, `pack`, `proceed local P2…` instead of MODE/MACHINE blocks; the agent fills the pack and respects phase scope (`.cursor/rules/aegis-short-command.mdc`). **Incident identity** (historical merchant names, user ids in stories) stays in **tests** as behavior/fixture labels — never `if user_id==…` or display-name conditionals in `app/`, and ops docs use neutral scenario labels (not named merchants). Generic AI prompt examples (e.g. “don’t open with Facebook display name”) may keep synthetic names.

**Multi-phase Local work:** For class **M+**, **L/XL**, or **≥2 phases**, maintain a **plan anchor** at `docs/changes/<Change-ID>-plan.md` ([`changes/README.md`](./changes/README.md), template [`_template-plan.md`](./changes/_template-plan.md)) — not chat-only memory. Agent-session failure modes (quota death mid-phase, context/compaction loss, runtimes without hooks) and the pre-phase headroom check: [agent-ops risk register](./ops/agent-ops-risk-register.md). One phase per Agent chat; no path overlap unless the anchor says so. Each phase: verify once (command in anchor), commit, push per anchor policy (**final-only default for all classes** — Agent Working Model v2; per-phase/checkpoint push only on triggers: parallel-anchor overlap, elevated domain, unpushed stack > ~2 days). Update anchor **Plan progress** every phase. **NEXT CHAT** handoff must link the anchor and include **Not run yet**, **Decisions**, **Open risks**, SHA, touch/do-not-touch. New chats: read anchor first; lean discovery with **break-glass** on elevated domains and blast-radius symbols. **Plan complete:** acceptance checklist in anchor, full verify green, work on `origin/main`, **`APPROVED_SHA=<full SHA>`** for Live `redeploy.sh` (matrix limits still need Admin **Publish Live**). **Stamp-closure (v2):** the acceptance stamp commit flips every phase row `Pushed? → yes` and `Status → done` in the same commit — not deferred to a later anchor edit. Details: `.cursor/rules/aegis-short-command.mdc` § Multi-phase.

---

## 6. Agent operating modes

| Mode | Live agent | Local agent |
|------|------------|-------------|
| Plan | Evidence + checklist + owner questions | Same + implementation design |
| Ask | Explain architecture/security | Same |
| Agent (fix) | Terminal / redeploy only | Code, migrate, Tailwind; commit when asked **or** multi-phase phase finish-gate after scoped `proceed`; always pass pre-commit/pre-push gate (`aegis-short-command.mdc`) |
| Security change | Diagnose only | Implement after the packet names an approver |

---

## 7. Live verify checklist (after deploy)

Automated HTTP subset (manual, after `redeploy.sh`):

```bash
bash scripts/post_deploy_smoke.sh
```

`/health` must be HTTP 200. A matrix version header, or `/api/landing-plans?version_only=1` when that route exists, must carry an integer version. Non-zero exit on failure. pm2, Socket.IO, and migration checks stay on this list.

- [ ] `bash scripts/post_deploy_smoke.sh` → exit 0 (`/health` 200)
- [ ] `curl -sf http://127.0.0.1:8000/health` → 200
- [ ] `pm2 status` — `example-app`, `worker-fast`, `worker-heavy-ai` online
- [ ] No repeating Socket.IO “Session ID unknown” 400 on realtime pages
- [ ] If limits changed: matrix version bumped + Redis snapshot matches admin publish
- [ ] If migration: `alembic` head matches repo; one write path smoke-tested
- [ ] Critical user flow for this change (name it in deploy note)

---

## 8. Dirty tracked files on Live (pull unblock)

Ignored runtime files are OK to leave: `broadcast_config.json`, `shop_limits_backup.json`, `venv/`, `app/static/`, `static/exports/`, logs. Before the pull that untracks the two JSON files, copy them to `logs/ops/runtime-json/`. Do not `git restore` them.

Tracked edits (e.g. `scripts/*.sh`) block checkout of `APPROVED_SHA`:

```bash
cd /var/www/example-app
git diff -- scripts/ > /tmp/live-ops-scripts.diff   # backup review
git restore -- scripts/check_pm2_heartbeat.sh scripts/install_ops_crontab.sh \
  scripts/pip_audit_monthly.sh scripts/restore_drill.sh scripts/verify_ops_foundation.sh
# add paths from `git status`
sed -i 's/\r$//' scripts/redeploy.sh
chmod +x scripts/redeploy.sh
APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh
```

A backup override on that command needs non-empty `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601). See §3.5.

If diff contains wanted logic → implement on **Local**, push, then restore and redeploy on Live with that `APPROVED_SHA`.
