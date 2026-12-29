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

## Appendix — App Developer Terms review record (2026-12-29)

`cognition.com/legal/app-terms` (last updated 2026-11-13) read in full.
Key obligations a Published App accepts:

- **Review cooperation (1.7):** respond to Cognition security questions
  within **10 business days**; provide docs/test env on request.
- **No misrepresentation (3.1):** submission and listing info must be
  accurate — the install skill's repo-materialization must be described
  upfront (it is).
- **Developer indemnity (7.1) + liability cap (7.5):** developer
  indemnifies Cognition for IP/legal/data/user claims; aggregate
  liability capped at $50,000 each way (excluded claims aside).
- **Mandatory arbitration (8.2):** AAA ICDR expedited rules, **New York**,
  English; jury trial waived; informal resolution first (8.1).
- **No implied endorsement (4.2):** marketing may not claim
  Cognition-verified/approved — dossier language stays "independently
  developed".
- **Terms changes (9.1):** 30-day email notice for material changes;
  keeping the App listed = acceptance.
- **Security/privacy (§2):** attestation duties attach only if the App
  handles user credentials/sensitive data — aegis ships a static
  file-bundle (no API, no credentials), so most of §1.2/1.3/2.4 is
  inapplicable.

Verdict: **no blocker.** Accepted cost = personal indemnity + NY
arbitration + the 10-day response duty. Board action item #3 (read terms
before marketplace PR) satisfied as of 2026-12-29.
