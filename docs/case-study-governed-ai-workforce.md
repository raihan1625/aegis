# Case study — I don't write the code. I govern the AI that does.

> **Provenance:** ported verbatim 2026-12-29 from the private MirOne
> repository, where the canonical copy lives. Generalized by design —
> safe to publish. Edit upstream, re-port to refresh.

*A publishable account of running a production SaaS through AI agents under
hardened governance. Internal paths, file names, key names, and guard rules are
deliberately generalized — this document shares the method, not the map.*

## Summary

I am a non-coder running a production multi-tenant e-commerce SaaS — a Python
web application with background task workers, Redis, Postgres, realtime
messaging, third-party webhooks, and payment flows. The codebase is written and
maintained almost entirely by AI coding agents. I do not review every diff —
that would not scale and is not my skill set. Instead, the safety that a senior
engineering team gets from code review, I get from an **operating contract**:
written rules, deterministic enforcement gates, and a deploy path that only
moves what has been explicitly approved.

This is the story of how that contract was built — and of the six-phase
hardening change that closed the five biggest gaps found in it.

## Why governance became the real problem

Six months ago I was running an online e-commerce business in Bangladesh and
kept hitting the same operational walls every seller here knows. I wanted a
system that solved them for my shop — and for every shop like mine. I started
with browser-based AI assistants for ideas and small snippets — copy-pasting
and hand-editing output into files myself, until that manual loop choked on
anything bigger than a snippet. That wall is what pushed me to
editor-integrated agents working on the codebase directly. Step by step, it
became a real product: live payment flows, webhooks, background jobs, and a
deployment pipeline.

At that point the question changes. It is no longer *"can AI write the
code?"* — it plainly can. The question becomes *"who checks the AI's work when
the owner cannot read every line?"* My answer: **process is the reviewer.** My
checkpoint is intent — I decide what may be built and approve each phase —
and the contract decides whether the work was done safely.

## The operating model

Two machines, one hard boundary:

- **The development machine** is the only place code is written.
- **The production server** is analysis-and-ops only for an agent: a fixed
  allowlist of read-only commands, plus one redeploy script. No agent edits a
  production file, ever.

Around that boundary, five mechanisms carry the weight:

1. **A change packet before any code.** Every task starts as a filled packet:
   change ID, size class, blast radius, the invariants that must not move,
   acceptance criteria, a verification artifact, and a rollback trigger.
   Without my explicit *proceed*, nothing is implemented.
2. **One phase per session, anchored in a file.** Multi-phase work keeps a
   written plan file — not chat memory — as the single source of truth. Each
   agent session implements only the phase I named, then leaves a structured
   handoff: commit SHA, the exact verification run, decisions made, open
   risks, and a touch / do-not-touch list for the next session.
3. **A gate before every commit and push.** Scope must match the approved
   phase; verification must have run once and passed; the diff gets reviewed
   for debug leftovers and stray files; a model change must carry its
   migration in the same commit. Before a push: the same lint/format ratchets
   CI runs, and — when the push carries migrations — a check that the local
   database is already at the repo head.
4. **Deterministic guards, not just instructions.** Where the agent runtime
   supports it, pre-tool and pre-shell hooks enforce the rules in code:
   credential-file reads are denied, quality-baseline files are frozen, shell
   commands that target secret files are rejected, production writes are
   blocked. On a runtime with no hook support, prompts are the only layer —
   so those runtimes are treated as untrusted by default for sensitive work.
5. **Deploys by approved SHA only.** Production redeploy requires the full
   commit hash, passed explicitly, and the script verifies that commit exists
   on the main branch before touching anything. Skipping the pre-deploy
   backup requires a written reason and a future expiry time. A failed health
   check rolls back automatically.

## The five gaps — and what closing them looked like

A self-review of the workflow found five weaknesses in the governance layer
itself. Each became one phase of a hardening change:

| Gap | Why it mattered | Fix |
|-----|-----------------|-----|
| Failure modes lived in memory | Session death mid-phase, context loss, unguarded runtimes — known risks, written nowhere | A written **risk register** for the agent process itself: seven named failure modes, each with mitigations and residual risk |
| Guards existed on one runtime only | The hooks ran on one agent platform; on any other runtime the same rules were prose an agent could ignore | Ported the **same decision logic** to a second runtime through a thin adapter — no duplication — and extended the shell guard so commands naming credential files are denied too. Verified by a 42-case automated decision matrix |
| The app factory was a ~500-line monolith | Boot logic was hard to audit and not ready for running multiple worker processes | Split into focused boot modules — security headers, blueprint registration, error handlers, scheduler config — each independently reviewable. The file slimmed to under 200 lines with zero behavior change, verified by its test suite |
| Boot-time seeding ran in every worker | Under multiple app workers, each one would seed at startup — wasteful contention on the same config row | A short-TTL, single-flight lock so the first worker seeds and the rest skip; if the lock backend is down, behavior degrades safely to the old path |
| The coverage floor could quietly lose meaning | A frozen floor drifts below real coverage and re-opens regression headroom — but letting the agent raise the floor is exactly the gaming the freeze exists to prevent | A recorded set of zero-coverage files is now enforced in the CI evidence gate — a file *outside* that set measuring ~0% fails the build, so uncovered surface can only shrink. Floor raises stay owner-manual against CI-measured values. Added 48 tests covering three previously uncovered services |

The sixth phase is this document — the process story was the last unpublished
piece.

## Numbers

- **6 phases**, one session each — every phase ending in verify → commit → push
- **~500 → <200 lines** in the app factory, reorganized into six focused boot
  modules, no behavior change
- **48 tests** added across three services that previously measured ~0%
  coverage
- **42 cases** in the automated hook-decision matrix
- **0** agent edits to production files; **0** merchant- or user-conditional
  branches in application code — real identities live only in test fixtures

## One incident that explains the rules

Early on, a payment settled for an order that had already been marked
returned — money arrived with no matching record, and for a while the ledger
and the order book disagreed about what was owed. That scar is why every
write path now assumes a webhook can arrive twice, late, or out of order —
and runs behind dedupe keys and idempotency checks by default.

## What actually mattered

1. **Process is the reviewer.** When the owner cannot audit every line, the
   gates — packet, anchor, ratchets, approved-SHA deploys — carry the safety
   a senior engineer's read-through would provide on a larger team.
2. **Chat is not state.** Sessions die; quotas run out. A written plan file
   plus a structured handoff makes six separate chats behave like one
   continuous, auditable unit of work.
3. **Deterministic beats instructive.** A hook that denies a credential read
   works on a tired agent on a bad day. A paragraph in a rules file might
   not. Every important rule deserved the question: *can a gate enforce this
   instead?*
4. **A floor the agent cannot raise is a feature, not a bug.** The coverage
   freeze looks inconvenient until you ask who benefits from loosening it.
   The honest ratchet — owner-applied, measured by CI — adds latency, not
   risk.
5. **Commit early inside scope.** Mid-phase session death is a known failure
   mode; finished units get committed rather than held for one final tip.
6. **Identity stays out of the code.** Test fixtures may carry scenario names
   for readability; the application never branches on a real user or shop.

## If you run agents on code you cannot fully review

- Write the operating contract down — which environments exist, what an agent
  may do in each.
- Require a filled change packet before implementation.
- Keep a plan file for anything longer than one phase; treat chat as scratch.
- Put deny-gates in hooks, not prose, wherever the runtime allows.
- Ratchet your quality baselines so an agent cannot quietly lower the bar.
- Deploy by approved commit SHA only, with a real rollback path.
- Keep a risk register for the *agent process itself* — and update it when a
  new failure mode shows up.

## The real headline

The interesting part is not that a non-coder shipped enterprise software. It
is that the control layer was designed first-class — then audited, found
wanting in five places, and hardened like any other part of the system. AI
wrote the code. Governance made it production-grade.

---

*Written by a non-coder merchant running a production SaaS through governed
AI agents — [mirone.online](https://mirone.online). The governance layer
described here ships as the open-source kit
[Aegis](https://github.com/raihan1625/aegis). The automated decision
matrix and the agent-ops risk register behind this story are available to
serious readers on request.*
