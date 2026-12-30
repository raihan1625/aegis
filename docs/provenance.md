# Aegis provenance ledger

Source-of-truth record for what entered this repo, from where, at which
upstream SHA. Updated on every import/sync batch — chat is not the store.

## Extraction batches

| Batch | Date | Source | Upstream SHA | Contents |
|-------|------|--------|--------------|----------|
| founding-docs | 2026-12-29 | authored (board minutes) | — | README, LICENSE, .gitignore, docs/board, docs/roadmap, this file |
| kit-import | 2026-12-29 | `mirone_governance_blueprint/` @ `E:\Project-1` | MirOne HEAD `1fc70f8b8e83e54b098681fd6675509fdd44a8e2` | full blueprint tree (153 files) |
| genericization | 2026-12-29 | transform pass on kit-import (`docs/genericization-map.md` + `scripts/genericize.py`) | unchanged — upstream base stays `1fc70f8b` | CHG-20261229-genericization P1–P4: map + anchor; P2 sealed surfaces (96 writes, 6 renames); P3 rules/skills/docs (29 writes, 8 renames, 10 `git mv` → `docs/rule-examples/`); P4 leftover audit + ledger/roadmap |
| forward-sync-1 | 2026-12-31 | `mirone_governance_blueprint/` @ `E:\Project-1` | MirOne `6b3936f7e7a065e9153f24baedf88cfb599142b9` (CHG-20261231-devin-floor-scope) | `.cursor/hooks/common.py` + `run_matrix.py` — `is_governance_path` home-`.devin` carve-out + F1–F4 matrix cases. **First forward-direction sync under alignment-contract rule 6**: `--check` reported exactly 1 unexplained drift (common.py, the upstream fix); token-free fix block applied identically to the aegis transform-copies; `--check` re-run → **0 unexplained drift, 23 declared-editorial**; aegis matrix 129/129 green; manifest regenerated 12/12 |
| forward-sync-2 | 2026-12-31 | `mirone_governance_blueprint/` @ `E:\Project-1` | MirOne `9f865af5` (over-reach window, `[over-reach]` register row) | `.cursor/hooks/common.py` + `run_matrix.py` — `_HOME_EXEMPT_PREFIXES` (`~/.devin/`+`~/.cursor/`), `is_restricted_path` home gate, `_HOME_TOKEN_RE` layer-1 strip, `->`/`=>`/`>=` arrow fix + F5–F8/G1–G6 cases. Rules docs synced earlier same pass (`mirone-agent-security.mdc` over-reach class + baseline owner-typed note). `--check` → **0 unexplained drift**; aegis matrix 139/139; manifests 12/12 ×3 |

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
