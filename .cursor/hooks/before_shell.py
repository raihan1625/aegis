#!/usr/bin/env python3
"""beforeShellExecution — Live default-deny allowlist + Local gates."""

from __future__ import annotations

import sys
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
if str(_HOOKS) not in sys.path:
    sys.path.insert(0, str(_HOOKS))

from common import (  # noqa: E402
    allow,
    ask,
    command_targets_live,
    deny,
    devin_chain_spawn_blocked,
    emit,
    governance_write_blocked,
    governance_write_restricted,
    ask_strict,
    is_bare_pm2,
    is_git_commit_or_push,
    is_live_redeploy_command,
    is_live_shell_allowed,
    is_live_write_command,
    mentions_live_db,
    project_root_from_payload,
    ratchet_write_blocked,
    read_stdin_json,
    references_secret_file,
    session_is_live,
    session_is_local,
    sibling_write_asked,
)


def decide(payload: dict) -> dict:
    command = payload.get("command") or ""
    cwd = payload.get("cwd") or ""
    live = session_is_live(payload)
    local = session_is_local(payload)

    if references_secret_file(command):
        return deny(
            "Denied: Agent shell must not read or write secret files "
            "(.env*, *credentials*.json). Ask the owner for needed values.",
            "Do not cat/type/Get-Content .env or credential JSONs — secrets "
            "never enter agent context (aegis-agent-security.mdc).",
        )

    root = project_root_from_payload(payload)
    roots = payload.get("workspace_roots")
    eff_cwd = Path(cwd) if cwd else root
    if governance_write_blocked(command, root, eff_cwd, roots):
        return deny(
            "Denied: shell write/delete/redirect targeting the TOP SECRET "
            "governance surface (.devin/, .cursor/hooks/, integrity/, "
            "quality-baseline.json, scripts/git-hooks/, "
            "scripts/pre_push_gate.py).",
            "Governance files are locked for agents. Owner flow: create "
            "integrity/UNLOCK, apply the change, regenerate "
            "integrity/manifest.sha256, remove UNLOCK.",
        )

    if ratchet_write_blocked(command, root, eff_cwd, roots):
        return deny(
            "Denied: shell writes to tests/baseline-tenant-scope.json — "
            "the tenant-scope ratchet is direction-gated (shrink only) "
            "via file tools; shell writes have no direction check.",
            "Shrink via write/edit (baseline_guard verifies the diff); "
            "growing the baseline whitelists real scope misses.",
        )

    if governance_write_restricted(command, root, eff_cwd, roots):
        return ask_strict(
            "RESTRICTED governance surface (.cursor/rules/, AGENTS.md, "
            ".agent.md, .cursorrules) — owner approve-click required.",
            "Policy-layer edits ask the owner on screen per call; deep gates "
            "still need integrity/UNLOCK.",
        )

    # Sibling-session clearance: a resolved write target under a declared
    # sibling root whose beacon is fresh drops to the ask tier — the owner
    # approve-click is the clearance. Deny tiers already ran.
    busy = sibling_write_asked(command, root, eff_cwd)
    if busy is not None:
        return ask_strict(
            f"sibling session active at {busy} — approve = clearance",
            f"Beacon {busy}/.agent-session is fresh; the sibling repo "
            "has a live session. Approve-click grants clearance for this "
            "write.",
        )

    if is_bare_pm2(command):
        return deny(
            "Denied: run pm2 as user example-app only "
            "(sudo -u example-app pm2 … or sudo -u example-app -i).",
            "Never run bare pm2 or root pm2 — that starts a second daemon copy. "
            "Use: sudo -u example-app pm2 status|logs|describe …",
        )

    if local and mentions_live_db(command):
        return deny(
            "Denied: Local Agent must not target example_app_db / live DB URLs "
            "(use example_app_local only).",
            "Remove example_app_db / example_app_admin / example_app_pgvector_db from this "
            "command. Local DB is example_app_local only.",
        )

    if live:
        if is_live_redeploy_command(command):
            return ask(
                "Confirm Live redeploy with owner-named APPROVED_SHA "
                "(full commit on origin/main).",
                "Redeploy only when the owner named that SHA. Backup override "
                "needs DEPLOY_EXCEPTION_REASON and a future DEPLOY_EXCEPTION_UNTIL.",
            )
        if is_live_shell_allowed(command):
            return allow()
        if is_git_commit_or_push(command):
            return deny(
                "Denied: git commit/push on Live. Ship from Local only.",
                "Live is pull-only. Commit and push from E:\\example-app, then "
                "APPROVED_SHA redeploy.",
            )
        if is_live_write_command(command):
            return deny(
                "Denied: Live tracked writes / migrate / Tailwind build from Agent. "
                "Fix on Local; redeploy with APPROVED_SHA only.",
                "Do not edit /var/www/example-app tracked files. Evidence Pack → Local "
                "implement → push → APPROVED_SHA redeploy as example-app.",
            )
        return deny(
            "Denied: Live shell is default-deny. Only allowlisted read-only / ops "
            "commands (docs/cursorrules-live-ops.md).",
            "Allowed examples: sudo -u example-app pm2 status|logs|describe, "
            "curl …/health, git status|log|rev-parse. No mutate/restart/write.",
        )

    chain_blocked = devin_chain_spawn_blocked(command, root)
    if chain_blocked:
        return deny(
            chain_blocked,
            "Auto-chain spawns are authorized only by "
            "docs/changes/<id>-chain.json (result null, launches_used < "
            "max_launches). The owner's kill switch is deleting/renaming "
            "that file — this hook enforces it before the process starts.",
        )

    if command_targets_live(command, cwd) and is_live_write_command(command):
        return deny(
            "Denied: Live tracked writes / migrate / Tailwind build from Agent. "
            "Fix on Local; redeploy with APPROVED_SHA only.",
            "Do not edit /var/www/example-app tracked files. Evidence Pack → Local "
            "implement → push → APPROVED_SHA redeploy as example-app.",
        )

    if is_git_commit_or_push(command):
        return ask(
            "Confirm git commit/push on Local. Pre-push: CI-parity Ruff ratchet "
            "must be green; never raise quality-baseline.",
            "Before push origin main, run the Ruff ratchet from "
            "aegis-short-command.mdc. Never raise .github/quality-baseline.json "
            "or coverage.floor_percent.",
        )

    return allow()


def main() -> int:
    try:
        payload = read_stdin_json()
        if not payload:
            emit(allow())
            return 0
        emit(decide(payload))
        return 0
    except Exception as exc:  # noqa: BLE001
        # Still emit valid JSON so failClosed does not brick on probe calls.
        emit(
            deny(
                f"before_shell hook error; denying for safety: {exc}",
                "Shell gate crashed; treat as deny (failClosed).",
            )
        )
        return 0


if __name__ == "__main__":
    sys.exit(main())
