# Aegis provenance ledger

Source-of-truth record for what entered this repo, from where, at which
upstream SHA. Updated on every import/sync batch — chat is not the store.

## Extraction batches

| Batch | Date | Source | Upstream SHA | Contents |
|-------|------|--------|--------------|----------|
| founding-docs | 2026-12-29 | authored (board minutes) | — | README, LICENSE, .gitignore, docs/board, docs/roadmap, this file |
| kit-import | 2026-12-29 | `mirone_governance_blueprint/` @ `E:\Project-1` | MirOne HEAD `1fc70f8b8e83e54b098681fd6675509fdd44a8e2` | full blueprint tree (153 files) |
| genericization | 2026-12-29 | transform pass on kit-import (`docs/genericization-map.md` + `scripts/genericize.py`) | unchanged — upstream base stays `1fc70f8b` | CHG-20261229-genericization P1–P4: map + anchor; P2 sealed surfaces (96 writes, 6 renames); P3 rules/skills/docs (29 writes, 8 renames, 10 `git mv` → `docs/rule-examples/`); P4 leftover audit + ledger/roadmap |

## Drift-sync ledger (filled in A-P2)

Files the Oct-26 blueprint snapshot lagged vs live MirOne — synced from
live on import:

| File | Synced from | Note |
|------|-------------|------|
| `.cursor/hooks/common.py` | live | — |
| `.cursor/hooks/devin_adapter.py` | live | includes R20/R24/R25 hardening + gate-events ledger |
| `.cursor/hooks/run_matrix.py` | live | + new matrix cases |
| `.cursor/hooks/testdata/` | live | new cases (C13/C14 etc.) |
| `docs/advisor-truth-doctrine.md` | live | — |
| `docs/rule-examples/architecture-roadmap.md` | live | moved to `docs/rule-examples/` in G-P3 |
| `docs/changes/README.md` | live | — |
| `docs/cursorrules-live-ops.md` | live | — |
| `docs/rule-examples/domain-boundary-map.md` | live | moved to `docs/rule-examples/` in G-P3 |
| `docs/ops/agent-ops-risk-register.md` | live | latest scar corpus — product asset |

**Intentionally NOT synced:** `.github/quality-baseline.json` (blueprint
starter is intentional — live baseline already captured as
`quality-baseline.mirone-example.json`); blueprint-only files
(`AUDIT-2026-10-26.md`, `README-INSTALL.md`, `reference/tests-conftest.py`,
`.starter.json`); `.cursor/rules/*.mdc` (verified in-sync 2026-12-29).
