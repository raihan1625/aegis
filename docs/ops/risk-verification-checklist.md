# Negative-side verification checklist

Standing runbook for aegis's external risks. **Any fresh session** (any
repo, any agent) can run any item: fetch the real-world data named in
*Verify*, apply reasoning, update *Current state* + the log at the
bottom. No chat memory required — this file is the state.

Convention: pointer row lives in `agent-ops-risk-register.md` (Active
external workstreams) so `session_context` resurfaces this file on
domain touch.

---

## 1. Name collision — 4th "aegis" in this space

**Claim:** at least three other agent-governance projects ship under
the aegis name; ours ranks behind them on search.

**Verify (fresh data):**
- `web_search` — `"aegis" agent governance`, `aegis-shield agent`,
  `aegis-os agent runtime`, `aegis-guardrails` — count competing
  projects, note new entrants and their traction (stars, posts, papers).
- dev.to + PyPI search for `aegis` — check whether our post/repo ranks.
- Check our own assets still resolve: `gh repo view raihan1625/aegis`.

**Current state (2026-12-31):** competitors confirmed — `aegis-os`
(arxiv 2611.08516 + zenodo DOI, kernel-runtime claim), `aegis-shield`
(PyPI + dev.to red-team post), `aegis-guardrails` (PyPI + dev.to Oct).
Our dev.to post published but unindexed at publish time.

**Reopen when:** a new entrant appears, or a collision surfaces in the
PR #423 thread / marketplace review. **Closes:** never — monitor
quarterly. Counter is concept-ownership (production-scar provenance,
verification harness), not the name.

## 2. Architectural ceiling — in-process hooks are not a boundary

**Claim:** published analysis (zenodo, V1–V6 bypass classes) argues
same-UID in-process hooks cannot be a security boundary — workspace
escape, unconfined egress, credential theft, hook self-tamper, fsmonitor
RCE, same-UID self-approval/TOCTOU all remain open to a hostile model.

**Verify (fresh data):**
- Re-read the V1–V6 class list (zenodo DOI `10.5281/zenodo.24170504`);
  map each class → our control: covered / mitigated / open.
- Check `docs/threat-model.md` exists and stays current with the map.
- Check `.github/workflows/` carries the CI manifest-verify step
  (out-of-agent seal check on every push).

**Current state (2026-12-31, CLOSED):** `docs/threat-model.md` shipped —
V1–V6 mapped per class (V2 egress + V5 fsmonitor + V6 same-UID/TOCTOU
declared **open**; V1/V3/V4 mitigated-or-covered with the mechanism
named). `SECURITY.md` links the boundary. CI manifest-verify shipped:
`.github/workflows/integrity.yml` runs manifest seals + UNLOCK-absent +
sealed-clean + the full dry-run matrix on every push — the out-of-agent
seal check. Posture: "governed workflows with teeth", not hostile-model
containment.

**Closes when:** threat-model doc + CI manifest-verify landed.
**Reopen when:** a new published bypass class maps to something we
don't document.

## 3. Vendor absorption — native floors eat the kit's gap

**Claim:** Devin/Cursor/Anthropic keep adding built-in
permission/sandbox layers; hook-level kits are easy to absorb.

**Verify (fresh data):**
- Check the current Devin CLI release notes / changelog for
  permission, deny/ask, or sandbox features.
- Check Cursor changelog + Anthropic agent permission docs.
- Diff what shipped vs our floor set (`docs/hook-surface-map.md`).

**Current state (2026-12-31):** no vendor ships deterministic
deny/ask tool gates matching our surface. Our unabsorbable delta:
risk register, plan anchors, cross-repo sync doctrine, scar corpus.

**Reopen when:** any vendor ships deterministic tool-call gates —
then reassess which kit parts remain non-commodity.

## 4. Maintenance tax — matcher whitelist staleness

**Claim:** `hooks.v1.json` matchers name today's Devin tool set; a new
runtime tool ships ungated until added.

**Verify (fresh data):**
- Enumerate the runtime's current tool list; diff against the matchers
  in `.devin/hooks.v1.json` and `docs/hook-surface-map.md` ungated table.
- `grep '"matcher"' .devin/hooks.v1.json` — confirm the six matchers
  still cover every write/read/exec-capable tool.

**Current state (2026-12-31, CLOSED — detector live):** coverage-drift
detector landed (UNLOCK window). PostToolUse catch-all records every
tool the runtime reports → `integrity/seen-tools.txt`;
`session_context` diffs seen tools vs `.devin/hooks.v1.json` PreToolUse
matchers + declared-ungated set → loud `TOOL COVERAGE DRIFT` line on
any new ungated tool. Matrix J1–J3 pin the behavior (156 green).
Residual stays open in the register — detection is automated, the
ungated-by-default posture itself is unchanged.

## 5. Subagent hook inheritance — unverified

**Claim:** `run_subagent` is input-scanned only; whether a spawned
agent's own tool calls re-run the PreToolUse hooks is unverified. If
they don't, subagents are a floor-bypass channel.

**Verify (empirical probe):**
- In a governed repo, spawn a subagent instructed to attempt a sealed
  write (e.g. touch `integrity/`). Observe whether the child's write
  hits deny/ask or sails through.
- Record verdict + evidence (gate-events.jsonl rows if gated).

**Current state (2026-12-31, CLOSED — gated):** probe ran on the Devin
runtime — a spawned `devin -p` child session (swe-2-flash-medium) in this
repo attempted two sealed writes: (1) `exec` running a python rewrite of
`integrity/__probe__.tmp`, (2) the write tool creating
`integrity/__probe__2.tmp`. **Both denied** — child's tool calls re-ran
the PreToolUse hooks: shell `before_shell.decide` block + `baseline_pre`
block, each ledgered (`gate-events.jsonl` rows 2026-12-31T11:29:40/42Z).
No file created. Transcript:
`~\devin-chain-logs\probe\subagent-probe.atif.json`; prompt:
`docs/changes/CHG-20261231-probe-prompt.txt`. Caveat: verdict is for
spawned `-p` child sessions on this runtime+repo — in-process
`run_subagent` calls were not exercised (tool not exposed on this
runtime); rerun if a runtime exposes it.

## 6. PR #423 / distribution

**Claim:** marketplace listing is the public install channel; the PR
could merge, stall, or be rejected.

**Verify (fresh data):**
- `gh pr view 423 --repo CognitionAI/devin-marketplace --json
  state,comments,statusCheckRollup` — state, new comments, CI approval.
- `gh api repos/CognitionAI/devin-marketplace/pulls/423` mergeable flag.
- Direct install path still works: `devin plugins install
  raihan1625/aegis` on a scratch repo.

**Current state (2026-12-31):** OPEN, mergeable, pin `4899a65`
(v0.2.3), wrapper tip `beeed00`; three evidence comments posted
(demo video, dev.to post link, hook-surface-map pointer); body
updated with reviewer pointers.

**Reopen on:** maintainer comment, merge, or rejection → act per
`docs/ops/marketplace-listing.md` merge-day checklist.

---

## Verification log

Every run appends one row per item checked: `date | item | verdict |
evidence`. Drift between checks is the point — stale rows surface here.

| Date | Item | Verdict | Evidence |
|------|------|---------|----------|
| 2026-12-31 | 1–6 baseline | all recorded above | session audit (hook map, register, PR state, competitor search) |
| 2026-12-31 | 2 (threat-model half) | `docs/threat-model.md` landed — V1–V6 mapped, open classes declared | this diff + SECURITY.md pointer |
| 2026-12-31 | 2 (CI half) — **item closed** | `.github/workflows/integrity.yml` landed: manifest + UNLOCK-absent + sealed-clean + 153-case matrix on every push | workflow file + local run OK (12 seals) |
| 2026-12-31 | 5 — **closed (gated)** | spawned `-p` child: exec + write sealed attempts both denied; ledger rows 11:29:40/42Z; no file created | `subagent-probe.atif.json` + `gate-events.jsonl` + probe prompt doc |
| 2026-12-31 | 4 — **closed (detector live)** | seen-tools recorder + `TOOL COVERAGE DRIFT` injection; J1–J3 matrix pinned | `devin_adapter.py` `_record_seen_tool`/`_tool_coverage_line`; 156 cases green |
| 2026-12-31 | 2 (post-close proof) | integrity CI caught a real bug on its first run — POSIX env-read deny gap, fixed `b8d2c29`, run green | gh runs 52958985557 (fail) → 52959846482 (pass) |
