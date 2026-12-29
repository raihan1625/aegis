# Domain ownership

**Scope:** who must approve a change packet before Local implementation.  
**Playbook:** [enterprise-change-workflow.md](./enterprise-change-workflow.md) §3.  
**Packet form:** [evidence-pack-template.md](./evidence-pack-template.md).  
**Agent entry:** [AGENTS.md](../AGENTS.md) and [.agent.md](../.agent.md) (pointers only; `.cursor/rules/` win).

The owner writes a person in the **Person** column. The agent leaves `—` in place and does not invent a name. An empty elevated seat still blocks implementation: the packet's approver line stays blank until the owner fills it.

Size class (S/M/L/XL) is blast radius. A chat scope (`proceed local P2`) is which paths that session may edit. Deploy phases in the playbook §4 are the Live ship sequence. Those three axes are independent.

**Where work starts (hot-path rules):** when editing the paths in a seat row, Cursor also auto-attaches the matching glob rule — the two universal process rules stay under `.cursor/rules/` (Migration → `migration-safety.mdc`; Release → `redeploy-discipline.mdc`); the domain worked examples live in `docs/rule-examples/` (Payment → `payment-idempotency.mdc`; Security/Meta ingress → `meta-webhook-security.mdc`; Celery → `celery-queues.mdc`; Feature Control → `feature-gates.mdc`) — copy-adapt them into `.cursor/rules/` for your stack.

---

## Seats

| Domain | Person | Elevated when | Where the work starts |
|--------|--------|---------------|------------------------|
| Payment | — | always | payment intents, wallet deduction, payment idempotency |
| Auth | — | always | `app/routes/auth.py`, session, admin sign-in |
| Migration | — | always | `app/models/`, `migrations/` |
| Celery | — | task name, queue, or retry changes | `app/tasks/celery_tasks.py` |
| Feature Control | — | always | `app/services/feature_control_service.py`, admin matrix publish |
| Security | — | always | webhook signatures, secrets, rate limits, session/CORS/cookie policy |
| Release | — | `scripts/redeploy.sh` or a backup override | `scripts/redeploy.sh`, `scripts/post_deploy_smoke.sh` |
| Inbox | — | dedupe, Redis lock, or queue changes | `app/routes/api_inbox.py` |
| Studio | — | `ai_tasks`, credits, or a provider contract changes | `app/routes/api_ai_studio.py` |
| Ops | — | alert payload or a backup exception changes | `app/utils/ops_logging.py`, ops alert and telemetry services |
| Catalog | — | the same change also touches payment or migration | `app/routes/api_shop.py`, `app/routes/api_commerce.py` |
| Ads | — | the same change also touches wallet, Feature Control, or `ai_tasks` | `app/routes/api_ads.py`, `app/routes/api_marketing.py` |

Paths are starting points, not a closed file list. A new module joins the domain whose invariant it can break.

---

## Elevated review checklist (v2.1)

The named approver verifies the row below — not just that the diff "looks right". An elevated packet must declare the protected invariant on `Invariants:` (never `none`), and the diff must land ≥1 test pinned to that invariant (fail-first preferred) — declared before implementation so the test can't encode the implementation's own assumption.

| Domain | Approver must check |
|--------|---------------------|
| Payment | idempotency key path, refund/reversal path, money rounding (Decimal, no float), reconciliation/audit row written |
| Auth | session lifecycle, CSRF on new state-changing route, role check present and ordered correctly |
| Migration | upgrade + downgrade both present, one head, backfill semantics, local DB at head before push |
| Celery | task name/queue/retry unchanged unless intended, beat schedule, task body idempotent |
| Feature Control | matrix publish path, no hardcoded limit, gate evaluated on both sides of the flag |
| Security | signature/secret handling, rate limit, no new unauthenticated surface, no merchant hardcode |
| Release | `APPROVED_SHA` path untouched, backup override fields validated |
| Inbox | dedupe key + Redis lock held across the dedupe window, queue lane unchanged |
| Studio | `ai_tasks` lane, credits charge path, provider contract versioned |
| Ops | alert payload shape, backup exception expiry fields |
| Catalog / Ads | elevated only via the joined domain — apply that domain's row |

---

## How to class a change

1. List every domain the diff touches.
2. Two domains → class **L** at minimum, and each elevated seat needs its approver (one person may hold several seats once the owner assigns them).
3. One domain, several files, no schema → class **M**, full packet.
4. One module, no schema, queue, payment, or auth change, and the domain row is not elevated for this diff → class **S**, short packet.
5. Release model, auth, payment idempotency, an irreversible migration, or splitting a service → class **XL**.

Feature Control limits stay in the published matrix. Heavy AI stays on `ai_tasks`. Webhooks, mail, and notifications stay on `default` / `celery`. Redis locks, scoped DB sessions, polling-only Socket.IO, and payment idempotency stay in place unless the matching elevated seat has approved that move on the packet.
