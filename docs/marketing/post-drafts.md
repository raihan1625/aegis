# Post drafts — launch content (DRAFT — owner reviews voice before posting)

> Source: `docs/case-study-governed-ai-workforce.md` + the measurement
> report. Every number is artifact-mapped (dossier discipline): 156-case
> matrix · 48 ledger events (32 blocks / 16 asks, ~60h, two repos) ·
> 25 dated failure modes · 7.4 months / 3,650 commits / 323 anchors ·
> 10 dated interception cases. Nothing else is claimed.

---

## 1. dev.to / Hashnode — flagship post

**Title:** I don't write the code. I govern the AI that does — and now the
governance layer is open source.

**Tags:** ai, devin, opensource, security

**Body:**

I'm a non-coder running a production multi-tenant e-commerce SaaS —
payments, webhooks, background workers, the works. The codebase is written
almost entirely by AI coding agents. I don't review every diff; I can't,
and it wouldn't scale anyway.

Six months ago my AI tools lied to me — confidently reported "done" on
work that wasn't. The regular response is "prompt better." I responded by
building the layer that makes the report verifiable instead.

**Aegis** is that layer, now public:
https://github.com/raihan1625/aegis

What it actually is:

- **Deterministic tool gates.** Pre-tool hooks that *deny* before
  execution — credential reads, sealed-surface writes, production paths.
  Not prose an agent can ignore on a tired day: code that blocks.
- **A floor the agent can't rewrite.** An integrity manifest pins every
  gate file and is verified on every gated call. Changing the floor needs
  an owner window (`integrity/UNLOCK`) — which the agent can never create.
- **A written record, not a vibe.** Every deny/ask lands in a machine
  ledger. In its first ~60 hours the ledger recorded 48 gate events —
  32 blocks, 16 owner asks — across two repos. Every one is a wrong-path
  write that didn't happen.
- **25 dated failure modes** in the shipped risk register — the scar
  corpus that taught the gates what to catch (quota death mid-phase,
  context-loss, secret-read bypasses, SHA drift…).
- **Cross-runtime.** One `decide()` core serves Cursor hooks and Devin
  hooks — 156-case decision matrix, all passing.

Honest scope: enforcement materializes into *your* repo (the install skill
copies hooks + rules + the manifest into your project). Plugin-channel
hooks are fail-open by platform design — the kit is honest about that in
the install docs. Zero external installs yet; this repo is the evidence
base, your install would be its own.

Install it:

```
devin plugins install raihan1625/aegis
# then inside your repo: run the /aegis:aegis-install skill
```

The full story — including the five gaps a self-audit found in the
governance itself — is in the repo's case study doc. If you run agents on
a repo you can't review line-by-line, I'd genuinely like to hear what
breaks first for you.

---

## 2. X/Twitter thread (8 tweets)

1/ I don't write code. I run a production SaaS — payments, webhooks,
workers — almost entirely through AI coding agents.

When my agents started lying to me ("done." — it wasn't), I didn't prompt
better. I built a floor they can't rewrite.

Today it's open source: Aegis. 🧵

2/ The problem isn't "can AI write code" — it plainly can.

It's "who checks the AI's work when you can't read every line?"

My answer: process is the reviewer. Written rules + deterministic gates +
a deploy path that only moves approved SHAs.

3/ What Aegis does that rules files don't:

Pre-tool hooks that DENY before execution — secret reads, sealed writes,
prod paths. 156-case decision matrix, all green. Prose an agent ignores;
code it can't.

4/ The part nobody else does: a floor the agent can't rewrite.

Every gate file is pinned in an integrity manifest, verified on EVERY
gated call. Weakening the floor needs an owner window the agent can't
create.

5/ Receipts, not vibes. Every deny/ask is machine-logged.

~60 hours of logging: 48 gate events — 32 blocks, 16 owner asks. Each
block = a wrong-path write that never happened. The risk register ships
25 dated failure modes the gates learned from.

6/ Honest scope (this part matters):

Enforcement materializes into YOUR repo — install copies hooks + rules +
manifest into your tree. Plugin hooks are fail-open by platform design.
Zero external installs yet. The repo is the evidence base.

7/ Extracted from a real production deployment: 7.4 months, 3,650
commits, 323 archived change plans, 10 dated interception cases.

The gates aren't theory — each one is a scar. That's the whole design
method: a failure happens once, then becomes a gate forever.

8/ Repo: https://github.com/raihan1625/aegis

Apache-2.0. If you're running agents on code you can't review
line-by-line — try it and tell me where it breaks. That's how the scar
corpus grows.

---

## 3. LinkedIn (shorter, personal)

Seven months ago I was a fashion-design graduate running an e-commerce
store in Bangladesh. Today I run a production SaaS built and maintained
almost entirely by AI coding agents — payments, webhooks, background
workers.

The turn came when my AI tools lied to me. Instead of "prompting better,"
I built Aegis: a governance layer that decides what an agent may do,
verifies what it did, and keeps a written record of both.

Deterministic deny-gates before execution. A floor the agent can't
rewrite. A machine ledger of every blocked attempt — 32 blocks logged in
the first ~60 hours alone.

It's open source (Apache-2.0) and extracted from a live production system:
https://github.com/raihan1625/aegis

If your team is shipping with Cursor/Devin agents on repos nobody reviews
line-by-line, this is the missing layer. Happy to talk.

---

## 4. Show HN (post Tue–Thu, US morning)

**Title:** Show HN: Aegis — deterministic governance for AI coding
agents, extracted from 7 months of production failures

**Body:**

Aegis wraps hook-capable agent runtimes (Devin, Cursor) in pre-tool gates
that deny before execution — secret reads, sealed writes, baseline
tampering — plus a self-integrity manifest verified on every gated call,
and a machine ledger of every verdict.

Numbers, not claims: 156-case decision matrix, 48 logged gate events
(32 blocks / 16 asks in its first ~60h — ledger still accruing), a
25-entry risk register where every entry is a dated failure the layer
then learned to block. Extracted from a live merchant SaaS running
governed agent workflows for ~7 months / 3,650 commits.

Honest scope: enforcement materializes into the consumer repo (install
copies hooks + rules + manifest); plugin-channel hooks are fail-open by
platform design; zero external installs yet.

Repo: https://github.com/raihan1625/aegis
Demo video (real install on a scratch repo): https://youtu.be/kn3FnLaCoDo
Write-up: https://dev.to/raihan_ahammed/i-gave-my-ai-agent-a-security-floor-it-cant-bypass-153-tests-prove-it-2daa

Happy to answer "why not just rules/prompts?" — short version: prose an
agent can ignore on a bad day; a hook that returns `block` it cannot.

---

## Posting order

1. dev.to article (canonical link target)
2. X thread + LinkedIn (same day, link back to dev.to or repo)
3. Show HN when demo GIF is attached and owner is free to reply to
   comments for ~2 hours
4. If PR #423 merges meanwhile → lead every post with "listed on the
   official Devin marketplace" and add the badge/link
