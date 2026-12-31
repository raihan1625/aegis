# Aegis

**Cross-runtime governance layer for autonomous AI engineering agents.**

Aegis is a drop-in control plane that wraps AI coding agents (Devin, Cursor,
and other hook-capable runtimes) in deterministic gates, evidence discipline,
and measurable process verification — so what an agent ships is what a
maintainer would actually merge.

Status: **v0.2.1 — shipped** (public repo; Devin Marketplace listing under
review — [CognitionAI/devin-marketplace#423](https://github.com/CognitionAI/devin-marketplace/pull/423)).
Origin: extracted from a live production deployment — a merchant-facing AI
platform that has run governed agent workflows on real engineering work for
over seven months. The scar corpus (observed failure catalog) ships with the kit.

## Who it's for — and the pain it removes

For anyone running AI coding agents on a repo they can't review
line-by-line — solo builders shipping real products with Devin/Cursor
agents, or teams adopting agent workflows. The agent will report "done."
Aegis is the layer that decides what it may do, verifies what it actually
did, and keeps a written record of both.

Measured, not marketed:

- **125-case** hook-decision matrix — every gate verdict is a tested
  case (`python .cursor/hooks/run_matrix.py`)
- **48 machine-logged gate events** in the ledger's first ~60 hours —
  32 blocks, 16 owner asks (`integrity/gate-events.jsonl`, two repos)
- **25 dated failure modes** in the shipped risk register — the scar
  corpus that taught the gates what to catch
- Extracted from a production SaaS: 7.4 months, 3,650 commits, 323
  archived change plans — see the
  [measurement report](docs/board/2026-12-29-measurement-report.md)

## Architecture (4 layers, weakest → strongest)

```
Layer 1  Prompt policy     AGENTS.md / .agent.md / .cursorrules / .cursor/rules/*.mdc
Layer 2  Permission belt   .devin/config.json (deny/ask) — runtime-honored
Layer 3  Deterministic     .devin/hooks.v1.json → .cursor/hooks/devin_adapter.py
         hooks             .cursor/hooks.json  → .cursor/hooks/before_*.py + baseline_guard.py
         + self-integrity  integrity/manifest.sha256 verified on EVERY gated call
Layer 4  Process + CI      docs/changes/*-plan.md anchors · handoff template ·
                           .github/quality-baseline.json ratchet · CI parity
```

Layer 3 is the only layer that can `block` inside a session. Layer 4's CI
ratchet is the only layer an agent cannot disarm. Per-runtime honesty
matrix — which layers bite on Devin, Cursor, and hookless runtimes:
[`docs/guarantee-tiers.md`](docs/guarantee-tiers.md).

## What it does

- **Deterministic tool gates** — shell/read/write/prompt hooks that deny
  secrets reads, sealed-surface writes, and unapproved actions *before* they
  execute. `fail_closed` by design.
- **Self-integrity** — `integrity/manifest.sha256` pins every gate file; a
  tampered gate disarms nothing.
- **Evidence discipline** — evidence packets, plan anchors, truth registers:
  every claim maps to a checkable artifact.
- **Measurement** — `gate-events` ledger + risk-register format turn
  "is governance worth it" into a measurable question.
- **Self-observing** — every gate verdict is machine-logged; session
  context (chat depth, standing backlog, model identity) is re-measured
  and injected on every session start. The layer learns at runtime,
  not just enforces.
- **Cross-runtime** — one `decide()` core serves Cursor hooks and Devin
  hooks (`devin_adapter.py`) with no logic duplication.

## Layout

- `docs/founder/` — the founder dossier + measured fact sheets
  (every claim → checkable artifact)
- `docs/case-study-governed-ai-workforce.md` — the publishable method
  story: "I don't write the code. I govern the AI that does."
- `docs/board/` — founding board minutes, measurement report, audits
- `docs/roadmap.md` — phase map and deferred work with named triggers
- `docs/provenance.md` — extraction provenance and drift-sync ledger
- `docs/` — full index in [`docs/README.md`](docs/README.md)
- `README-INSTALL.md` — drop-in install guide for a new project
- `reference/` — source references for porting CI gate checks

## License

Apache-2.0 — see `LICENSE`.
