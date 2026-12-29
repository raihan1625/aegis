# Architecture Roadmap — decision ledger

> **Worked example — reference deployment companion doc.** Companion to the
> relocated worked-example rules in this directory, preserved verbatim for
> provenance (personal contact details removed). Its paths and identifiers
> describe the upstream layout — adapt before following them.

**Canonical owner:** the repo owner — the `Owner` field in packets/anchors always uses the owner's real name (their git identity). A session login or IDE display name is never the owner.
**Last reviewed:** 2026-12-01
**Basis:** agent-orchestration / scaling / flywheel / resource-orchestration session (4 classes + mentor critique pass)
**Status file of record:** this doc is read by every Local agent session via `AGENTS.md` / `.agent.md` pointer and `.cursor/rules/architecture-roadmap.mdc`.

This file is the **horizon tier** above `docs/changes/<Change-ID>-plan.md` anchors.
It holds: the baseline floor, what we do now (NOW), what we do later and
**when exactly** (LATER + machine-readable triggers), what we will never do
(NEVER), unreviewed agent discoveries (Candidates), and the AI data-egress
policy. It ships to Live via `git pull` — deployed code may read the
`roadmap-triggers` block below directly.

---

## 1. Baseline floor (do not regress)

Every change packet's **Invariants** field is checked against this list.
Any proposal that moves a floor item needs the matching elevated seat.

- Redis atomic dedupe + per-sender chat locks (O(1) idempotency, `SET NX EX`)
- Celery lanes split by **deadline**, not weight: `default` (customer-touch,
  sub-second SLA) | `ai_tasks` (customer-facing AI, seconds SLA) |
  future `learn_tasks` (batch, hours SLA)
- Handover-safe degradation: a wrong price is worse than a handover;
  no silent guesses, no catalog dumps on a miss
- Meta orchestrator token bucket + priority shed (`messaging_priority_mode`)
- Provenance + quarantine on learned data (flywheel: staging → gate → promote)
- Synthetic/test traffic never enters the production pipeline (fixtures only)
- At-rest encryption + identifier redaction for customer data
- **Editor/agent is never in the availability path** — production heals known
  pains itself; agents diagnose novel ones on evidence
- **Repo is the decision store** — if a decision (and its rejected
  alternatives) is not in git, the decision was not made

## 2. NOW — active work

| Item | Anchor | Status |
|------|--------|--------|
| Flywheel v0 — miss evidence, miss metrics, human-label hook, manual-approve promote, `/learn_image`, canary probe | `docs/changes/_archive/CHG-20261030-flywheel-v0-plan.md` | done (P1–P4, on `origin/main`) |

## 3. LATER — each row has a measurable trigger

When a trigger fires (or `warn_at` is crossed), the owner runs `check`/`pack`
→ evidence packet → plan anchor → phased `proceed`. Do not start LATER items
early — premature work is also drift.

| Item | Trigger (plain language) | Signal source | Elevated |
|------|--------------------------|---------------|----------|
| `learn_tasks` third Celery lane + dedicated worker | learn backlog > 50 candidates/day for 14 days | `ops:signal_feed` / Redis counter (flywheel P2) | celery |
| Nightly auto-promotion (no human approve) | manual-approve false-label rate < 2% over 30 days | promote funnel metrics (flywheel P3) | celery |
| `VisualLearnCandidate` durable DB table | Redis staging proves value; > 200 retained candidates | signal feed | migration |
| pgBouncer / read replica | pg pool wait or connection saturation observed | readiness snapshot + DB metrics | release |
| Gemini tier-routing (cheap tier for trivial intents) | trivial-intent share > 30% of daily AI spend | `ops_ai_daily_cost_check` | no |
| Per-tenant fairness quotas (noisy neighbor) | one workspace > 40% of a lane's queue depth, sustained | queue depths in readiness snapshot | feature-control |
| `roadmap_radar_service` + `roadmap-trigger-check` beat task | first counters exist (flywheel P2 landed); `ops:signal_feed` landed CHG-20261201 | this doc's JSON block + signal feed | celery |
| `tests/test_architecture_governance.py` — CI governance check | owner scope widens | repo contents | no |
| Self-healing playbooks (repair chains in `scripts/`) | repeated alert on a known issue class ≥ 3× | Ops Guard alert history | ops |
| Remote Command Queue v2 (owner-approved remote actions) | ≥ 3 phone-SSH interventions in a month | self-reported | security (threat model + approver) |
| Multi-server move | `docs/multi-server-plan.md` trigger block fires | readiness snapshot | release |
| Internal event-bus abstraction over Celery | ≥2 evidence-packed lost/cross-coupled side-effect incidents of the same class, OR multi-server trigger fires | Evidence Packs / postmortems | celery |
| Transactional outbox table | postmortem-verified crash-between-commit-and-task lost side-effect | incident Evidence Pack | migration |
| Circuit-breaker lib per provider | a provider outage causes worker saturation (queue depth / dead-letter spike in readiness snapshot) | readiness snapshot | release |
| Physical vertical-slice restructure (file moves into slice dirs) | multi-server trigger fires, OR a second sustained engineer joins | `docs/multi-server-plan.md` / owner call | release |
| Cell/pod tenancy (tenant-pinned `workspace_id` shards, thin router, no cross-cell calls) | multi-server trigger fires — design constraint for the move, not before | `docs/multi-server-plan.md` | release |
| Domain health scorecard (per-domain coverage / contract tests / adapter compliance auto-report) | `docs/domain-boundary-map.md` stable ≥1 quarter | domain map + conftest metrics | ops |
| Per-domain SLO / error budgets | scorecard landed; readiness snapshot already feeds the SLIs | readiness snapshot | ops |
| CQRS read models / read replica | pgbouncer trigger fires AND read-heavy endpoints dominate DB wait | DB metrics | migration |
| Order-lane hedge — revive subordinate order rails when one rail dominates | `dominant_order_ingress_share` > 90% sustained 30d (**already true** 2026-12-01: woo=1.00) — see `docs/master-plan.md` | `ai_auto_orders` channel rollup (lands with anchor) | no |
| Engagement-rail hedge — non-Meta chat channel (new rail build, large item) | `dominant_inbox_share` > 90% sustained 30d (**already true** 2026-12-01: meta≈0.94) — see `docs/master-plan.md` | `inbox_conversations` group-by rollup | feature-control |
| ORM-level tenant scoping (`query_class` / scoped session auto-filter on `user_id` models) | `check_tenant_scope` baseline at 0 sites AND stable ≥1 quarter | tenant-guard baseline report (CHG-20261213) | security |
| Postgres RLS (DB-level row security — code+test both wrong still can't leak) | dedicated security program opened, OR a cross-tenant incident escapes code+tests | tenant-guard history / Evidence Packs | security |
| Second-model elevated-diff review (different-vendor AI, advisory not blocking) | review-API infra exists; owner call | owner call | security |
|| Governance-text dedupe — push-policy/stamp-forward prose is duplicated 4× (short-command, phase-lifecycle, changes/README, `_template-plan.md`); canonicalize to one source + pointers | next policy-text edit touches ≥2 copies, or a third drift instance is observed | rule diff review / grep | no |
|| Aggregate always-on injection budget — per-file ≤16,384 B is gated (CHG-20261225); total always-on payload (~35 KB) still overflows aggregate-cap runtimes — decide a total budget or accept list-on-overflow | an aggregate-cap runtime silently drops a *listed* always-on file (not just truncates), or total always-on bytes > ~48 KB | `check_rule_payload_size` report (extend to sum) | security |

### Frontier register — AI-reply stack (tiered, CHG-20261214 A1)

Board-locked 2026-12-14. Tier order = review priority; promotion requires
measured data from the L5 ledger (`reply_quality_turn` events), not taste.
Revisit checkpoint: the `post-l5-review` trigger below + monthly
`roadmap-review` — LATER must not become never-revisited.

| ID | Item | Tier | Revisit trigger |
|----|------|------|-----------------|
| G8a | Deterministic claim-check — reply facts (price/address/availability) verified against structured context before send; extends the L3 gate, no new provider | A trust | fabricated-claim count/rate on the L5 ledger above owner-set threshold → `check`/packet → extend `reply_quality_service` |
| G3 | Retrieval grounding for merchant knowledge | A trust | measured context-gap/miss class dominates L5 violations → packet |
| G5 | Failure-harvest review queue — production bad replies → golden-replay fixtures after human review | A trust | harvested-miss volume on L5 exceeds manual triage, or ≥3 same-class failures recur → review-queue UX |
| G8b | Model-based reply verifier | B economics — **egress-elevated** (new provider surface) | G8a measured insufficient on the miss classes AND cost model approved |
| G2 | Model router (task → model tier) | B economics | trivial-intent share of AI spend > threshold (rides `tier-routing`) |
| G1 | Agentic generation loop | B economics | deterministic L1–L4 ceiling reached on measured ledger data |
| G4 | Task stack (multi-step agent actions) | B economics | owner-scoped product need + measured demand |
| G7 | Composed replies (multi-part answers) | C experience | L5 shows multi-intent turns underserved |
| G6 | LLM-as-judge eval tier | C experience | deterministic eval coverage gaps measured |

Rejected at review: one-shot G1–G8 commitment; model-based verifier as the
default (deterministic G8a first — the deterministic-only lock stays).

```roadmap-triggers
{
  "version": 1,
  "evaluate_every": "weekly",
  "signals": {
    "queue_len_default": "redis:LLEN default (readiness snapshot)",
    "queue_len_ai_tasks": "redis:LLEN ai_tasks (readiness snapshot)",
    "meta_queue_depth": "meta_orchestrator_service.queue_depth()",
    "pm2_cpu_mem": "pm2 jlist monit (readiness snapshot)",
    "dl_depth": "webhook_dead_letter_depth()",
    "ai_daily_cost": "cost_tracker_service (ops_ai_daily_cost_check)",
    "learn_backlog": "redis:LLEN learn_candidates:<ws> (flywheel P2+)",
    "false_label_rate": "promote funnel metrics (flywheel P3+)",
    "dominant_order_ingress_share": "ai_auto_orders lane share: woo=[WO# marker, meta_social, whatsapp_meta_rails, storefront, screenshot — trashed_at IS NULL, rolling 30d (check_order_channel_share rollup — lands with hedge anchor)",
    "dominant_inbox_share": "inbox_conversations lower(platform) share by updated_at, rolling 30d",
    "rq_turns_logged": "conversation_handling_events reply_quality_turn row count (reply_quality_ledger)",
    "rq_ledger_age_days": "days since the first reply_quality_turn event — L5 live age"
  },
  "triggers": [
    {
      "id": "multi-server",
      "signal": "queue_len_default > 500 AND pm2_cpu_mem.worker-heavy-ai.cpu > 70",
      "window": "7d sustained",
      "warn_at": 0.8,
      "action": "pack → docs/multi-server-plan.md becomes anchor"
    },
    {
      "id": "learn-lane",
      "signal": "learn_backlog > 50",
      "window": "14d sustained",
      "warn_at": 0.8,
      "action": "pack → new queue + worker (celery-elevated)"
    },
    {
      "id": "auto-promote",
      "signal": "false_label_rate < 0.02",
      "window": "30d",
      "warn_at": 0.8,
      "action": "pack → remove manual-approve gate"
    },
    {
      "id": "pgbouncer",
      "signal": "pg_pool_wait_p95 > 200ms OR conn_exhaustion_events > 0",
      "window": "7d",
      "warn_at": 0.8,
      "action": "pack → pgBouncer deploy (release-elevated)"
    },
    {
      "id": "tier-routing",
      "signal": "trivial_intent_share_of_ai_cost > 0.30",
      "window": "30d",
      "warn_at": 0.8,
      "action": "pack → Gemini tier split inside provider boundary"
    },
    {
      "id": "fairness-quota",
      "signal": "single_workspace_share_of_lane > 0.40",
      "window": "3d",
      "warn_at": 0.8,
      "action": "pack → feature-control quota (feature-control-elevated)"
    },
    {
      "id": "order-lane-concentration",
      "signal": "dominant_order_ingress_share > 0.90",
      "window": "30d sustained",
      "warn_at": 0.8,
      "action": "pack → subordinate order-rail revive anchor"
    },
    {
      "id": "engagement-lane-concentration",
      "signal": "dominant_inbox_share > 0.90",
      "window": "30d sustained",
      "warn_at": 0.8,
      "action": "pack → non-Meta chat rail anchor (feature-control)"
    },
    {
      "id": "meta-hedge-event",
      "type": "event",
      "signal": "ops:signal_feed 'Platform update needs attention: meta' — PlatformUpdateItem kind='deprecation' AND severity>='high'",
      "window": "immediate",
      "action": "pack → Meta-lane hedge anchor regardless of share"
    },
    {
      "id": "roadmap-review",
      "type": "date",
      "expr": "monthly day 1",
      "action": "owner reviews Candidates + trigger states → promote/discard"
    },
    {
      "id": "post-l5-review",
      "signal": "rq_ledger_age_days >= 14 OR rq_turns_logged >= 1000",
      "window": "immediate",
      "once": true,
      "action": "owner check → re-score the tiered frontier register (G1–G8) on measured L5 data — Candidates 2026-12-14"
    }
  ]
}
```

## 4. NEVER — closed decisions (do not re-propose)

| Idea | Reason closed |
|------|---------------|
| Kafka for webhook burst | Celery broker is already the durable buffer; fix = bounded workers + drain, not a new log system |
| Edge/local vision model | pHash + vector already is the cheap local matcher; re-evaluate only with measured miss data |
| External LLM router (Groq/Llama) | New PII egress point + weak Banglish on 8B + marginal gain over `gemini-2.5-flash`; route inside Gemini tiers instead |
| Live "shadow bot" attacking prod | Synthetic traffic is fixtures-only (baseline floor); red-team = replay harness + canary tenant + adversarial pytest |
| Unattended agent on Live | Rules forbid auto-approve on Live; dead laptop = silent failure; direction is always pull, never push |
| `.env` / secrets / customer PII to any LLM | Egress policy §6 — never |
| Blanket zero-coupling rule between all feature services | Composite features (inbox reply consuming order + courier + credit context) are the product — the ban breaks the business, not the code; ratcheted edges instead (`domain-boundary-map.md`) |
| Big-bang vertical-slice rewrite of existing modules | ~140K LOC / ~358 cross-domain edges = unverifiable diff; violates verify-first + one-phase-per-chat doctrine; direction is Packwerk-style ratcheted decay, not rewrite |
| Hard "no cross-domain joins" rule | Order↔catalog↔user joins are product reality; enforce write-ownership per domain, not read-topology |

## 5. Candidates inbox (unreviewed agent discoveries)

Protocol (enforced by `.cursor/rules/architecture-roadmap.mdc`): when any
agent finds something architecture-relevant while working, it **stops and
discusses with the owner first** — no silent writes. On owner OK it lands
here as a one-line row with a proposed trigger. Monthly review (see
`roadmap-review` trigger) promotes or discards.

| Date | Found by | Idea | Proposed trigger | Owner verdict |
|------|----------|------|------------------|---------------|
| 2026-11-03 | Local×Live advisor scan (dual-agent audit) | Meta channel concentration — revenue core rides on Meta webhook/API surface; WhatsApp/Woo hedging exists but no written trigger | Meta API deprecation/policy notice, or order-ingress share via Meta channels crosses owner-set threshold for 30d → hedging anchor | **measured 2026-12-01** — Meta order share 28% all-time / **0% trailing-30d** (Woo 72%/100%); Meta inbox share ~94%. Concentration confirmed on the **engagement** rail, inverted on the **order** rail → generalized to `dominant_*_share` triggers (§3 + JSON); Meta deprecation arm kept as `meta-hedge-event`. See `docs/master-plan.md` |
| 2026-11-03 | Local×Live advisor scan | Approver bench — every elevated seat in `domain-ownership.md` sits on one person; owner absence freezes elevated work | Owner unavailable >48h while an elevated change waits → name a bench seat holder in domain-ownership | **reviewed 2026-12-01** — pending by design: no deputy exists; accepted residual risk (bus factor 1, master-plan §1). Revisit when a second engineer joins or an owner absence looms |
| 2026-11-03 | Local×Live advisor scan | Consolidation sprint — baseline-held hygiene debt (BLE001/F821/F401/I001 in hot route files) is stopped but not healed | Hot-file finding counts unchanged at baseline for ≥1 quarter → dedicated burn-down anchor + owner UNLOCK to lower baseline | **reviewed 2026-12-01** — deferred; baseline quarter runs to ~2027-02 |
| 2026-11-03 | Local×Live advisor scan | Cold-rebuild runbook — backup/restore is drilled, but a host-loss rebuild path (new VPS → restore → DNS) was not written | Landed: `docs/cold-rebuild-runbook.md` (created this scan); review at monthly cycle | **landed** — `docs/cold-rebuild-runbook.md` on `origin/main` |
| 2026-11-03 | Local×Live advisor scan | Per-domain coverage floor — aggregate 55% can hide hot-domain skew (e.g. payment high, admin low) | Any of payment/auth/order-integrity paths measured below owner-set module floor in CI → extend `check_coverage_evidence` with per-module targets | **landed 2026-12-01** — CHG-20261201-domain-coverage-floors: `coverage.domain_floors` spliced (13 domains, kernel 67 … insights 75), enforced in `check_coverage_evidence` |
| 2026-11-03 | Local×Live advisor scan | Discovery-feed gap — ~130 anchors shipped while this inbox stayed empty; agents likely never feed it | Inbox still empty at next `roadmap-review` → add an explicit candidate-feed line to the session bootstrap order in §12 | **resolved 2026-12-01** — inbox is being fed (9 rows since 2026-11-03, incl. 3 from the 2026-12-01 master-plan scan) |
| 2026-12-01 | Layer-2 verify (ruleset dormant on free org) | GitHub Team upgrade — unlocks ruleset enforcement on the private repo (`main-protection` already configured, auto-activates) | A second pusher/ops deputy joins (links to approver-bench row), or owner decides the paywall is worth it → upgrade org → verify ruleset enforces | **reviewed 2026-12-01** — owner call; low urgency (Layer-3 `APPROVED_SHA` is the physical gate; Layer-2 stays detection-only on free org) |
| 2026-12-01 | G7 rail-share measurement (master-plan scan) | Meta order-conversion silence — zero Meta-lane orders for 35+ days while Meta inbox stays active (~94% share). Lane is alive (chats flowing); the invoice→order path (`upsert_invoice_draft_order` / confirm_token binding) may be silently degraded or conversion genuinely dropped | Named owner-run check on the invoice→confirm path (Event evidence from `conversation_handling_events` / confirm-token issuance) — if broken, promote to incident packet; if organic, close with the measured note | **measured 2026-12-01** — verdict: **organic channel substitution, not code regression**. Funnel intact (last Meta-lane Draft 2026-10-26 alive, `trashed_at` never set; zero `invoice rejected` / `order save failed` across full `worker-fast` logs); zero order-intent in active Meta DMs (owner eyeball); non_woo weekly volume decayed 2→1→0 in step with the Woo ramp (77 orders wk-2026-10-12, all site pulls tagged `platform='WhatsApp'`). Reactivation is an ops/product lever; watch `dominant_order_ingress_share` |
| 2026-12-01 | G7 dependency scan (master-plan) | Pinecone dead boot-dep — `config.py` raises without `PINECONE_API_KEY`/`PINECONE_HOST_URL`, but no `app/` code imports Pinecone (pgvector is the real store). Unused SaaS gates app boot | Owner OK → remove the env-gate + dead config block (class S; verify = boot + pytest) | **landed 2026-12-01** — CHG-20261201-pinecone-boot-gate-removal: env-gate + dead block removed from `config.py`, CI env placeholders dropped; `.env.example` PINECONE lines pending owner scrub (agent `.env*` deny) |
| 2026-12-14 | AI-reply board review (CHG-20261214) | Post-L5 reply-quality review — after the reply-quality ledger lands, re-score the tiered frontier register (A: G8a det claim-check, G3 retrieval, G5 harvest; B: G8b model verifier, G2 router, G1 agentic gen, G4 task stack; C: G7 composed replies, G6 LLM-judge) on measured data | L5 ledger live ≥14 days OR ≥1k routed turns logged → owner `check` → promote only data-backed gaps; LATER must not become never-revisited | **landed 2026-12-14** — G-register recorded in §3; `post-l5-review` trigger wired in the radar JSON (`once:true` — monotonic signal alerts exactly once) |
| 2026-12-14 | AI-reply board review (CHG-20261214) | G8a deterministic claim-check — reply facts (price/address/availability) verified against structured context before send; deterministic extension of the P3 quality gate, no new provider | fabricated-claim rate or claim-mismatch count on L5 ledger above owner-set threshold → `check`/packet → extend `reply_quality_service` | **approved 2026-12-14** — Tier-A candidate; deterministic-first (G8b model verifier stays cost + egress-elevated) |
| 2026-12-14 | AI-reply board review (CHG-20261214) | G5 failure-harvest review queue — production bad replies become golden-replay fixtures after human review (teacher-forced eval flywheel) | harvested-miss volume on L5 exceeds manual triage capacity, or ≥3 same-class failures recur → `check`/packet → review-queue UX | **approved 2026-12-14** — Tier-A enabler: feeds the fixtures G1/G2/G3 bake-offs need |
| 2026-12-13 | Content Agent re-polish board meeting (CHG-20261213) | SimGym-style shopper simulation — pre-publish content scoring against a simulated merchant-audience model (predict which mix/pillar converts before the merchant posts; Meta SimGym pattern) | Content Agent measure_delta data live >=30d AND >=50 published-mix outcomes logged -> owner check -> promote only if measured deltas justify a simulation tier (else deterministic mix stays enough) | **open** — recorded at P0; deferred behind measure-loop evidence |

## 6. AI Egress Policy

Three tiers — applies to every agent and every automation:

| Tier | Data | May leave to LLM/agent? |
|------|------|-------------------------|
| **Never** | `.env`, tokens (`page_access_token`, API keys), real phone numbers/names, payment data, raw message bodies | **never** — not even "for testing" |
| **Derived only** | customer images → vision call (the function itself), visual signatures, embeddings, learned rules, aggregate metrics (counts, miss rates) | yes, minimized — signature goes, chat log does not; count goes, message does not |
| **Open** | this doc, anchors, rules, code patterns, candidates, trigger JSON | fully open — its purpose is agent context |

Rule: **adding a new external AI provider = elevated review** (packet +
approver) — a new provider is a new egress surface, regardless of cost.

## 7. Signal plane — Live → owner/agent

Three channels; direction is always Live-out, never Live-inbound-dependent:

- **PUSH (owner):** Ops Guard deduped email/Telegram (`OPS_ALERT_*`,
  `OPS_ALERT_DEDUP_SECONDS`) + dashboard `create_notification`.
- **PULL (agent):** `GET /internal/ops/readiness` (X-Ops-Token, hmac) → full
  `collect_readiness_snapshot()` JSON — DB/Redis ping, Celery worker ping,
  pm2 per-process cpu/memory, queue lengths (`celery`, `default`,
  `ai_tasks`), webhook dead-letter depth, meta queue depth.
- **FEED (landed — CHG-20261201-ops-signal-feed):** `ops:signal_feed` — every
  dispatched alert appends one whitelisted entry (bounded Redis list,
  `OPS_SIGNAL_FEED_MAX` default 200); sibling `GET /internal/ops/signals`
  (X-Ops-Token) exposes last-N (`?n=` clamped, default 50). Any session
  opens with "what fired recently" without owner copy-paste.

Every alert should carry a deployed-code-assembled **evidence block**
(trigger id, metric values, window) — verification is reading numbers,
not trusting the alert.

## 8. Remote ops v0 — phone-SSH runbook card

The IDE is never the remote control. Saved allowlisted commands for a phone
SSH app (Termius-class), always via `sudo -u mirone` or `sudo -u mirone -i`:

```bash
sudo -u mirone pm2 status
sudo -u mirone pm2 describe worker-heavy-ai
sudo -u mirone pm2 logs worker-fast --lines 80 --nostream
curl -sf http://127.0.0.1:8000/health
cd /var/www/mirone && python scripts/diagnose_celery_worker_fast.py
# celery -A app.celery_app inspect active   (queue diagnosis only)
sudo -u mirone pm2 restart worker-fast      # only when the fix is a restart
```

Restart-class needs ≠ code change. A code need waits for the morning —
incident → Evidence Pack → Local proceed → push → `APPROVED_SHA` redeploy.

## 9. Self-healing plane (editor off = non-event)

Already running on Live (verified): `check_pm2_heartbeat.sh` 5-min cron,
`reconcile_pending_payments.py` 5-min (flock), daily `backup_database.sh`,
monthly `restore_drill.sh --check-only`, `pip_audit_monthly.sh`,
`head_ai_security_scan` 15-min beat, pm2 autorestart, Ops Guard deduped
alerts, UptimeRobot on `/health`.

Extension (LATER): codify repair chains as documented `scripts/` playbooks
run by a watchdog cron — detect → safe repair → alert with outcome. Anything
outside the whitelist escalates; nothing novel is auto-fixed.

Security incidents: attack-class response belongs to the infra layer
(fail2ban/ufw/nginx rate-limit), not app code.

## 10. Enforcement depth — why advisory alone is not the plan

```
Layer 1 — laptop (fast feedback, bypassable): .mdc rules, editor hooks,
           pre_push_gate git hook. `--no-verify` exists; accept it.
Layer 2 — integration point (authority):      GitHub Actions CI on
           origin/main + branch protection. Verified 2026-12-01:
           ruleset `main-protection` exists (deletion + force-push
           blocked, required check `pytest`) but is **inert on the
           free org plan** — private-repo ruleset enforcement needs
           GitHub Team. Effective Layer 2 = CI detection only; the
           physical gate remains Layer 3. Upgrade trigger below.
Layer 3 — deploy gate (physical):             Live accepts only
           `APPROVED_SHA=<sha on origin/main>` — a CI-failed commit
           is not deployable.
```

Corollary: machine-checkable rules should live in `tests/` / CI, not only in
prose (LATER item: `test_architecture_governance.py` — validates this doc's
trigger JSON, canonical-owner line, NEVER symbols absent from `app/`, `.mdc`
frontmatter).

## 11. Distillation ritual

Plan files and chats are scratch. On every phase end and plan complete:

- anchor **Decisions** column must carry *why this path* **and** *what was
  rejected* — not just what shipped
- rejected ideas with staying power → NEVER table (one line + reason)
- discoveries → Candidates inbox (owner-gated)
- if the reasoning lives only in chat, the phase is not done

## 12. How agents use this file

1. Session start: read `.mdc` rule → this file → active anchor → packet →
   owner's NEXT CHAT block.
2. Check NOW status and whether any LATER trigger has already fired —
   `grep` the metric, or pull `/internal/ops/readiness` when on Live.
3. Finding something new → discuss → Candidates row (never silent edit).
4. Never lower the baseline floor; never re-propose NEVER rows; never put a
   login/display name in the Owner field.
