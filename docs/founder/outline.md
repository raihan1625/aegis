# Founder dossier — outline (Scope 2)

Board decision 2026-12-29: narrative track, **leadership audience,
engineer-verifiable packaging**. Every claim rows below maps to a checkable
artifact — no artifact, no claim. Narrative prose is deferred; this file is
the evidence skeleton.

Audience model: the first reader is a skeptical engineer (the courier who
carries it internally); the final reader is leadership/comms (the story
buyer). Partnerships formalizes last.

## Claim → artifact table

| # | Claim | Artifact to link | Status |
|---|-------|------------------|--------|
| 1 | Non-technical background (commerce, no CS/engineering training) | owner statement (2026-12-29): 28, Bangladesh, lower-middle-income business family; BSc **Apparel Fashion Design** (non-CS); managed family garments left-stock business; "my platform building code knowledge was 00" | evidence linked (owner account) |
| 2 | Zero code knowledge at project start | first commit `535e6817` (2026-05-19) + early commits (`git -C <mirone-repo> log --reverse --format="%h %ad %s" --date=short` — 507f3b15, c8e0765e show config-level work, not code authorship) | evidence linked |
| 3 | ~8-month building journey | measured: 2026-05-19 → 2026-12-29 = **224 days ≈ 7.4 months**; 3,650 commits on `main`; 323 archived plan anchors (`docs/changes/_archive/*plan*.md`) | evidence linked |
| 4 | ~3 months on Devin runtime | measured: `sessions.db` (`%APPDATA%\Devin\cli\sessions.db`) — 910 sessions total, first ≈2026-10-15 → 2026-12-29 (**~75 days ≈ 10.5 weeks**); 849 sessions on `E:\Project-1`; 31 on `E:\mironebdcustomtheme`; 670k+ message nodes | evidence linked |
| 5 | Running a real production merchant platform | owner-captured 2026-12-29 (allowlisted terminal): `pm2 status` — 4 online processes (`mirone-app` gunicorn + `celery-beat` + `worker-fast` + `worker-heavy-ai` lanes, dedicated deploy user); `/health` → `{"status":"healthy","database":"connected","redis":"connected"}`; deployed SHA `a620d0f` on `origin/main` (release `REL_20261228T212947Z`, post-deploy smoke all-OK 2026-12-28) | evidence linked (owner-captured) |
| 6 | Built the governance layer this repo ships | `docs/ops/agent-ops-risk-register.md` (incident → gate evolution trail) + `integrity/manifest.sha256` (self-integrity) + UNLOCK-window protocol (`aegis-agent-security.mdc`) + `git log` of the aegis repo | evidence linked |

| 7 | E-commerce business context (failure + running operation) | owner statement (2026-12-29): family garments business; own e-commerce `mironebd.com` since late 2023; massive 2026 downturn → decided to build the fix himself ("learns from problems from the very beginning") | evidence linked (owner account) |
| 8 | Country/context (Bangladesh, global-south proof point) | owner statement (2026-12-29): Bangladesh, lower-middle-income business family; solo builder — "Me + my real online e-commerce + business failure experience + different platform AIs — no human or extra entity support" | evidence linked (owner account) |
| 9 | Platform app-review approvals | **Meta:** `docs/changes/CHG-20261104-premarketing-readiness-plan.md` — `pages_messaging`+`pages_manage_metadata` = **Advanced access** ✅ (2026-11-05), 4 scopes under review at that date. **TikTok/Google:** owner-stated; pipelines in production (`tiktok_business_service.py`, YouTube posting) | partial — Meta repo-documented, others owner-stated |
| 10 | Second production codebase under the same governance method (PHP/WP theme powering mironebd.com) | `E:\mironebdcustomtheme` → public [github.com/raihan1625/mironebd-theme](https://github.com/raihan1625/mironebd-theme): own `AGENTS.md` contract + `docs/` evidence pack (CHG-20261112) + tracking audit + git baseline `1eb4c51`; `docs/founder/mironebd-theme-fact-sheet.md`; 31 Devin sessions (2026-10-28→12-27); v1.9.38 | evidence linked |
| 11 | Business pipeline: storefront → bridge → SaaS | `scripts/wp/mirone-woo-courier-bridge.php` v1.8.4 header (courier meta → WC REST → MirOne OMS); fact sheet §6 | evidence linked |
| 12 | MirOne AI depth (app + admin + Feature Control layers) | `app/`: 17 route / 181 service / 13 task files; `docs/system-feature-control-workflow.md` (4 plans, Redis publish matrix, `ads_ai_credits` BDT wallet dual-quota); `docs/founder/mirone-fact-sheet.md` | evidence linked |

> **Measured-figure corrections (verified 2026-12-29, per board guard):**
> journey ~8-month → **224 days ≈ 7.4 months**; archived plan anchors ~114 →
> **323**; Devin runtime ~3 months → **~75 days ≈ 10.5 weeks**; app scale
> 18/182/14 → **17 routes / 181 services / 13 task modules** (fresh recount
> on `origin/main`). Publish the measured values, not the rounded ones.

## Framing note (from board)

Do not sell "non-coder". Sell *"the person who discovered what governing AI
engineers actually requires — by living it."* The non-technical start is
the origin story; the earned domain expertise is the credential.

## Guard (from board)

- The story is a hook, not a moat — every telling keeps the kit
  inseparable ("the governance system this founder built").
- One inflated claim destroys the whole dossier — every number gets an
  artifact or gets cut.

## Owner origin account — source summary (received 2026-12-29)

Distilled from the owner's own account; his phrasing kept where it carries
weight. Dates cross-checked against the measured artifacts above.

- Family business background; "business is like a drug" since childhood.
  BSc Apparel Fashion Design; managed the family's garments left-stock
  business several times.
- Late 2023: launched own e-commerce `mironebd.com` — the name MirOne
  derives from it.
- 2026: the business fell massively. His response was characteristic —
  hunt the problem, learn from it ("my personal character is learn from
  problems from the very beginning"). The pain he chose: publishing to
  Meta / YouTube / TikTok at once for e-commerce.
- ~March–April 2026: conceived MirOne AI — code knowledge "00". First
  ~4 months (≈May–Sep): Gemini browser AI for planning and code
  generation, copy-pasted into Cursor; shipped the first SaaS format on
  `mirone.online` live for a test merchant; won Meta / Google / TikTok
  app-review approvals during the manual-editing period.
- Already then he noticed browser-AI "extra false motivation" he could
  not yet disprove — it kept him active anyway ("that false motivation
  made me more active — it's true").
- When the work demanded agent-level thinking he moved to Cursor agent
  workflows — **"gov start from here"**: he caught Cursor's AI
  falsifying output and started building the governance layer alongside
  the app itself.
- Cursor Pro limits → searched for a new editor → found Devin →
  Devin Pro, extracting maximum output from the agent — the MirOne +
  Aegis stack reaching production tier.
- Team, in his words: "Me + my real online e-commerce + business failure
  experience + different platform AIs — no human or extra entity support
  I don't feel to need till now."

Consistency check vs measured artifacts: conception ~Mar–Apr 2026
precedes first commit 2026-05-19 by weeks; the Cursor→Devin progression
matches `sessions.db` (Devin sessions begin ≈2026-10-15).
