# Presentation audit — user-intent-first (2026-12-29)

Owner directive: docs were written from "what we built" POV; the missing
core is **user intent to use** — what pain it removes for the reader,
whether it's for them, what to do next. Audience weighting: **partners/
press first** (credibility track), solo-dev discovery second.

Method: cold-read simulation per surface (first screen only), scored
against 5 questions — **WHO** (is the reader named) · **PAIN** (opens
with their problem, not our architecture) · **PROOF** (evidence adjacent
to claims) · **PATH** (next action obvious) · **TRUTH** (claims match
fact sheets). Findings in register format below — severity: **blocker**
(kills credibility on first read) · **high** (loses the reader) ·
**medium** (degrades conversion) · **low** (polish).

## Gap register

| # | Surface | Intent | Evidence | Severity | Fix proposal |
|---|---------|--------|----------|----------|--------------|
| G-01 | `dossier.md` | TRUTH | Line claims "**MIT-clean** provenance" — repo ships **Apache-2.0** (`LICENSE`, `plugin.json`, `NOTICE` all say Apache-2.0) | **BLOCKER** — a skeptical reviewer's first kill-shot; wrong license = "claims unchecked" verdict | `Apache-2.0-clean provenance` — fixed this pass (fact-error class, same as measured-figure corrections) |
| G-02 | `README.md` | WHO | Zero audience line — never says who installs this | high | One line: "for anyone running coding agents on a repo they can't fully review" |
| G-03 | `README.md` | PAIN | Opens with 4-layer architecture; the lying-agent pain exists nowhere on landing | high | 2-line problem para before architecture — the dossier's own hook: the agent reports done; did it ship? |
| G-04 | `README.md` | PROOF | No artifact on landing — no matrix count, no ledger excerpt, no scar-corpus numbers | high | 3–4 measured proof points (125-case decision matrix, 45 gate events/~48h, 25 dated failure modes, 8,835 tests) + link to measurement report |
| G-05 | `README.md` | PATH | Layout lists board/roadmap/provenance/install/reference — **dossier, case-study, fact sheets all unlinked**; no get-started pointer | high | Add "Read the story" links (dossier → fact sheets → measurement report) + install pointer |
| G-06 | `plugin.json` desc + PR #423 body | WHO/PAIN | Mechanism list only ("tool gates, secret scrub, …") — no outcome, no reader | medium | Prepend one outcome line ("for repos you let agents touch but can't fully review") — keep the honest fail-open disclosure, it's a trust asset |
| G-07 | PR #423 | TRUTH/PATH | Pin `7e92684` is **6 commits behind** — marketplace readers would see pre-enrichment README | medium | Owner decision: bump pin after dossier sign-off (already roadmap-deferred to v0.2.0) |
| G-08 | `docs/` | PATH | 16 top-level docs, **no index** — press wandering the repo hits a wall of filenames | medium | `docs/README.md` index grouped by reader: adopter / reviewer / operator |
| G-09 | `docs/system-feature-control-workflow.md` | WHO/TRUTH | MirOne-domain spec (`studio.html`, `PLAN_LINS`, `ads_ai_credits`, `/ai_ads_control`) sits in public kit docs; extraction-map declares FC matrix **MirOne-bound** — import drift or intentional reference? | medium | Owner decision: banner it "reference-deployment artifact" header, or move under `docs/rule-examples/` |
| G-10 | `README` "What it does" | PROOF | Missing truth-register + runtime-learning items (added to dossier this session — framing not propagated) | low–medium | 1–2 bullets mirroring dossier: truth registers, self-observing ledger/context injection |
| G-11 | `measurement-report` | TRUTH | Layer B counts age as ledger accrues (aegis 28 → 30 already) | low | Doc already prescribes "re-run at publish" — pin refresh to the publish action, not a doc edit now |
| G-12 | `case-study` | PATH | Ends "risk register on request" — no link back to the public repo | low | Optional: append public repo link at footer |

## Journey traces

**Press/partner (primary):** repo landing → README → `docs/board/` (linked)
→ measurement report — works. But `docs/founder/` is reachable only by
guessing the dir name: the dossier + fact sheets (the strongest
credibility artifacts) are **invisible from the landing page**. If the
owner shares a dossier link directly the story→artifact loop closes;
organic discovery loses it. → **G-05 is the highest-leverage fix.**

**Solo dev (secondary):** marketplace → mechanism-dense description →
README → architecture → install doc (strong, §0–§7) → gated session.
Drop-offs: no "is this for me" (G-02), no pain frame (G-03), no proof
before the ask to install (G-04). The conversion path exists end-to-end;
the motivation to walk it doesn't.

## What scored WELL (keep)

- Dossier: PROOF discipline — every claim resolves to artifact/fact-sheet
- Measurement report: methodology disclosure + "do not claim adoption"
  (zero external installs stated plainly) — best trust asset in the repo
- Case study: generalized method story, real CTA footer
- plugin.json: fail-open disclosure is honest-scoped marketing — rare + right
- README-INSTALL: full day-0→gated-session path exists (§0–§7 + verify)
- License hygiene: Apache-2.0 consistent everywhere except G-01

## Recommended fix order (owner picks; separate proceed)

1. **G-01** license fix — immediate, this pass (fact-error)
2. **G-05 + G-02/03/04** — README gets audience line, pain para, proof
   points, trust-content links (one coherent README pass)
3. **G-08** docs index
4. **G-06** plugin.json outcome line (pairs with the pin bump in G-07)
5. **G-09** FC-workflow doc disposition — owner call
6. G-10/11/12 polish batch

*Audit compiled 2026-12-29 from cold reads of all listed surfaces.
Numbers cross-checked against `docs/founder/*-fact-sheet.md` same day.*
