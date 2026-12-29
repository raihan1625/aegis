# Evidence Pack template

Copy one block at the start of every bug or feature (Live agent or owner paste).  
Field meanings: [enterprise-change-workflow.md](./enterprise-change-workflow.md) §3.  
Domain seats: [domain-ownership.md](./domain-ownership.md).

This file is the only copy-paste form. Discovery may fill symptom, signal, layer, hypothesis, and disproof first. The same packet is complete before `proceed`.

**Live discovery:** on `/var/www/example-app`, run allowlisted terminal only (`docs/cursorrules-live-ops.md` § Live incident), fill the **full** block below, list Local files, then hand off to a Local chat — do not patch Live.

Use the **short** block only when class is **S** and the domain is not elevated. Every other change uses the **full** block.

---

## Short block (class S, not elevated)

```text
Change ID:    CHG-YYYYMMDD-slug
Class:        S
Elevated:     no
Owner:        (who asked)
Change:       (1–2 sentences)
Symptom:      (user-visible + URL/route)
Signal:       (log line, HTTP code, task name, or file)
Local files:  (list only — no Live patch)
Invariants:   none
Acceptance:   (observable done condition)
Verify:       (command, test id, or diff path)
Rollback:     git revert this commit on Local, then redeploy
Exception:    none
```

`Invariants: none` means Feature Control publish, Celery queue split, Redis locks, scoped DB sessions, polling-only Socket.IO, and payment idempotency stay as they are. If any of those move, switch to the full block and the matching elevated domain.

---

## Full block (M, L, XL, or any elevated domain)

```text
Change ID:    CHG-YYYYMMDD-slug
Class:        S | M | L | XL
Elevated:     no | payment | auth | migration | celery | feature-control | security | release
Owner:        (who asked)
Approver:     (named person — required for elevated, L, and XL)
Change:       (1–2 sentences)
Symptom:      (user-visible + URL/route)
Signal:       (log line, HTTP code, task name, queue)
Layer:        (nginx / Gunicorn / Celery / Redis / DB / external API)
Hypothesis:   (one primary)
Disproof:     (what ruled out alternatives)
Blast radius: (routes, services, tasks, models, matrix keys)
Local files:  (list only — no Live patch)
Invariants:   none | which of Feature Control, queues, Redis locks, DB sessions, Socket.IO, payment idempotency move
Acceptance:   (observable done condition)
Verify:       (command, test id, or diff path)
Risk:         (3 break scenarios and the test for each)
Security:     (new input surface or privilege change — or none)
Deploy:       code only | migration | matrix publish | nginx manual
Rollback:     (observation that causes revert, and the revert action)
Exception:    none | reason + DEPLOY_EXCEPTION_UNTIL=<UTC timestamp>
```

Elevated domains need this full block and a named approver even for a one-file diff. The agent leaves the approver blank until the owner names a person ([domain-ownership.md](./domain-ownership.md)). On elevated work (v2.1): `Invariants:` must name the protected invariant — `none` is invalid — and the approver reviews per the domain checklist in [domain-ownership.md](./domain-ownership.md) § Elevated review checklist; the diff must land ≥1 test pinned to the declared invariant.

Measure **Blast radius** with `python scripts/domain_blast_radius.py <module>` — it reports static import consumers plus runtime edges (Celery string task names incl. `beat_schedule` rows, Socket.IO channels, Redis pub/sub peers); its **Honest misses** section lists the dynamic names it cannot see.

`Exception` other than `none` must match the Live override: `DEPLOY_EXCEPTION_REASON` plus `DEPLOY_EXCEPTION_UNTIL=<UTC ISO-8601>`. `scripts/redeploy.sh` reads both and stops deploy when the timestamp is missing, invalid, or in the past. Every Live run also requires `APPROVED_SHA` (full commit SHA).

---

## Short owner vocab (agent expands)

| Say | Agent does |
|-----|------------|
| `check`, `dekho`, `issue`, `bug`, `chat` | Fill the matching block above → stop |
| `pack` | Same template → stop |
| `proceed`, `kor`, `ha` | Local implement (named phase only), packet already accepted |
| `health`, `log`, `redeploy` | Live terminal as `example-app` (see [cursorrules-live-ops.md](./cursorrules-live-ops.md)) |
| Live `fix` without proceed | Pack + Local file list — no Live patch |

Full table: `.cursor/rules/aegis-short-command.mdc`.

---

## Multi-phase plan anchor (M+, L/XL, or ≥2 phases)

When **proceed** spans more than one phase or class is **M** or higher:

1. Set **Change ID** in the packet (full block for M+).
2. Create `docs/changes/<Change-ID>-plan.md` from [`changes/_template-plan.md`](./changes/_template-plan.md) before the first code phase.
3. List **Blast radius** and per-phase **Verify** in the anchor; handoffs must point to this file.

Single-phase class **S** (not elevated, one file): packet only — no anchor required. Still run **Pre-commit and pre-push gate** before commit/push (`aegis-short-command.mdc`).
