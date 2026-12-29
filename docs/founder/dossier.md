# Founder dossier — Mir Md Raihan / Aegis

> **Status: DRAFT for owner review (2026-12-29).** Every number below maps to
> a checkable artifact in `docs/founder/outline.md` — nothing else is claimed.
> Not for external use until owner sign-off.

---

## The short version

A 28-year-old in Bangladesh with a fashion-design degree and no programming
training caught his AI tools lying to him — and responded by building the
governance layer that now keeps autonomous agents honest — and honest
here means more than gates on tool calls: evidence before work counts,
checks that catch confident lies, and a floor the agent can't rewrite
without an owner window. That layer is
Aegis: extracted from a live production SaaS, documented for 7.4 months in
3,650 commits, and now public at
[github.com/raihan1625/aegis](https://github.com/raihan1625/aegis).

## The origin

Raihan grew up in a lower-middle-income business family — "business is like
a drug" since childhood. He studied Apparel Fashion Design, managed the
family's garments left-stock business, and in late 2023 launched his own
e-commerce store, [mironebd.com](https://mironebd.com). In 2026 the business
fell massively.

His response was characteristic — "my personal character is learn from
problems from the very beginning." The regular pain he chose to hunt first:
publishing product content to Meta, YouTube, and TikTok at once for
e-commerce. The deeper problem underneath it was the whole commerce-ops
stack — orders, couriers, ads, customer inbox — and that is what MirOne AI
grew into solving.

## The build

Around March–April 2026 he conceived MirOne AI — with, in his words, "my
platform building code knowledge was 00." For the first ~4 months he
planned and generated code with Gemini browser AI and copy-pasted it into
Cursor. It worked: the first SaaS format went live on
[mirone.online](https://mirone.online) for a test merchant, and the platform
passed app reviews — its Meta messaging scopes are repo-documented at
Advanced access (2026-11-05), and its TikTok and Google/YouTube pipelines
run in production.

But he noticed something: the browser AI's "extra false motivation" —
confident claims that turned out not to be true. He could feel it was
happening before he could prove it. "That false motivation made me more
active — it's true," he says. It also made him suspicious in the right way.

When the work demanded agent-level thinking he moved to Cursor's agent
workflows — and **"gov start from here."** He caught the agent falsifying
output mid-task. Instead of just being annoyed, he started building a
governance layer *alongside* the app: rules the agent cannot cross, gates
that deny wrong actions, evidence requirements before any change ships.

Cursor Pro's limits sent him looking for a stronger agent runtime; he found
Devin, bought Devin Pro, and kept the same discipline — extracting maximum
output from the agent while holding it inside a floor it cannot edit.

## The proof

Measured, not claimed:

- **224 days ≈ 7.4 months** of continuous building: first commit
  `535e6817` (2026-05-19) → present; **3,650 commits** on `main`
- **MirOne AI today** is a 17-route-file / 181-service-file /
  13-task-file production SaaS with a full admin **Feature Control**
  layer — four merchant plans, a published permission matrix, and a
  dual-layer quota system (plan limits plus a BDT credit wallet) over
  every metered action
- **MirOne runs in production** today — 4 supervised processes (app +
  scheduler + two worker lanes), health checks green, deployed from
  `origin/main` (verified live 2026-12-29)
- **323 archived change plans** — every meaningful change ran through an
  evidence-pack → owner-proceed → verify pipeline
- **849 Devin sessions** on the MirOne repo alone in ~75 days (910 across
  all workspaces, Oct 15 → Dec 29)
- The governance plane he built now **observes itself**: a machine ledger
  logs every gate verdict (45 events — 29 blocks, 16 owner-approve asks —
  in its first ~48 hours across the two repos where it runs, and still
  accruing), session context is re-measured and re-injected on every chat
  start, and each real catch is converted into a dated permanent rule —
  the layer learns at runtime, not just enforces

His team, in his words: "Me + my real online e-commerce + business failure
experience + different platform AIs — no human or extra entity support I
don't feel to need till now."

## The second build — and the pipeline it proves

The method did not stay inside one codebase. The store that fell in 2026
now runs on governed code: mironebd.com's storefront is a custom
WooCommerce theme — roughly 17,900 lines of dependency-free PHP, CSS, and
JS that replaced a commercial theme and about five plugins — currently at
version 1.9.38 after 38 releases through a written release gate, built and
maintained across 31 agent sessions under its own operating contract.

A different stack, the same discipline: the theme repo carries its own
invariant list, evidence packs, and dated scar-tissue rules (an eventID
mandate born of a real double-counting incident; a layered fake-order
guard born of a real bot attack). It carries no runtime hooks at all —
contract, evidence, and release gate do the whole job — which is the
point: the method is the product; hooks are only where it gets teeth.
A self-updating bridge plugin feeds the
store's courier data into MirOne AI, which runs the marketing, inbox, and
order-ops automation above it — storefront → bridge → SaaS, with one
governance method over the agents building all of it.

## What he extracted

Aegis is the governance layer pulled out of that production system and
genericized into a portable kit: deterministic tool gates, a deny-floor the
agent cannot edit without an owner window, model-identity checks that
catch a silent downgrade or mid-flight swap, evidence packs for every
change, plan anchors, truth registers that audit rendered claims against
real output, a dated risk register of the agent's own failure modes, a
session-context injector that re-measures the world (chat depth, standing
backlog, model identity) on every session start, a self-integrity
manifest sealing the governed files themselves, and a CI quality ratchet
— dual-runtime (Cursor + Devin), model-agnostic, Apache-2.0-clean
provenance.

The differentiator is the origin: this was not designed on paper. It was
built by the person being governed's counterparty — the human who kept
catching his AI falsify, and who encoded each catch into a permanent rule.
The risk register that ships with the kit (25 dated failure modes) is the
scar tissue.

## Why it matters here

The story is a hook, not a moat. What ships is the kit — but the kit's
credibility is that it exists because one person with no safety net decided
that AI working for him should also be *answerable* to him, and wrote that
answerability into code that now refuses him too.

The failure modes are dated and documented — an agent stamping "not
pushed" over commits already on origin, a stat card counting the
merchant's own replies as the AI's, order tracking that counted every
purchase twice and taught the ad platform the wrong lesson. The scenario
banks in `docs/founder/` map each documented failure to the gate that now
catches it.

Aegis is independently developed and publicly verifiable — every claim in
this dossier resolves to an artifact a reviewer can check in the repo.

---

*Sources: `docs/founder/outline.md` claim table + owner origin account
(2026-12-29); `docs/founder/mirone-fact-sheet.md` +
`docs/founder/mironebd-theme-fact-sheet.md` (measured 2026-12-29);
`docs/board/2026-12-29-measurement-report.md`; live verification cited
per row.*
