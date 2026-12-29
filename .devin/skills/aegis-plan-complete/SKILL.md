---
name: aegis-plan-complete
description: >-
  Close a Aegis multi-phase plan: full verify, acceptance check, commit/push
  per anchor policy, SHIP SHA. Use when the owner says plan-complete, plan
  complete, final phase done, or asks to finish the change plan.
allowed-tools:
  - read
  - edit
  - grep
  - glob
  - exec
---

# Aegis plan complete

## Do

1. Read the plan anchor `docs/changes/<Change-ID>-plan.md` (required for M+ / L/XL / ≥2 phases).
2. Confirm **Acceptance** checklist for phases the owner ran; update **Plan progress** / **Not run yet**.
3. Run **full** verify once: packet/anchor **Verify**, or project `pytest` when that is the plan-complete gate. Include CI-parity Ruff ratchet before any `git push origin main`.
4. Apply pre-commit / pre-push gate from `.cursor/rules/aegis-short-command.mdc`. Never raise `.github/quality-baseline.json` or `coverage.floor_percent`.
5. Commit remaining in-scope work; push only per anchor **Push policy** (and owner).
6. End with deploy-ready SHA when app/docs ship to Live:

```text
SHIP — Live redeploy (owner, SSH as example-app):
cd /var/www/example-app
APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh
```

Matrix/limit changes still need Admin **Publish Live**.

## Do not

- Start the next optional product phase in the same pass unless the owner named it.
- Duplicate enterprise workflow prose — follow the rules below.

## Source of truth

- Handoff + gates: `.cursor/rules/aegis-short-command.mdc` (Plan complete / Pre-commit and pre-push)
- Workflow: `docs/enterprise-change-workflow.md`
- Anchors: `docs/changes/README.md`
