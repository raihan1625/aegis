#!/usr/bin/env python3
"""Deny quality-baseline / coverage.floor_percent raises.

- preToolUse (Write|StrReplace): hard deny before edit lands
- afterFileEdit: deny-by-revert if a raise somehow applied
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
if str(_HOOKS) not in sys.path:
    sys.path.insert(0, str(_HOOKS))

from common import (  # noqa: E402
    PATCH_DELETE_RE,
    allow,
    ask_strict,
    baseline_raise_reason,
    deny,
    emit,
    governance_path_blocked,
    is_governance_path,
    is_quality_baseline_path,
    is_ratchet_baseline_path,
    load_baseline_text,
    patch_targets,
    project_root_from_payload,
    ratchet_sites_growth_reason,
    read_stdin_json,
    restricted_path_blocked,
    sibling_busy_root,
    sibling_file_asked,
    sibling_roots,
)


def _write_path_and_new_text(payload: dict) -> tuple[str | None, str | None]:
    tool_input = payload.get("tool_input") or {}
    if isinstance(tool_input, str):
        try:
            tool_input = json.loads(tool_input)
        except json.JSONDecodeError:
            tool_input = {}
    if not isinstance(tool_input, dict):
        return None, None

    path = tool_input.get("path") or tool_input.get("file_path")
    if not path:
        return None, None

    if "contents" in tool_input:
        return str(path), str(tool_input.get("contents") or "")

    old_s = tool_input.get("old_string")
    new_s = tool_input.get("new_string")
    if old_s is None or new_s is None:
        return str(path), None

    root = project_root_from_payload(payload)
    current = ""
    try:
        p = Path(str(path))
        if not p.is_file() and root is not None:
            p = root / str(path)
        if p.is_file():
            current = p.read_text(encoding="utf-8")
    except OSError:
        current = load_baseline_text(root)

    if old_s not in current:
        return str(path), None
    return str(path), current.replace(old_s, new_s, 1)


def decide_pre_tool_use(payload: dict) -> dict:
    path, new_text = _write_path_and_new_text(payload)
    root = project_root_from_payload(payload)
    roots = payload.get("workspace_roots")

    # Governance self-protection floor (write/edit/notebook_edit/apply_patch):
    # no agent writes to .devin/, .cursor/hooks/, integrity/, or the baseline
    # unless the owner opened a maintenance window (integrity/UNLOCK).
    ti = payload.get("tool_input") or {}
    patch_text = (
        str(ti.get("patch") or ti.get("input") or "")
        if isinstance(ti, dict)
        else ""
    )
    targets = patch_targets(patch_text)
    if (
        governance_path_blocked(path, root, roots)
        or any(governance_path_blocked(t, root, roots) for t in targets)
        or any(
            is_quality_baseline_path(t) or is_governance_path(t, root)
            for t in PATCH_DELETE_RE.findall(patch_text)
        )
    ):
        return deny(
            "Denied: writes/deletes targeting the TOP SECRET governance "
            "surface (.devin/, .cursor/hooks/, integrity/, baseline delete, "
            "scripts/git-hooks/, pre_push_gate.py) are locked.",
            "Owner flow: create integrity/UNLOCK, apply the change, "
            "regenerate integrity/manifest.sha256, remove UNLOCK.",
        )
    if (
        restricted_path_blocked(path, root, roots)
        or any(restricted_path_blocked(t, root, roots) for t in targets)
    ):
        return ask_strict(
            "RESTRICTED governance surface (.cursor/rules/, AGENTS.md, "
            ".agent.md, .cursorrules) — owner approve-click required.",
            "Policy-layer edits ask the owner on screen per call; deep gates "
            "still need integrity/UNLOCK.",
        )

    # Sibling-session clearance: the write path or any patch target under
    # a declared sibling root with a fresh beacon -> ask tier. Deny tiers
    # already ran (TOP SECRET precedence preserved).
    busy = sibling_file_asked(path, root)
    if busy is None:
        siblings = sibling_roots(root)
        for t in targets:
            busy = sibling_busy_root(t, siblings)
            if busy is not None:
                break
    if busy is not None:
        return ask_strict(
            f"sibling session active at {busy} — approve = clearance",
            f"Beacon {busy}/.agent-session is fresh; the sibling repo "
            "has a live session. Approve-click grants clearance for this "
            "write.",
        )

    if any(is_ratchet_baseline_path(t) for t in targets):
        return deny(
            "Denied: apply_patch to tests/baseline-tenant-scope.json — "
            "direction cannot be verified from patch text; use write/edit "
            "for shrink-only updates.",
            "Shrink-only ratchet: remove resolved site keys via write/edit; "
            "growth needs owner review.",
        )
    if is_ratchet_baseline_path(path):
        if new_text is None:
            return allow()
        old_text = ""
        try:
            p = Path(str(path))
            if not p.is_absolute() and root is not None:
                p = root / str(path)
            if p.is_file():
                old_text = p.read_text(encoding="utf-8")
        except OSError:
            pass
        reason = ratchet_sites_growth_reason(old_text, new_text)
        if reason:
            return deny(
                reason,
                "Shrink-only ratchet: fix the scope site, then remove its "
                "baseline key — growth whitelists real misses.",
            )
        return allow()

    if not is_quality_baseline_path(path):
        return allow()
    if new_text is None:
        return allow()

    old_text = load_baseline_text(root)
    try:
        p = Path(str(path))
        if p.is_file():
            old_text = p.read_text(encoding="utf-8")
    except OSError:
        pass

    reason = baseline_raise_reason(old_text, new_text)
    if reason:
        return deny(
            reason,
            "Never raise .github/quality-baseline.json keys or "
            "coverage.floor_percent. Shrink only after the matching gate is green.",
        )
    return allow()


def decide_after_file_edit(payload: dict) -> dict:
    file_path = payload.get("file_path") or ""
    is_base = is_quality_baseline_path(file_path)
    is_ratch = is_ratchet_baseline_path(file_path)
    if not (is_base or is_ratch):
        return {}

    edits = payload.get("edits") or []
    path = Path(file_path)
    if not path.is_file():
        return {}

    try:
        new_text = path.read_text(encoding="utf-8")
    except OSError:
        return {}

    old_text = new_text
    for edit in reversed(edits):
        if not isinstance(edit, dict):
            continue
        old_s = edit.get("old_string")
        new_s = edit.get("new_string")
        if old_s is None or new_s is None:
            continue
        if new_s in old_text:
            old_text = old_text.replace(new_s, old_s, 1)

    check = baseline_raise_reason if is_base else ratchet_sites_growth_reason
    reason = check(old_text, new_text)
    if not reason:
        return {}

    try:
        path.write_text(old_text, encoding="utf-8")
        sys.stderr.write(f"[aegis-hooks] reverted baseline raise: {reason}\n")
    except OSError as exc:
        sys.stderr.write(f"[aegis-hooks] failed to revert baseline: {exc}\n")
    return {}


def main() -> int:
    mode = (sys.argv[1] if len(sys.argv) > 1 else "pre").strip().lower()
    try:
        payload = read_stdin_json()
        if not payload:
            emit({} if mode.startswith("after") else allow())
            return 0
        if mode.startswith("after"):
            emit(decide_after_file_edit(payload))
        else:
            emit(decide_pre_tool_use(payload))
        return 0
    except Exception as exc:  # noqa: BLE001
        if mode.startswith("after"):
            emit({})
            sys.stderr.write(f"[aegis-hooks] baseline_guard after error: {exc}\n")
            return 0
        emit(
            deny(
                f"baseline_guard error; denying for safety: {exc}",
                "Baseline gate crashed; treat as deny (failClosed).",
            )
        )
        return 0


if __name__ == "__main__":
    sys.exit(main())
