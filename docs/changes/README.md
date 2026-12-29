# Change plan anchors (multi-phase Local work)

Chat handoff alone is not enough for **class M+**, **class L/XL**, or **two or more implementation phases**. The agent must create or update a **plan anchor** in this folder before the first `proceed` that touches code (P1 rules-only may reference the packet only).

## File naming

`docs/changes/<Change-ID>-plan.md` — same `Change ID` as the Evidence Pack (e.g. `CHG-20251007-social-sync-plan.md`).

Copy structure from [`_template-plan.md`](./_template-plan.md).

### Signal contract (hook + gate shared)

- `_`-prefixed files (`_template-plan.md`, future fixtures) are templates —
  never scanned by the session-context hook or `check_anchor_consistency`.
- Phase labels are `P\d+` (`P1`, `P2`…). The session signal and the gate read
  `## Phases` rows matching `| Pn |` only — custom labels (`R1`, `B-P1`,
  `V-P1`, `P1 (only)`) are **invisible** to both; use `P\d+` when the phase
  must surface in the "Active plan anchors" signal.
- A `P\d+` phase with Status `pending`/`in progress` that already has a
  covering Plan-progress row (committed work) is a violation — flip Status
  to `done` when the progress row lands (stamp-forward / stamp-closure).
- Status vocabulary is **exact-match** (`pending`, `in progress`, `done`,
  `blocked`, `superseded`) — the scanner is a full-match regex, so
  decorated cells (`done local — commit pending`, `pending — owner`,
  `pending push`) are invisible to BOTH the hook and the gate. Decorations
  belong in neighboring cells (Scope/Decisions), never inside Status.
- `Pushed?` vocabulary: `yes…` / `no…` — anything else (`pending push`,
  `this commit`) is unverifiable by the unpushed-row check.
- Owner-side steps keep a canonical Status (`pending`/`blocked`) and carry
  the word `owner` in the **Scope** cell — that is how the owner-action
  surface finds them.
- The section heading is the contract: `## Phases` only — variants
  (`## Phase table`) put the whole table outside hook and gate scanning.

### Archive contract (landed 2026-12-28)

- Completed anchors move to `docs/changes/_archive/` — the scanners glob
  `*-plan.md` non-recursively, so the subdirectory retires a file from
  both the session signal and `check_anchor_consistency` with no code
  change. Same effect as the `_` prefix; `_archive/` keeps the top level
  readable.
- **Move only when**: every `## Phases` row is closed (done/superseded/
  deferred-with-recorded-reason), no `pending`/`blocked` owner-action
  rows remain in `## Phases` or `## External gate`, and no unchecked
  `- [ ]` items sit under `## Follow-up backlog`.
- **Before the move**: migrate surviving open items —
  `## Follow-up backlog` rows and deferred owner checklists go to
  `docs/ops/agent-ops-risk-register.md` § Standing backlog; tick the
  anchor's rows `[x]` with a `moved → register` note so provenance
  survives in the file itself.
- Archived anchors stay **verbatim** — no content rewrites. Their
  internal `docs/changes/<id>` self/cross-references still name the old
  top-level path; resolve by filename under `_archive/` (filenames are
  unchanged).
- The `check_anchor_consistency` warn-lint prints "archive candidate"
  for any top-level anchor with zero open rows — treat it as the
  re-sprawl alarm: archive, don't accumulate.

## Rules

1. **Single source of truth** — phases, path scope, verify commands, invariants, blast radius, and push policy live in the plan file. Update **Plan progress** after every phase (SHA, verify run, decisions).
2. **New Agent chat** — read the plan file + Evidence Pack first; then the owner’s **NEXT CHAT** block. Do not rely on chat history for design.
3. **Handoff** — every multi-phase handoff must include `Plan anchor: docs/changes/<id>-plan.md`.
4. **Stamp forward** — fill Plan progress *before* the push (`Commit SHA` = `git rev-parse HEAD`, `Pushed?` = `yes (this push)`); the push tip lives in the chat handoff and is retro-stamped on the next anchor edit. A stamp-only docs commit never gets its own push — every push runs the full pre-push gate. `no` is only for an intentionally-deferred push — when a push carries earlier rows still stamped `no`, the stamp commit riding that push flips them all to `yes (this push)` first; leaving `no` after the push lands is a guaranteed stale-claim window (learned 2026-12-28).
5. **Keep-warm ritual** — anchors whose remaining rows are external-gated (owner-side steps, third-party approvals, dependency-release triggers) need a periodic glance, not silence: the session signal surfaces them via the owner-action sweep, and when a trigger fires (release ships, account approved, owner step done) the row flips and the work proceeds. Armed-and-waiting is correct; armed-and-forgotten is drift. Same glance covers `integrity/restricted-ops.log` when it exists — the RESTRICTED witness ledger is post-hoc audit, worthless if nobody reads the entries.
6. **Gate-side verify-first** — hook-contract changes (decision semantics, event names, output shape) land with a testdata/matrix case in the **same commit**, not probed live after. The compact-event sequence needed three fix commits in ~90 minutes because the contract was discovered on a live gate instead of pinned in the matrix first (learned 2026-12-27).

See `.cursor/rules/aegis-short-command.mdc` — **Every Local Agent session**, **Task routing**, **Pre-commit and pre-push gate** — and `.cursor/rules/aegis-phase-lifecycle.mdc` — **§ Multi-phase**, **handoff**, **plan complete** — and [enterprise-change-workflow.md](../enterprise-change-workflow.md) §5.

Agents must pass the pre-commit/pre-push checklist before any `git commit` or `git push`, and update this plan file’s **Plan progress** / **Not run yet** when the anchor exists.
