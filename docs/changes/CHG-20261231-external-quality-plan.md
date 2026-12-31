# Plan: CHG-20261231-external-quality

**Change ID:** CHG-20261231-external-quality
**Class:** M
**Elevated:** security (P1 touches TOP SECRET `scripts/pre_push_gate.py`)
**Owner:** Mir Md Raihan
**Approver:** Mir Md Raihan (owner — plan approved via Devin plan review 2026-12-31)

Link to Evidence Pack: `C:\Users\ABC\.devin\plans\plan-c18b6d900b260590.md` (approved plan)

## Goal

Close three negative-side gaps in the kit: (P1) dogfood the shipped
pre-push gate on this clone via a kit-mode ladder, (P2) publish a
per-runtime guarantee-tier honesty doc, (P3) produce n=2 install evidence
from a fresh simulated-consumer demo repo. Theme repo stays hookless.

## Invariants

Deterministic floors unchanged: rules floor, `AGENTS.md`, the integrity
seal set, `hooks.v1.json` matcher coverage, fail-closed semantics,
append-only gate-event audit. UNLOCK window owner-opened, agent-closed.
**Declared invariant for P1:** the consumer path (`tests/conftest.py`
present) is byte-identical in behavior — kit-mode only activates on
conftest-miss. Every kit step fails closed except documented skips.

## Blast radius

`scripts/pre_push_gate.py` (sealed), `integrity/manifest.sha256` (sealed,
regen), `docs/guarantee-tiers.md` (new), `README-INSTALL.md`, `README.md`
(cross-links), `docs/ops/agent-ops-risk-register.md` (row :1002 flip +
evidence rows), `docs/board/<date>-demo-install-evidence.md` (new),
local `git config core.hooksPath` (untracked).

## Push policy

- **Final only** — commit each phase locally; one `git push origin master`
  at plan complete.
- Trigger watch: P1 is elevated (sealed surface) — checkpoint push if the
  owner asks or a sibling anchor emerges.

## Phases

| Phase | Scope (paths) | Verify (one command) | Status |
|-------|---------------|----------------------|--------|
| P1 | `scripts/pre_push_gate.py`, `integrity/manifest.sha256`, register row, local `core.hooksPath` | `python scripts/pre_push_gate.py` (kit ladder) + `python .cursor/hooks/run_matrix.py` | done |
| P2 | `docs/guarantee-tiers.md` (new), `README-INSTALL.md`, `README.md` links | doc review + link check | done |
| P3 | `E:\aegis-demo` install + probes, `docs/board/` evidence doc | demo `run_matrix` green + gate-events rows captured | done |

## Plan progress (update every phase end)

| Phase | Commit SHA | Pushed to origin/master? | Verify run | Decisions (why) | Open risks |
|-------|------------|------------------------|------------|-----------------|------------|
| P1 | c821889 | no (final-only) | `pre_push_gate.py` self-run `[kit] 5/5 PASS`; matrix 156/156; manifest 12 seals; sync_check OK except sealed-clean (pre-commit) + genericize (expected-drift arg is gate-internal) | `_MissingConftest` placeholder over ImportError fallback — fail-closed, keeps consumer table buildable; declared-drift ratchet file `scripts/genericize.expected-drift`=3 (3 aegis-first drifts pending E:\Project-1 UNLOCK backport, register :991) | `git config core.hooksPath` is agent-denied by design — owner runs `git config core.hooksPath scripts/git-hooks` to finish arming this clone |
| P2 | acd2c67 | no (final-only) | doc review + link check — every path/matcher/count in `docs/guarantee-tiers.md` re-verified against `.devin/hooks.v1.json`, `.devin/config.json`, `.cursor/hooks.json`, manifest (12 seals), register rows; cross-links landed in `README-INSTALL.md` (§Architecture + file map) and `README.md` | matrix phrased "which layer is real", not "which exists" — L2 marked belt-not-wall (runtime-honored); every row carries an artifact or a register residual ref (board guard) | `TOOL COVERAGE DRIFT` trigger fired this session — `exit_plan_mode`, `write_plan` seen-but-undeclared; fix needs sealed `_DECLARED_UNGATED_TOOLS` edit → rides next UNLOCK window (register matcher-staleness row) |

## Not run yet (cumulative)

- Owner step: `git config core.hooksPath scripts/git-hooks` (agent-denied;
  completes the arm). Until run, the gate self-run above is the evidence.
- `genericize --check` = 3 declared drift — backport rides the next
  `E:\Project-1` UNLOCK window (register :991), then ratchet file → 0.
- `TOOL COVERAGE DRIFT` live: `exit_plan_mode`, `write_plan`, `glob`
  in `seen-tools.txt` but undeclared — declaring needs sealed
  `_DECLARED_UNGATED_TOOLS` (devin_adapter.py) + hook-surface-map table
  row → next aegis UNLOCK window (register :976 trigger fired).
  `glob` = runtime-reported name for `find_file_by_name` (recorded
  during P3); it is *read-class* — likely belongs in the read matcher,
  not the ungated set. Decide in the window.
- Install-doc gaps found by the P3 demo (evidence doc F-1/F-2):
  `skills/aegis-install` §1 doc list doesn't name `SECURITY.md`,
  `docs/hook-surface-map.md`, `docs/threat-model.md`; README-INSTALL
  §3 `.gitignore` list omits `.env` + runtime-ledger/beacon entries.
  Doc fix = unsealed, rides any later pass.
- Demo artifacts are machine-local, not pushed: `E:\aegis-demo`
  (seed `0789c93`), `C:\Users\ABC\aegis-src-v024` (v0.2.4 worktree —
  `git worktree remove` when done), `C:\Users\ABC\materialize_demo.py`,
  `C:\Users\ABC\aegis-demo-probes\` payloads.

## Acceptance (plan complete)

- [ ] Pre-commit/pre-push gate passed (`aegis-short-command.mdc`)
- [ ] Full verify: matrix green + gate self-run green + sync_check OK
- [ ] All work on `origin/master` per push policy (final-only)
- [ ] Register row :1002 flipped with dated evidence; demo evidence doc
  committed labeled "simulated consumer"
- [ ] Docs+kit change — no Live redeploy required; ship SHA printed
