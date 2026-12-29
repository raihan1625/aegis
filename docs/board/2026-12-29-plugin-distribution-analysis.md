# Plugin distribution — board analysis (2026-12-29)

Verified analysis of the sibling research report on Devin's plugin
marketplace and plugin hooks. Prepared for the board meeting; all claims
checked against the shipped Devin CLI documentation.

## Verdict: all three research claims CONFIRMED

| Claim | Verification | Result |
|-------|-------------|--------|
| Marketplace = PR to `CognitionAI/devin-marketplace`, `plugins/<slug>/.devin-plugin/plugin.json` wrapper pinning a reviewed 40-char SHA (`git-subdir` source), `validate.py` in CI | `extensibility/plugins/marketplace` docs + repo layout | **Confirmed** |
| Direct install `devin plugins install <owner>/<repo>` works today with no approval for public repos | CLI plugin docs | **Confirmed** |
| Plugin hooks **fail open** | `extensibility/plugins/overview.mdx`: *"Plugin hooks are currently best effort and fail open — if a hook fails to load or run, the session continues without it — so don't rely on them for crucial guardrails yet."* | **Confirmed** |

## Two additional constraints found during verification

Not in the sibling report; both independently force the same conclusion:

1. **`plugin.json setup{}` is descriptive, not executable** — it carries
   `{"notice": "...", "steps": [...]}` shown on the install form. There is no
   plugin-delivered post-install command channel; materialization must be
   skill-mediated (agent runs an `aegis-install` skill) or a documented
   manual step.
2. **Plugin installs are USER-level across all projects** — a plugin
   installed once applies to every project in the user's Devin. Shipping a
   deny-gate `hooks.json` inside the plugin would fire our gates in every
   unrelated session — wrong blast radius *and* fail-open. **Design rule:
   the plugin ships no deny-gate hooks.** Enforcement materializes into the
   consumer repo (`.devin/hooks.v1.json` + `.cursor/hooks/`) where it is
   project-scoped and real.

Bonus insight: materialization has no bootstrap paradox — at install time
the consumer repo has no deny-floor, so agent-mediated writes bypass nothing;
they *create* the floor. (The TOP-SECRET problem exists only in our own
dogfooding repo, which already has the floor.)

## Recommendation: hybrid packaging (Option A)

- **Canonical source stays `.cursor/`-first blueprint** — single source of
  truth, no dual-source drift.
- **Thin plugin surface alongside:** `.devin-plugin/plugin.json` +
  `skills/` + an `aegis-install` skill that writes the hooks files into the
  consumer repo.
- Two distribution surfaces, one source.

Rejected: full restructure into plugin layout (breaks the blueprint
pipeline, duplicates the source); plugin-less (loses discovery — kept as
fallback positioning, not sole path).

**Positioning line for the dossier:**
*Aegis doesn't trust the delivery channel — it materializes enforcement into
your repo.* The platform's documented fail-open gap is our differentiator,
not our risk.

## Sequencing

P3 (rules/skills/docs genericization — this commit) → P4 audit sweep →
**P5 plugin-packaging** (new anchor row) → measurement report →
marketplace PR. Direct-install launch is possible as soon as the repo is
public — shipping does not wait on marketplace acceptance.

## Owner actions

1. **Approve** the hybrid direction (done — proceed line 2026-12-29).
2. **Approve** the new P5 phase in the change anchor (recorded in
   `docs/changes/CHG-20261229-genericization-plan.md`).
3. **Read the Cognition App Developer Terms** before the marketplace PR —
   submitting a PR accepts them.

## SECURITY.md decision

Distribution is GitHub-centric → vulnerability reporting via **GitHub
Security Advisories** (draft advisory / private reporting button). No
personal contact address. Landed in `SECURITY.md` this phase (E8).
