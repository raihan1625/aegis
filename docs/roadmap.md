# Aegis roadmap

Phases use the same convention as the source governance layer: one phase
per work session, owner proceed per phase, each phase committed.

## v0.1 — Founding + extraction (plan: 2026-12-29)

| Phase | Scope | Status |
|-------|-------|--------|
| A-P1 | Founding scaffold — git init, README, LICENSE (Apache-2.0), .gitignore, `docs/board/`, `docs/roadmap.md`, `docs/provenance.md` | done (squashed into `v0.1` root commit, tag `v0.1.0`) |
| A-P2 | Kit import — `mirone_governance_blueprint/` tree → `E:\aegis` + live drift sync (hooks trio, testdata, 6 docs) + `integrity/manifest.sha256` regen | done (squashed into `v0.1` root commit, tag `v0.1.0`) |
| A-P3 | Productization docs — `docs/extraction-map.md`, `docs/alignment-contract.md`, `docs/disproof-strategy.md`, `docs/founder/outline.md` | done (squashed into `v0.1` root commit, tag `v0.1.0`) |
| A-P4 | Self-verification — `run_matrix.py` inside aegis, manifest check, secrets sweep, clean repo | done (squashed into `v0.1` root commit, tag `v0.1.0`) |

## Deferred — named, with triggers

| Item | Trigger |
|------|---------|
| ~~Genericization pass~~ — **done 2026-12-29** (CHG-20261229-genericization P1–P4: `mirone-*` → `aegis-*`, `example-app` placeholder family, domain rules → `docs/rule-examples/`); P5 plugin-packaging **done** (consumer materialization verified 2026-12-29) | After v0.1 import verified — fired 2026-12-29 |
| ~~Measurement report~~ — "do the gates prevent enough defects to justify the time they eat". **Published 2026-12-29**: `docs/board/2026-12-29-measurement-report.md` — two-layer report: Layer A retro-mine of Nov-28→Dec-28 documented interception cases + Layer B live `gate-events.jsonl` ledger refreshed at publish (48 events / 32 blocks / 16 asks across two repos). Owner decision 2026-12-29: instrumentation landed 2026-12-28, so a pure ~30-day accrual gate would wait while Dec already held the evidence in dated commit-anchored artifacts. | ~~≥30 days of `gate-events.jsonl` data~~ → compiled from retro-mine + live ledger (MirOne Standing backlog trigger item to be updated on next touch) |
| MCP plugin / Devin Marketplace listing | ~~Measurement report published~~ — fired 2026-12-29; work tracked in the PR row below (PR #423 open, awaiting Cognition review) |
| ~~Founder dossier full write~~ — **done 2026-12-29**: `docs/founder/dossier.md` owner-signed (`cff409d`); every claim maps to a checkable artifact in `docs/founder/outline.md` | — |
| ~~Public repo~~ — **done 2026-12-29**: `github.com/raihan1625/aegis` public (private-first → rendered review → flip; review pass caught + fixed one inflated figure before exposure); tags `v0.1.0` (`7e92684`), `v0.2.0` (`cff409d` — dossier sign-off + refreshed measurement figures) | — |
| Cognition contact / marketplace PR — **opened 2026-12-29**: `CognitionAI/devin-marketplace` PR #423 (wrapper `plugins/aegis` pinned `4e59615` = `v0.2.1`, `source: url`; pin bumped `7e92684` → `b44f8bb` → `cff409d` → `4e59615`; description synced to marketplace convention — one sentence ≤200 chars, mirrors vendor manifest; wrapper tip `de47c4a`; validate `--fix`+`--fetch` green locally; OPEN + mergeable, CI awaits first-time-contributor approval). Maintenance runbook: `docs/ops/marketplace-listing.md` | Cognition review/merge |
| Advisor-layer doctrine (dual-voice checkpoint role) | Owner names direction — **MirOne backlog item, not Aegis** |

## Inversion milestone (named per board R-3)

Today: MirOne (`E:\Project-1`) is the canonical source; Aegis imports.
Milestone **I-1**: when the kit matures (genericization done + measurement
report published), Aegis becomes canonical source and MirOne consumes it
via the parity-check install path. The flip is an explicit owner decision —
never silent.

**Status: PARKED (owner decision 2026-12-31)** — both preconditions are
met, but the flip is deferred. Rationale: the kernel is still churning
(3 new residuals landed the same day — ungated egress, subagent hook
inheritance, matcher staleness), so MirOne remains the correct lab under
"kit absorbs only what canonical proves"; the two-UNLOCK sync friction
is ~1–2 windows/week, smaller than the cutover cost (delta-layer design
+ MirOne migration); and an early flip is expensive to undo.

**Revisit triggers (any one reopens the discussion):**

1. Kernel ≥30 days residual-free.
2. An external contributor requests a kernel change in the kit.
3. Post-PR-#423-merge listing posture demands canonical-first.

Before any flip discussion resumes: the delta-layer boundary design
(which MirOne domain rules stay outside the kit) must exist. Blueprint
fate preference: parity-baseline — pressure-test in the flip anchor draft.
