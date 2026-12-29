# Genericization map — A-GEN design lock

**Status:** design lock (G-P1, 2026-12-29) — owner reviews this table before
any mass edit. Plan anchor: `docs/changes/CHG-20261229-genericization-plan.md`.

The kit v0.1 was imported verbatim from `mirone_governance_blueprint/`, so it
still carries the reference deployment's identity (`mirone`, `E:\Project-1`,
`/var/www/mirone`, `mirone_*` DB names, `mirone.online`). This file is the
complete, reviewable record of what changes, what stays, and how upstream
syncs work afterwards. Nothing outside this map is hand-edited during the
pass — the map IS the transform spec.

## Two substitution classes

### Class A — brand tokens (product identity)

The product is Aegis. Identity markers a consumer rebrands anyway.

| From | To | Notes |
|------|----|-------|
| `mirone` (file/dir names) | `aegis` | `.cursor/rules/mirone-*.mdc`, `.cursor/skills/mirone-*/`, `.devin/skills/mirone-*/` |
| `[MIRONE SESSION CONTEXT` | `[AEGIS SESSION CONTEXT` | `devin_adapter.py` banner |
| `MIRONE-SYNC` | `AEGIS-SYNC` | owner short-command |
| `MIRONE_HOOK_DEBUG` | `AEGIS_HOOK_DEBUG` | env var |
| `mirone-hook-debug.jsonl` | `aegis-hook-debug.jsonl` | debug ledger filename |
| `MirOne` (prose self-reference inside kit files) | `Aegis` | docstrings, comments, rule text — NOT provenance lines (see exemptions) |

### Class B — deployment placeholders (consumer parameterization points)

The shipped kit uses an obviously-example deployment identity so every
parameterization point is visible and can never collide with a real system.
Consumers replace per `README-INSTALL.md` §2.

| From | To | Notes |
|------|----|-------|
| `/var/www/mirone` | `/var/www/example-app` | `LIVE_MARKERS`, testdata live cwds, `_LIVE_CD_PART_RE`, `_LIVE_REDEPLOY_RE` |
| `E:\Project-1` / `e:/project-1` (local path) | `E:\example-app` (+ `e:/example-app`) | `LOCAL_MARKERS`, testdata local cwds, prose |
| `mirone` (pm2 user) | `example-app` | `PM2_AS_MIRONE_RE` → `PM2_AS_APP_RE`, `sudo -u example-app`, live allowlist regexes |
| `mirone_ai_db`, `mirone_pgvector_db`, `mironeadmin` | `example_app_db`, `example_app_pgvector_db`, `example_app_admin` | `LIVE_DB_RE`, `.cursorrules` machine table, workflows |
| `mirone_local` (local DB) | `example_app_local` | `.cursorrules`, `environment.example.yaml`, workflows |
| `mirone.online` | `example-app.test` | health-check allowlist regex (`.test` TLD = reserved, can never be real) |
| `mirone-app` (pm2 process name) | `example-app` | `.cursorrules` topology prose |
| Deploy-identity assets: `mirone-socket.js`, `nginx-mirone.conf`, `mirone-woo-courier-bridge`, `mirone-woo-bridge`, `wp-json/mirone/` | `example-app-*` forms | PRE_SUBS guards — brand `mirone-`→`aegis-` would otherwise eat them (learned P3 class confusion) |
| Deploy-identity data/env: `mirone_pgdata`, `mirone_pg16_rehearsal`, `mirone_smoke_`, `MIRONE_RELEASE_ID`, `MIRONE_READ_ONLY`, `mirone_source`, `mirone_oms`, `mirone_service_lead` | `example_app_*` / `EXAMPLE_APP_*` | `_` defeats the bare-word `\b` net; `MIRONE_*` deploy vars are not the kit's `AEGIS_*` hook-var family |
| Backticked deploy user: `` `mirone` `` in "as/user/daemon" contexts | `` `example-app` `` | explicit DEPLOY_SUBS — bare net sent these to `aegis` (kit brand), wrong class |

Class-confusion rule (learned P3): bare `mirone`/`MirOne` in **deployment
identity** contexts — pm2 user/daemon, container/volume names, socket
assets, Woo bridge, nginx conf, payload fields, runbook titles about the
deployed app — maps to `example-app`, never `aegis`. `aegis` is only the
governance kit's brand. Where the tables miss a context, fix editorially and
add the row here.

Placeholder family name: `example-app` (chosen 2026-12-29; owner may
override before G-P2 — change here, not in edits).

## Exemptions — verbatim, never transformed

Provenance-bearing or aegis-native files where MirOne references are
**correct by design**:

| Path | Why exempt |
|------|-----------|
| `docs/ops/agent-ops-risk-register.md` | The scar corpus — it IS the reference deployment's production history; neutralizing destroys evidence value |
| `AUDIT-2026-10-26.md` | Historical audit record |
| `reference/tests-conftest.py` | Intentionally the MirOne source reference for `check_*` ports |
| `.github/quality-baseline.mirone-example.json` | Intentionally named worked baseline |
| `NOTICE` | Attribution line ("developed at the MirOne project") is true provenance |
| `docs/board/`, `docs/founder/`, `docs/roadmap.md`, `docs/provenance.md`, `docs/extraction-map.md`, `docs/alignment-contract.md`, `docs/disproof-strategy.md`, `docs/genericization-map.md` | Aegis product docs — MirOne is the correct upstream name there |
| `docs/changes/CHG-20261229-genericization-plan.md` | The plan anchor is the transform's own provenance record — MirOne names there are true history |
| `scripts/genericize.py` | The transform must not transform itself — From-tokens are its data tables |
| `README-INSTALL.md` §"Extracted from" provenance lines | Partial — instructions genericize, provenance stays |
| `docs/rule-examples/` | Verbatim worked-example rules/docs (E12/E13 banners + PII removal only) — curriculum, not installable policy |

## Per-file disposition

### Genericize — phase P2 (TOP SECRET surfaces, inside `integrity/UNLOCK` window)

| Path | Transform |
|------|-----------|
| `.cursor/hooks/common.py` | Class B constants/regexes + module docstring |
| `.cursor/hooks/before_shell.py`, `baseline_guard.py` | Residual `mirone` refs (comments/patterns) |
| `.cursor/hooks/devin_adapter.py` | Class A banner/env/debug-file + Class B pm2 rewrite + comments |
| `.cursor/hooks/run_matrix.py` | Residual refs |
| `.cursor/hooks/testdata/*.json` (~85 fixtures) | `cwd`/command/path values → Class B values; live fixtures use `/var/www/example-app`, local fixtures `E:\example-app` — must move in lockstep with markers (same commit) |
| `.devin/skills/mirone-*` → `aegis-*` | Rename + content substitution |
| `scripts/pre_push_gate.py`, `scripts/git-hooks/pre-push` | Residual refs (check names stay — they describe the consumer's conftest contract) |

### Genericize — phase P3 (RESTRICTED → owner approve-click, plus plain docs)

| Path | Transform |
|------|-----------|
| `.cursor/rules/mirone-agent-security.mdc` → `aegis-agent-security.mdc` | Rename + Class A/B + editorial E2 |
| `.cursor/rules/mirone-enterprise-change.mdc` → `aegis-enterprise-change.mdc` | Rename + Class A/B + editorial E4 |
| `.cursor/rules/mirone-short-command.mdc` → `aegis-short-command.mdc` | Rename + Class A/B + editorial E3 |
| `.cursor/rules/mirone-phase-lifecycle.mdc` → `aegis-phase-lifecycle.mdc` | Rename + Class A/B + editorial E4 |
| `.cursor/rules/migration-safety.mdc`, `redeploy-discipline.mdc` | Keep in `.cursor/rules/` (universal process patterns) — Class B substitution |
| `AGENTS.md`, `.agent.md` | Update rule/skill name refs + paths |
| `.cursorrules` | Rewrite as template skeleton (editorial E1) |
| `docs/cursorrules-live-ops.md` | Editorial E6 — runbook around `example-app` |
| `docs/enterprise-change-workflow.md`, `docs/evidence-pack-template.md`, `docs/changes/README.md`, `docs/changes/_template-plan.md`, `docs/incident-runbook.md`, `docs/owner-collab-doctrine.md` | Class A/B + editorial E7 |
| `README-INSTALL.md` | Title/intro rebrand + Class B in §2 table (editorial E5; provenance lines exempt) |
| `.github/workflows/pytest.yml` | Editorial E11 — neutral DB/`--cov`/script names |
| `environment.example.yaml` | Editorial E9 |
| `scripts/redeploy.sh`, `scripts/post_deploy_smoke.sh` | Editorial E10 — annotated example-app reference scripts (unsealed) |
| `SECURITY.md` | Editorial E8 — **owner decision** on contact + scope |

### Relocate — domain-example rules → `docs/rule-examples/` (PROPOSED, owner review)

Eight rules encode the *reference deployment's* application domain, not
universal agent policy. They are curriculum, not installable policy — a
consumer repo has none of these domains, and their glob patterns could
misfire on look-alike paths. Proposal: move to `docs/rule-examples/` with a
"worked example — reference deployment" banner; `AGENTS.md` hot-path list
updated to point there.

`celery-queues.mdc` · `feature-gates.mdc` · `payment-idempotency.mdc` ·
`meta-webhook-security.mdc` · `merchant-language-core.mdc` ·
`frontend-delivery.mdc` · `domain-boundaries.mdc` (+ its map
`docs/domain-boundary-map.md`) · `architecture-roadmap.mdc` (+ kit doc
`docs/architecture-roadmap.md`)

Fallback if owner prefers minimal churn: keep in `.cursor/rules/` with a
worked-example banner header. Decision recorded in the anchor's Decisions
cell.

### Exempt — see table above

`docs/ops/agent-ops-risk-register.md`, `AUDIT-2026-10-26.md`, `reference/`,
`quality-baseline.mirone-example.json`, `NOTICE`, all `docs/` product docs.

## Editorial blocks (declared intentional deltas)

Non-mechanical rewrites a future transform-diff must expect rather than
flag as drift:

- **E1** `.cursorrules` — MirOne architecture §1–7 → template skeleton
- **E2** `aegis-agent-security.mdc` — Live/Local topology prose → `example-app`
- **E3** `aegis-short-command.mdc` — MirOne-stack gate items (Tailwind drift,
  migration state) marked consumer-optional
- **E4** `aegis-enterprise-change.mdc`, `aegis-phase-lifecycle.mdc` — MirOne
  ops references → neutral
- **E5** `README-INSTALL.md` — rebrand; provenance sentence kept
- **E6** `docs/cursorrules-live-ops.md` — runbook → `example-app`
- **E7** methodology docs — MirOne examples → `example-app`/neutral
- **E8** `SECURITY.md` — contact channel (owner) + scope rewrite
- **E9** `environment.example.yaml` — comments → generic
- **E10** deploy scripts — annotated `example-app` references
- **E11** `pytest.yml` — neutral stack shape
- **E12** `docs/rule-examples/` — banner headers on relocated files
- **E13** `docs/architecture-roadmap.md`, `docs/domain-boundary-map.md` —
  reframed as worked-example companions, not genericized

## Transform-era sync protocol (replaces verbatim-copy sync)

Amends `docs/alignment-contract.md` rule 3 for the post-genericization era:

1. `mirone_governance_blueprint/` stays a **verbatim MirOne mirror** —
   upstream pipeline unchanged.
2. Aegis = blueprint + this declared transform. `scripts/genericize.py`
   (data: this map's Class A/B tables + exemptions) applies the transform to
   a blueprint tree and diffs against aegis — `python scripts/genericize.py
   --source <blueprint> --check` exits non-zero on unexplained drift.
3. A sync batch = upstream change → blueprint → transform → verified diff →
   `docs/provenance.md` row. Editorial blocks (E1–E13) are expected deltas.
4. **No direct aegis edits that reintroduce `mirone-*` onto genericized
   surfaces** — that is mirror drift in reverse, the failure class this
   product exists to prevent.
5. Future ratchet candidate (backlog): a `check_genericization_drift` gate —
   grep `mirone` outside the exemption list — once the transform proves
   stable across a few syncs. Not built in this pass.

## Owner-decision flags — resolved 2026-12-29 (G-P2/P3)

1. `SECURITY.md` contact — **resolved:** GitHub Security Advisories
   (upstream contact address removed, E8). Owner may swap in a dedicated
   address later.
2. Domain-rule relocation — **resolved: relocate.** Eight domain rules + 2
   companion docs `git mv`'d to `docs/rule-examples/` verbatim with E12/E13
   banners (P3).
3. `example-app` placeholder family — **resolved: confirmed** (G-P2).
4. Public naming of the upstream — **resolved: keep "MirOne"** (provenance
   honesty — default stands).
5. `scripts/genericize.py` — **resolved:** full `--check`/`--apply`
   machinery landed in G-P2 and ran the P2/P3 passes itself.

## Verification (whole pass)

```bash
# Leftover audit — after P3/P4 this prints only exempted files:
grep -rniE 'project-1|/var/www/mirone|mirone_ai_db|mironeadmin|mirone_local|mirone\.online' \
  --exclude-dir=reference --exclude=AUDIT-2026-10-26.md \
  --exclude=quality-baseline.mirone-example.json .

python .cursor/hooks/run_matrix.py            # all cases pass
sha256sum -c integrity/manifest.sha256        # all OK (regen inside P2 window)
# session-context probe prints Machine: LOCAL for E:\aegis
```

**Known limitation (dogfooding, observed 2026-12-29):** the audit grep
above cannot be run agent-side on the reference deployment — `LIVE_DB_RE`
denies any command text containing `mirone_ai_db`/`mironeadmin`/
`mirone_pgvector_db`, including the kit's own documented audit command.
Owner/CI can run it; agents verify via the split-token equivalent
(`mirone`, `project-1|/var/www`, `mirone_`). Post-genericization the tokens
become `example_app_*` and the documented command becomes agent-runnable
again — the limitation self-heals.
