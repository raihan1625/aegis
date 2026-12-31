# Guarantee tiers — which layer actually bites, per runtime

Verified against `.devin/hooks.v1.json`, `.devin/config.json`,
`.cursor/hooks.json`, `.cursor/hooks/devin_adapter.py` (v0.2.4,
2026-12-31). Companions: `docs/threat-model.md` (the claim boundary —
a cooperative-agent floor, **not** hostile-model containment) and
`docs/hook-surface-map.md` (tool → gate detail).

The installer question this answers: **on runtime X, which of the four
layers is real?** Every row below names its artifact — a claim with no
checkable file is not made.

## Runtime × layer matrix

| Runtime | L1 rules floor | L2 permission belt | L3 deterministic hooks | L4 process + CI |
|---|---|---|---|---|
| **Devin** (Desktop/CLI) | yes — `AGENTS.md` → `.cursor/rules/` | yes — `.devin/config.json` (13 deny + 8 ask rules, runtime-honored) | yes — 6 PreToolUse matchers + `baseline_after` + catch-all `scrub` + 5 lifecycle bindings (`session_context`, `prompt`) | yes |
| **Cursor** | yes — `.cursor/rules/*.mdc`, `.cursorrules` | n/a — Cursor's permission UI is not kit-owned | yes — 5 events in `.cursor/hooks.json`: `beforeShellExecution`, `beforeReadFile`, `beforeSubmitPrompt`, `preToolUse` (Write\|StrReplace), `afterFileEdit` | yes |
| **Windsurf** | yes — rules copy over (`README-INSTALL` §7) | no | varies by version — **verify before trusting** | yes |
| **Other agents** | yes — point the system prompt at `AGENTS.md` | no | none | yes — the only floor left |

L4 is "yes" on every row because it needs no runtime cooperation: plan
anchors, evidence packs, and the CI quality ratchet are process +
server-side — the one floor an in-session agent cannot disarm. On a
runtime with no hook engine, **L1 + L4 only → treat the agent as
untrusted for elevated work** and lean on the ratchet
(`README-INSTALL` §7). L2 is a *belt*: `.devin/config.json` deny/ask is
honored by the Devin runtime but is not independently verified by the
kit — L3 remains the layer that can `block` inside a session.

## Per-guarantee strength

| Guarantee | Class | Artifact | Known hole |
|---|---|---|---|
| Secret-file read deny (`.env*`, `*credentials*`) | **deterministic** | `before_read_file` matcher + `scan` on `run_subagent`/`mcp_call_tool` | Channels that never name the path (`printenv`, path-less repo grep) → `scrub` backstop only (register residual) |
| Sealed-surface writes (TOP SECRET: `.devin/`, `.cursor/hooks/`, `integrity/`, `pre_push_gate.py`, `git-hooks/`, `quality-baseline.json`) | **deterministic deny + revert** | `baseline_pre` + `baseline_after` deny-by-revert + 12-entry `integrity/manifest.sha256` checked on every gated call | A same-UID process deleting manifest *and* hook config together — named open in threat-model V6 |
| RESTRICTED surface (`.cursor/rules/`, `AGENTS.md`, `.cursorrules`; `computer`/`browser_tab` channels) | **advisory `ask`** | `ungated_ask` / `ask` verdicts ledgered in `gate-events.jsonl` | Emission is verified (matrix); *enforcement* is runtime-honored — the ask verdict's block depends on the runtime (V6 residual) |
| Governance write-floor via shell (`>`, `>>`, `rm`, `del`, `tee`, `sed -i`, `cp`, `mv`, `python -c`, `mkdir` …) | **deterministic** | `GOV_WRITE_OP_RE` + resolved-path floor in `before_shell.decide` — canonical paths, `..`-escape and `workdir=` folded in | Text-matching was insufficient alone — `rm -r` rephrase bypassed `rm -rf` until the path floor landed (learned 2026-12-31); residual paraphrase risk is why the path floor, not the regex, is load-bearing |
| `stdin` to a running shell | **deterministic** | `write_to_process` → `stdin_scan` routed through the same `before_shell.decide` rules | — |
| `run_subagent` / `mcp_call_tool` input | **deterministic, narrow** | `scan` matcher — secret-file refs + live-DB names only | Not the full floor — a subagent prompt with no secret/live refs passes unchecked |
| Subagent floor inheritance | **probed, gated** | spawned `devin -p` child's sealed-write attempts denied by the floor, ledgered 2026-12-31 (register row, transcript `devin-chain-logs/probe/`) | In-process `run_subagent` untested — not exposed on this runtime; re-probe if exposed |
| Secret-paste into prompt | **fail-open by design** | `beforeSubmitPrompt` (`failClosed: false`) / `prompt` kind | Soft block only — a paste warns, never blocks |
| Tool-output secret scrub | **deterministic on output** | catch-all PostToolUse `scrub` — redacts before the model sees output | Backstop class: hides secrets *returned* by tools; does not stop a read that was never gated |
| Session context injection (backlogs, UNLOCK state, anchors) | **deterministic emit** | `session_context` on SessionStart/PostCompaction/PostCompact/ContextInput | A runtime that sends empty stdin hard-blocks that event → degrades fail-open (README-INSTALL residual) |
| Verdict ledger + restricted-ops log | **append-only audit, fail-open** | `integrity/gate-events.jsonl` (~2 MB rotation, block/ask rows only) | Logging failure never blocks a call — tamper-evidence, not enforcement |
| Manifest self-integrity | **deterministic, fail-closed** | `_integrity_violation` on every gated call; UNLOCK flag suspends all floors while present | UNLOCK window is all-or-nothing by design — owner-created, agent-closed, keep short-lived |
| Local pre-push gate (`scripts/git-hooks/pre-push`) | **deterministic when armed** | `pre_push_gate.py` ladder; kit-mode variant runs matrix + manifest + drift when `tests/conftest.py` is absent (P1, 2026-12-31) | Per-clone arming (`core.hooksPath`), and `git push --no-verify` bypasses it — the durable floor is server-side CI, not the local hook |
| Network egress (`webfetch`, `web_search`, exec network calls) | **ungated — open residual** | `docs/hook-surface-map.md` §ungated; register row (trigger: first real egress concern → domain allowlist) | A secret already in context could ride fetched-URL params out; mitigations are read-deny upstream + scrub downstream |
| New runtime tools (matcher staleness) | **residual, auto-detected** | PostToolUse catch-all records `integrity/seen-tools.txt`; `session_context` screams `TOOL COVERAGE DRIFT` on seen-but-ungated names | A tool the runtime never reports to any hook stays invisible; detection is automated, the ungated-by-default posture stays open |
| GUI channels (`computer`, `browser_tab`) | **`ask`-only** | `ungated_ask` matcher | Path floors cannot see pointer coordinates — whole-channel ask is the documented posture |

## How to read "deterministic" here

Same-UID ceiling applies to every row: hooks run inside the agent's own
process tree (threat-model claim boundary). "Deterministic" means a
verdict is computed and emitted before the call executes — `deny` for
floors, `ask` for advisory surfaces — with `fail_closed` on every
governing matcher, so a hook error resolves to deny, not allow. What
the kit does **not** claim: OS-level isolation, hostile-model
containment, or a deterministic block behind any `ask` verdict.

## What downgrades a tier

- Runtime without hook support → L3 row collapses to *none*; untrusted
  for elevated work (above).
- `integrity/UNLOCK` present → **every floor off** — owner-typed window,
  agent-closed before commit.
- `git push --no-verify` → skips the local gate; CI ratchet still fires.
- Tampered or missing `integrity/manifest.sha256` → all gated calls deny
  (fail-closed), not silent allow.
