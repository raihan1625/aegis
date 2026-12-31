---
name: Aegis AGENTS entry
summary: |
  Thin Cursor-native pointer. Same contract as `.agent.md`.
  If this file disagrees with `.cursor/rules/`, the rules win.
---

# Aegis agent entry

This file does not add a second policy. Execution source is `.cursor/rules/`.

Read and follow (same list as `.agent.md`):

- `.cursor/rules/aegis-agent-security.mdc` — Live versus Local
- `.cursor/rules/aegis-enterprise-change.mdc` — change packet, proceed, one phase per chat
- `.cursor/rules/aegis-short-command.mdc` — bootstrap, task routing, pre-commit/pre-push gate
- `.cursor/rules/aegis-phase-lifecycle.mdc` — multi-phase, merged sessions, handoff, plan complete, post-deploy regression
- Hot-path globs still active under `.cursor/rules/`:
  - `.cursor/rules/migration-safety.mdc`
  - `.cursor/rules/redeploy-discipline.mdc`
- Worked-example rules under `docs/rule-examples/` (reference deployment —
  curriculum to copy-adapt, not installed policy): `celery-queues`,
  `feature-gates`, `payment-idempotency`, `meta-webhook-security`,
  `merchant-language-core`, `domain-boundaries` (map:
  `docs/rule-examples/domain-boundary-map.md`), `architecture-roadmap`
- `docs/changes/README.md` — plan anchor when M+ or ≥2 phases
- `docs/enterprise-change-workflow.md` — packet fields, size class
- `docs/evidence-pack-template.md` — the only copy-paste packet
- `docs/domain-ownership.md` — domain seats and elevated review
- `docs/rule-examples/architecture-roadmap.md` — horizon/decision ledger (baseline floor, NOW/LATER+triggers, NEVER, candidates, egress)
- `docs/ads-truth-doctrine.md` — Meta ads/pixel reasoning baseline (required before ads/CAPI/OmniAds work)
- `docs/owner-collab-doctrine.md` — owner working style baseline (verify-first, mirrors the owner's language, senior-level framing)

## Before implementation

1. Detect workspace path. `E:\example-app` = Local. `/var/www/example-app` = Live (terminal/redeploy only).
2. Fill Evidence Pack. Elevated domains need a named Approver before code.
3. Wait for owner `proceed` / `kor` / `ha` scoped to **one** phase.
4. Never raise `.github/quality-baseline.json` or `coverage.floor_percent`.
5. Before `git commit` / `git push`: **Pre-commit and pre-push gate** in `aegis-short-command.mdc`.

Project skills: `.cursor/skills/aegis-evidence-pack/SKILL.md` (`check`/`pack`), `.cursor/skills/aegis-live-incident/SKILL.md` (Live terminal → pack), `.cursor/skills/aegis-plan-complete/SKILL.md`, `.cursor/skills/aegis-live-redeploy/SKILL.md` (`redeploy`).
