# Extraction map — what is Aegis, what stays in MirOne

Board decision 2026-12-29: the product is **data + methodology**; code is the
carrier. This map is the boundary of the kit.

## Portable — ships in Aegis

| Layer | Contents | Notes |
|-------|----------|-------|
| Deterministic gates | `.cursor/hooks/` (common, before_*, baseline_guard, devin_adapter, run_matrix + testdata), `.cursor/hooks.json`, `.devin/hooks.v1.json`, `.devin/config.json` | Runtime-agnostic core: one `decide()` serves Cursor + Devin; adding a runtime = one adapter |
| Policy templates | `.cursor/rules/*.mdc` (13 files), `AGENTS.md`, `.agent.md`, `.cursorrules` | v0.1 keeps `mirone-*` names (provenance); genericization is a named phase |
| Methodology | `docs/evidence-pack-template.md`, `docs/changes/` anchor system, `docs/enterprise-change-workflow.md`, `docs/domain-ownership.md`, `docs/owner-collab-doctrine.md`, truth-doctrine docs, incident runbook, `docs/changes/_template-plan.md` | The "how to think" layer — portable verbatim |
| Measurement | `integrity/` manifest scheme, `gate-events.jsonl` schema, risk-register format (`docs/ops/agent-ops-risk-register.md` ships as the worked corpus) | The scar corpus is the product's spine |
| CI gates | `scripts/pre_push_gate.py`, `scripts/git-hooks/pre-push`, `.github/workflows/pytest.yml`, quality-baseline starter | Consumer ports `check_*` per `reference/tests-conftest.py` |
| Skills | `.cursor/skills/`, `.devin/skills/` (evidence-pack, live-incident, live-redeploy, plan-complete) | Runtime twins already exist |

## MirOne-bound — reference implementation, not product

| Surface | Why it stays |
|---------|--------------|
| Feature Control matrix + `extra_config` semantics | MirOne's plan/pricing domain model |
| Celery queue lanes, Socket.IO polling, Redis locks | MirOne infrastructure |
| Wallet/credits ledger, payment idempotency rules | Merchant money domain |
| Meta webhook ingress, courier, OmniAds engines | Product internals |
| `/var/www/mirone` Live paths, pm2 allowlist | MirOne's production topology |

These remain as **worked examples** inside kit docs — neutral labels, no
merchant identity — proving the patterns survived real production.

## What the consumer must parameterize (install-time)

Per `README-INSTALL.md` §2: machine/workspace path detection, secret-file
basenames, plan-anchor paths, quality-baseline seeding, `python` vs
`python3` in hook commands, runtime identity strings (`MIRONE SESSION
CONTEXT` banner text is a cosmetic hardcode — genericization pass).
