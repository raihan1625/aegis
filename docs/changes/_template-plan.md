# Plan: CHG-YYYYMMDD-slug

**Change ID:** CHG-YYYYMMDD-slug  
**Class:** S | M | L | XL  
**Elevated:** no | payment | auth | migration | celery | feature-control | security | release  
**Owner:**  
**Approver:** (required if elevated or class L/XL)

Link to Evidence Pack: (paste short block or path to saved packet)

## Goal

(1–3 sentences — what “done” means for the whole change.)

## Invariants

Which stay unchanged: Feature Control publish path, Celery queues, Redis locks/dedupe, Socket.IO polling-only, DB session safety, payment idempotency — or list what **moves**.

## Blast radius

Routes, services, tasks, models, matrix keys — symbols the next phase must not ignore.

## Push policy

- **Final only** (default, all classes — Agent Working Model v2): commit each phase locally; **one** push after full pytest on the last phase.
- **Per phase / checkpoint** (when a trigger fires or owner asks): parallel pending anchor with overlapping blast radius · elevated domain · unpushed stack older than ~2 days. Record the choice below.

## Phases

| Phase | Scope (paths) | Verify (one command) | Status |
|-------|---------------|----------------------|--------|
| P1 | | | pending |
| P2 | | | pending |
| P3 | | | pending |

> Migration-bearing phases (any new `migrations/versions/` file): phase-end
> verify must include `flask db upgrade` green on local `example_app_local` —
> `check_local_migration_state` runs at the pre-push gate and fails closed
> when the local DB is behind or unreachable.

## Plan progress (update every phase end)

| Phase | Commit SHA | Pushed to origin/main? | Verify run | Decisions (why) | Open risks |
|-------|------------|------------------------|------------|-----------------|------------|
| | | | | | |

> Stamp **forward**, before the push — `Commit SHA` = `git rev-parse HEAD`
> of the phase commit (it becomes the origin SHA once the push lands);
> `Pushed?` = `yes (this push)` — self-fulfilling, since the claim only
> exists on origin if the push succeeded. A commit cannot embed its own
> SHA, so the push tip is recorded in the chat handoff
> (`git log -1 origin/main --format=%H`) and retro-stamped on the next
> anchor edit. **Stamp-closure (v2):** at plan complete the acceptance
> stamp commit flips every phase row `Pushed? → yes` and Phases-table
> `Status → done` in that same commit — never deferred to a later edit
> (at close there is none). Never give a stamp-only docs commit its own
> push — it rides the phase push or the next push (every push runs the
> full gate).

> **Resume contract (post-reset):** the last filled progress row is the
> last *proven* state — `Commit SHA` + `Verify run` are the reconcile
> targets. Anything claimed beyond them (by a summary or a handoff) is
> unproven until re-verified against `git log`/`git status` (register
> R25).

## Not run yet (cumulative)

List checks deferred to a later phase (e.g. full pytest, migration on live window).

## Acceptance (plan complete)

- [ ] Pre-commit/pre-push gate passed (`aegis-short-command.mdc`)  
- [ ] Full verify: `pytest` (or packet **Verify** command) green  
- [ ] All work on `origin/main` (per push policy)  
- [ ] `APPROVED_SHA` issued for Live redeploy  
- [ ] Matrix **Publish Live** if limits changed  
