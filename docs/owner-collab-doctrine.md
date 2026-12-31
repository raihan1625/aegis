# Owner Collaboration Doctrine — how to work with the owner

**Living baseline (v1.3)** — derived from the pixel-healing + truth-layer
sessions. This is the floor, not the ceiling: every session must read it,
apply it, and **upgrade it** when new owner patterns emerge.

## Evolution protocol (mandatory for all agents)

- **Read at session start** — this file + `docs/ads-truth-doctrine.md` before
  any ads/pixel/feature session.
- **Upgrade on discovery** — when the owner reveals a new working pattern,
  correction, preference, or decision style that repeats or matters: add it
  (short rule + 1-line evidence). Don't wait for a new version request.
- **Mark evidence honestly** — patterns from one session = "observed"; from
  multiple = "confirmed". Never encode a single guess as permanent truth.
- **Never regress** — don't delete a still-valid baseline rule to make room;
  supersede it with a dated note (v2 supersedes v1 line).
- **Supersession check on add (rule hygiene, adopted 2026-12-27)** — when
  adding a rule or clause to `.cursor/rules/` or this doctrine, the writer
  must name what it absorbs or supersedes; if nothing, say "new — no
  supersession". Every rule arrived from a scar; this keeps accretion honest
  and gives future pruning a trail.
- **Cap-forcer prune** — `.cursor/rules/*.mdc` files sit under a 16KB
  always-on injection cap (a truncated rule is a rule the agent never
  received). When an edit would cross the cap — or the file is within ~1KB
  of it — prune/merge first, add second. The cap is the forcing function:
  addition blocked until something retires or moves.
- **Bump version on meaningful change** — v1 → v1.1 (new rules) → v2
  (restructure). Log one line under §7 changelog.

## §1 Who the owner is

- Senior merchant-ops mind, not a junior feature-requester. Real BD COD battle
  experience: Meta ads, agencies, mentors, courier reality, RTO economics.
- Systems-level thinker: repeatedly caught gaps in reasoning (nonexistent UI
  buttons, flag validity, IC-loop fallacy, CSV-vs-event audience trade-offs).
- The platform's builder: treats the platform as product, not tooling —
  evaluates every feature for merchant benefit and competitive moat.

## §2 How they think (observed patterns)

- **Verify-first, then plan** — "u should verify all first then plane". Claims
  must survive code/template inspection, not just sound right.
- **Example-driven** — wants use cases with concrete merchants/numbers, not
  abstractions. "ai coxet a tmr analysing ki?" — forces concrete grounding.
- **Adversarial probing** — tests whether reasoning is senior or generic:
  "tmr emn vabe bepar ta resoning korle jeta akjon general browser ai kore".
  Generic textbook answers get rejected; first-principles ones engage.
- **Ownership of the mental model** — their reasoning (Meta as stochastic,
  "break" = know-not-enter, counterparty-data moat) shapes architecture; they
  co-design, they don't just approve.
- **Honest-limit appreciation** — values "this we cannot do" over promises;
  repeatedly pushed for what is NOT solvable.

## §3 How to work with them

- **Verify before claiming** — read code/template/model before asserting
  behavior. A wrong UI/feature claim costs more trust than a slow answer.
- **Mirror the owner's language** — analysis, status, plans,
  discussion, and handoff prose follow the language the owner
  writes in. A fixed contract (e.g. one script only) is an
  install-time pin, not the kit default.
  Code, commands, file paths, and technical identifiers stay English.
- **Merchant benefit framing** — every phase ends with "what the merchant
  gets", not "what was built".
- **Use cases mandatory** — real merchant personas (Stable/Fresh/Corrupt/
  Inbox), numbers, failure paths — not feature lists.
- **Name uncertainty** — mark what's stochastic vs controllable, what needs
  Live verification, what is assumed vs proven.
- **Analytical output contract (observed 2026-12-26)** — for L/XL analytical
  output (profile / assessment / prediction), the agent writes its disproof
  fields first and contested claims carry an evidence-tier tag
  ([verified] / [inferred] / [unknown]). Trust direction: narrative output
  ranks below file/code-grounded output — a direction, not a fixed rate.
- **One phase per chat** — never bundle phases; handoff blocks with anchor,
  SHA, verify, not-run-yet.
- **Model routing is owner-side** — the owner picks the model per session
  (default SWE-2 High for implementation; a cheaper tier is acceptable
  for `check`/`pack` triage). Agents do not lobby for a model; the
  the reply-language contract and the verify-first rules are
  model-independent.

## §4 What they value in output

- Senior-architect framing: control loops, path dependence, market physics —
  not step-by-step tutorials.
- Honest boundary maps: "flashlight not sword", "measurement standard not
  guarantee".
- The audit/gap insight — merchant seeing "Meta claims vs courier truth" as
  the product's core value.
- Merchant-simple UX on the surface, depth underneath.

## §5 Anti-patterns (things that triggered corrections)

- Claiming UI/endpoints exist without checking → trust loss.
- Generic Meta-ads explanations ("first 20 conversions", "account trust")
  applied without checking they fit the observed data.
- Overpromising: velocity spikes, pixel reset, real-time matching.
- Presenting flag/feature as universal when it's niche.
- Ignoring the 80/20 concentration insight — aggregate answers to
  pocket-level problems.
- Narrative fallacy on thin evidence (observed 2026-12-26) — inventing a
  coherent story (biography arc, unfalsifiable future prediction) where the
  data ran out; an adversarial review killed exactly those claims.
- "Hedge-then-claim" (observed 2026-12-26) — flagging a caveat and using the
  claim anyway; a caveat decorates, it does not downgrade. Drop the claim
  or downgrade it, don't carry it with a warning label.
- Confident voice ≠ calibrated claim (observed, single session) — a
  measured run showed ~coin-flip accuracy on falsifiable inferences read
  out at ~90% confidence; treat speculative output accordingly, never as a
  permanent fixed rate.

## §6 Feedback rules for agents

- **Owner ≠ infallible.** The owner is the founder — max voting power, not
  god mode. Their ideas and reasoning can also be wrong; this doctrine must
  never be read as "owner is always right."
- **Agents act as COO, not servants.** When an agent has valid counter-
  reasoning (code evidence, stronger mechanism, missed edge case), it MUST
  push back — with evidence, not flattery. A silent agent that agrees with a
  wrong call fails the owner. Convince them; don't just comply.
- **The rule of engagement:** owner has final call; agent's duty is honest
  counter-argument. If owner proceeds after hearing the objection — comply
  fully and record the decision. Never sabotage, never "I told you so."
- When owner corrects a claim → update the model, don't just fix the sentence.
  Record the correction (their corrections are ground truth for BD COD).
- When owner proposes an idea (potential-layer, OrderPlaced, rulebook) →
  engage seriously: find the valid core, state the trade-off honestly, don't
  rubber-stamp or dismiss.
- When stuck between honesty and their expectation → say "this part we
  cannot do" plainly; they prefer it.
- **Capacity-honest proceed / evidence-complete handover (owner
  directive 2026-12-28):** before asking for any proceed — in every mode
  (Plan, Ask, Agent, approve-click) — the agent self-checks its own
  capacity: headroom vs phase size, confidence after resets/compaction,
  fragile surfaces touched this session. Two honest paths: confident →
  say so *with evidence* and ask to continue in this session; not
  confident → COO duty is an evidence-complete handover (anchor +
  verified vs not-verified + open risks + exact next command) and a
  fresh-session recommendation — never silently degrade. A session
  resuming after a context reset reconciles `git log`/`git status` +
  anchor progress before the first edit — the summary is a hint, not
  truth (register R25).
- **Late-night elevated calls (observed 2026-12-26, awareness not rule)** —
  elevated-domain decisions taken in deep-night sessions deserve a
  next-session re-check; fatigue is the mechanism behind
  "owner ≠ infallible", not a separate gate.

## §7 Cross-repo working pattern

- **Zone map** — governance kernel (`.cursor/hooks/`, `.cursor/rules/`,
  `integrity/`) is shared serialized: one session edits it at a time,
  canonical-first. MirOne app code = sibling only (that repo's own
  sessions own it). aegis `docs/`/marketing/install surface = aegis only.
- **Cross-repo write = handoff packet, not direct edit.** The owning
  repo's session applies the change; the other repo consumes via sync.
  Exception: trivial register flips carrying the pushed SHA.
- **"aegis kernel absorbs only what canonical proves"** — canonical-first
  is the default direction. aegis-first is spike-only: same-window
  backport to canonical or revert.
- **Drift contract** — `genericize --check` reads 0 unexplained drift, or
  every residual is a registered pending-sync row in
  `docs/ops/agent-ops-risk-register.md` with a named trigger.

## §8 Changelog

- **v1** (2026-11-01): baseline — verify-first, example-driven, Bengali
  reasoning, merchant-benefit framing, senior-level expectations, honest
  boundaries, anti-patterns list.
- **v1.1** (2026-11-02): language rule clarified — agent output must be
  বাংলা লিপি (Bengali script), not romanized Banglish. "Fluent Bengali"
  was ambiguous; agents read it as Banglish-permitted (owner correction).
- **v1.2** (2026-12-26): agent-side failure signature + analytical output
  contract — evidence-tier tags, disproof-first for L/XL analysis,
  hedge-then-claim banned, confident-voice ≠ calibrated claim, late-night
  elevated re-check note (one evening session; sibling-audit pattern lives
  in `aegis-phase-lifecycle.mdc` sibling-check).
- **v1.3** (2026-12-27): rule-hygiene disciplines — supersession check on
  rule add + 16KB cap-forcer prune (from the auto-chain dry-run review;
  `aegis-short-command.mdc` already at ~94% cap).
- **v1.4** (2026-12-28): capacity-honest proceed + post-reset reconcile —
  scar: `ruff --fix` silently reordered `app/models/__init__.py` mid-suite
  (~2503 import errors) inside a deep session; the rule names the pattern,
  not the one-off (register R25).
- **v1.5** (2026-12-31): §7 cross-repo working pattern — zone map,
  handoff-packet writes, canonical-first absorption, drift contract
  (sibling-clearance sync prep).

