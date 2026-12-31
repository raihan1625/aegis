---
name: aegis-install
description: >-
  Materialize the Aegis governance layer into the consumer repo — hooks,
  rules, skills, docs, integrity manifest, CI ratchet. Use when the owner
  says install aegis, set up governance, materialize gates, or adopt the
  blueprint in this repo.
allowed-tools:
  - read
  - grep
  - glob
  - exec
  - write
  - edit
triggers:
  - user
---

# Aegis install — materialize enforcement into the consumer repo

The plugin deliberately ships **no hooks** (platform plugin hooks fail open
and installs are user-global). This skill is the install path: it copies the
gate files into the **consumer repository**, where enforcement is
project-scoped and real. There is no bootstrap paradox — at install time the
consumer repo has no floor, so nothing is bypassed; you *create* the floor.

## 0. Locate the kit source

Plugin root = **two directories above this file** (`../../`). Confirm it by
checking `.cursor/hooks/common.py` exists there. If this skill was invoked
from a regular repo checkout instead of a plugin install, that checkout's
root is the source.

Throughout, `SRC` = plugin root, `DST` = consumer repo root (the workspace
you are running in — never install Aegis into its own repo).

## 1. Copy the governance tree

Copy these paths from `SRC` to `DST`, preserving relative layout:

| Path | Notes |
|------|-------|
| `.cursor/hooks/` | entire dir incl. `testdata/` |
| `.cursor/hooks.json` | Cursor hook wiring |
| `.cursor/rules/` | all `.mdc` policy files |
| `.cursor/skills/` | all skill dirs |
| `.devin/hooks.v1.json` | Devin hook wiring |
| `.devin/config.json` | permission belt |
| `.devin/skills/` | all skill dirs |
| `AGENTS.md`, `.agent.md`, `.cursorrules` | pointer files |
| `scripts/pre_push_gate.py`, `scripts/git-hooks/`, `scripts/redeploy.sh`, `scripts/post_deploy_smoke.sh` | gate + deploy reference |
| `.github/quality-baseline.json`, `.github/quality-baseline.starter.json`, `.github/quality-baseline.mirone-example.json`, `.github/workflows/` | starter ratchet + CI reference |
| `reference/` | `tests-conftest.py` CI-gate sources |
| `README-INSTALL.md`, `LICENSE`, `NOTICE`, `SECURITY.md` | install doc + attribution + security policy |

`docs/` — copy **only** the governance set, not product-internal docs:

- `docs/changes/README.md`, `docs/changes/_template-plan.md`
- `docs/cursorrules-live-ops.md`, `docs/domain-ownership.md`,
  `docs/enterprise-change-workflow.md`, `docs/evidence-pack-template.md`,
  `docs/incident-runbook.md`, `docs/owner-collab-doctrine.md`,
  `docs/ads-truth-doctrine.md`, `docs/advisor-truth-doctrine.md`,
  `docs/system-feature-control-workflow.md`
- `docs/hook-surface-map.md`, `docs/threat-model.md`,
  `docs/guarantee-tiers.md` (gate-facing docs the file map advertises —
  coverage map, claim boundary, per-runtime honesty matrix)
- `docs/ops/agent-ops-risk-register.md` (the scar corpus — the methodology
  is the product; ship it)
- `docs/rule-examples/` (entire dir — worked examples, inert globs)

**Do not copy:** `docs/board/`, `docs/founder/`, `docs/roadmap.md`,
`docs/extraction-map.md`, `docs/alignment-contract.md`,
`docs/disproof-strategy.md`, `docs/genericization-map.md`, `docs/provenance.md`,
`docs/changes/CHG-*`, `scripts/genericize.py`, `AUDIT-*.md`,
`environment.example.yaml`, `integrity/`, `.devin-plugin/`, `skills/` —
these are Aegis-internal or regenerated at install.

## 2. Parameterize (mandatory — do not skip)

Read **`DST/README-INSTALL.md` §2** and apply every row: `LIVE_MARKERS` /
`LOCAL_MARKERS`, live allowlist regexes, pm2 user, health URL, DB names,
`.cursorrules` machine table, rule/skill path substitutions, testdata `cwd`
values, workflow DB/app names, `redeploy.sh` rewrite-or-drop.

**Reply language (optional pin).** The kit's shipped default is
*mirror-owner* — agent prose follows the language the owner writes in;
no hardcoded language anywhere. **Ask the owner** whether they want a
fixed contract instead; if yes, apply it to every reply-language
surface — currently `aegis-short-command.mdc` §"Reply language",
`docs/owner-collab-doctrine.md` §3 (+ its normative line), and the
`AGENTS.md` summary line — then sweep `rg -ni "reply language|mirrors
the owner|বাংলা" .cursor/rules AGENTS.md docs/owner-collab-doctrine.md`
to catch any other spot.

Then run the leftover sweep from §2 — every `example-app` / `example_app`
hit outside `reference/`, `AUDIT-*`, `README-INSTALL.md`, and
`*example*` files is an unparameterized identity marker.

## 3. Baseline, gitignore, manifest

Per `README-INSTALL.md` §3–§5:

- Keep `.github/quality-baseline.json` as the empty starter.
- Add the full runtime/secret set to `.gitignore` (see README-INSTALL §3):
  `integrity/UNLOCK`, `integrity/gate-events.jsonl`,
  `integrity/restricted-ops.log`, `integrity/seen-tools.txt`,
  `.agent-session`, `.agent-siblings`, `.env`, `.env.*`, `__pycache__/`,
  `*.pyc`, `.coverage`, `quality-reports/`, `venv/`, `.venv/`;
  **never** gitignore the gate files.
- Create `integrity/` and generate `integrity/manifest.sha256` with the
  `sha256sum` line from §5 (LF-normalized hashes).

## 4. Verify

```bash
python .cursor/hooks/run_matrix.py          # "All N cases passed."
sha256sum -c integrity/manifest.sha256      # all OK
```

Plus the JSON-parse check and `session_context` probe from §6 — the probe
must print `additionalContext` naming the machine class.

## 5. Report

End with: files installed, parameterization rows applied, any leftover
`example-app` hits, and the owner-side checklist — port `check_*` gates
from `reference/tests-conftest.py` into the consumer `tests/conftest.py`,
install `scripts/git-hooks/pre-push` as the git hook, tailor the workflow.
An unported CI ratchet means Layer 4 does not exist yet — say so plainly.

## Do not

- Install into the Aegis repo itself (it already has the floor — use its
  UNLOCK-window maintenance flow instead).
- Ship or copy `integrity/UNLOCK` — it is owner-created, untracked, per-repo.
- Weaken any copied gate to make the matrix pass — fix parameterization
  instead; the matrix is the proof the floor works.
