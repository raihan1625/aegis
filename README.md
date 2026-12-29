# Aegis

**Cross-runtime governance layer for autonomous AI engineering agents.**

Aegis is a drop-in control plane that wraps AI coding agents (Devin, Cursor,
and other hook-capable runtimes) in deterministic gates, evidence discipline,
and measurable process verification — so what an agent ships is what a
maintainer would actually merge.

Status: **v0.1 — extraction in progress** (founding + kit import).
Origin: extracted from a live production deployment — a merchant-facing AI
platform that has run governed agent workflows on real engineering work for
over seven months. The scar corpus (observed failure catalog) ships with the kit.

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
ratchet is the only layer an agent cannot disarm.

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
- **Cross-runtime** — one `decide()` core serves Cursor hooks and Devin
  hooks (`devin_adapter.py`) with no logic duplication.

## Layout

- `docs/board/` — founding board minutes (strategy + resolutions)
- `docs/roadmap.md` — phase map and deferred work with named triggers
- `docs/provenance.md` — extraction provenance and drift-sync ledger
- `README-INSTALL.md` — drop-in install guide for a new project
- `reference/` — source references for porting CI gate checks

## License

Apache-2.0 — see `LICENSE`.
