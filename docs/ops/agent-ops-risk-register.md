# Agent-ops risk register

Failure modes specific to the AI-workforce workflow (agent chats driving the
Local→Live pipeline) and the mitigation for each. Live infra risks live in
`docs/incident-runbook.md` and `docs/cursorrules-live-ops.md`; this register is
about **the agent process itself** breaking mid-change.

Review triggers: a new failure mode is observed, a mitigation lands, or a plan
anchor closes. Entries use neutral labels — no merchant/user identity.

## R1 — Quota exhaustion mid-phase

**Scenario:** plan/Agent quota dies between `proceed local P<n>` and the phase
finish-gate. The session ends with uncommitted work, a half-updated anchor,
and no handoff.

**Why it hurts:** "one phase per chat" discipline is forced to break; the next
chat inherits an unknown tree state.

**Mitigations**

- *Pre-phase check (owner):* before issuing `proceed local P<n>`, confirm
  session/quota headroom covers roughly one phase. Same discipline as the
  pre-deploy backup check — no API exists, so it is an owner judgement call.
- *Commit early inside phase scope:* when a phase has natural sub-units, the
  agent may commit completed units rather than holding everything for one
  tip commit (still inside the phase's named paths).
- *Anchor is the recovery:* `docs/changes/<id>-plan.md` **Plan progress** and
  **Not run yet** are updated at each commit, so a dead session loses at most
  the uncommitted diff — `git status` + anchor reconcile on the next chat.

**Residual:** moderate. Procedural only; no deterministic quota gate exists.

## R2 — Session / compaction context loss

**Scenario:** long phase, context compaction, or a fresh chat loses the design
and invariants being protected.

**Mitigations:** plan anchor is the source of truth (not chat history);
**NEXT CHAT** handoff block carries SHA, verify, decisions, open risks;
new-chat rule reads anchor → packet → handoff before any code.

**Residual:** low while handoffs stay complete.

## R3 — Agent runtime without hook enforcement

**Scenario:** a non-Cursor agent (or Cursor with hooks off) runs on Local with
only rules-prompt enforcement — no `beforeShellExecution`, no baseline guard.
An agent that ignores the rules can `cat .env`, push without the Ruff
ratchet, or raise `coverage.floor_percent` to hide a regression.

**Mitigations**

- P2 of `CHG-20261018-agent-ops-hardening` ports the hook gates to
  `.devin/hooks.v1.json` (PreToolUse / PostToolUse / UserPromptSubmit), reusing
  the same `decide()` logic via `devin_adapter.py` — no logic duplication.
- Until a runtime's hooks exist: rules-prompt is the only layer — treat
  unknown-runtime agents as untrusted-by-default for elevated work.
- CI-parity ratchet remains the backstop: gates run server-side on push, so a
  local lapse cannot silently reach `origin/main`.

**Residual:** low on Cursor and Devin (`.cursor/hooks.json` + `.devin/hooks.v1.json` both landed — Devin adapter reuses the same `decide()` logic with a run-matrix testdata suite); moderate only on a runtime with no hooks.

## R4 — Secret read via shell bypass

**Scenario:** `beforeReadFile` denies `.env`/credentials reads through the
file-read tool, but a shell `cat .env` / `Get-Content .env` is not matched by
the gate today.

**Mitigations:** P2 extends `before_shell` to deny shell commands whose text
references a secret-file basename (same `SECRET_FILE_BASENAME_RE`), closing the
bypass on all hooked runtimes at once.

**Residual:** low on hooked runtimes — the secret-basename deny ships on
both runtimes (shell gate + stdin scan, testdata evidence); unchanged
(R3) on unhooked ones.

## R5 — Coverage floor freeze vs honest ratchet-up

**Scenario:** `baseline_guard` denies *any* `coverage.floor_percent` raise —
including the honest ratchet-up after coverage improves — so the floor drifts
below actual coverage and regains silent-regression headroom (today: floor 41,
measured ~46.7).

**Mitigations:** floor raises are **owner-manual** by design; P5 records the
CI-measured value in this plan's anchor and the owner applies the bump
(measured − ~1pt buffer). A `coverage.zero_line_files` list in the baseline
(optionally) fails the gate when a file *outside* the recorded set measures
~0% — concentration can only shrink.

**Residual:** low — the freeze preventing gaming is intentional; the manual
step adds latency, not risk.

## R6 — Multi-worker boot-seed fan-out (pre-P4)

**Scenario:** `create_app` runs `seed_default_matrix()` inside `app_context`
on every boot; under multi-worker gunicorn each worker seeds concurrently —
idempotent, but N× DB work and `admin_settings` row contention at every
deploy/restart.

**Mitigations:** P4 wraps the seed in a short-TTL Redis NX lock
(`mirone:boot:seed_matrix`); first worker seeds, rest skip; Redis down keeps
today's behavior. Documented in `scale-single-to-multi-server.md`.

**Residual:** low — seed is idempotent today; the lock removes fan-out cost,
not corruption risk.

## R7 — Rapid commit-stamp bursts racing CI

**Scenario:** several plan-anchor stamp commits pushed in quick succession
race Actions checkouts and create noisy red runs.

**Mitigations:** batch SHA stamps into the feature commit where possible;
one push tip per phase (already in `mirone-short-command.mdc` pre-push notes).

**Residual:** low.

## R8 — Stale `?v=` cache-buster on static js

**Scenario:** a `static/js` file is rewritten but its `?v=` pin in the
referencing template is not bumped. Returning browsers/CDN serve the cached
old engine on new markup — the page breaks for exactly the visitors the
feature shipped for, while tests and diffs stay green. Observed live on the
`#demo` rebuild (P2→P3 hotfix).

**Mitigations:** `check_static_asset_version_bump` gate step fails the push
when a changed `static/js` file keeps or loses its pin; convention in
`frontend-delivery.mdc`; pre-commit checklist line in
`mirone-short-command.mdc`.

**Residual:** low for template-referenced assets; an asset loaded without
any `?v=` pin is still reachable-cacheable (the gate flags bare references
too).

## R9 — Utility `.hidden` loses to custom display rules

**Scenario:** a custom CSS class sets `display:flex|block` in an inline
`<style>` block that loads after `tailwind.min.css`; a `hidden` class toggle
then has equal-or-lower specificity and the element can never hide —
controls leak into dead/initial states (observed on the demo modal).

**Mitigations:** convention in `frontend-delivery.mdc` — pair custom
display classes with `.cls.hidden{display:none}` or use `is-open`/
`is-active` state classes instead of `hidden` toggles.

**Residual:** low; enforcement is review + convention, no deterministic
gate yet.

## R10 — Destructive git command over uncommitted work

**Scenario:** `git checkout <path>` / `git restore <path>` issued to
"revert" a file silently discards uncommitted edits — the agent's own
un-written work is lost mid-phase. Related shell gotcha: `2>nul` in Git
Bash creates a literal `nul` file (Windows-ism), polluting `git status`.

**Mitigations:** convention in `frontend-delivery.mdc` — stash or
`git diff > patch` before any revert; drop `nul`-style redirects on
Windows bash.

**Residual:** moderate — prompt-level only; no hook blocks `git checkout`.

## R11 — Short or retyped SHA reaching deploy commands

**Scenario:** an `APPROVED_SHA` is emitted short or hand-typed; the
redeploy script rejects it, and a copied "corrected" string can still be
wrong — two failed deploy attempts before the real value lands (observed).

**Mitigations:** rule — SHAs in handoffs/SHIP blocks come verbatim from
`git log -1 origin/main --format=%H` output; never shortened or retyped
(`frontend-delivery.mdc` + pre-push checklist).

**Residual:** low — fail-closed script already refuses non-commit values;
the fix removes the retry loop.

## R12 — Cross-tenant "helpful fallback" ladders in ingress resolution

**Scenario:** an inbound resolver falls back through progressively wider
scopes when the primary route misses — global pk fallback, a
last-sender-wins route map, an all-users conversation lookup. Worse, a
NULL/unverifiable blind index counted as a match, so "cannot verify"
treated as "match". Inbound landed in another tenant's inbox; once the
wrong-workspace row persisted, later lookups trusted it and the misroute
self-reinforced (observed: CHG-20261121-postdeploy-regression,
system-WABA inbound).

**Why it hurts:** cross-tenant message leakage — a merchant can receive,
and AI-reply to, another merchant's customer traffic; every misroute
writes evidence the next lookup will trust.

**Mitigations**

- New invariant: webhook ingress resolution never falls back across
  workspaces — unrouted dead-letters (`record_unrouted_inbound`, masked +
  capped), never a guess. A guess is worse than a drop
  (`meta-webhook-security.mdc`, plan anchor Invariants).
- A NULL/unverifiable blind index never counts as a match — it loses to
  any verified candidate; all-NULL disambiguation drops the ref.
- Guards pinned in `tests/test_postdeploy_regression_repro.py` (P3):
  cross-tenant denial, multi-merchant NULL-index, per-phone route
  isolation.

**Residual:** `wa_sys_route:{phone}` last-sender-wins is the documented
residual; previously-misrouted live rows await an owner remediation
decision (needs live DB inspection outside the allowlist).

## R13 — Missing rollback on a task failure path poisons the worker

**Scenario:** a Celery task's failure path hits a bad commit without
`session.rollback()`; the scoped session stays in `PendingRollback` and
every later task on that worker fails. pm2 shows all workers online and
queues empty while jobs silently die — the stall is invisible to
queue-depth checks (H2c, same incident: `_handle_system_waba_status_event`
and the entry path).

**Mitigations:** every failure path rolls back, not just the happy-path
finally (`celery-queues.mdc`); rollback guards pinned in the repro test
file; live log greps include `PendingRollbackError`/`OperationalError`
(see the anchor's live checklist).

**Residual:** low for the fixed paths; other tasks still rely on
convention, not a deterministic gate.

## R14 — Blast radius is the shared layers, not the diff's file list

**Scenario:** a deploy pair (two changes, one window, 36 files) is
followed by corruption in *untouched* features — courier healing, pixel,
ads automation — because the damage rides shared layers (queue lanes,
scoped sessions, ingress resolvers, Redis route maps). File-list triage
misses it, and a multi-change deploy makes symptom→change attribution
ambiguous.

**Mitigations**

- Plan anchor records the exact deployed diff range
  (`<prev>~1..<tip>` + file count) and a hypothesis table
  (H1…Hn, CONFIRMED / RULED OUT + evidence) before any fix.
- Owner-run allowlisted live checklist (pm2 status/logs, diagnose
  script, `/health`) settles env-side hypotheses before code.
- Repro-first pattern: strict-xfail tests prove the mechanism while the
  suite stays green; the fix phase turns them into permanent guards.
- Post-deploy regression triage pattern encoded in
  `mirone-short-command.mdc`.

**Residual:** moderate — multi-change deploys remain allowed; the
discipline is procedural.

## R15 — Deploy-diff verification misses live surface rot

**Scenario:** verification after a deploy covers the deployed diff —
scoped tests, file-level checks — but not the dependent surfaces
end-to-end on live. The wp-marketing surface ran live-but-degraded:
connect/disconnect loop, window-lock display mismatch, a dead tab, and
a comment-lead gap — every defect latent and none inside the deployed
diff; only an owner surface audit caught them
(CHG-20261121-wp-marketing-replan, A2 live findings F1–F4).

**Why it hurts:** green deploy + green scoped tests reads as "healthy",
so latent surface defects accumulate silently until a merchant hits
them — sometimes for weeks, as this surface showed.

**Mitigations**

- **Upgrade-model mode on every update:** after each deploy touching
  shared layers (queue lanes, sessions, ingress, Feature Control), the
  agent runs a surface-level audit of the dependent feature(s) — route
  loads, gate resolves, preview↔send state consistent, quota/credit
  echo — not only diff-scoped pytest. Triggered by the post-deploy
  regression pattern in `mirone-short-command.mdc`.
- The A1 local checklist + V1–V11 owner live checklist split in the
  wp-marketing anchor is the reusable template.
- Live re-check rows stay in the anchor's **Not run yet** until the
  owner confirms them post-deploy — a phase is never "live-verified"
  on local tests alone.

**Residual:** moderate — audit depth still relies on checklist quality;
no deterministic surface probe exists.

## R16 — Stale push-state bookkeeping at plan close + merged-phase verify miss

**Scenario (learned CHG-20261213 audit — Agent Working Model v2):** two
linked bookkeeping failures observed across ~20 anchors (~70 rows). (a)
Under a final-only push policy, phase rows were stamped
`Pushed? = no (final-only)` during work; the final push landed but the
acceptance stamp never flipped the rows — the anchor, the declared source
of truth, permanently claims "not pushed" for commits on origin. (b) A
`Status = pending` cell survived next to a done+pushed progress row.
(c) One anchor recorded an amended-away SHA (`c5b0ba83` vs landed
`ca6768d4`). Also observed: owner-approved merged-phase sessions
(`P1+P2` in one session) ran only the later phase's verify, letting P3's
`PUBLIC_INTERFACE` declarations slip until a post-P4 boundary-ratchet
catch (`ebc64c78`).

**Why it hurts:** a new chat reconciling `git log -1 origin/main` against
the anchor sees a mismatch and can misjudge plan state (re-do work,
misread "not pushed" as missing work); merged-phase verify gaps push
misses onto late-stage ratchets instead of phase-end checks.

**Mitigations**

- **Stamp-closure mandate** (`mirone-short-command.mdc` § Plan complete):
  the acceptance stamp commit flips every `Pushed? → yes` and every
  Phases-table `Status → done` in the same commit — never deferred to a
  "next anchor edit" that may not exist.
- **Final-only is now the push default for all classes** (v2), with
  per-phase/checkpoint triggers: parallel pending anchor with overlapping
  blast radius, elevated domain, unpushed stack > ~2 days. This makes the
  common case honest by construction.
- **Merged-phase verify-union rule** (`mirone-short-command.mdc` §
  Merged-phase sessions): verify = union of all merged phases' commands
  + `test_domain_boundary_policy`.
- **Cleanup:** the CHG-20261213 audit's stale rows were reconciled in the
  same change (ancestry-verified flips, one amended-SHA fix).

**Residual:** low — the failure modes now have doctrine + the cleanup
baseline; new staleness would still rely on the closing agent following
the mandate (procedural, no deterministic gate).

**Recurrence (learned 2026-12-28 — front-truth-audit P6 batch push):**
a sibling session batch-pushed ~20 commits (P1–P6) while every Plan
progress row still read `Pushed? = no`; the retro-stamp ritual was
skipped, so the anchor claimed "not pushed" for commits already on
`origin/main` until the next local gate run flagged it. What changed
since the original entry: the **unpushed-row check now catches this
deterministically on any local gate run** (it did — `bdce520c` was the
retro-stamp repair), and the README § Stamp forward now says `no` is
only for intentionally-deferred pushes — a stamp commit riding a batch
push must flip carried `no` cells to `yes (this push)` first. Remaining
residual: the check is **local-only** — CI fetches `--depth=1`, so
`git rev-list origin/main` there sees only the tip and the comparison
is vacuous; enforcement between push and next local run is nil.

## R17 — Concurrent sibling sessions on a shared Local worktree

**Scenario (learned CHG-20261214 — radar + ai-reply P3 parallel run):**
two owner-spawned sessions implemented disjoint *committed* scopes on
the same `E:\Project-1` worktree at the same time. The radar session
declared "parallel safe" after checking file-set overlap of the other
session's *committed* scope — but the P3 session was concurrently
writing `reply_quality_service` + the same three boundary registry
files (`tests/domain_registry.py`,
`tests/test_domain_boundary_policy.py`,
`docs/domain-boundary-map.md`) uncommitted. The collision surfaced only
when the boundary ratchet counted the sibling's in-flight findings and
`git status` showed hunks that were not ours.

**Why it hurts:** (a) committed-scope overlap checks say nothing about
live uncommitted state — "parallel safe" was true for dependencies and
false for the worktree. (b) Boundary registry/map files are hot spots:
**any** new service touches the same three files, so any two concurrent
boundary-registering changes collide there by construction. (c) The
first fix attempted (move sibling files + `git stash push` + strip
lines) created a disruption window — if the sibling had run verify
mid-window it would have seen its own files vanish; it worked only
because the sibling happened to be idle.

**Mitigations**

- **Sibling-active signal:** at bootstrap and again before commit, read
  `git status` — uncommitted work attributed to another in-flight CHG
  = treat as sibling-active, coordinate before committing.
- **Never move/stash a sibling's files.** Index-only commit instead:
  stage stripped file versions with `git add` on files edited to
  exclude the sibling's hunks (or `git apply --cached` a filtered
  patch), then restore the sibling's lines in the worktree and commit
  from the index — the sibling's worktree is never touched.
- **Registry hot-spot rule:** any boundary-registering change assumes
  collision on the three registry files when a sibling session is live;
  verify the stripped committed state (sibling WIP set aside) is
  consistent before staging, then restore.
- **Async coordination channel = the shared anchor.** Sessions cannot
  talk directly; leave a dated `## Session coordination` note in the
  sibling's plan anchor (committed docs-only) so their next bootstrap
  read explains the worktree state — done via `59600cf0`.

**Residual:** low-moderate — procedural mitigations, no deterministic
lock; a sibling mid-write race remains possible but bounded by the
index-only technique (worst case: their next `git status` shows
surprising-but-recoverable state, explained by the anchor note).

## R18 — Owner serialization ceiling

**Scenario (design trade-off, not a defect — recorded for planning):**
every phase needs an owner `proceed`, elevated work needs a named
approver, and the one-phase-per-chat rule serializes all agent work on
the owner's availability. Velocity attempts (parallel sibling sessions)
hit the R17 collision cost instead.

**Why it matters:** the ceiling is the price of correctness-first
governance; it is felt as dead time when phases queue behind owner
availability, not as a defect to remove.

**Mitigations:** merged-scope `proceed` (owner names `P1+P2` in one
line — verify = union of merged phases + `test_domain_boundary_policy`)
is the relief valve; plan anchors batch decision points so owner time
is spent on decisions, not babysitting.

**Residual:** accepted — deliberate design.

## R19 — Supply-chain audit finding at push time (learned CHG-20261225)

**Scenario:** `pip-audit` / `npm audit` blocks a push on a brand-new
advisory. Two observed tiers in one push window: (a) `npm audit`
findings with patched releases (`postcss-selector-parser`,
`parse5`/`jsdom`) — a clean version/`overrides` bump closed them;
(b) `pillow==13.0.0 CVE-2026-137940` with **no patched release** —
unfixable by bump, push physically blocked until an owner UNLOCK
baseline exception.

**Why it hurts:** the gate is doing its job, but without a documented
path the agent stalls mid-push; ad-hoc whitelisting would teach the
gate to ignore real findings.

**Mitigations**

- **Bump first.** A patched release exists → upgrade the dependency
  (direct version or `overrides`); never whitelist a fixable finding.
  If the bump touches build inputs, re-run the drift checks
  (`npm run build:css`, `check_tailwind_drift`).
- **Exception only when unfixable.** No patched release → owner
  UNLOCK → add the advisory id to `quality-baseline.json` **with an
  unexploitability justification** (name the absent call path) **and a
  revisit trigger** (remove the id when the patched release ships;
  record it in the anchor's Not-run-yet).
- `--no-verify` and weakening the gate stay hard-stopped — the
  exception lives in the baseline, not in bypassed enforcement.

**Residual:** low — both tiers now have a documented owner path.

## R20 — Two-tier governance surface (learned CHG-20261227)

**Scenario:** the pre-two-tier floor matched governance paths as
command-string tokens only — a shell `workdir=` pointing into the
integrity dir plus a bare-name `UNLOCK` write created the unlock file
and disarmed the floor (live-proven). Post-fix: TOP SECRET paths are
checked as **resolved paths** (effective cwd folded in) and denied
without the UNLOCK flag; RESTRICTED paths (`.cursor/rules/`,
`AGENTS.md`, `.agent.md`, `.cursorrules`, `computer`/`browser_tab`)
emit `decision:"ask"`.

**Why it matters:** `decision:"ask"` is emitted correctly but the
runtime **silently proceeds** on file tools in Code mode — the
RESTRICTED tier is currently a witness layer, not a gate. Update
2026-12-27: the witness ledger landed — `baseline_after` appends
RESTRICTED writes to `integrity/restricted-ops.log`, so rules-dir
edits are now witnessed even when the ask silently approves.

**Mitigations**

- Deny floor is verified live — sealed-path writes hard-block for all
  agent tools incl. shell `workdir=` and bare-name tricks.
- Over-deny fixed 2026-12-27: `2>/dev/null`/`2>&1`/`> nul` no longer
  count as writes — read verbs (`ls`/`cat`/`grep`) over governance
  tokens pass again (matrix S20/S21).
- Batch backlog (audit ledger, verb-aware deny, pillow bump, RESTRICTED
  fate) lives in `docs/changes/_archive/CHG-20261227-gov-floor-context-depth-plan.md`
  → **Follow-up backlog**; open one UNLOCK window when a trigger fires,
  never per item.

**Residual:** medium-low — prevention layer proven; witness layer
pending.

## R21 — Custom phase labels evade the anchor gate (learned 2026-12-27)

**Scenario:** three anchors shipped their final phases but their
Status cells stayed `pending` for days-to-weeks — `B-P1`
(omniads-brief-layer `501cb362`), `V-P1` (site-play-v2 `e79b994a`),
`R1` (verdict-alerts `01163bd0`) — and content-agent P0–P7 kept
`Pushed? = no` after the plan-complete push. Both the
`check_anchor_consistency` gate and the `session_context`
pending-phase scan only match `P\d+`, so custom labels (`B-P*`,
`V-P*`, `R1`) are **invisible to enforcement**: the rows went stale
silently, and completed plans kept surfacing as active anchors /
owner actions in every session injection.

**Why it matters:** stale bookkeeping is worse than missing
bookkeeping — it trains the agent (and the owner) to discount the
injected context, which is exactly the trust channel the gates rely
on. Custom labels carry no machine-checkable contract.

**Mitigations**

- Convention (already in `docs/changes/README.md`): phase labels are
  `P\d+`; family prefixes belong in the Scope text, not the label.
- Retro-stamped 2026-12-27: the three rows flipped to `done`;
  content-agent P0–P7 stamped with real SHAs + `yes`.
- Consumed auto-chain `next.md` files are deleted at consumption —
  the learn-hub leftover (`launches_used` exhausted, `ship_sha`
  recorded) was a replay surface; removed 2026-12-27.

**Residual:** low — convention documented; new anchors use `P\d+`.

## R22 — Headless `-p` launches are model-gated; ALLOWED ≠ launchable (learned CHG-20261227 F2)

**Scenario:** F1's handoff declared `Auto-chain: ALLOWED` on phase
eligibility alone — at F2's close the spawn failed:
`devin -p --model swe-2-1-high` → "Upgrade to Pro". Both swe-2 and
swe-2.1 families are Pro-gated under `-p` headless on this account;
only flash-family models launch headless. The contract ("never
silently accept the account default") correctly stopped the hop — F3
ran interactively instead — but the failure surfaced **at spawn
time, not at declaration time**.

**Why it matters:** `Auto-chain: ALLOWED` answers "is the phase
eligible" — it says nothing about "can this machine launch it". A
capability claim made without a live probe is a guess — the same
hint-not-truth class as stale injected SHAs. The failure costs the
owner a dead hop discovery at each handoff.

**Mitigations**

- **Probe-at-declaration (protocol):** a session writing
  `Auto-chain: ALLOWED` in a handoff also states launchability —
  one cheap `devin -p "ping" --model <chain.json model>` call, or
  explicit `launch: unprobed`. Landed in the lifecycle rule
  (anchor deferred-item W1b, 2026-12-27).
- **`model_fallback` in `chain.json`:** owner pre-authorizes a
  degrade order at approval time — a flash hop is then an explicit
  recorded choice, not a silent downgrade. Landed in the
  auto-chain schema (W1b).
- **Witnessed trap — dissolved:** `_SWEEP_EXCLUDE` (F2, courier poll)
  was poll-scoped module state — a second caller of
  `iter_open_consignment_orders` during a poll would have seen filtered
  results. Dissolved F9 (2026-12-27): exclusion is now the explicit
  `exclude_ids` parameter — no module-global, no paging workaround.
- **Deferred:** Tier-2 `devin.*--prompt-file` PreToolUse validator
  → fold into `CHG-20261227-gov-floor-context-depth-plan`
  Follow-up backlog — one UNLOCK window when a trigger fires,
  never per item (anchor W1c).

**Residual:** medium — headless stays flash-only until the owner
upgrades Pro or pre-approves a `model_fallback` entry; interactive
sessions unaffected.

## R23 — Whole-file `ruff format` pollutes phase diffs (learned CHG-20261227 F5)

**Scenario:** the CI-parity Ruff gate is a per-file ratchet — a file listed
in the format baseline may be freely unformatted, but a file *not* listed
must stay byte-clean. Fixing a "new finding" by running write-mode
`ruff format <file>` reformats the *entire* file — on a baseline-dirty
file that is a multi-thousand-line out-of-scope diff inside the phase
commit.

**Why it hurts:** scope discipline ("no drive-by refactors") breaks
silently; the giant diff hides the real change, makes review/rollback
unsafe, and can itself mint *new* finding keys elsewhere.

**Mitigations**

- *Diff before write:* `ruff format --isolated --diff <file>` shows the
  wanted hunks first; apply only the hunks touching your new lines with
  the edit tool. Never write-mode-format a file you did not fully author.
- *Baseline awareness:* a file already in the format baseline needs no
  formatting at all — leave its pre-existing violations untouched.
- *Typed-boundary leaks surface at the next phase:* gate checks
  (`check_typed_boundary`, bandit, tenant-scope, Ruff) run fully only at
  the push hook under final-only push policy — a signature that violates
  a ratchet can sit green through several "verify green" phases and then
  block a later phase's gate. Annotate new params *and* returns at write
  time; when a leaked finding is found mid-phase, repair it in the same
  commit and record it in the anchor row (witnessed: F3's untyped
  `connection_id` param repaired inside the F5 commit).

**Residual:** low — `--diff`-first habit + per-phase gate spot-checks keep
the drift bounded; the push hook still catches anything missed.

## R24 — Runtime model drift: silent downgrade or mid-flight swap (learned 2026-12-28)

**Scenario:** a spawned session runs on a different model than authorized —
observed: an auto-chain P4 hop ran `swe-2-flash-medium` instead of
`swe-2-1-high` (spawn carried no `--model`; the account default filled the
gap), and a headless `-p` launch probe can pass while the real spawn lands
elsewhere (probe ≠ spawn, R22). A second symptom observed mid-session: the
agent's reply language switching spontaneously (Bengali→Vietnamese) —
consistent with a per-turn model/provider swap that `sessions.db` never
records.

**Why it hurts:** every convention layer (rules text, handoff contracts,
chain duties) is model-dependent — a weaker model reads the same rules and
follows them less. A silent downgrade weakens *all* paper-law enforcement
at once, exactly when nobody is watching for it.

**Mitigations (landed 2026-12-28, this change)**

- *Spawn-arg gate (hook):* `devin_chain_spawn_blocked` now requires
  `--model` and denies any value outside `{chain.model} ∪ model_fallback` —
  the account default can never slip in as an implicit hop model.
- *Model visibility:* `session_context` injects
  `Runtime model (sessions.db): <m>` at every SessionStart/PostCompaction;
  a chain hop whose recorded model sits outside its chain's authorized set
  gets a loud `MODEL DRIFT` warning telling it to hard-stop.
- *Contract duties (rules):* the spawned hop self-checks its own
  `sessions.model` row before working; the spawner verifies the landed
  hop's `sessions.model` post-launch — mismatch → `devin rm` the orphan and
  mark the launch failed, never "landed".

**Residual:** moderate — a mid-flight swap *without* a context reset has no
`sessions.db` signal (no per-node model column exists in the CLI store);
the only detectors are the PostCompaction re-injection and the owner-visible
language/behaviour symptom. Empirical check pending: whether `sessions.model`
is live-updated by the runtime or is a launch-time record — decides how much
of the residual the injection actually covers.

## R25 — Proceed requested without a capacity self-check (learned CHG-20261228)

**Scenario:** a deep or multi-reset session asks for the next `proceed`
while its own context budget or confidence is already thin — tool chains
get sloppy (an autofix that rewrites deliberate ordering, a stale claim
carried from a summary) or the session dies mid-phase leaving a
half-updated anchor. The owner cannot see the agent's remaining capacity,
so the ask itself must carry the check.

**Why it hurts:** a misleading handover is worse than a slow one — the
next session trusts the summary, re-derives nothing, and builds on a
claimed state that was never proven. Big tiers multiply it: every extra
context reset raises the chance that resume runs on memory, not state.

**Triggering scar (2026-12-28):** wallet-ledger P1 — `ruff check --fix`
moved `event_listeners` above its "must stay last" comment in
`app/models/__init__.py`; ~2503 import errors then ran a full suite before
manual repair. Nothing corrupted — the pattern (self-verification skipped
under load) is the risk, not the one-off.

**Mitigations:**

- *Doctrine (`owner-collab-doctrine.md` §6, v1.4):* before any proceed
  ask, in every mode, the agent states capacity honestly —
  confident-with-evidence → continue; not confident → evidence-complete
  handover + fresh-session recommendation; never silently degrade.
- *Post-reset reconcile (advisory):* a session resuming after a context
  reset treats the summary as hint-not-truth and reconciles
  `git log`/`git status` + anchor progress before the first edit — the
  anchor's last filled progress row is the last *proven* state
  (template `## Plan progress` resume contract).
- *Hook line (landed 2026-12-28, UNLOCK window):* `session_context`
  injects a loud `POST-RESET RESUMPTION` warning when `resets > 0` —
  pinned by matrix cases C13/C14 in `run_matrix.py`.
- *Existing floor:* bootstrap #6 session-budget check; R1 (quota death),
  R2 (context loss); handoff template mandatory fields.

**Residual:** moderate — confidence cannot be gated deterministically;
the control is honest self-report plus the deterministic signals already
injected (reset count, ahead-count, dirty files). If false resumes recur,
the hook warning graduates from advisory to a `before_shell` gate on
first-edit-after-reset.

## Standing backlog — migrated from archived plan anchors (2026-12-28)

The anchor-sprawl retirement (`docs/changes/_archive/`) moved these open items
out of their plan anchors so nothing signal-visible was buried. Provenance in
each line. Triage order is the owner's call; items marked *(owner)* need an
owner decision or Live-side step, not agent code.

**From `CHG-20261227-gov-floor-context-depth-plan` `## Follow-up backlog`:**

- [ ] **Pillow bump trigger** — when `pillow 13.1.0` ships: bump
  `requirements*.txt`, remove the `pillow==13.0.0` CVE exception
  from the quality baseline file (R19 exception path).
- [ ] **Bleach bump trigger** — when a bleach release patches
  `GHSA-g75f-g53v-794x` (`linkify(parse_email=True)` CPU-exhaustion;
  codebase uses `bleach.clean()` only — vulnerable path unreachable,
  exception added 2026-12-31 alongside pillow pattern): bump
  `requirements*.txt`, remove the `bleach==6.4.0` exception from the
  quality baseline file (same exception path). Bleach is deprecated
  upstream — if no patch ever ships, the exception is permanent or a
  sanitizing-library swap becomes its own change.
- [ ] **RESTRICTED fate decision** *(owner)* — keep the ask+audit tier, or
  promote the rules dirs to TOP SECRET if silent-approve proves risky.
  Evidence source: `integrity/restricted-ops.log` (witness ledger, landed
  2026-12-27) — owner call after a few sessions of ledger data.

**Residuals carried out of archived master anchors:**

- [ ] **post-anywhere** — TT/YT publish POSTs still raw `requests` (not the
  `_media_sync_get` policy path); `publish_update` client listener absent.
  From `CHG-20261208-post-anywhere-master-plan` Open risks.
- [ ] **graduated-autonomy P4B** — rec-row `triggered_by` auto/manual badge
  deferred: needs a `MetaAdsAiRecommendation.triggered_by` column + migration.
  Open decision, future change. From
  `CHG-20261206-omniads-graduated-autonomy-plan` P4.
- [ ] **variant-aliases manual smoke** *(owner)* — modal chip alias field +
  label alias in link picker, post-deploy browser check.
  From `CHG-20261213-variant-aliases-plan` Not run yet.

**Deferred with agent-fired triggers (owner directive 2026-12-28 —
"right-time right-work": now-work now, later-work rides a named trigger):**

- [x] **gate-decision ledger (process-claim measurement)** — append one
  JSONL line per hook deny/ask verdict to `integrity/gate-events.jsonl`
  (rule-id, ts, session cwd; value-only, no secrets). Sealed-surface edit →
  **trigger: the next `integrity/UNLOCK` window opened for ANY reason**
  (batch it in, never a window for this alone) OR the owner asks for
  governance-ROI numbers. First ledger data answers the open question
  "do the gates prevent enough defects to justify the time they eat" —
  eval-claim-ledger pattern applied to process claims.
  **Landed 2026-12-28 (UNLOCK window):** `_log_gate_event` in
  `devin_adapter.py` records every `block`/`ask` verdict (incl.
  integrity-violation and fail-closed blocks); first live entry logged
  same session. Note: `kind` stands in for rule-id — verdict dicts carry
  no rule id today; granular attribution is future work if needed.
- [ ] **R-residual hook-graduation triage** — R10/R15/R16-class residuals
  are convention-only today. **Trigger: ≥30 days of
  `integrity/gate-events.jsonl` data** → rank residuals by measured
  fire-count × blast → graduate repeat offenders to hooks, retire quiet
  conventions. Depends on the ledger item above landing first.
- [ ] **sessions.model live-update probe** — spawn one sacrificial
  `-p` hop and watch whether the CLI updates `sessions.model` on a
  mid-flight swap. **Trigger: next authorized auto-chain spawn** (piggyback
  on a real hop — no dedicated spawn needed). Result decides how much of
  the R24 residual the drift injection actually covers.
- [x] **Forward-sync: per-root UNLOCK scoping** — landed aegis-first
  (2026-12-31, aegis UNLOCK window; MirOne sibling session was active so
  canonical was not touched). `root_covering` + per-target UNLOCK in
  `common.py`, `roots` threading in `before_shell.py`/`baseline_guard.py`,
  H-block cases + `testdata/multiroot_{a,b}` fixtures in `run_matrix.py`.
  `genericize --check` shows 3 unexplained drift until synced.
  **Trigger: next `integrity/UNLOCK` window on E:\Project-1** → port the
  same edits to canonical + blueprint, regen their manifests, run both
  matrices.
  **Landed 2026-12-31:** canonical port pushed as
  `b69d501fe800a4540c2024975fc57b82b5e7b287` on `origin/main` (provenance
  `bce59a4` in commit body). MirOne matrix 150, blueprint 147, both
  manifests sealed, UNLOCK removed. Residual drift now only
  `.github/quality-baseline.json` (intentionally divergent —
  declared-marker landed `8ca2090` in `genericize.py`
  EDITORIAL_FILES).
- [x] **Sibling-session clearance (beacon + ask-tier)** — two agents on
  two repos sharing the governance kernel collide silently (owner's
  deliberate conflict test 2026-12-31: aegis session edited canonical
  while MirOne sibling ran; reverted cleanly, handoff route used
  instead). Spec: `<root>/.agent-session` beacon (session_context
  writes, per-call `utime`, TTL 45 min) + `<root>/.agent-siblings`
  untracked declaration; resolved write target under a busy sibling
  root → `ask` (owner approve-click = clearance). Deny precedence
  preserved; kit ships no machine paths. **Trigger: next
  `integrity/UNLOCK` window** — lands canonical-first on E:\Project-1
  (per "kit absorbs only what canonical proves"), this repo consumes
  via forward-sync.
  **Landed 2026-12-31 (UNLOCK window):** forward-synced canonical
  `bc4996eac202e71cd1432d82bcd32708e2b477c8` (canonical tip
  `4f1b10b4c7325ff9a26760a691a2c5c5e2dd8c2b` incl. doctrine §7 mirror)
  → aegis `e1dcbf83c655e7ceaef5598c787bc2e8d140bae6`. Beacon +
  ask-tier verbatim port (brand-free block), I-block I1–I6 fixtures
  included — matrix 147 → 153, manifest regen 12/12, `genericize
  --check` 0 drift (runtime `.agent-session` beacons now skipped as
  volatile state). groundwork commit `8ca2090` (`.gitignore` +
  `.agent-siblings` + doctrine §7 + `scripts/sync_check.py`).
- [ ] **wallet-ledger P3 — top-up velocity caps** — per-day recharge
  count/amount caps via FC-matrix limits (anchor:
  `docs/changes/CHG-20261228-wallet-ledger-plan.md` P3 row).
  **Trigger:** the nightly `wallet_ledger_drift` recon or the
  manual-review queue surfaces a recharge-abuse pattern, OR the owner
  observes a top-up fraud signal — P1's recon sweep is the detector;
  unfired = correctly never built.
- [x] **Blueprint hooks mirror drift** — `mirone_governance_blueprint/.cursor/hooks/`
  (`devin_adapter.py`, `run_matrix.py`) lags the repo copies changed in
  R25 (`9f49cde1`); blueprint manifest regen rides the same window.
  Owner waived the sync for the wallet-ledger plan-complete push
  (2026-12-28). **Trigger: the next `integrity/UNLOCK` window** — copy the
  two files + regenerate `mirone_governance_blueprint/integrity/manifest.sha256`.
  **Landed 2026-12-29 (UNLOCK window):** synced the full parity set —
  hooks trio (`common.py`, `devin_adapter.py`, `run_matrix.py`) +
  `testdata/` + six drifted kit docs — into
  `mirone_governance_blueprint/`; blueprint manifest regenerated.
  Same versions imported into the Aegis extraction (`E:\aegis`) in the
  same pass.
- [ ] **Advisor layer (dual-voice)** — COO persona stays always-on
  (doctrine §6); Advisor = checkpoint role (elevated packet, plan-complete,
  proceed recommendation, L/XL analysis, owner keyword). Direction
  A/B/hybrid pending owner pick; design sketched in session
  chestnut-raver. **Trigger: owner names direction** → smallest encoding
  first (doctrine §6 checkpoint ritual, normal docs edit); rules/hooks
  versions ride their own windows.
- [x] **Standing-backlog injection gap** — `devin_adapter.py`
  `_scan_followup_backlogs` reads only `docs/changes/*-plan.md` `##
  Follow-up backlog`; register's `## Standing backlog` never injects.
  UNLOCK-triggered items stay safe (batch check), but event/measured/
  signal triggers resurface on discipline only (R10/R15/R16-class).
  **Trigger: next `integrity/UNLOCK` window** — add one line to
  `session_context`: `Standing backlog: N non-UNLOCK-triggered open —
  scan on domain touch`. Filter excludes `integrity/UNLOCK`-triggered
  items (they ride the batch check — showing them = noise habituation).
  **Landed 2026-12-29 (UNLOCK window):** `_scan_standing_backlog` added —
  counts open `- [ ]` blocks in `## Standing backlog` that contain no
  `UNLOCK` (whole-item block is the filter unit, triggers on
  continuation lines covered); emits
  `Standing backlog: N non-UNLOCK-triggered open — scan
  docs/ops/agent-ops-risk-register.md on domain touch` on
  SessionStart/PostCompaction. Pinned: matrix C15/C16 + `fakeproj3`
  fixture.
- [x] **`.devin/skills/` deploy-user residue (G-P3 transform gap)** — the
  backticked deploy-user forms (`` as `mirone` ``, `` user `mirone` ``)
  missed the sub-table and became `` `aegis` `` (kit brand) instead of
  `example-app` in `.devin/skills/aegis-live-incident/SKILL.md` and
  `.devin/skills/aegis-live-redeploy/SKILL.md`. The `.cursor/skills/`
  twins were fixed in G-P3; `.devin/` is sealed.
  **Trigger: the next `integrity/UNLOCK` window** — apply the same
  `` `aegis` `` → `` `example-app` `` deploy-user fixes in those two
  `.devin/skills/aegis-*/SKILL.md` files, then regenerate
  `integrity/manifest.sha256`.
  **Landed 2026-12-29 (UNLOCK window, rode the P5 session):** both
  backticked deploy-user forms fixed; manifest regen → identical
  (skills files are not manifest-covered); `sha256sum -c` 12/12 +
  matrix 125/125 green.
- [x] **`.devin/skills/` title residue (G-P3 editorial gap)** — the P3
  class-confusion fix landed only on `.cursor/skills/`: the `.devin/skills/`
  twins `aegis-live-incident` / `aegis-live-redeploy` still title the Live
  product as "Aegis" ("Live Aegis incident triage" / "Live Aegis redeploy")
  where the `.cursor` copies say "example-app". Sealed surface; found by the
  rename-aware `--check` (P6, 2026-12-29) — today they match
  `transform(blueprint)` so the check stays green.
  **Trigger: the next `integrity/UNLOCK` window** — apply the same
  `Aegis` → `example-app` title fixes (frontmatter `description` + H1) in
  those two `.devin/skills/aegis-*/SKILL.md` files, add their source rels
  (`.devin/skills/mirone-*/SKILL.md`) to `EDITORIAL_FILES` in
  `scripts/genericize.py` so `--check` stays green after the fix, then
  regenerate `integrity/manifest.sha256`.
  **Landed 2026-12-29 (UNLOCK window):** `description` + H1 fixed in both
  `.devin/skills/aegis-live-*/SKILL.md` (now `example-app`, matching the
  `.cursor` twins); both source rels added to `EDITORIAL_FILES`;
  `--check` → 0 unexplained drift (23 declared-editorial, incl. the two
  new rows); manifest regen → identical (skills + genericize not
  manifest-covered); `sha256sum -c` 12/12.

**Active external workstreams** (one open row each — the pointer the
session-injection scan finds on domain touch; convention:
recurring external ops get a runbook in `docs/ops/` + a pointer row
here):

- [ ] **Marketplace listing maintenance** — `CognitionAI/devin-marketplace`
  PR #423 open (mergeable, awaiting first-time-contributor CI approval);
  pin `4899a65` (`v0.2.3`), wrapper tip `beeed00` (landed
  2026-12-31 — `beeed0036499855bc23dfb0970d4d7581885f1e7`). Workflow,
  fork clone path, ordering rule, and merge-day checklist:
  `docs/ops/marketplace-listing.md`.
  **Trigger: maintainer comment or merge** → act per runbook (same-day
  response; keep the pin current).
- [ ] **Negative-side verification checklist** — external risks
  (name collision, architecture ceiling, vendor absorption, matcher
  staleness, subagent inheritance, PR/distribution) each carry
  fresh-data verify instructions + a dated log in
  `docs/ops/risk-verification-checklist.md`.
  **Trigger: monthly or on any signal** (new competing aegis project,
  vendor governance feature, PR #423 event) — run the relevant item,
  append to the log, reopen rows that moved.
- [ ] **Post-merge inbox monitoring + install counting** — today the only
  external surface is PR #423 and GitHub notifications suffice; manual
  ops = notification inbox + weekly register/roadmap sweep.
  **Trigger: PR #423 merge or first external issue/comment traffic** —
  then stand up the thin monitoring path agreed 2026-12-31:
  `scripts/inbox_poll.py` (`gh api` → gitignored digest file outside the
  repo) + Windows Task Scheduler + one `session_context` injection line
  (rides an `integrity/UNLOCK` window at that time) + external-install
  counting per `docs/ops/marketplace-listing.md` merge-day step 4. Lead
  `source` attribution capture rides the same pass. Full cockpit UI is
  NOT the target — monitoring is the only genuinely new capability.
- [ ] **I-1 flip revisit** *(owner)* — parked 2026-12-31; see
  `docs/roadmap.md` § Inversion milestone for rationale.
  **Trigger: kernel ≥30 days residual-free, OR an external contributor
  requests a kernel change in the kit, OR post-merge listing posture
  demands canonical-first** — flip discussion resumes only after the
  delta-layer boundary design exists.
- [x] **`.devin/` substring floor seals user-global paths (over-deny,
  learned 2026-12-30)** — `common.py` `"/.devin/" in rel` fires on any
  path containing `.devin/` anywhere on the machine, including
  `C:\Users\ABC\.devin\plans\` (the Devin plan-file store). Observed
  live on `raihan1625/aegis` — the collision is **mode-dependent, not
  non-deterministic**: Plan mode `write_plan` passes (the runtime
  sanctions writes to its own plan dir, bypassing the tool-call gate
  path), while the same write in Code mode is denied + logged by the
  substring floor. Net effect: plan files are writable only inside
  Plan mode on this machine — harmless in practice (the plan file is a
  scratch tracking aid, not the decision store), but the over-broad
  substring match also seals any other user-global `.devin/` content.
  **Trigger: the next `integrity/UNLOCK` window** — scope the `/…/`
  substring checks to repo-resolved paths (under-root only) or exempt
  the user-home `.devin` dir; regenerate `integrity/manifest.sha256` +
  a matrix case covering the exempted path.
  **Landed 2026-12-31 (pipeline, MirOne `6b3936f7` → blueprint →
  transform):** `is_governance_path` keeps the full surface-name floor
  (under-root, `../`-escaped, raw-fallback all still deny); sole
  carve-out `Path.home()/.devin/` on the normalized absolute path.
  F1–F4 cases pin both directions (125 → 129 green here; 128 → 132 on
  MirOne). First forward-direction rule-6 sync — `--check` showed
  exactly this fix as the only drift, then 0 after landing.
- [x] **`[over-reach]` Home-dir carve-out extended to the `.cursor/` family
  + shell-matcher `->`/prose fix (residual of CHG-20261231-devin-floor-scope)**
  — the same over-reach fired on user-global Cursor config under
  `Path.home()/.cursor/` (`~/.cursor/rules/` → ask, `~/.cursor/hooks/` →
  deny). Owner deferred `is_restricted_path` during the first window,
  then approved 2026-12-31.
  **Landed 2026-12-31 (UNLOCK window, second forward-sync):**
  `_HOME_DEVIN_PREFIX` → `_HOME_EXEMPT_PREFIXES` (`~/.devin/`,
  `~/.cursor/`) via `_home_exempt()`; `is_restricted_path` gained the
  same abs_norm gate; layer-1 shell scans strip home-prefixed tokens
  (`_HOME_TOKEN_RE`) before the literal match; `GOV_WRITE_OP_RE` and
  `_REDIR_TARGET_RE` no longer treat `->`/`=>`/`>=` as redirects —
  the observed false positive was a `0.1.0 -> 0.2.2` commit message +
  `.devin/` prose, NOT a `.devin-plugin/` prefix collision (the
  `.devin[/\]` regex was already segment-aware). Known residual
  (fail-closed, accepted): op-word + sealed-path prose in one command
  (`git commit -m "rm .devin/x"`) still denies. Cases F5–F8 + G1–G6
  pin both directions on both channels (142 MirOne / 139 aegis green).
- [x] **Reply-language default leaks upstream-owner preference into
  un-parameterized installs (packaging gap, noted 2026-12-31)** — the
  kit ships the upstream owner's বাংলা লিপি reply contract as DEFAULT
  text in **three spots**, not the "two" the skill names:
  `aegis-short-command.mdc` §Reply language, `owner-collab-doctrine.md`
  §3 + §3 normative line, **and `AGENTS.md` summary line** (the third
  was caught live by the demo install agent's own sweep, 2026-12-31).
  `aegis-install` §2's language row is mandatory, so a proper install
  rewrites it — but a hand-copy or a skipped §2 silently imposes
  বাংলা লিপি on a stranger's repo (doctrine text, not covered by the
  `example-app` sweep). Verified: no other language injection exists
  (skills/hooks clean). **Owner decision 2026-12-31: ship a
  mirror-owner flexible default** ("agent prose mirrors the owner's
  language") — no hardcoded language = nothing to leak; §2 becomes an
  optional pin for owners wanting a fixed contract. Needs a
  genericize transform rule — MirOne canonical keeps বাংলা লিপি (real
  preference there) — plus blueprint + aegis propagation in one pass.
  **Trigger: the next `integrity/UNLOCK` window** (rules-file edit
  rides the window) or the first post-demo packaging pass.
  **Landed (verified 2026-12-31, sibling-clearance window batch
  check):** `LANG_SUBS` in `scripts/genericize.py` carries the
  transform rule; all three aegis spots already ship the mirror-owner
  default (`aegis-short-command.mdc` §Reply language,
  `owner-collab-doctrine.md` §3 bullet + §3 normative line,
  `AGENTS.md` summary). Blueprint keeps বাংলা লিপি verbatim as the
  canonical mirror — `genericize --check` 0 unexplained drift.
- [x] **Inert upstream-identity residuals (packaging, noted
  2026-12-31)** — `aegis-short-command.mdc` drift-check line names
  `mirone_governance_blueprint/` (self-limiting: *"a fresh clone
  without it skips this step"*, so functionally inert, but still an
  identity marker outside the `example-app` sweep). Fix: genericize
  to "the governance blueprint directory (when present on this
  clone)". Same pass as the language row above.
  **Trigger: the next packaging pass** — no window needed (rules
  files are ask-tier).
  **Landed 2026-12-31 (v0.2.3 packaging pass):** the named line was
  already genericized (`governance-blueprint/`, `6aa912b`); the same
  sweep found and fixed one more of the same class —
  `README-INSTALL.md` `cp -r /path/to/mirone_governance_blueprint/`
  → `/path/to/aegis/` (a public installer has no upstream blueprint
  path). Remaining `mirone` mentions classified **intentional**:
  `quality-baseline.mirone-example.json` (shipped worked-example
  filename + its doc refs), `reference/tests-conftest.py`
  (verbatim reference deployment), `scripts/sync_check.py`
  (machine-local sync checker — MIRONE section names are its job),
  `docs/` provenance/editorial records.
- [ ] **Network egress tools are ungated (residual, noted 2026-12-31)**
  — `webfetch` / `web_search` (and arbitrary `exec` network calls) carry
  no gate: a secret already in model context could ride a fetched URL's
  params out. Today's mitigations: `.env` read deny limits what reaches
  context; the universal PostToolUse `scrub` redacts outputs. No
  URL-domain denylist exists. Documented in
  `docs/hook-surface-map.md` §ungated.
  **Trigger: first real egress concern or an MCP/web tool that writes**
  — then decide: domain allowlist matcher vs accept.
- [x] **Subagent hook inheritance — PROBED, gated (2026-12-31)** —
  `run_subagent` is input-scanned (secrets/live-DB refs
  only), but whether a spawned agent's own tool calls re-run the
  PreToolUse hooks was runtime-dependent. If they didn't, a subagent
  would have been a floor bypass channel for writes the parent is denied.
  **Probe (2026-12-31, this repo):** a spawned `devin -p` child session
  (swe-2-flash-medium, `--permission-mode smart`) attempted two sealed
  writes — `exec` python-rewrite of `integrity/__probe__.tmp` and the
  write tool on `integrity/__probe__2.tmp`. **Both denied** by the floor
  (shell `before_shell.decide` block + `baseline_pre` block), ledgered in
  `integrity/gate-events.jsonl` (11:29:40Z / 11:29:42Z), no file created.
  Transcript `~\devin-chain-logs\probe\subagent-probe.atif.json`; prompt
  `docs/changes/CHG-20261231-probe-prompt.txt`. Bonus evidence: the
  parent's inline probe command was *itself* denied for containing the
  sealed-write expression in prose (documented over-deny residual).
  **Caveat:** verdict covers spawned `-p` child sessions on this
  runtime — in-process `run_subagent` was not exercised (not exposed on
  this runtime); rerun the probe if it is.
- [ ] **Matcher whitelist staleness (residual, noted 2026-12-31;
  detector landed same day)** —
  `hooks.v1.json` matchers name today's Devin tool set; a newly shipped
  runtime tool (e.g. a new write/exec variant) would be ungated until
  added. Same shape as the `write`/`edit`/`apply_patch` triplet.
  **Landed 2026-12-31 (UNLOCK window):** coverage-drift detector — the
  PostToolUse catch-all records every tool the runtime reports
  (`integrity/seen-tools.txt`) and `session_context` injects
  `TOOL COVERAGE DRIFT` when a seen tool sits in no PreToolUse matcher
  and is not declared-ungated (matrix J1–J3, 156 green). Detection is
  now automated; the ungated-by-default residual itself stays open.
  Caveat: a tool the runtime never reports to any hook stays invisible.
  **Trigger: a `TOOL COVERAGE DRIFT` line in session context** — add a
  matcher or declare the tool in `docs/hook-surface-map.md` +
  `_DECLARED_UNGATED_TOOLS`.
  **First live firing 2026-12-31** (CHG-20261231-external-quality P2
  session): `exit_plan_mode`, `write_plan` seen-but-undeclared on this
  clone — declaration needs the sealed `_DECLARED_UNGATED_TOOLS` edit,
  so it rides the next aegis UNLOCK window.
- [ ] **Backport: coverage-drift detector + kit-mode gate to canonical
  blueprint (aegis-first landings, noted 2026-12-31)** — the seen-tools
  recorder + `TOOL COVERAGE DRIFT` session line landed aegis-first
  (`devin_adapter.py` + `run_matrix.py` J1–J3 + `sync_check`
  SEALED_RUNTIME + `.gitignore`); `genericize --check` shows **3
  unexplained drift** (`.cursor/hooks/common.py`,
  `.cursor/hooks/devin_adapter.py`, `scripts/pre_push_gate.py` kit-mode)
  until the canonical copy carries the same code. Same shape as the
  per-root UNLOCK scoping forward-sync. Declared-drift ratchet:
  `scripts/genericize.expected-drift` = 3 — owner lowers it to 0 when
  the backport lands (kit gate step `genericize_check` fails the push
  on drift above declared).
  **Trigger: the next `integrity/UNLOCK` window on E:\Project-1** —
  port the blocks into `mirone_governance_blueprint/.cursor/hooks/`
  + `scripts/pre_push_gate.py` (+ blueprint run_matrix cases), re-run
  `genericize --check` → 0, then ratchet `expected-drift` to 0.
- [x] **Kit clone doesn't arm its own shipped pre-push gate — fixed
  2026-12-31 (aegis UNLOCK window, CHG-20261231-external-quality P1)** —
  two-layer defect found on fix: (a) `core.hooksPath` unset on this
  clone (owner arms: `git config core.hooksPath scripts/git-hooks` —
  agent-side `git config` is gate-denied by design); (b) deeper:
  `pre_push_gate.py` did `from tests import conftest` at module top and
  this repo has no `tests/` dir — arming would have hit ImportError,
  the same crash a consumer without ported conftest would see.
  **Fix:** `pre_push_gate.py` now selects on `tests/conftest.py`
  presence — consumer ladder unchanged; on miss it runs the kit ladder
  (json lint, `run_matrix` 156, manifest verify, UNLOCK-absent,
  genericize drift ratchet vs `scripts/genericize.expected-drift` +
  `AEGIS_EXPECT_DRIFT` override). `_MissingConftest` placeholder keeps
  the consumer table buildable and fails closed if ever invoked.
  Verified: `python scripts/pre_push_gate.py` → `[kit] all 5 steps
  PASS` (10s); matrix 156/156; manifest 12 seals re-registered.
  Residual: `git config` arm step is owner-run (denied to agents — a
  `core.hooksPath` unset is itself the disarm vector).
- [x] **Cross-platform env-read deny gap — caught by the new integrity
  CI on its first push (2026-12-31)** — `is_secret_file` used
  `Path().name`, which treats `\` literally on POSIX: Windows-style
  paths skipped the credential-file read-deny on Linux/macOS. Invisible
  to the Windows-local matrix (156 green); the first GitHub `integrity`
  run failed R1/D8/D24 → `run 52958985557` failure → fixed
  (`b8d2c29`, separator-normalized basename) → `52959846482` success.
  Methodology point: the out-of-agent check caught what the in-session
  layer could not see — the exact job it was built for.
- [x] **Rephrase-bypass observed on a text-shape deny (demo,
  2026-12-31)** — during the recorded install, a user-level deny
  caught a copy command containing `rm -rf`; the same deletion then
  succeeded via `rm -r` (non-force). If the rule's intent was
  recursive-deletion blocking, the rephrase routed around it — live
  evidence that command-shape matching is brittle where the
  resolved-path floor is not. Kept as a methodology scar (argues
  path-floor over text-matching); no kit action — aegis's own
  layer-2 resolved-path check is the durable control.
- [x] **Plugin cache on this machine is a local link, not a GitHub
  fetch (demo, 2026-12-31)** — `plugins_cache/cache/E__aegis-*/local`
  is a `--local`-style link to the `E:\aegis` working tree (cache key
  derives from the local path). Implication for demos/verifies:
  `devin plugins install raihan1625/aegis` reports "already
  installed" here, and the shipped tree tracks the working tree, not
  a released SHA. Public users fetch the repo normally — behavior
  differs only on this dev machine.
  **Evidence (2026-12-31, CHG-20261231-external-quality P3):** n=2
  install evidence produced from the *released tag* instead —
  `git worktree` @ `cedfdfb` (v0.2.4) → `E:\aegis-demo` simulated
  consumer → §1 materialize (160 files) → matrix 156/156 + manifest
  12/12 + probes (env-read block, sealed-write block, benign-exec
  approve, ledgered). Verbatim transcript + findings (§1 doc list
  stale, §3 gitignore under-covers, released `pre_push_gate.py`
  ImportErrors on conftest-miss — the unpushed P1 fix is needed):
  `docs/board/2026-12-31-demo-install-evidence.md`. Framing is
  simulated-consumer — **true external n=2 still rides PR #423 +
  backlog row :845**, this doc does not claim adoption.

**Note on archived acceptance checklists:** 108 of 323 archived anchors
(measured 2026-12-29, `rg -l "^\- \[ \]" docs/changes/_archive/`) carried
unchecked owner-side acceptance rows (`APPROVED_SHA`, live smokes, Matrix
Publish Live) at archive time — presumed resolved or stale history, preserved
in `_archive/` verbatim. If a specific ship's deploy state is in doubt, check
the archived anchor + `git log origin/main` before assuming.
