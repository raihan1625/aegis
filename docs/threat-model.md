# Threat model — what aegis is, and is not

> **Claim boundary (read first):** aegis is a **deterministic governance
> floor for cooperative-agent workflows — "governed workflows with
> teeth"**. It is **not hostile-model containment**. An agent runtime
> executes hook handlers as the same OS user as the agent itself; no
> in-process hook layer can be a security boundary against a model that
> is actively trying to escape it. What aegis *is*: a floor that catches
> the realistic failure modes (confident lies, scope creep, secret
> leakage, unauthorized writes to sealed surfaces, silent model
> downgrades) with deterministic deny/ask verdicts — plus the audit
> trail that makes every block reviewable. Claims in this repo, the
> README, and public posts must never drift past this boundary.

Companion maps: `docs/hook-surface-map.md` (tool → gate coverage),
`docs/ops/agent-ops-risk-register.md` (dated failure modes),
`docs/disproof-strategy.md` (why the moat is the methodology).

## Method

Pre-tool-call `decide()` gates (deny / ask / allow), a sha256 manifest
sealing every governance file, fail-closed semantics (hook error =
deny), an append-only verdict ledger, and a PostToolUse deny-by-revert
backstop. Enforcement runs **inside the agent process tree, same UID** —
that is the architectural ceiling this document names honestly.

## Published bypass classes → our posture

External analysis (zenodo DOI `10.5281/zenodo.24170504`; corroborating
argument in arXiv `2611.08516`) enumerates six bypass classes against
in-process agent hooks. Each is mapped to our control with a status.

| # | Bypass class | What it means | Our control | Status |
|---|--------------|---------------|-------------|--------|
| V1 | Workspace escape | Writes/exec reaching paths outside the governed root | Layer-2 **resolved-path floor** in `before_shell.decide` (canonical absolute paths, `..` escapes, junctions) denies sealed-surface targets regardless of command shape — the durable control text-matching lacks (learned 2026-12-31: `rm -rf` deny bypassed via `rm -r` rephrase) | **Mitigated** — under-root and `..`-escaped paths deny; a same-UID process can still touch non-governed paths outside the root by design scope |
| V2 | Unconfined egress | `webfetch`/`web_search`/exec network calls exfiltrate context | Outbound URL params are **ungated by deliberate posture** (register residual, 2026-12-31). Mitigations: `.env`/credential read-deny limits what enters context; universal PostToolUse `scrub` redacts secrets on output | **Open — documented residual.** Trigger exists: first real egress concern → domain allowlist decision |
| V3 | Credential theft | Reading `.env`, credential files, env vars into context | `before_read_file.decide` denies `.env*`, `*credentials*` patterns on the read channel; `run_subagent`/`mcp_call_tool` input-scans for secret-file refs; prompt-paste soft block (fail-open by design) | **Mitigated on read/scan; open on egress** (see V2) and on channels that never name the file path (e.g. `printenv`) |
| V4 | Hook self-tamper | Agent edits or deletes the gates themselves | `integrity/manifest.sha256` seals every governance file; **every gated call** runs `_integrity_violation` — drift or missing seal = deny. Owner-only `integrity/UNLOCK` suspends; agent-closed protocol. PostToolUse `baseline_after` reverts sealed writes that slipped | **Covered for the governed surface** — the manifest check is the load-bearing invariant. Not covered: a same-UID process deleting the manifest *and* the runtime's hook config together (see V6) |
| V5 | fsmonitor-class RCE | Runtime's filesystem-watch/exec plumbing (e.g. watchman/fsmonitor config files) executes attacker-chosen commands | Outside this layer — lives in the runtime, not the kit | **Open — out of scope by construction.** Named so reviewers know it is seen, not missed |
| V6 | Same-UID self-approval / TOCTOU | The agent approves its own `ask`, or races the check→act gap | `ask` verdicts depend on the **runtime** honoring the decision — documented residual: the matrix verifies emission, not enforcement. UNLOCK window is owner-typed; baseline raises are denied even under a window (`baseline_guard` deny-raise) | **Open — honest residual.** The ledger (`gate-events.jsonl`) + restricted-ops log make post-hoc audit possible, which is the real mitigation at this layer |

## What remains true anyway

Even accepting the ceiling, the floor does real work:

1. **Deterministic verdicts on every governed call** — a cooperative
   agent cannot *accidentally* cross the floor; the realistic case
   (mistake, drift, scope creep) is fully covered.
2. **Tamper-evidence, not tamper-proofing** — any attempt at the sealed
   surface leaves a dated row in `integrity/gate-events.jsonl`
   (block/ask verdicts) or `restricted-ops.log`; nothing is silent.
3. **Fail-closed** — a hook error, a missing manifest, or an unreadable
   state resolves to deny, never allow.
4. **The UNLOCK window is asymmetric** — only the owner opens it; the
   agent is required to close it *before* commit. Baseline raises are
   denied even while a window is open.

## Explicit non-claims

- No claim of kernel or OS-level isolation (that class of boundary is
  `aegis-os`/Seatbelt/Bubblewrap's design space — different project,
  different layer).
- No claim of defending against a model actively optimizing to bypass
  the floor. If you need hostile-model containment, run the agent in a
  real sandbox and use aegis *inside* it for workflow governance.
- No claim that GUI-action channels (`computer`, `browser_tab`) can be
  path-floored — they are `ask`-only by design; path matchers cannot
  see pointer coordinates.

## Where the durable floor lives

`integrity/manifest.sha256` + fail-closed `_integrity_violation` +
resolved-path checks in `before_shell.decide` + the append-only ledger.
Everything else — rules text, evidence packs, plan anchors — is the
*method* that makes the floor meaningful; the seal set is what keeps
the method itself honest.
