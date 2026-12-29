# Aegis roadmap

Phases use the same convention as the source governance layer: one phase
per work session, owner proceed per phase, each phase committed.

## v0.1 — Founding + extraction (plan: 2026-12-29)

| Phase | Scope | Status |
|-------|-------|--------|
| A-P1 | Founding scaffold — git init, README, LICENSE (Apache-2.0), .gitignore, `docs/board/`, `docs/roadmap.md`, `docs/provenance.md` | this plan |
| A-P2 | Kit import — `mirone_governance_blueprint/` tree → `E:\aegis` + live drift sync (hooks trio, testdata, 6 docs) + `integrity/manifest.sha256` regen | this plan |
| A-P3 | Productization docs — `docs/extraction-map.md`, `docs/alignment-contract.md`, `docs/disproof-strategy.md`, `docs/founder/outline.md` | this plan |
| A-P4 | Self-verification — `run_matrix.py` inside aegis, manifest check, secrets sweep, clean repo | this plan |

## Deferred — named, with triggers

| Item | Trigger |
|------|---------|
| ~~Genericization pass~~ — **done 2026-12-29** (CHG-20261229-genericization P1–P4: `mirone-*` → `aegis-*`, `example-app` placeholder family, domain rules → `docs/rule-examples/`); P5 plugin-packaging **done** (consumer materialization verified 2026-12-29) | After v0.1 import verified — fired 2026-12-29 |
| Measurement report — "do the gates prevent enough defects to justify the time they eat". **Revised 2026-12-29** (owner decision): instrumentation landed 2026-12-28, so a pure `gate-events.jsonl` accrual gate would wait ~30 days for *quiet-period* data while Dec (highest-velocity month) already holds the evidence in dated commit-anchored artifacts → **two-layer report**: Layer A retro-mine of Nov-28→Dec-28 documented interception cases (risk register, archived anchors, audits) + Layer B live `gate-events.jsonl` ledger through report date. | ~~≥30 days of `gate-events.jsonl` data~~ → report compiles from retro-mine + live ledger (MirOne Standing backlog trigger item to be updated on next touch) |
| MCP plugin / Devin Marketplace listing | Measurement report published |
| Founder dossier full write | Owner supplies/verifies artifact links per `docs/founder/outline.md` |
| ~~Public repo~~ — **done 2026-12-29**: `github.com/raihan1625/aegis` public (private-first → rendered review → flip; review pass caught + fixed one inflated figure before exposure); tag `v0.1.0` | — |
| Cognition contact / marketplace PR — **opened 2026-12-29**: `CognitionAI/devin-marketplace` PR #423 (wrapper `plugins/aegis` pinned `7e92684`, `source: url`; validate `--fix`+`--fetch` green locally; CI awaits first-time-contributor approval) | Cognition review/merge |
| Advisor-layer doctrine (dual-voice checkpoint role) | Owner names direction — **MirOne backlog item, not Aegis** |

## Inversion milestone (named per board R-3)

Today: MirOne (`E:\Project-1`) is the canonical source; Aegis imports.
Milestone **I-1**: when the kit matures (genericization done + measurement
report published), Aegis becomes canonical source and MirOne consumes it
via the parity-check install path. The flip is an explicit owner decision —
never silent.
