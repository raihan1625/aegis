# Founding Board Meeting — 2026-12-29

**Format:** COO-council (agent-side) + Owner (chair). Verified discussion only —
every claim tagged `[repo]` (verified inside the MirOne codebase) or `[web]`
(public source) or `[inferred]` (reasoned, not directly measured).

**Context:** MirOne — a production merchant-AI platform at `E:\Project-1` —
has run a governance layer on top of AI coding agents for ~7 months. The board
met to decide whether that layer could become a standalone product ("GovDevin
→ Aegis") positioned as a helper for Cognition's announced direction (agent
teams, proactive engineering, security agents, FrontierCode).

---

## Agenda 1 — Path to Cognition (not the default line)

**Correction recorded:** "we built governance for your agent" is the default
line and fails — Cognition already ships org-level governance `[web]`:
SAML/OIDC, RBAC, model/command allowlists, audit log + exports + API
("Nothing unapproved, nothing unseen").

**Differentiation (verified):**

| Cognition governance (shipped) | Aegis governance (proven) |
|---|---|
| Access, budgets, audit of *actions* | Process correctness of *the diff itself* — what lands on main, under what evidence |
| Org-level controls | Change-level discipline — evidence packet, plan anchor, blast-radius triage, push ratchets |
| FrontierCode measures merge-worthiness | This stack is the machine that *produces* mergeable output |

**Second wedge — scar corpus:** `agent-ops-risk-register.md` R1–R25 = ~7
months of production-observed agent-ops failure modes `[repo]` (quota death,
mid-flight model drift, sibling-session collision, custom-label gate
evasion). Not obtainable from a lab benchmark.

**Connection mechanics `[web]`:** Devin Marketplace/plugins (org-scope MCP +
skills), Devin MCP server (`mcp.devin.ai`), partner program's "Build a Devin
practice" tier (governance is a listed partner activity). Decision: artifact
first, contact later.

## Agenda 2 — Aegis as separate project: extraction + proof plan

Extraction vehicle already exists: `mirone_governance_blueprint/` —
gitignored, machine-local, README-INSTALL file map, own integrity manifest,
parity-diff sync duty `[repo]`. Aegis = blueprint promoted to standalone repo.

**Extraction map:**

| Layer | Contents | Status |
|---|---|---|
| Deterministic gates | `hooks.v1.json` + `devin_adapter.py` + `run_matrix.py` + testdata | Portable — Devin-native already |
| Policy templates | 13 `.cursor/rules/*.mdc` | Needs genericization (MirOne specifics) |
| Methodology | Evidence pack, plan anchor, truth register, eval registry | Portable — already templates |
| Measurement | `gate-events.jsonl` schema, risk register format | Portable |
| Domain internals | wallet, FC matrix, meta webhook | Stays in MirOne — reference impl |

**Proof plan:** measurement substrate exists (`gate-events.jsonl` +
risk register). Core question — *"do the gates prevent enough defects to
justify the time they eat"* — already armed as a backlog measurement item;
first data landed 2026-12-28. Proof = same engineering task under stock vs
governed agent, defect-escape measured. FrontierCode-shaped evaluation.

**Gap to close first:** blueprint hooks mirror drift already a backlog item —
`devin_adapter.py`/`run_matrix.py` lag repo (`9f49cde1`). Product's own
mirror must be consistent before anything else.

## Agenda 3 — MirOne ↔ Aegis alignment

```
Aegis (standalone product)          MirOne AI (reference deployment)
─────────────────────────          ──────────────────────────────
rules/hooks/methodology   ←─consume── kit installed and running
                          ──verify──→ scar corpus + gate-events +
                                      truth registers = live evidence
```

Mechanisms: (1) MirOne = kit's first customer — install path proven by
use; (2) MirOne = regression corpus — historical failure modes regression-
test new kit versions; (3) source-of-truth inversion is a **named
milestone**, never silent — today MirOne is canonical; when the kit matures,
Aegis becomes source and MirOne imports.

Guard: neutral labels, no merchant identity — convention already baked into
the layer, separation is clean.

## Agenda 4 — Pending gov updates (meeting scope)

Triaged standing backlog `[repo]`: blueprint hooks mirror drift
(UNLOCK-trigger armed) · R-residual hook-graduation (≥30d ledger data) ·
RESTRICTED fate (owner decision, `restricted-ops.log` evidence) · pillow
bump (release watch) · sessions.model probe (next auto-chain spawn) ·
known residuals (`.github/workflows` unsealed, UNLOCK machine-global) ·
advisor thought-layer (direction pending) · owner actions pending.

---

## Board resolutions

- **R-1** — Extraction roadmap approved: blueprint→standalone repo (P1),
  genericization (P2), MCP plugin (P3), measurement report (P4).
- **R-2** — Cognition approach: artifact-first; Marketplace/plugin channel
  primary, partner tier secondary; **cold outreach excluded**.
- **R-3** — MirOne stays canonical source until kit matures; inversion is
  a named milestone.
- **R-4** — Advisor thought-layer: direction A/B/hybrid pending owner pick
  (MirOne Standing backlog row, trigger-bound — not an Aegis item).
- **R-5** — Two tracks: (A) kit extraction roadmap; (B) founder dossier —
  artifact-backed timeline, `aegis/docs/founder/`.

## Two-scope strategy (recorded 2026-12-29, post-board)

**Claim under attack:** "Cognition can build this layer internally — bigger
resources." True at code level; disproof targets what code can't copy.

| Aegis asset | Why an internal version lacks it |
|---|---|
| Time-in-production scar catalog (R1–R25) | Data is a product of time — gates can be designed; *knowing which gates* took the failures |
| Cross-runtime neutrality (Cursor + Devin adapters) | First-party governance is self-audit — banks don't audit themselves; structural credibility gap |
| Living reference deployment | Designed-on-paper vs evolved-under-fire |

**Architecture rule:** product = data + methodology; code is the carrier.
Portability is the headline ("Devin AND Cursor AND any agent"). Falsifiable
publication cadence — head-start timestamps can't be retro-faked. Honest
counter: if they ship first-party governance inside the product,
distribution crushes us — so Marketplace listing is a required leg, not
optional.

**Founder dossier (Scope 2):** narrative track, leadership audience,
engineer-verifiable packaging — every claim backed by artifact (git log,
sessions.db, anchors, gate ledger). Decision chain: published artifact →
engineer champion carries internally → leadership picks the story →
partnerships formalizes LAST. Partnerships is a closing function, not an
opening one.

## Open risk (for the minutes)

Cognition can build this internally with bigger resources — the hedge is
not secrecy but **scar corpus + measurement data + neutrality**, which are
products of time and position, not engineering hours.

## Post-meeting addendum — first dogfooding catch (2026-12-29)

The kit's own `run_matrix.py` harness crashed inside `E:\aegis` on first
self-verification: `_domain_freeze_payloads` assumed
`coverage.domain_floors` exists in the consumer's quality baseline — the
starter baseline intentionally lacks the key. The live repo never crashed
because its real baseline has the key. **The kit caught its own
extraction bug** — a consumer repo with a different baseline shape would
have hit the same wall. Fixed upstream (MirOne, canonical) with
`setdefault` writes; propagated to blueprint + aegis; all three manifests
regenerated. Recorded as evidence: the verification layer works even on
itself.

**Second catch (same pass):** matrix then crashed on missing
`tests/baseline-tenant-scope.json` — a consumer-side ratchet fixture the
blueprint never shipped. Fix: harness now skips ratchet cases when the
baseline is absent (defensive, like the `domain_floors` fix).

**Third catch (same pass):** an agent-written starter fixture was
**denied by the kit's own ratchet gate** — `version` is an owner-only
marker, so baseline seeding is owner-only *by design*. Documented in
README-INSTALL file map instead of shipping a fixture. Two gates fired
on the kit itself during A-P4 — dogfooding evidence, not just code.

## Post-meeting addendum 2 — genericization pass opened (2026-12-29)

Deferred roadmap item **genericization** triggered ("after v0.1 import
verified" — verified same day). Owner delegated item ordering to the
agent; genericization was sequenced before the founder dossier because it
has no owner-input blockers (dossier claims 1/7/8 need owner statements)
and sits on the critical path to both Marketplace listing and I-1.

**Design locked in `docs/genericization-map.md` (phase P1, docs-only):**

- Two substitution classes: brand tokens → `aegis`/`AEGIS`; deployment
  tokens → `example-app` placeholders (visible parameterization points,
  impossible to collide with a real system — `.test` TLD is reserved).
- The scar corpus and all aegis product docs are exempt verbatim —
  neutralizing the register would destroy its evidence value.
- Eight MirOne-domain rules proposed for relocation to
  `docs/rule-examples/` (curriculum, not installable policy) — flagged
  for owner review alongside `SECURITY.md`'s contact channel.
- Drift strategy: alignment-contract rule 6 added — blueprint stays a
  verbatim MirOne mirror, aegis = blueprint + declared transform
  (`scripts/genericize.py`), syncs become transform-verified diffs rather
  than file copies. This is the pre-I-1 divergence made explicit instead
  of silent — the contract now describes it.

Plan anchor: `docs/changes/CHG-20261229-genericization-plan.md`
(P1 map/anchor → P2 sealed surfaces under UNLOCK → P3 rules/skills/docs →
P4 audit sweep).

**Fourth dogfooding catch (same day, P1):** `LIVE_DB_RE` denied the agent
from running the kit's own documented leftover-audit grep — the command
literally contains `mirone_ai_db`/`mironeadmin`/`mirone_pgvector_db`.
Correct gate behavior (command text is indistinguishable from real
DB-targeting), wrong ergonomics for the audit use-case — recorded in
`docs/genericization-map.md` §Verification. Post-genericization the tokens
are `example_app_*` and the documented command is agent-runnable again.
