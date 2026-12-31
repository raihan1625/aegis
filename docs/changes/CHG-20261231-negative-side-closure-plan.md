# Plan: CHG-20261231-negative-side-closure

**Change ID:** CHG-20261231-negative-side-closure
**Class:** M
**Elevated:** security (P2 workflow + P4 hook script)
**Owner:** Mir Md Raihan
**Approver:** Mir Md Raihan (owner — named 2026-12-31, "prove us to Devin" directive)

Link to Evidence Pack: `C:\Users\ABC\.devin\plans\plan-7050c8405731f8fa.md` (approved plan)

## Goal

Close every closable row in `docs/ops/risk-verification-checklist.md` with
dated, checkable evidence: threat-model doc + CI manifest-verify (item 2),
empirical subagent-inheritance probe (item 5), matcher coverage-drift
detector (item 4). Monitor-only rows (1, 3, 6) stay trigger-gated — not faked.

## Invariants

Deterministic floors unchanged: the rules floor, `AGENTS.md`, the
integrity seal set, `hooks.v1.json` matcher coverage, fail-closed
semantics, append-only gate-event audit. UNLOCK window only
owner-opened, agent-closed. **Declared invariant for P4:** sealed-deny
coverage — the detector must not weaken any existing matcher or floor.

## Blast radius

`docs/` additions (threat-model, checklist edits), `.github/workflows/`
(new workflow only — never edit `pytest.yml` consumer reference),
`devin_adapter.py` + `run_matrix.py` hook scripts (P4 only, sealed),
integrity manifest regen (P4 only), register residual rows.

## Push policy

- **Final only** — commit each phase locally; one push at plan complete.
- Trigger watch: elevated surface (P4 hooks) may force a checkpoint push.

## Phases

| Phase | Scope (paths) | Verify (one command) | Status |
|-------|---------------|----------------------|--------|
| P1 | `docs/threat-model.md` (new), `docs/ops/risk-verification-checklist.md` §2 | `python .cursor/hooks/run_matrix.py` | done |
| P2 | `.github/workflows/integrity.yml` (new) | `python scripts/sync_check.py` + workflow lint | done |
| P3 | probe + checklist §5, register row, `docs/hook-surface-map.md` | probe evidence in gate-events log | done |
| P4 | hook scripts + integrity manifest (UNLOCK window) | matrix + manifest verify | done |

## Plan progress (update every phase end)

| Phase | Commit SHA | Pushed to origin/master? | Verify run | Decisions (why) | Open risks |
|-------|------------|------------------------|------------|-----------------|------------|
| P1 | 9e70739 | yes (plan-complete push) | run_matrix 153/153 | V1–V6 mapped from checklist's named enumeration (zenodo fetch 403 — used the repo's own class names); open classes declared, not padded | none |
| P2 | 1325515 | yes (plan-complete push) | sync_check checks local OK (12 seals, UNLOCK absent, sealed-clean); CI green verifies on next push | reuses `sync_check` functions — no duplicated logic | workflow green not yet observed on GitHub |
| P3 | 15d5660 | yes (plan-complete push) | probe: both child writes denied; gate-events 55→58 rows; no stray file | `devin -p` child used (run_subagent not exposed on this runtime); swe-2-1-high model-gated → swe-2-flash-medium; `-p` needed `--respect-workspace-trust false` on this clone | in-process run_subagent still untested on runtimes that expose it |
| P4 | 340af6b | yes (plan-complete push) | matrix 156/156; manifest 12 seals; UNLOCK removed pre-commit | catch-all recorder + context-line detector; backlog batch check found zero pending UNLOCK-triggered rows | detector sees only tools the runtime reports to hooks |

## Not run yet (cumulative)

- P4 gated on owner creating `integrity/UNLOCK`. — DONE, window closed.
- `genericize --check` = 1 unexplained drift (detector landed
  aegis-first; blueprint port rides next E:\Project-1 UNLOCK window —
  register backlog row opened).
- Vendor-absorption measurement report deferred: ≥30d `gate-events.jsonl`
  data matures ~2026-01-28.
- Name collision + PR #423 = monitor-only (quarterly verify / maintainer).

## Acceptance (plan complete)

- [x] Pre-commit/pre-push gate passed (`aegis-short-command.mdc`)
- [x] Full verify: matrix 156/156 green, manifest 12 seals verified,
  `genericize --check` = 1 documented drift (blueprint port scheduled)
- [x] Checklist items 2 + 5 + 4 carry dated evidence rows
- [x] All work on `origin/master` per push policy (final-only) —
  ship SHA `b8d2c298040b18c764b02eba7e2ee4b57f9aa141`; integrity CI
  green on the push (run 52959846482)
- [x] SHIP block: docs+hooks kit release — no Live redeploy required
