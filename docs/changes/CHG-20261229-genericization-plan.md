# Plan: CHG-20261229-genericization

**Change ID:** CHG-20261229-genericization  
**Class:** L  
**Elevated:** security (governance-surface edits — sealed + restricted paths)  
**Owner:** owner  
**Approver:** owner (board-delegated; non-MirOne elevated domains, single-owner repo)

Link to Evidence Pack: short block — roadmap deferred item "Genericization
pass" trigger fired (v0.1 import verified 2026-12-29: 125/125 matrix,
12/12 manifest seals). Transform spec: `docs/genericization-map.md`.

## Goal

Ship the kit free of the reference deployment's identity: every `mirone`/
`Project-1`/`/var/www` residue either transformed per
`docs/genericization-map.md` or declared exempt there — so a consumer
installs governance, not someone else's topology.

## Invariants

- Transform spec is `docs/genericization-map.md` — no substitution outside it.
- `mirone_governance_blueprint/` stays a verbatim MirOne mirror; aegis =
  blueprint + declared transform (one-way pipeline preserved).
- Exempt surfaces keep every `mirone` byte (corpus, product docs, provenance).
- Matrix stays green after each phase; manifest regenerated inside the same
  UNLOCK window that touches sealed files; `integrity/UNLOCK` removed before
  commit.
- testdata fixtures and hook markers change in lockstep (same commit) —
  live-detection cases must never disagree with `LIVE_MARKERS`.

## Blast radius

`.cursor/hooks/` (5 scripts + ~85 testdata fixtures), `.cursor/rules/` (14
mdc: 4 renamed, 2 genericized in place, 8 proposed relocate),
`.cursor/skills/` + `.devin/skills/` (8 dirs renamed), `.devin/` config +
wiring residue, `AGENTS.md`, `.agent.md`, `.cursorrules`, 11 kit `docs/`
files, `scripts/` (4 files), `.github/workflows/pytest.yml`,
`environment.example.yaml`, `SECURITY.md`, `README-INSTALL.md`. `AGENTS.md`
rule references and skill-directory renames change what future sessions
inject — note in every handoff.

## Push policy

- **No remote configured** — commit each phase locally; the owner decides
  when aegis goes public (artifact-first launch is itself the event).

## Phases

| Phase | Scope (paths) | Verify (one command) | Status |
|-------|---------------|----------------------|--------|
| P1 | `docs/genericization-map.md`, this anchor, `docs/alignment-contract.md`, `docs/board/2026-12-29-founding-board.md`, `scripts/genericize.py` | audit-grep output reviewed against map disposition table | done |
| P2 | `.cursor/hooks/`, `.devin/`, `scripts/pre_push_gate.py`, `scripts/git-hooks/` — inside one `integrity/UNLOCK` window + manifest regen | `python .cursor/hooks/run_matrix.py` | done |
| P3 | `.cursor/rules/`, `.cursor/skills/`, `AGENTS.md`, `.agent.md`, `.cursorrules`, kit `docs/`, `README-INSTALL.md`, `.github/workflows/`, `environment.example.yaml`, `SECURITY.md`, `scripts/redeploy.sh`, `scripts/post_deploy_smoke.sh` | `grep -rn "mirone" .cursor AGENTS.md .agent.md .cursorrules docs` prints only exempted paths | done |
| P4 | Leftover audit, full verify, `docs/provenance.md` batch row, `docs/roadmap.md` status flip | `sha256sum -c integrity/manifest.sha256` + §2 audit grep clean | done |
| P5 | Plugin-packaging surface: `.devin-plugin/plugin.json` + `skills/` + `aegis-install` skill (materializes `.devin/hooks.v1.json` + `.cursor/hooks/` into consumer repo); thin surface over the same `.cursor/`-first source — no deny-gate hooks inside the plugin | `devin plugins install <owner>/aegis` on a scratch clone → `aegis-install` materializes gates; `run_matrix` green in consumer | done (added 2026-12-29, board-approved hybrid — `docs/board/2026-12-29-plugin-distribution-analysis.md`) |
| P6 | `scripts/genericize.py` — rename/move/delete-aware `--check` + full `EDITORIAL_FILES`; register backlog row + this anchor | `python scripts/genericize.py --source E:\Project-1\mirone_governance_blueprint --target . --check` → exit 0 | done |
| P7 | Public-readiness (D-audit): P7a privileged-flag/contact placeholders in working tree; P7b history squash to single `v0.1` commit (`archive/pre-public-history` keeps the dev trail locally) | `git grep` residue 0 + `--check` exit 0 + `git diff archive/pre-public-history HEAD` empty | done |

> P2 needs the owner to create `E:\aegis\integrity\UNLOCK` first —
> TOP SECRET surfaces. P3 rules writes fire RESTRICTED approve-clicks.

## Plan progress (update every phase end)

| Phase | Commit SHA | Pushed to origin/main? | Verify run | Decisions (why) | Open risks |
|-------|------------|------------------------|------------|-----------------|------------|
| P1 | 44a64dc469e3d2755fb83ad4df68e805493e5a85 | no remote | `python scripts/genericize.py --help` + audit-grep vs map: 139 files inventoried, all dispositioned | `example-app` placeholder family; two substitution classes; domain rules → `docs/rule-examples/` proposed | upstream sync landing mid-pass — map is the reference, queue to next provenance batch |
| P2 | abeb159ca0ac5d8543545ee29765e6fad223fe7f | no remote | `python .cursor/hooks/run_matrix.py` — 125/125; `sha256sum -c integrity/manifest.sha256` — 12/12; session-context probe: `Machine: LOCAL (E:/aegis)` | script-driven apply (`genericize.py --apply --scope p2`: 96 files + 6 renames); `MIRONE_*` env vars → `AEGIS_*` (same class as declared `MIRONE_HOOK_DEBUG`); `PM2_AS_MIRONE_RE`→`PM2_AS_APP_RE`; owner flags: `example-app` confirmed, domain rules relocate, "MirOne" upstream name kept | blueprint absent → `--check` end-to-end deferred; C6 fixture pointed at real `E:\Project-1` checkout — replaced by runtime-constructed cwd (suite idiom) |
| P3 | e0fe97c36ae3cc776a161a75809db43eb9166c38 | no remote | `python .cursor/hooks/run_matrix.py` — 125/125; `sha256sum -c integrity/manifest.sha256` — 12/12; audit grep on P3 surfaces prints only exempted paths | `git mv` 8 domain rules + 2 companion docs → `docs/rule-examples/` verbatim + E12/E13 banners (curriculum, not policy — PII removed); `--apply --scope p3`: 29 writes + 8 renames; class-confusion fixed editorially: bare `mirone` in deploy-identity contexts (pm2 user/daemon, socket asset, Woo bridge, nginx conf, `mirone_*` data/env tokens, runbook titles) → `example-app`, not `aegis` — new PRE_SUBS/DEPLOY_SUBS rows + map note; `.cursorrules` → template skeleton (E1); SECURITY.md → GitHub Security Advisories (E8); P5 plugin-packaging phase added (hybrid: `.cursor/`-first source + thin plugin surface, no deny-gates inside plugin — hooks fail open + installs are user-global); `C:\Users\ABC` machine paths → `C:\Users\<you>`; board doc `docs/board/2026-12-29-plugin-distribution-analysis.md` rode inside the P3 commit (reset blocked — kept, no history rewrite) | `.devin/skills/` `user `aegis`` residue sealed → UNLOCK-triggered backlog row in risk register; `--check` end-to-end still deferred (blueprint absent); moved rules' `app/…` globs inert by design (worked examples) |
| P4 | retro-stamp on next anchor edit | no remote | `python .cursor/hooks/run_matrix.py` — 125/125; `sha256sum -c integrity/manifest.sha256` — 12/12; §Verification audit grep + broad `mirone|Project-1|/var/www` sweep — only exempted paths | map exemption table synced to `genericize.py` `EXEMPT_PATHS` (added `docs/changes/…-plan.md` + `scripts/genericize.py` rows — audit-grep hits were code-exempt but spec-undocumented); owner-decision flags 1–5 marked resolved in the map; provenance `genericization` batch row; roadmap deferred item flipped done (P5 open); P5 row annotated owner-side | `.devin/skills/` `user `aegis`` residue still sealed — backlog row armed for next UNLOCK window; `--check` end-to-end still deferred (blueprint absent) |
| P5 | d446aaad16c98e2544226f80b5b8c9c6ab15d8c4 (authoring) | no remote | `python .cursor/hooks/run_matrix.py` — 125/125; manifest 12/12 (regen identical); `.devin/skills` residue backlog item landed in same session's UNLOCK window; **owner-side verify green 2026-12-29:** `plugins install --local` + `info` correct; `E:\scratch\consumer-sim` materialization → matrix 125/125, manifest 12/12, `example-app` leftover 0 (README-INSTALL only), `session_context` probe `Machine: LOCAL` | `"skills": ["skills", ".devin/skills"]` — no skill copies; no `hooks` field (board rule); `aegis-install` locates source via `../../` plugin root | none — plan complete |
| P6 | ae1aba4f2dd4819e2024d005b524dd21fa01ba4c | no remote | `--check` end-to-end vs `E:\Project-1\mirone_governance_blueprint` (154 files): 149 checked — **0 unexplained drift**, 20 declared-editorial, 10 renamed-verified, 10 moved-verbatim, 1 declared-deleted | first raw run showed 33 "drift" — all were rename-blind false positives or undocumented editorial; `check()` now resolves RENAMES + `MOVED_VERBATIM` + `DELETED_PATHS` and the expanded `EDITORIAL_FILES` declares the P2/P3 editorial overrides | `.devin/skills` title residue surfaced → UNLOCK-triggered backlog row in risk register |
| P7a | 9f74bf97f37071f4549619b0680bc6c587ea240e | no remote | `git grep black_shadow\|mironeai01` → 0; `--check` exit 0 (21 editorial); matrix 125/125 | public-readiness audit (D) — upstream privileged flag + contact address replaced by generic placeholders in working tree incl. exempt surfaces (banner precedent: personal details removed) | none — history still carries pre-transform content until P7b |
| P7b | (history squash — see note) | no remote | `git diff archive/pre-public-history HEAD` empty; manifest 12/12 | owner call: single `v0.1` root commit replaces 12-commit trail; local trail preserved on `archive/pre-public-history` branch; SHA references in this anchor point at the archived line | none |

## P5 authoring notes (2026-12-29)

- `plugin.json` `"skills": ["skills", ".devin/skills"]` — the four workflow
  skills ride the plugin namespace via the existing `.devin/skills/` source;
  no second copy (single-source rule). Plugin ships **no** `hooks` field and
  no root `hooks.json` — board rule: plugin hooks fail open + installs are
  user-global.
- `skills/aegis-install/SKILL.md` locates the kit source as `../../` (plugin
  root), copies the portable surface per `docs/extraction-map.md`, defers
  parameterization/manifest/verify to `README-INSTALL.md` §§2–6.
- Owner-side steps remaining: `devin plugins install --local .` smoke +
  scratch-clone materialization verify; repo-public + marketplace PR are
  roadmap-gated (measurement report first).
- Install smoke **done 2026-12-29**: `devin plugins install --local -y .`
  (elevated once — Windows symlink privilege; junction fallback fails,
  installer calls symlink() unconditionally). `plugins info aegis` shows
  5 skills + AGENTS.md rule, no hooks (board design). Scratch consumer
  repo prepared at `E:\scratch\consumer-sim` — materialization test next.

## Not run yet (cumulative)

- Resolved P6 (2026-12-29): `python scripts/genericize.py --source
  E:\Project-1\mirone_governance_blueprint --target . --check` ran
  end-to-end — 149 files checked, 0 unexplained drift. The exercise caught
  `check()` being rename-blind (33 false drifts); the script now models
  renames, verbatim moves, declared deletions, and the full editorial set,
  so `--check` is a real green gate for future blueprint syncs.
- Owner-decision flags, resolved P2 (2026-12-29): `example-app` family
  confirmed; domain rules → `docs/rule-examples/` (P3); upstream keeps the
  "MirOne" name; `--apply` landed and ran the P2 pass itself.
- Resolved P3 (2026-12-29): `SECURITY.md` contact channel → GitHub Security
  Advisories (owner may override); plugin hooks documented **fail open** +
  installs are user-global → enforcement materializes into the consumer repo
  via `aegis-install` skill (P5), never inside the plugin; `plugin.json
  setup{}` is descriptive only.
- Resolved P4 (2026-12-29): leftover audit clean — every `mirone`/`Project-1`/
  `/var/www/mirone` hit sits on an exempted surface; map exemption table now
  carries the two rows `genericize.py` already knew (`docs/changes/…-plan.md`,
  `scripts/genericize.py`); owner-decision flags 1–5 recorded resolved in the
  map; P5 reclassified owner-side steps.

## Acceptance (plan complete 2026-12-29 — P1–P7 all landed, P5 owner-side verify green)

- [x] Audit grep (map §Verification) prints only exempted files
- [x] `python .cursor/hooks/run_matrix.py` all cases pass
- [x] `sha256sum -c integrity/manifest.sha256` all OK
- [x] `docs/provenance.md` genericization batch row + `docs/roadmap.md` status flip
- [x] `git status` clean; every phase committed with explicit paths
- [x] Owner-decision flags in `docs/genericization-map.md` resolved
