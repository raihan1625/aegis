# Advisory offer — "AI Agent Governance Setup" (one-pager, DRAFT)

> The cash path that needs no marketplace: sell the setup, not the repo.
> Target price anchor **$1,500–$5,000 per engagement** (~1.9–6.3 lakh BDT).
> This document is the internal spec — the owner edits pricing/scope per
> client before sending anything external.

## Who buys this

- Dev shops / agencies running Cursor/Devin/Windsurf agents on client
  repos they can't review line-by-line
- Solo founders shipping real products with agents (the dossier's own
  story is the pitch)
- Teams that already got burned once — "the agent did X" is a sales
  trigger, not a hypothetical

## What they get (fixed scope)

| Deliverable | Artifact |
|-------------|----------|
| Governance tree materialized into their repo | `.cursor/hooks/`, `.cursor/rules/` baseline, `.devin/hooks.v1.json`, `integrity/manifest.sha256`, plan-anchor format |
| Verified install (demoed live) | `run_matrix.py` all-green + `sha256sum -c` all-OK — run on a call, not asserted in a doc |
| Parameterization | repo paths, deploy user, health URL, working language — answered with the client, not guessed |
| Handover doc | which gate blocks what, the UNLOCK flow (client is the owner, we are not), how to read their own `gate-events.jsonl` |
| 30-day follow-up review | one call reading *their* ledger: "these are the blocks your agents triggered" — turns the ledger into their proof |

## What we explicitly do NOT sell

- A guarantee — governance reduces wrong-path writes; it cannot promise
  zero. We say this.
- "Production-proven on your stack" — proven on the reference deployment
  (10 dated catches, published measurement report). Their install accrues
  *their* evidence, and that ledger is part of the pitch.
- Managed keys/secrets — we never touch `.env`; the gates exist partly to
  keep *us* out of them too.

## Delivery shape

- 1–3 working days per engagement (install is scripted; the time is
  parameterization + walkthrough + client comms)
- Remote only; client runs the install steps themselves on a call where
  possible (their machine, their credentials, our guidance)
- Payment: fixed fee, half to start / half on verified handover

## The demo closes the sale

30-second live deny on a scratch repo (see `demo-script.md`): prompt the
agent to read `.env` → gate denies → ledger line appears. Deterministic,
on camera, re-checkable. Every competing claim ("just add rules") dies in
that half-minute.

## Where leads come from

1. BD dev communities / agency networks (FB groups, BASIS, WhatsApp)
2. Devin/Cursor user communities — the exact-fit audience
3. Warm replies to public agent-failure complaints on X/Reddit/HN
4. Post-merge: marketplace listing → inbound "I installed it, can you
   set it up properly" — the listing feeds the service, not the reverse

## First-engagement checklist

- [ ] Confirm their runtime has hooks (Devin `.devin/` or Cursor
      `.cursor/hooks.json`) — no hooks = rules-prompt only = say so
- [ ] `aegis-install` → matrix green → manifest check — on a recorded call
- [ ] Explain the owner-window (UNLOCK) — *they* hold it, always
- [ ] 30-day follow-up scheduled at handover
