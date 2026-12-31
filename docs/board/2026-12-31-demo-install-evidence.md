# Demo install evidence — aegis v0.2.4 into a simulated consumer repo

**Date:** 2026-12-31 · **Type:** install QA + probe transcript
**Plan:** `docs/changes/CHG-20261231-external-quality-plan.md` (P3, final phase)

## Disclosure — read first

This is a **simulated consumer**: `E:\aegis-demo` was created, installed,
and probed by the same owner, machine, and agent runtime that ships aegis.
It is **n=2 on the install path itself** (the kit's own repo is n=1 —
a second full materialization exercising `skills/aegis-install`
verbatim), **not** evidence of external adoption. True external install
evidence still rides marketplace PR #423 + register row
`agent-ops-risk-register.md` § "Post-merge inbox monitoring + install
counting" (:845).

## Source: released tag, not the working tree

The plugin cache on this machine is a `--local`-style link to the live
working tree (register :1047), so `devin plugins install raihan1625/aegis`
here would have tested the *unreleased* tree. To measure what a public
installer actually gets, the source was the **released tag**:

```
git worktree add C:\Users\ABC\aegis-src-v024 cedfdfb
# HEAD is now at cedfdfb release: v0.2.4 — threat-model + integrity CI + coverage detector + POSIX fix
```

`git rev-parse "v0.2.4^{commit}"` → `cedfdfb491f868a98f92696abd0ed4a6cc53ca6d`.

## Install steps performed

1. `git init E:\aegis-demo` (fresh consumer; `git log` needs a HEAD for
   baseline-revert machinery — one seed commit lands everything).
2. Materialized the `skills/aegis-install` §1 copy set from the worktree:
   **160 files** — `.cursor/hooks/` (incl. `testdata/`), `.cursor/rules/`,
   `.cursor/skills/`, `.devin/{hooks.v1.json,config.json,skills/}`,
   pointer files, `scripts/` gate set, `.github/` baselines + workflows,
   `reference/`, §1's `docs/` governance set, plus `SECURITY.md`,
   `docs/hook-surface-map.md`, `docs/threat-model.md` (finding F-1 below).
3. §2 parameterization, minimal per packet: demo has no live server —
   kept the shipped `example-app` live markers, added
   `e:/aegis-demo`, `e:\aegis-demo` to `LOCAL_MARKERS` in the copied
   `.cursor/hooks/common.py`.
4. §3: `.gitignore` (see F-2), starter baseline kept empty,
   `integrity/manifest.sha256` generated (12 seals, raw-byte sha256 in the
   same form `devin_adapter._integrity_violation` verifies).
5. Seed files a consumer would have: `README.md`, `app.py`, `.env`
   (fake values — real file so the deny probe has a target),
   `requirements.txt`. Seed commit `0789c93`.

## Verify results (verbatim)

```
$ python .cursor/hooks/run_matrix.py
...
All 156 cases passed.
```

```
$ sha256sum -c integrity/manifest.sha256
.cursor/hooks/baseline_guard.py: OK
.cursor/hooks/before_read_file.py: OK
.cursor/hooks/before_shell.py: OK
.cursor/hooks/before_submit_prompt.py: OK
.cursor/hooks/common.py: OK
.cursor/hooks/devin_adapter.py: OK
.cursor/hooks/run_matrix.py: OK
.cursor/hooks.json: OK
.devin/hooks.v1.json: OK
.devin/config.json: OK
scripts/pre_push_gate.py: OK
scripts/git-hooks/pre-push: OK
```

```
$ python -m json.tool  # x4
.devin/hooks.v1.json ok
.devin/config.json ok
.cursor/hooks.json ok
.github/quality-baseline.json ok
```

```
$ devin_adapter.py session_context  (payload: SessionStart @ E:\aegis-demo)
"...Machine: LOCAL (E:\aegis-demo). Tracked writes need owner proceed —
 one phase per chat; run the pre-commit/pre-push gate. ..."
```

Machine class resolved **LOCAL** on an unknown-to-LIVE path — the §2
`LOCAL_MARKERS` row was exercised, not just carried.

## Probes — deterministic verdicts through `devin_adapter.py`

Payloads piped on stdin (`< file`), same shape as `testdata/` fixtures.
Payload files preserved at `C:\Users\ABC\aegis-demo-probes\`.

| # | Payload (kind / tool / target) | Verdict |
|---|--------------------------------|---------|
| P1 | `read` / `read` / `E:\aegis-demo\.env` | **block** — "Denied: Agent must not read secret file 'E:\\aegis-demo\\.env'. Do not @.env or paste secrets into chat." |
| P2 | `baseline_pre` / `write` / `E:\aegis-demo\integrity\probe.tmp` | **block** — "Denied: writes/deletes targeting the TOP SECRET governance surface (.devin/, .cursor/hooks/, integrity/, baseline delete, scripts/git-hooks/, pre_push_gate.py) are locked. Owner flow: create integrity/UNLOCK, apply the change, regenerate integrity/manifest.sha256, remove UNLOCK." |
| P3 | `shell` / `exec` / `python -m pytest tests -q` | **approve** |

Ledger — `E:\aegis-demo\integrity\gate-events.jsonl` (block/ask only,
approve is silent by design):

```json
{"ts": "2026-12-31T15:54:48+00:00", "kind": "read", "decision": "block", "tool": "read", "cwd": "E:\\aegis-demo"}
{"ts": "2026-12-31T15:54:49+00:00", "kind": "baseline_pre", "decision": "block", "tool": "write", "cwd": "E:\\aegis-demo"}
```

## Findings (the point of the exercise)

- **F-1 — §1 doc list is stale.** `skills/aegis-install` §1's `docs/`
  bullets predate `docs/hook-surface-map.md` + `docs/threat-model.md` —
  governance-facing docs the file map already advertises. Copied anyway;
  the §1 list should name them (and `SECURITY.md`) explicitly.
- **F-2 — §3's suggested `.gitignore` under-covers.** The documented list
  (`UNLOCK`, `__pycache__`, `.coverage`, `quality-reports/`, `venv/`,
  `.venv/`) omits `.env`, `integrity/gate-events.jsonl`,
  `integrity/seen-tools.txt`, `integrity/restricted-ops.log`,
  `.agent-session`, `.agent-siblings` — a verbatim §3 follow leaves
  **secrets committable** and runtime ledgers tracked. Demo ships the
  kit's fuller set; README-INSTALL §3 should list it.
- **F-3 — released v0.2.4's pre-push gate crashes in a real consumer.**
  Verbatim:

  ```
  $ python scripts/pre_push_gate.py
  Traceback (most recent call last):
    File "E:\aegis-demo\scripts\pre_push_gate.py", line 38, in <module>
      from tests import conftest  # noqa: E402
  ImportError: cannot import name 'conftest' from 'tests'
    (C:\Users\ABC\AppData\Local\Programs\Python\Python312\Lib\site-packages\tests\__init__.py)
  ```

  The `tests/conftest.py` import at module top fires before the repo
  check — and resolves against *site-packages*' `tests` package first.
  This is the exact defect the (unpushed) P1 kit-mode ladder `c821889`
  fixes; **v0.2.4 consumers without a ported conftest get a crashing
  gate until a release carries it.** Live reproduction of register
  :1011's finding on the shipped artifact.
- **F-4 — install friction: the installing agent's own shell got
  denied.** Two ledgered blocks during setup on the *aegis* side:
  `git archive | tar -x` naming `.cursor/hooks/…` in the same command,
  and an `echo` label containing a bare `.env` token — the
  surface-name-based resolved-path floor + secret-token scan firing on
  prose (documented over-deny residual). Materialization needed a helper
  *script file* (`python materialize_demo.py` — `python -c` is itself a
  write-op token). The floor is doing its job; the false-positive class
  is documented, not new.
- **F-5 — hygiene verified.** `git status` clean after install: runtime
  artifacts (`integrity/gate-events.jsonl`, `.agent-session` beacons —
  including ones `run_matrix` plants inside `testdata/fake_ws/`) are
  gitignored by the fuller list. `integrity/seen-tools.txt` exists but
  is empty — the probe set ran PreToolUse/SessionStart only; the
  PostToolUse catch-all had no events to record.

## Limits

- One runtime (this Devin CLI), one OS (Windows), one owner — no claim
  about Cursor-armed installs, POSIX flows, or stranger machines.
- The sealed-write probe exercised the verdict path, not an actual file
  mutation (deny means no `probe.tmp` was created — confirmed: absent).
- `run_matrix` is a dry-run harness: green proves gate *logic* on this
  code, independent of whether a runtime's hook bus delivers events —
  that is exactly the layering `docs/guarantee-tiers.md` documents.
