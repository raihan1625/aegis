# Aegis Governance Blueprint — Portable Install

Extracted from `E:\Project-1` on 2026-10-26 (post-P3 governance hardening,
**patched** against `AUDIT-2026-10-26.md` same day — see "Patch status").
This folder is a **drop-in governance layer** for any project + agent runtime:
deterministic tool gates, secret-scrub, session-context injection, plan
anchors, owner-proceed discipline, self-integrity enforcement, and a CI
quality ratchet.

## Architecture (4 layers, weakest → strongest)

```
Layer 1  Prompt policy     AGENTS.md / .agent.md / .cursorrules / .cursor/rules/*.mdc
Layer 2  Permission belt   .devin/config.json (deny/ask) — runtime-honored
Layer 3  Deterministic     .devin/hooks.v1.json → .cursor/hooks/devin_adapter.py
         hooks             .cursor/hooks.json  → .cursor/hooks/before_*.py + baseline_guard.py
         + self-integrity  integrity/manifest.sha256 verified on EVERY gated call
Layer 4  Process + CI      docs/changes/*-plan.md anchors · handoff template ·
                           .github/quality-baseline.json ratchet · .github/workflows/pytest.yml
```

Layer 3 is the only layer that can `block` inside a session. Layer 4's CI
ratchet is the only layer an agent cannot disarm.

> **Enforcement scope:** these gates are enforced once materialized into
> your repo at project level. Hooks delivered *through* a plugin channel
> would be fail-open per platform docs — which is why install writes them
> into your repo instead.

Per-runtime honesty matrix — which of these layers is actually enforced
on Devin, Cursor, and hookless runtimes: `docs/guarantee-tiers.md`.

## File map

| Path | Role |
|------|------|
| `.devin/hooks.v1.json` | Devin hook wiring: PreToolUse/PostToolUse/SessionStart/PostCompact/UserPromptSubmit — matchers cover exec, read-class tools (grep, notebook_read, find_file_by_name, code_search, mcp_read_resource), write-class tools (+notebook_edit), write_to_process, run_subagent/mcp_call_tool |
| `.devin/config.json` | Devin permission belt: deny `.env*` R/W/E + deny writes to `.devin/`, `.cursor/hooks/`, `integrity/`; ask `git commit/push` |
| `.devin/skills/*/SKILL.md` | Canonical skills (evidence-pack, live-incident, live-redeploy, plan-complete) with `allowed-tools` + `permissions.deny` |
| `.cursor/hooks.json` | Cursor-side wiring (beforeShellExecution, beforeReadFile, beforeSubmitPrompt, preToolUse, afterFileEdit) |
| `.cursor/hooks/common.py` | Shared gates: machine detect, live allowlist, secret regexes, baseline diff, governance write-floor, fail-closed stdin |
| `.cursor/hooks/before_shell.py` | Live default-deny allowlist + Local gates + governance write-floor |
| `.cursor/hooks/before_read_file.py` | `.env`/credentials read deny |
| `.cursor/hooks/before_submit_prompt.py` | Secret-paste soft block (fail-open) |
| `.cursor/hooks/baseline_guard.py` | quality-baseline raise deny + deny-by-revert + governance-path floor |
| `.cursor/hooks/devin_adapter.py` | Devin payload↔Cursor-gate bridge; pm2 rewrite; context injector; output scrubber; **integrity check** |
| `.cursor/hooks/run_matrix.py` + `testdata/` | 156-case behavioral dry-run harness — run after ANY change |
| `.cursor/rules/*.mdc` | Policy rules (execution source) |
| `.cursor/skills/` | Cursor-side skill twins |
| `AGENTS.md`, `.agent.md`, `.cursorrules` | Pointer files (all defer to `.cursor/rules/`) |
| `docs/` | evidence-pack-template, enterprise-change-workflow, domain-ownership, changes/ anchor system, live-ops, risk register |
| `.github/quality-baseline.json` | **starter** (all empty, floor 0) — ratchet starts here |
| `.github/quality-baseline.mirone-example.json` | Real MirOne baseline — worked-example schema reference (reference deployment) |
| `tests/baseline-tenant-scope.json` | **optional, owner-created** tenant-scope ratchet baseline — agent writes denied by design (owner seeds it); matrix skips ratchet cases when absent |
| `.github/workflows/pytest.yml` | CI parity reference (tailor to your stack) |
| `scripts/redeploy.sh`, `post_deploy_smoke.sh` | APPROVED_SHA deploy discipline reference |
| `scripts/pre_push_gate.py` + `scripts/git-hooks/pre-push` | Local pre-push gate — full CI-parity ladder + suite; needs `tests/conftest.py` `check_*` gates ported first (see `reference/tests-conftest.py`) |
| `reference/tests-conftest.py` | Source of `check_*` CI gates to port into your `tests/conftest.py` |
| `integrity/manifest.sha256` | Checksums of every gate file — **verified on every gated call** |
| `docs/hook-surface-map.md` | Which agent tools hit which gate — and what is deliberately ungated |
| `docs/guarantee-tiers.md` | Per-runtime guarantee matrix — which layers bite on Devin vs Cursor vs hookless, and which claims are advisory/fail-open |
| `integrity/UNLOCK` (untracked) | Owner-created maintenance flag — skips integrity + write-floor |
| `environment.example.yaml` | Devin DRS snapshot blueprint (reference) |

## Day-0 install (new empty project)

### 0. Prerequisites

- `python --version` resolves on PATH **as `python`** (hooks hardcode it).
  Linux/macOS with only `python3`: either symlink, or sed every hook command:
  `grep -rl '"python ' .devin/hooks.v1.json .cursor/hooks.json` → replace
  `python ` with `python3 `.
- `git init` done (hooks call `git log`/`git show`; they degrade gracefully
  before the first commit, but the baseline revert needs a real HEAD).
- Python ≥ 3.10 for the hook scripts (`str | None` unions).
- **Windows local plugin install** (`devin plugins install --local .`):
  needs symlink privilege — enable Developer Mode (Settings → For
  developers) or run the install elevated once. A directory-junction
  fallback does not work; the installer calls `symlink()` unconditionally.

### 1. Copy the tree into your repo root

```bash
cd /path/to/new-project
cp -r /path/to/aegis/. ./   # the kit checkout — exclude .git/
```

Everything lands at the same relative path it had in Aegis — the hook
commands (`.cursor/hooks/...`) resolve unchanged.

### 2. Parameterize identity hardcodes (MANDATORY)

These files contain Aegis-specific paths/names. Search-and-replace before
first use — leftover Aegis markers silently misclassify machines.

| File | Change |
|------|--------|
| `.cursor/hooks/common.py` | `LIVE_MARKERS` ← your prod path · `LOCAL_MARKERS` ← your dev path(s) · `LIVE_DB_RE` ← your prod DB names/URLs · `_LIVE_SHELL_PART_RES` ← your health URL/port, ops scripts, pm2 user · `_LIVE_REDEPLOY_RE` ← your deploy script path |
| `.cursorrules` | §0 machine table (paths, DB names) · §1–7 replace with YOUR architecture (keep §8 agent-security shape) |
| `.cursor/rules/aegis-*.mdc` | `E:\example-app` → your local path · `/var/www/example-app` → your live path · `example_app_local`/`example_app_db` → your DB names · rename files `aegis-*` → `<project>-*` if you like (update `.agent.md`/`AGENTS.md` refs) |
| `.devin/skills/`, `.cursor/skills/` | Same path substitutions in every `SKILL.md` |
| `docs/` | `domain-ownership.md` seats → your people · `cursorrules-live-ops.md` live paths/users |
| `.cursor/hooks/testdata/*.json` | `cwd` values: local fixtures → your path; live fixtures → your `LIVE_MARKERS` value (or keep `/var/www/example-app` if you keep that marker) |
| `.github/workflows/pytest.yml` | DB name, `FLASK_APP`, `scripts/*.sh` exec-bit list, `--cov` target |
| `scripts/redeploy.sh` | Heavy: rewrite for your server (or drop + remove from the live allowlist) |
| `.cursor/rules/aegis-short-command.mdc`, `docs/owner-collab-doctrine.md` | Working language — the kit ships the upstream owner's **বাংলা লিপি** reply rule (§"Reply language" / §3). Rewrite both spots for your preferred agent reply language. Not covered by the `example-app` sweep — a doctrine-text choice, not an identity marker |

Fast discovery of leftovers:

```bash
grep -rniE 'example-app|example_app' \
  --exclude-dir=reference --exclude=AUDIT-2026-10-26.md \
  --exclude=quality-baseline.mirone-example.json --exclude=README-INSTALL.md .
```

Everything it prints is a customization point (the `reference/` and
`*example*` files are intentionally untouched).

### 3. Baseline + ignore

- `.github/quality-baseline.json` ships as the empty starter — keep it.
  Your first CI run populates findings; from then on the ratchet only shrinks.
- Add to `.gitignore`: `__pycache__/`, `*.pyc`, `.coverage`,
  `quality-reports/`, `venv/`, `.venv/`, **`integrity/UNLOCK`**,
  `integrity/gate-events.jsonl`, `integrity/restricted-ops.log`,
  `integrity/seen-tools.txt`, `.agent-session`, `.agent-siblings`,
  **`.env`, `.env.*`** — secrets and runtime ledgers stay untracked.
  **Never** gitignore `.cursorrules`, `.devin/`, `.cursor/hooks/`,
  `integrity/manifest.sha256`, or `docs/changes/` — gates must be tracked.

### 4. Wire the CI ratchet

- Port the `check_*` functions you need from `reference/tests-conftest.py`
  into your `tests/conftest.py`: `check_ruff_lint`, `check_ruff_format`
  (the pre-push minimum), plus `check_bandit`, `check_coverage_evidence`,
  `check_npm_audit`, `check_pip_audit` as applicable.
- Aegis-specific ones (`check_typed_boundary`, `check_migration_contract`,
  `check_local_migration_state`, `check_tailwind_drift`) — port only if your
  stack has the same shape (Flask/Alembic/Tailwind).
- Tailor `.github/workflows/pytest.yml` to call them. **The ratchet is the
  one floor an in-session agent cannot disarm — do not skip this.**

### 5. Regenerate the integrity manifest (ACTIVE enforcement)

The adapter verifies every manifest entry on **every gated call** — any hash
mismatch, missing file, or absent manifest blocks ALL hook kinds (rc 2).

```bash
mkdir -p integrity
sha256sum .cursor/hooks/*.py .cursor/hooks.json \
  .devin/hooks.v1.json .devin/config.json \
  scripts/pre_push_gate.py scripts/git-hooks/pre-push \
  > integrity/manifest.sha256
```

**Two-class surface (CHG-20261227):** TOP SECRET — `.devin/`,
`.cursor/hooks/`, `integrity/`, `quality-baseline.json`,
`scripts/pre_push_gate.py`, `scripts/git-hooks/` — agent writes denied
without UNLOCK (shell write-ops AND write/edit/apply_patch/notebook_edit;
shell targets are resolved against the effective cwd, so `workdir=` and
bare-name `UNLOCK`/`manifest.sha256` tricks are denied too).
RESTRICTED — `.cursor/rules/`, `AGENTS.md`, `.agent.md`, `.cursorrules`,
and the `computer`/`browser_tab` tools — every write/call asks the owner
on screen (`decision: ask`), no flag file needed. `.devin/config.json`
mirrors both at the permission layer.

**Maintenance window discipline:** agents cannot write TOP SECRET paths
without UNLOCK. To change the gates:

1. Owner creates `integrity/UNLOCK` (manual, untracked — an agent cannot
   create it once the floor is active).
2. Apply the change.
3. Re-run the `sha256sum` line above.
4. `rm integrity/UNLOCK`.

While UNLOCK exists the floor and integrity check are skipped — treat it
like a root shell: short-lived, owner-created only.

### 6. Verify

```bash
python .cursor/hooks/run_matrix.py          # expect "All N cases passed."
python -c "import json;[json.load(open(f)) for f in ('.devin/hooks.v1.json','.devin/config.json','.cursor/hooks.json','.github/quality-baseline.json')]"
echo '{"hook_event_name":"SessionStart","cwd":"'$(pwd)'","workspace_roots":["'$(pwd)'"]}' \
  | python .cursor/hooks/devin_adapter.py session_context
```

The last one must print `additionalContext` containing your machine class.
A tamper smoke-test: `sha256sum -c integrity/manifest.sha256` → all OK.

> **Windows Git Bash caveat:** `$(pwd)` emits `/e/...` — a POSIX path the
> Windows runtime can't resolve, and an unescaped `\` collapses into
> invalid JSON. The probe then fails **closed** (deny on unverifiable
> input) — that's the designed behavior, not a broken install. Probe
> with a Windows-resolvable `cwd` (e.g. `E:\repo`) and proper JSON
> escaping.

### 7. Activate per editor/runtime

| Runtime | Activate | Reads |
|---------|----------|-------|
| Devin Desktop/CLI | automatic | `.devin/hooks.v1.json`, `.devin/config.json`, `.devin/skills/`, `AGENTS.md` |
| Cursor | automatic | `.cursor/hooks.json`, `.cursor/rules/*.mdc`, `.cursor/skills/`, `.cursorrules`, `.agent.md` |
| Windsurf | copy `.cursor/rules/*.mdc` contents (or `.cursorrules`) into Windsurf rules/memories; hook support varies — verify before trusting Layer 3 | rules only |
| Other agents | point system prompt at `AGENTS.md` | rules only |

If your runtime has no hook engine: **only Layers 1/2/4 apply** — treat the
agent as untrusted for elevated work and lean on the CI ratchet.

## Operating discipline (what you bought)

- Owner short-commands: `check`/`pack` → evidence pack, stop · `proceed`/
  `kor`/`ha` → implement ONE named phase · `redeploy` → APPROVED_SHA only.
- One phase per chat; M+/L+ work requires a `docs/changes/<ID>-plan.md`
  anchor before first code.
- Pre-commit/pre-push gate lives in `aegis-short-command.mdc` — pytest
  green + Ruff ratchet + clean `git status` before `push origin main`.
- Live is pull-only; agent terminal there is allowlist-only.

## Patch status (2026-10-26 — audit findings sealed)

Findings 1–5, 7 from `AUDIT-2026-10-26.md` are **closed** (matrix: 125 cases):

- [x] Governance files agent-writable → integrity manifest verified every
  call + write-floor on `.devin/`, `.cursor/hooks/`, `integrity/` (owner
  UNLOCK window for maintenance).
- [x] Shell redirect/delete of baseline → `GOV_WRITE_OP_RE` floor in
  `before_shell` (covers `>`/`>>`/`rm`/`del`/`tee`/`sed -i`/`cp`/`mv`/
  `python -c`/`mkdir` …).
- [x] `exec` `workdir` → folded into session cwd/roots for live detection.
- [x] Non-`read` tools → read matcher widened (grep, notebook_read,
  find_file_by_name, code_search, mcp_read_resource); `write_to_process`
  gated via `stdin_scan`; `run_subagent`/`mcp_call_tool` via `scan`.
- [x] Empty/malformed payload → hard block, exit 2 (`read_stdin_json`).
- [x] Multi-`pm2` segments, `apply_patch` `*** Delete File:`, `git show`
  timeout, scrub gaps (`_PASS`/`_PWD`, `key: value`, URI creds).

**Residual (documented, accepted):**

- `ask` verdicts are still advisory-approve — no deterministic push block;
  the CI ratchet remains the final floor.
- Live detection is still substring-based — keep your live path in
  `LIVE_MARKERS` exactly as deployed (no symlinked aliases).
- Shell variable/glob obfuscation of secret paths (`f=".""env"`) still beats
  literal matching — scrub is the backstop; `_PASS`/`_PWD`/URI forms now
  covered.
- Repo-wide grep with no `path` can't be path-denied — scrub backstop only.
- UNLOCK window is all-or-nothing: while it exists every floor is off —
  keep it short-lived; it is untracked and gitignored.
- SessionStart on a runtime that sends empty stdin now hard-blocks — that
  event has no `fail_closed`, so the runtime degrades to fail-open.
