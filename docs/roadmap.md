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
| Measurement report — "do the gates prevent enough defects to justify the time they eat" (same-task stock vs governed defect-escape comparison) | ≥30 days of `gate-events.jsonl` data — trigger already armed in MirOne Standing backlog |
| MCP plugin / Devin Marketplace listing | Measurement report published |
| Founder dossier full write | Owner supplies/verifies artifact links per `docs/founder/outline.md` |
| Public repo + Cognition contact (artifact-first, per board R-2) | Measurement report + dossier ready |
| Advisor-layer doctrine (dual-voice checkpoint role) | Owner names direction — **MirOne backlog item, not Aegis** |

## Inversion milestone (named per board R-3)

Today: MirOne (`E:\Project-1`) is the canonical source; Aegis imports.
Milestone **I-1**: when the kit matures (genericization done + measurement
report published), Aegis becomes canonical source and MirOne consumes it
via the parity-check install path. The flip is an explicit owner decision —
never silent.
