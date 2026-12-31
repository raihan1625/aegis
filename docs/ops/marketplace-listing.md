# Marketplace listing runbook — `plugins/aegis` on CognitionAI/devin-marketplace

> **Why this doc exists:** the listing lives in someone else's repo. The
> state that matters (fork clone, branch, pin ordering, PR state) is not
> in this repo's git — without this file a fresh session re-discovers it
> from scratch. Convention: every multi-session **external workstream**
> gets one runbook like this plus one open pointer row in
> `docs/ops/agent-ops-risk-register.md` § Standing backlog (the
> session-injection scan finds the pointer on domain touch).

## Locations

| What | Where |
|------|-------|
| Upstream marketplace | `github.com/CognitionAI/devin-marketplace` |
| Our fork | `github.com/raihan1625/devin-marketplace` |
| Local clone of fork | `E:\scratch\devin-marketplace` (branch `add-aegis-plugin`) |
| Wrapper (the only listing files we own) | `plugins/aegis/.devin-plugin/plugin.json` + `./plugins/aegis` row in root `.devin-plugin/plugin.json` |
| Our PR | [#423](https://github.com/CognitionAI/devin-marketplace/pull/423) — OPEN, mergeable, BLOCKED (first-time-contributor; CI runs after maintainer approval) |
| Vendor manifest we pin | `.devin-plugin/plugin.json` in **this** repo (`raihan1625/aegis`) |
| Listing conventions | `.agents/skills/adding-a-plugin/SKILL.md` in the marketplace repo |

## Pin-bump procedure (ordering matters)

The wrapper's `requiredPlugins[].sha` must name a commit that **already
exists on `github.com/raihan1625/aegis`** — pinning a local-only SHA
fails `validate.py --fetch` and review.

1. Land the vendor change here → `git push origin master` (optional:
   `git tag vX.Y.Z` for a readable pin).
   - **Sanity before pinning:** `git rev-parse <tag>^{commit}` — the
     `^{commit}` suffix matters: annotated tags (`v0.2.0`) resolve to a
     tag *object* SHA without it (`c029cd01`), not the commit; pinning
     that fails `--fetch`. Then confirm the SHA exists on origin:
     `gh api repos/raihan1625/aegis/commits/<sha>` → 200.
   - Pin only at meaningful points (feature/fix worth a reviewer
     re-read, maintainer request, or pre-merge sync) — not every
     commit; each bump is a new PR commit reviewers must re-read.
2. In the fork clone: update `plugins/aegis/.devin-plugin/plugin.json` —
   `sha` → the pushed 40-hex SHA, and `description`/`shortDescription`/
   `setup` to mirror the vendor manifest **at that commit** (the
   third-party rule: wrapper fields follow the vendor plugin's own
   manifest; description = one sentence, ~200 chars max, no trailing
   period, expands `shortDescription`).
3. `python scripts/validate.py --fix` then `python scripts/validate.py
   --fetch` — both must print `ok`.
4. Commit + `git push origin add-aegis-plugin` → PR #423 updates itself.
5. Comment on the PR noting the pin bump + why (reviewer audit trail).

## Current state (update on every touch)

- Pin: `c079a0c` (`v0.2.5`) — wrapper tip `289e61e` on
  `raihan1625/devin-marketplace` `add-aegis-plugin` (2026-12-31)
- Listing description: compliant one-liner, mirrors vendor manifest
- `statusCheckRollup`: empty — first-time-contributor approval pending
- PR #423 comments (latest, 2026-12-31): v0.2.5 pin bump — kit-mode
  pre-push ladder + install doc coverage (F-1/F-2/F-3 from the demo
  install evidence); earlier: v0.2.4 bump + evidence trail, demo video,
  dev.to post + YouTube, hook-surface-map pointer
- Release: `v0.2.3` tag → `4899a65685c096546e1db5bf99c59084f42617dc`,
  release notes carry inline demo + YouTube
  (`https://youtu.be/kn3FnLaCoDo`)
- dev.to post published:
  `dev.to/raihan_ahammed/i-gave-my-ai-agent-a-security-floor-it-cant-bypass-153-tests-prove-it-2daa`
- `plugins info aegis` (local install from `E:\aegis`) shows the
  compliant card text

## Merge-day checklist

1. Verify listing live (`plugins info aegis` against the marketplace, or
   the merged `plugins/aegis` tree on upstream `main`).
2. Roadmap row → done; close the standing-backlog pointer row.
3. Announcement bump: update posts/README if the listing line changes
   ("now listed on the Devin marketplace").
4. Start external-install counting (GitHub traffic/issues) — the Step-2
   proof metric.

## Caveats

- `devin plugins install --local ./plugins/aegis` on Windows fails with
  `os error 1314` (symlink privilege) unless run elevated — the installer
  calls `symlink()` unconditionally; junction fallback fails. Preview +
  `plugins info` still verify the manifest fine.
- Install does **not** need the merge: `devin plugins install
  raihan1625/aegis` works from the source URL today. Merge = discovery.
- Marketplace repo's default branch is `main` (not `master`) — compare
  API calls need the right base.
