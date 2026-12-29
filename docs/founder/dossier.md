# Founder dossier — Mir Md Raihan / Aegis

> **Status: DRAFT for owner review (2026-12-29).** Every number below maps to
> a checkable artifact in `docs/founder/outline.md` — nothing else is claimed.
> Not for external use until owner sign-off.

---

## The short version

A 28-year-old in Bangladesh with a fashion-design degree and no programming
training caught his AI tools lying to him — and responded by building the
governance layer that now keeps autonomous agents honest. That layer is
Aegis: extracted from a live production SaaS, documented for 7.4 months in
3,650 commits, and now public at `github.com/raihan1625/aegis`.

## The origin

Raihan grew up in a lower-middle-income business family — "business is like
a drug" since childhood. He studied Apparel Fashion Design, managed the
family's garments left-stock business, and in late 2023 launched his own
e-commerce store, `mironebd.com`. In 2026 the business fell massively.

His response was characteristic — "my personal character is learn from
problems from the very beginning." The problem he chose to hunt: publishing
product content to Meta, YouTube, and TikTok at once for e-commerce.

## The build

Around March–April 2026 he conceived MirOne AI — with, in his words, "my
platform building code knowledge was 00." For the first ~4 months he
planned and generated code with Gemini browser AI and copy-pasted it into
Cursor. It worked: the first SaaS format went live on `mirone.online` for a
test merchant, and the platform passed Meta, Google, and TikTok app-review
approvals.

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
- **MirOne runs in production** today — 4 supervised processes (app +
  scheduler + two worker lanes), health checks green, deployed from
  `origin/main` (verified live 2026-12-29)
- **323 archived change plans** — every meaningful change ran through an
  evidence-pack → owner-proceed → verify pipeline
- **909 Devin sessions** in ~75 days on this one project (Oct 15 → Dec 29)
- The governance plane he built now **logs its own verdicts**: in its first
  ~48 hours of machine logging it recorded 45 gate events — 29 blocks,
  16 owner-approve asks — across the two repos where it runs

His team, in his words: "Me + my real online e-commerce + business failure
experience + different platform AIs — no human or extra entity support I
don't feel to need till now."

## What he extracted

Aegis is the governance layer pulled out of that production system and
genericized into a portable kit: deterministic tool gates, a deny-floor the
agent cannot edit without an owner window, evidence packs for every change,
plan anchors, a self-integrity manifest, and a CI quality ratchet — dual-
runtime (Cursor + Devin), model-agnostic, MIT-clean provenance.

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

Aegis is independently developed and publicly verifiable — every claim in
this dossier resolves to an artifact a reviewer can check in the repo.

---

*Sources: `docs/founder/outline.md` claim table + owner origin account
(2026-12-29); `docs/board/2026-12-29-measurement-report.md`; live
verification cited per row.*
