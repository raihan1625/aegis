#!/usr/bin/env python3
"""Dry-run allow/deny matrix for Aegis Cursor hooks (P2 verify).

Usage (from repo root):
  python .cursor/hooks/run_matrix.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from functools import partial
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
REPO = HOOKS_DIR.parents[1]
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

from baseline_guard import decide_pre_tool_use  # noqa: E402
from before_read_file import decide as decide_read  # noqa: E402
from before_shell import decide as decide_shell  # noqa: E402
from before_submit_prompt import decide as decide_prompt  # noqa: E402
from common import BEACON_TTL_SECONDS, baseline_raise_reason  # noqa: E402
from devin_adapter import decide as decide_devin  # noqa: E402

TESTDATA = HOOKS_DIR / "testdata"
BASELINE = REPO / ".github" / "quality-baseline.json"


def _perm(result: dict | None) -> str:
    if result is None:
        return "silent"
    if "permission" in result:
        return str(result["permission"])
    if "decision" in result:
        if result["decision"] == "block":
            return "deny"
        if result["decision"] == "ask":
            return "ask"
        if "OWNER CONFIRM REQUIRED" in str(result.get("reason") or ""):
            return "advisory"
        return "allow"
    if "continue" in result:
        return "allow" if result["continue"] else "deny"
    return "allow"


def _extra_failures(case_id: str, result: dict, extra: dict) -> list[str]:
    """Assert hookSpecificOutput fields: updatedInput / additionalContext /
    updatedToolOutput (P2 — session_context, pm2 rewrite, secret scrub)."""
    fails: list[str] = []
    if extra.get("silent") and result is not None:
        fails.append(f"expected silent (no stdout), got {result!r}")
    result = result or {}
    hso = result.get("hookSpecificOutput") or {}
    if "updated_input_command" in extra:
        got = (hso.get("updatedInput") or {}).get("command")
        if got != extra["updated_input_command"]:
            fails.append(f"updatedInput.command={got!r}")
    if extra.get("no_hook_specific") and "hookSpecificOutput" in result:
        fails.append("unexpected hookSpecificOutput")
    if "hook_event" in extra and hso.get("hookEventName") != extra["hook_event"]:
        fails.append(f"hookEventName={hso.get('hookEventName')!r}")
    ctx = str(hso.get("additionalContext") or "")
    for needle in extra.get("context_contains", []):
        if needle not in ctx:
            fails.append(f"additionalContext missing {needle!r}")
    for needle in extra.get("context_lacks", []):
        if needle in ctx:
            fails.append(f"additionalContext still contains {needle!r}")
    uto = hso.get("updatedToolOutput")
    blob = json.dumps(uto)
    if extra.get("output_scrubbed") and (uto is None or "[REDACTED]" not in blob):
        fails.append("updatedToolOutput missing redaction")
    for needle in extra.get("output_lacks", []):
        if needle in blob:
            fails.append(f"secret {needle!r} still present")
    if extra.get("no_updated_output") and "updatedToolOutput" in hso:
        fails.append("unexpected updatedToolOutput")
    return fails


def _load(name: str) -> dict:
    return json.loads((TESTDATA / name).read_text(encoding="utf-8"))


def _baseline_payloads() -> tuple[dict, dict]:
    old_text = BASELINE.read_text(encoding="utf-8")
    old = json.loads(old_text)
    raised = json.loads(old_text)
    raised.setdefault("coverage", {})["floor_percent"] = int(
        raised.get("coverage", {}).get("floor_percent") or 0
    ) + 1
    # Shrink: drop one ruff_format path if present, else leave identical (still allow).
    shrunk = json.loads(old_text)
    paths = (shrunk.get("ruff_format") or {}).get("paths")
    if isinstance(paths, list) and paths:
        shrunk["ruff_format"]["paths"] = paths[:-1]

    deny_payload = {
        "tool_name": "Write",
        "cwd": str(REPO),
        "workspace_roots": [str(REPO)],
        "tool_input": {
            "path": str(BASELINE),
            "contents": json.dumps(raised, indent=2) + "\n",
        },
    }
    allow_payload = {
        "tool_name": "Write",
        "cwd": str(REPO),
        "workspace_roots": [str(REPO)],
        "tool_input": {
            "path": str(BASELINE),
            "contents": json.dumps(shrunk, indent=2) + "\n",
        },
    }
    # Sanity: pure helper agrees.
    assert baseline_raise_reason(old_text, json.dumps(raised)) is not None
    assert baseline_raise_reason(old_text, json.dumps(shrunk)) is None
    return deny_payload, allow_payload


def _domain_freeze_payloads() -> dict[str, dict]:
    """P2 — coverage.domain_floors/markers frozen for agent writes.

    Built against the live baseline so raise/lower directions stay honest
    even when floors move; static snapshots live in testdata/ for review.
    """
    old_text = BASELINE.read_text(encoding="utf-8")
    old = json.loads(old_text)
    floors = (old.get("coverage") or {}).get("domain_floors") or {}
    name = sorted(floors)[0] if floors else "kernel"
    val = floors.get(name, 0)

    def _wrap(mutated: dict) -> dict:
        return {
            "tool_name": "Write",
            "cwd": str(REPO),
            "workspace_roots": [str(REPO)],
            "tool_input": {
                "path": str(BASELINE),
                "contents": json.dumps(mutated, indent=2) + "\n",
            },
        }

    raised = json.loads(old_text)
    raised.setdefault("coverage", {}).setdefault("domain_floors", {})[name] = val + 1
    lowered = json.loads(old_text)
    lowered.setdefault("coverage", {}).setdefault("domain_floors", {})[name] = val - 1
    deferred = json.loads(old_text)
    deferred["coverage"]["_defer"] = {name: "agent self-silence probe"}
    zeroed = json.loads(old_text)
    zeroed["coverage"]["zero_line_files"] = list(
        zeroed["coverage"].get("zero_line_files") or []
    ) + ["agent/probe.py"]

    payloads = {
        "raise": _wrap(raised),
        "lower": _wrap(lowered),
        "defer": _wrap(deferred),
        "zero": _wrap(zeroed),
    }
    # Sanity: pure helper agrees.
    for key, mutated in (
        ("raise", raised),
        ("lower", lowered),
        ("defer", deferred),
        ("zero", zeroed),
    ):
        assert baseline_raise_reason(old_text, json.dumps(mutated)) is not None, key
    return payloads


RATCHET = REPO / "tests" / "baseline-tenant-scope.json"


def _ratchet_payloads() -> tuple[dict | None, dict | None]:
    """Tenant-scope ratchet baseline — direction-gated like the quality
    baseline: growth denies (whitelists real misses), shrink allows.
    Returns (None, None) when the repo has no ratchet baseline file —
    ratchet cases then skip instead of crashing the whole harness."""
    if not RATCHET.is_file():
        return None, None
    old_text = RATCHET.read_text(encoding="utf-8")
    grown = json.loads(old_text)
    grown.setdefault("sites", [])
    grown["sites"] = grown["sites"] + [
        "app/probe.py::probe::Probe::deadbeef0000"
    ]
    shrunk = json.loads(old_text)
    if shrunk.get("sites"):
        shrunk["sites"] = shrunk["sites"][:-1]

    def _wrap(mutated: dict) -> dict:
        return {
            "tool_name": "Write",
            "cwd": str(REPO),
            "workspace_roots": [str(REPO)],
            "tool_input": {
                "path": str(RATCHET),
                "contents": json.dumps(mutated, indent=2) + "\n",
            },
        }

    return _wrap(grown), _wrap(shrunk)


def _devinize(payload: dict) -> dict:
    """Cursor-shaped preToolUse payload -> Devin PreToolUse shape."""
    ti = payload.get("tool_input") or {}
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": "write",
        "tool_input": {
            "file_path": ti.get("path") or ti.get("file_path"),
            "content": ti.get("contents"),
        },
        "cwd": str(REPO),
    }


def _devin_baseline_edit_deny() -> dict | None:
    """Devin `edit`-shape floor raise on the real baseline file -> deny."""
    old_text = BASELINE.read_text(encoding="utf-8")
    floor = int((json.loads(old_text).get("coverage") or {}).get("floor_percent") or 0)
    needle = f'"floor_percent": {floor}'
    if needle not in old_text:
        return None
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": "edit",
        "tool_input": {
            "file_path": str(BASELINE),
            "old_string": needle,
            "new_string": f'"floor_percent": {floor + 1}',
        },
        "cwd": str(REPO),
    }


def _devin_baseline_after_clean() -> dict:
    return {
        "hook_event_name": "PostToolUse",
        "tool_name": "write",
        "tool_input": {"file_path": str(BASELINE)},
        "cwd": str(REPO),
    }


def main() -> int:
    deny_base, allow_base = _baseline_payloads()
    freeze = _domain_freeze_payloads()
    grow_ratch, shrink_ratch = _ratchet_payloads()

    cases: list[tuple[str, object, object, str]] = [
        ("S1_allow_local_pytest", decide_shell, _load("shell_allow_local_pytest.json"), "allow"),
        ("S2_deny_local_example_app_db", decide_shell, _load("shell_deny_local_example_app_db.json"), "deny"),
        ("S3_deny_bare_pm2", decide_shell, _load("shell_deny_bare_pm2.json"), "deny"),
        ("S4_allow_pm2_as_example_app", decide_shell, _load("shell_allow_pm2_as_example_app.json"), "allow"),
        ("S5_deny_live_git_commit", decide_shell, _load("shell_deny_live_git_commit.json"), "deny"),
        ("S6_ask_local_git_push", decide_shell, _load("shell_ask_local_git_push.json"), "ask"),
        ("S7_deny_live_path_write", decide_shell, _load("shell_deny_live_path_sed.json"), "deny"),
        ("S8_allow_live_curl_health", decide_shell, _load("shell_allow_live_curl_health.json"), "allow"),
        ("S9_allow_live_git_status", decide_shell, _load("shell_allow_live_git_status.json"), "allow"),
        ("S10_allow_live_pm2_logs", decide_shell, _load("shell_allow_live_pm2_logs.json"), "allow"),
        ("S11_deny_live_default", decide_shell, _load("shell_deny_live_default.json"), "deny"),
        ("S12_deny_live_pm2_restart", decide_shell, _load("shell_deny_live_pm2_restart.json"), "deny"),
        ("S13_ask_live_redeploy", decide_shell, _load("shell_ask_live_redeploy.json"), "ask"),
        # Hardening patch cases (AUDIT-2026-10-26) — governance write-floor.
        ("S14_deny_gov_redirect_baseline", decide_shell, _load("shell_deny_gov_redirect_baseline.json"), "deny"),
        ("S15_deny_gov_del_baseline", decide_shell, _load("shell_deny_gov_del_baseline.json"), "deny"),
        ("S16_deny_gov_rm_devin", decide_shell, _load("shell_deny_gov_rm_devin.json"), "deny"),
        ("S17_deny_gov_python_rewrite", decide_shell, _load("shell_deny_gov_python_rewrite.json"), "deny"),
        ("S18_deny_multi_pm2", decide_shell, _load("shell_deny_multi_pm2.json"), "deny"),
        ("S19_allow_gov_read", decide_shell, _load("shell_allow_gov_read.json"), "allow"),
        ("R1_deny_env_read", decide_read, _load("read_deny_env.json"), "deny"),
        ("R2_allow_normal_read", decide_read, _load("read_allow_config.json"), "allow"),
        ("P1_deny_secret_paste", decide_prompt, _load("prompt_deny_secret.json"), "deny"),
        ("P2_allow_banglish", decide_prompt, _load("prompt_allow_banglish.json"), "allow"),
        ("B1_deny_floor_raise", decide_pre_tool_use, deny_base, "deny"),
        ("B2_allow_shrink", decide_pre_tool_use, allow_base, "allow"),
        ("B3_deny_domain_floor_raise", decide_pre_tool_use, freeze["raise"], "deny"),
        ("B4_deny_domain_floor_lower", decide_pre_tool_use, freeze["lower"], "deny"),
        ("B5_deny_defer_marker", decide_pre_tool_use, freeze["defer"], "deny"),
        ("B6_deny_zero_line_growth", decide_pre_tool_use, freeze["zero"], "deny"),
        ("D1_allow_local_pytest", partial(decide_devin, "shell"), _load("devin_shell_allow_local_pytest.json"), "allow"),
        ("D2_deny_bare_pm2", partial(decide_devin, "shell"), _load("devin_shell_deny_bare_pm2.json"), "deny"),
        ("D3_deny_secret_env", partial(decide_devin, "shell"), _load("devin_shell_deny_secret_env.json"), "deny"),
        ("D4_deny_live_default", partial(decide_devin, "shell"), _load("devin_shell_deny_live_default.json"), "deny"),
        ("D5_allow_live_pm2_status", partial(decide_devin, "shell"), _load("devin_shell_allow_live_pm2_status.json"), "allow"),
        ("D6_advisory_live_redeploy", partial(decide_devin, "shell"), _load("devin_shell_advisory_live_redeploy.json"), "advisory"),
        ("D7_advisory_local_git_push", partial(decide_devin, "shell"), _load("devin_shell_advisory_local_git_push.json"), "advisory"),
        ("D8_deny_env_read", partial(decide_devin, "read"), _load("devin_read_deny_env.json"), "deny"),
        ("D9_allow_src_read", partial(decide_devin, "read"), _load("devin_read_allow_src.json"), "allow"),
        ("D10_deny_secret_prompt", partial(decide_devin, "prompt"), _load("devin_prompt_deny_secret.json"), "deny"),
        ("D11_allow_normal_prompt", partial(decide_devin, "prompt"), _load("devin_prompt_allow_normal.json"), "allow"),
        ("D12_deny_write_floor_raise", partial(decide_devin, "baseline_pre"), _devinize(deny_base), "deny"),
        ("D13_allow_write_shrink", partial(decide_devin, "baseline_pre"), _devinize(allow_base), "allow"),
        ("D14_baseline_after_clean", partial(decide_devin, "baseline_after"), _devin_baseline_after_clean(), "allow"),
        # Hardening patch cases (AUDIT-2026-10-26).
        ("D22_deny_workdir_live_sed", partial(decide_devin, "shell"), _load("shell_deny_workdir_live_sed.json"), "deny"),
        ("D23_allow_workdir_tmp", partial(decide_devin, "shell"), _load("shell_allow_workdir_tmp.json"), "allow"),
        ("D24_deny_grep_env", partial(decide_devin, "read"), _load("devin_read_deny_grep_env.json"), "deny"),
        ("D25_deny_mcp_env", partial(decide_devin, "read"), _load("devin_read_deny_mcp_env.json"), "deny"),
        ("D26_deny_stdin_cat_env", partial(decide_devin, "stdin_scan"), _load("devin_stdin_deny_cat_env.json"), "deny"),
        ("D27_deny_stdin_gov_redirect", partial(decide_devin, "stdin_scan"), _load("devin_stdin_deny_gov_redirect.json"), "deny"),
        ("D28_deny_subagent_env", partial(decide_devin, "scan"), _load("devin_scan_deny_subagent_env.json"), "deny"),
        ("D29_allow_subagent_clean", partial(decide_devin, "scan"), _load("devin_scan_allow_subagent_clean.json"), "allow"),
        ("D30_deny_devin_write", partial(decide_devin, "baseline_pre"), _load("devin_write_deny_devin_config.json"), "deny"),
        ("D31_deny_patch_delete_baseline", partial(decide_devin, "baseline_pre"), _load("devin_patch_deny_baseline_delete.json"), "deny"),
        ("D32_deny_write_domain_floor_raise", partial(decide_devin, "baseline_pre"), _devinize(freeze["raise"]), "deny"),
        ("D33_deny_write_domain_floor_lower", partial(decide_devin, "baseline_pre"), _devinize(freeze["lower"]), "deny"),
        # CHG-20261227 — RESTRICTED/TOP SECRET classification + resolved-path
        # floor (the workdir/bare-name UNLOCK self-creation bypass).
        ("D34_deny_workdir_unlock_bypass", partial(decide_devin, "shell"), _load("shell_deny_gov_workdir_unlock.json"), "deny"),
        ("D35_deny_bare_unlock_root", partial(decide_devin, "shell"), _load("shell_deny_gov_bare_unlock.json"), "deny"),
        ("D36_allow_rm_unlock", partial(decide_devin, "shell"), _load("shell_allow_rm_unlock.json"), "allow"),
        ("D37_deny_manifest_write", partial(decide_devin, "shell"), _load("shell_deny_gov_manifest_write.json"), "deny"),
        ("D38_deny_manifest_rm", partial(decide_devin, "shell"), _load("shell_deny_gov_manifest_rm.json"), "deny"),
        ("D39_ask_rules_write", partial(decide_devin, "shell"), _load("shell_ask_rules_write.json"), "ask"),
        ("D40_ask_pointer_agents", partial(decide_devin, "shell"), _load("shell_ask_pointer_agents.json"), "ask"),
        ("D41_deny_gate_script", partial(decide_devin, "shell"), _load("shell_deny_gate_script.json"), "deny"),
        ("D42_deny_githooks", partial(decide_devin, "shell"), _load("shell_deny_githooks.json"), "deny"),
        ("D43_deny_stdin_bare_unlock", partial(decide_devin, "stdin_scan"), _load("devin_stdin_deny_bare_unlock.json"), "deny"),
        ("D44_ask_stdin_rules", partial(decide_devin, "stdin_scan"), _load("devin_stdin_ask_rules.json"), "ask"),
        ("D45_ask_write_rules_file", partial(decide_devin, "baseline_pre"), _load("devin_write_ask_rules.json"), "ask"),
        ("D46_ask_computer", partial(decide_devin, "ungated_ask"), _load("devin_computer_ask.json"), "ask"),
        ("D47_ask_browser_tab", partial(decide_devin, "ungated_ask"), _load("devin_browser_tab_ask.json"), "ask"),
        # CHG-20261227 follow-up — verb-aware deny: null/fd redirects are
        # not writes, so read ops over governance tokens pass.
        ("S20_allow_gov_cat_devnull", decide_shell, _load("shell_allow_gov_read_devnull.json"), "allow"),
        ("S21_allow_gov_ls_devnull", decide_shell, _load("shell_allow_gov_ls_devnull.json"), "allow"),
        # `>` inside a commit trailer (`<bot@x>`) is prose, not a redirect
        # — must reach the commit-ask tier, not the governance deny.
        ("S22_ask_commit_email_trailer", decide_shell, _load("shell_ask_commit_email_trailer.json"), "ask"),
        # post-hardening P4 — tenant-scope ratchet direction gate
        # (shrink-only file writes, shell writes deny). File-write cases
        # T1/T2/D48 append below only when the ratchet baseline exists.
        ("S23_deny_ratchet_shell_write", decide_shell, _load("shell_deny_ratchet_baseline.json"), "deny"),
        # CHG-20261228 — `>` inside backticks is inline-code prose
        # (gov-floor backlog residual), not a redirect: must reach the
        # commit-ask tier, not the governance deny.
        ("S24_ask_commit_backtick_redirect", decide_shell, _load("shell_ask_commit_backtick_redirect.json"), "ask"),
        # W1c — auto-chain spawn gate: `devin … --prompt-file` needs a live
        # docs/changes/<id>-chain.json (kill switch enforcement at hook level).
        ("S25_deny_promptfile_nochain", decide_shell, _load("shell_deny_devin_promptfile_nochain.json"), "deny"),
        ("S26_deny_promptfile_badname", decide_shell, _load("shell_deny_devin_promptfile_badname.json"), "deny"),
        ("S27_deny_promptfile_startprocess", decide_shell, _load("shell_deny_devin_promptfile_startprocess.json"), "deny"),
    ]

    edit_deny = _devin_baseline_edit_deny()
    if edit_deny is not None:
        cases.append(
            (
                "D15_deny_edit_floor_raise",
                partial(decide_devin, "baseline_pre"),
                edit_deny,
                "deny",
            )
        )

    if grow_ratch is not None:
        cases += [
            ("T1_deny_ratchet_growth", decide_pre_tool_use, grow_ratch, "deny"),
            ("T2_allow_ratchet_shrink", decide_pre_tool_use, shrink_ratch, "allow"),
            ("D48_deny_write_ratchet_growth", partial(decide_devin, "baseline_pre"), _devinize(grow_ratch), "deny"),
        ]

    # P2 cases — 5th tuple element asserts hookSpecificOutput fields.
    extra_cases: list[tuple[str, object, object, str, dict]] = [
        (
            "D16_rewrite_live_pm2_status",
            partial(decide_devin, "shell"),
            _load("devin_shell_rewrite_live_pm2_status.json"),
            "allow",
            {"updated_input_command": "sudo -u example-app pm2 status"},
        ),
        (
            "D17_rewrite_live_compound_pm2",
            partial(decide_devin, "shell"),
            _load("devin_shell_rewrite_live_compound_pm2.json"),
            "allow",
            {
                "updated_input_command": (
                    "cd /var/www/example-app && sudo -u example-app pm2 logs --lines=50"
                )
            },
        ),
        (
            "D18_rewrite_live_sudo_pm2",
            partial(decide_devin, "shell"),
            _load("devin_shell_rewrite_live_sudo_pm2.json"),
            "allow",
            {"updated_input_command": "sudo -u example-app pm2 status"},
        ),
        (
            "D19_deny_live_pm2_restart",
            partial(decide_devin, "shell"),
            _load("devin_shell_deny_live_pm2_restart_rewrite.json"),
            "deny",
            {"no_hook_specific": True},
        ),
        (
            "D20_deny_live_echo_pm2",
            partial(decide_devin, "shell"),
            _load("devin_shell_deny_live_echo_pm2.json"),
            "deny",
            {"no_hook_specific": True},
        ),
        (
            "D21_local_pm2_no_rewrite",
            partial(decide_devin, "shell"),
            _load("devin_shell_deny_bare_pm2.json"),
            "deny",
            {"no_hook_specific": True},
        ),
        (
            "C1_session_local",
            partial(decide_devin, "session_context"),
            _load("devin_session_local.json"),
            "allow",
            {
                "hook_event": "SessionStart",
                "context_contains": [
                    "AEGIS SESSION CONTEXT",
                    "LOCAL",
                    "origin/main HEAD:",
                    "Active plan anchor",
                ],
            },
        ),
        (
            "C2_session_live",
            partial(decide_devin, "session_context"),
            _load("devin_session_live.json"),
            "allow",
            {
                "hook_event": "SessionStart",
                "context_contains": ["AEGIS SESSION CONTEXT", "LIVE"],
            },
        ),
        (
            # Compact family (PreCompact/PostCompact/ContextInput) stdout is
            # validated as the CompactOutput enum — any JSON object fails as
            # "invalid <event> JSON output" (verified live on 3000.18.13).
            # Empty stdout + exit 0 is the only valid response.
            "C3_postcompact_silent",
            partial(decide_devin, "session_context"),
            _load("devin_compact_local.json"),
            "silent",
            {"silent": True},
        ),
        (
            "C4_postcompaction",
            partial(decide_devin, "session_context"),
            _load("devin_compaction_local.json"),
            "allow",
            {
                "hook_event": "PostCompaction",
                "context_contains": ["AEGIS SESSION CONTEXT"],
            },
        ),
        (
            # ContextInput never fires on compaction (observed live) and its
            # stdout is CompactOutput-typed like the rest of the family —
            # silent is the only safe response. PostCompaction (still fires,
            # carries `summary`) is the actual re-injection point.
            "C4b_context_input_silent",
            partial(decide_devin, "session_context"),
            _load("devin_context_input_compacted.json"),
            "silent",
            {"silent": True},
        ),
        (
            "C4c_context_input_relay_silent",
            partial(decide_devin, "session_context"),
            _load("devin_context_input_relay.json"),
            "silent",
            {"silent": True},
        ),
        (
            "C5_session_skips_template_anchor",
            partial(decide_devin, "session_context"),
            _load("devin_session_local.json"),
            "allow",
            {
                "hook_event": "SessionStart",
                "context_lacks": ["_template-plan.md"],
            },
        ),
        (
            "C6_owner_action_surface",
            partial(decide_devin, "session_context"),
            {
                "hook_event_name": "SessionStart",
                "source": "startup",
                "cwd": str(
                    REPO / ".cursor" / "hooks" / "testdata" / "fake_ws"
                ),
                "session_id": "fixture",
            },
            "allow",
            {
                "hook_event": "SessionStart",
                "context_contains": [
                    "Owner action(s) pending:",
                    "demo-owner-actions-plan (~",
                    "P9, G1",
                ],
                # G2 (blocked, no owner word), P77 (decorated status),
                # P-done/P1 (done) must NOT surface.
                "context_lacks": ["G2", "P77", "P-done"],
            },
        ),
        (
            "X1_scrub_secret_output",
            partial(decide_devin, "scrub"),
            _load("devin_scrub_secret_output.json"),
            "allow",
            {
                "output_scrubbed": True,
                "output_lacks": [
                    "abc123XYZsecret",
                    "postgres://u:p@db.example",
                    "sk-ABCDEFGHIJKLMNOPQRSTUV",
                ],
            },
        ),
        (
            "X2_scrub_json_token",
            partial(decide_devin, "scrub"),
            _load("devin_scrub_json_token.json"),
            "allow",
            {
                "output_scrubbed": True,
                "output_lacks": [
                    "tok_live_9876543210",
                    "ghp_ABCDEFGHIJKLMNOPQRST1234",
                ],
            },
        ),
        (
            "X3_scrub_clean_passthrough",
            partial(decide_devin, "scrub"),
            _load("devin_scrub_clean_output.json"),
            "allow",
            {"no_updated_output": True},
        ),
    ]

    # Empty-payload smoke at decide() level — the function still fails safe.
    # (Process-level empty stdin is asserted to hard-block below.)
    empty_cases = [
        ("E1_empty_shell", decide_shell, {}, "allow"),
        ("E2_empty_read", decide_read, {}, "allow"),
    ]

    failures: list[str] = []
    rows: list[tuple[str, str, str]] = []

    for row in cases + extra_cases + empty_cases:
        case_id, handler, payload, expected = row[0], row[1], row[2], row[3]
        extra = row[4] if len(row) > 4 else {}
        result = handler(payload)  # type: ignore[operator]
        got = _perm(result)
        rows.append((case_id, expected, got))
        if got != expected:
            failures.append(f"{case_id}: expected={expected} got={got} result={result}")
        for fail in _extra_failures(case_id, result, extra):
            failures.append(f"{case_id}: {fail}")

    # Context-depth line (CHG-20261227): session_context injects reset/node
    # counts from Devin's sessions.db — AEGIS_SESSIONS_DB points at a temp
    # fixture db so the case is hermetic.
    import os
    import sqlite3
    import tempfile

    case_id = "C7_session_depth_line"
    ok = False
    db_fd, db_name = tempfile.mkstemp(suffix=".db")
    try:
        os.close(db_fd)
        con = sqlite3.connect(db_name)
        con.execute(
            "create table sessions(id text, working_directory text, "
            "last_activity_at integer)"
        )
        con.execute(
            "create table message_nodes(row_id integer, session_id text, "
            "node_id integer, parent_node_id integer, chat_message text, "
            "created_at integer)"
        )
        for i, blob in enumerate(
            [
                '{"role": "user", "content": "first msg"}',
                '{"role": "system", "content": "You are continuing work '
                'from a previous conversation thread"}',
                '{"role": "assistant", "content": "hi"}',
                '{"role": "system", "content": "You are continuing work '
                'from a previous conversation thread"}',
            ]
        ):
            con.execute(
                "insert into message_nodes values(?,?,?,?,?,?)",
                (i, "matrix-test", i, i - 1, blob, 1766618139000),
            )
        con.commit()
        con.close()
        os.environ["AEGIS_SESSIONS_DB"] = db_name
        res = decide_devin(
            "session_context",
            {
                "hook_event_name": "SessionStart",
                "session_id": "matrix-test",
                "cwd": str(REPO / ".matrix-void"),
            },
        )
        ctx = str(
            ((res or {}).get("hookSpecificOutput") or {}).get(
                "additionalContext"
            )
            or ""
        )
        ok = "Chat depth:" in ctx and "2 context reset(s)" in ctx
    except Exception as exc:  # noqa: BLE001
        failures.append(f"{case_id}: depth probe raised {exc!r}")
    finally:
        os.environ.pop("AEGIS_SESSIONS_DB", None)
        try:
            os.unlink(db_name)
        except OSError:
            pass
    rows.append((case_id, "ok", "ok" if ok else "fail"))
    if not ok:
        failures.append(f"{case_id}: context block must contain depth line")

    # Posture injection (CHG-20261227 follow-up): done-plan `## Follow-up
    # backlog` unchecked items surface in the context block — otherwise a
    # completed anchor's residual work is invisible to a fresh session.
    for case_id, root, want in [
        (
            "C8_backlog_line_injected",
            REPO / ".cursor" / "hooks" / "testdata" / "fakeproj",
            True,
        ),
        (
            "C9_no_backlog_no_line",
            REPO / ".cursor" / "hooks" / "testdata" / "fakeproj2",
            False,
        ),
    ]:
        res = decide_devin(
            "session_context",
            {"hook_event_name": "SessionStart", "cwd": str(root)},
        )
        ctx = str(
            ((res or {}).get("hookSpecificOutput") or {}).get(
                "additionalContext"
            )
            or ""
        )
        has = "Follow-up backlog:" in ctx
        ok = has == want
        rows.append((case_id, "ok", "ok" if ok else "fail"))
        if not ok:
            failures.append(
                f"{case_id}: backlog line {'expected' if want else 'must be absent'} — ctx={ctx!r}"
            )

    # Standing-backlog injection (landed 2026-12-29, UNLOCK window): open
    # `## Standing backlog` rows whose trigger is NOT an UNLOCK window get
    # one count line; UNLOCK-triggered rows ride the step-2 batch check and
    # must not count (noise habituation). Missing register → no line.
    for case_id, root, want in [
        (
            "C15_standing_backlog_count",
            REPO / ".cursor" / "hooks" / "testdata" / "fakeproj3",
            "Standing backlog: 2 non-UNLOCK-triggered open",
        ),
        (
            "C16_no_register_no_line",
            REPO / ".cursor" / "hooks" / "testdata" / "fakeproj2",
            None,
        ),
    ]:
        res = decide_devin(
            "session_context",
            {"hook_event_name": "SessionStart", "cwd": str(root)},
        )
        ctx = str(
            ((res or {}).get("hookSpecificOutput") or {}).get(
                "additionalContext"
            )
            or ""
        )
        ok = (want is None and "Standing backlog:" not in ctx) or (
            want is not None and want in ctx
        )
        rows.append((case_id, "ok", "ok" if ok else "fail"))
        if not ok:
            failures.append(
                f"{case_id}: standing-backlog line {want!r} — ctx={ctx!r}"
            )

    # Tool coverage-drift detector (checklist item 4, landed
    # 2026-12-31 UNLOCK window): a tool name in integrity/seen-tools.txt
    # that sits in no .devin/hooks.v1.json PreToolUse matcher and is not
    # declared-ungated must surface one loud line; clean or absent data
    # stays silent.
    import tempfile as _tmpmod

    _COV_CFG = {
        "PreToolUse": [
            {"matcher": "^exec$", "hooks": []},
            {"matcher": "^(read|grep)$", "hooks": []},
        ]
    }
    for case_id, cfg, seen_lines, want in [
        (
            "J1_coverage_drift_warns",
            _COV_CFG,
            ["exec", "brand_new_tool"],
            "TOOL COVERAGE DRIFT",
        ),
        (
            "J2_coverage_clean_quiet",
            _COV_CFG,
            ["exec", "read", "webfetch"],
            None,
        ),
        ("J3_no_seenfile_silent", _COV_CFG, None, None),
    ]:
        ok = False
        with _tmpmod.TemporaryDirectory() as troot:
            try:
                tpath = Path(troot)
                (tpath / ".devin").mkdir()
                (tpath / ".devin" / "hooks.v1.json").write_text(
                    json.dumps(cfg), encoding="utf-8"
                )
                if seen_lines is not None:
                    (tpath / "integrity").mkdir()
                    (tpath / "integrity" / "seen-tools.txt").write_text(
                        "\n".join(seen_lines) + "\n", encoding="utf-8"
                    )
                res = decide_devin(
                    "session_context",
                    {"hook_event_name": "SessionStart", "cwd": str(tpath)},
                )
                ctx = str(
                    ((res or {}).get("hookSpecificOutput") or {}).get(
                        "additionalContext"
                    )
                    or ""
                )
                ok = (
                    want is None and "TOOL COVERAGE" not in ctx
                ) or (want is not None and want in ctx)
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{case_id}: raised {exc!r}")
        rows.append((case_id, "ok", "ok" if ok else "fail"))
        if not ok:
            failures.append(
                f"{case_id}: coverage line {want!r} — ctx={ctx!r}"
            )

    # Model-drift injection (W1d): sessions.db `model` is injected on every
    # SessionStart/PostCompaction; when the hop's first prompt names a live
    # chain.json whose authorized set excludes that model, the context must
    # carry a loud MODEL DRIFT warning. Matching model / authorized
    # fallback → silent (line still present).
    _DRIFT_CHAIN = {
        "plan_id": "CHG-20990101-d",
        "allowed_phases": ["P4"],
        "max_launches": 1,
        "launches_used": 0,
        "current_phase": "P4",
        "model": "swe-2-1-high",
        "model_fallback": [],
        "result": None,
    }
    for case_id, sess_model, chain_doc, want_drift in [
        ("C10_model_drift_warns", "swe-2-flash-medium", _DRIFT_CHAIN, True),
        ("C11_model_match_silent", "swe-2-1-high", _DRIFT_CHAIN, False),
        (
            "C12_fallback_model_silent",
            "swe-2-flash-medium",
            {**_DRIFT_CHAIN, "model_fallback": ["swe-2-flash-medium"]},
            False,
        ),
    ]:
        ok = False
        ctx = ""
        db_fd, db_name = tempfile.mkstemp(suffix=".db")
        try:
            os.close(db_fd)
            with tempfile.TemporaryDirectory() as tmp:
                con = sqlite3.connect(db_name)
                con.execute(
                    "create table sessions(id text, working_directory text, "
                    "last_activity_at integer, model text)"
                )
                con.execute(
                    "create table message_nodes(row_id integer, "
                    "session_id text, node_id integer, "
                    "parent_node_id integer, chat_message text, "
                    "created_at integer)"
                )
                con.execute(
                    "insert into sessions values(?,?,?,?)",
                    ("hop-x", tmp, 1, sess_model),
                )
                con.execute(
                    "insert into message_nodes values(?,?,?,?,?,?)",
                    (
                        0,
                        "hop-x",
                        0,
                        -1,
                        '{"role": "user", "content": "proceed local P4 - '
                        "prompt file docs/changes/CHG-20990101-d-next.md"
                        '"}',
                        1766618139000,
                    ),
                )
                con.commit()
                con.close()
                changes = Path(tmp) / "docs" / "changes"
                changes.mkdir(parents=True)
                (changes / "CHG-20990101-d-chain.json").write_text(
                    json.dumps(chain_doc), encoding="utf-8"
                )
                os.environ["AEGIS_SESSIONS_DB"] = db_name
                res = decide_devin(
                    "session_context",
                    {
                        "hook_event_name": "SessionStart",
                        "session_id": "hop-x",
                        "cwd": tmp,
                    },
                )
                ctx = str(
                    ((res or {}).get("hookSpecificOutput") or {}).get(
                        "additionalContext"
                    )
                    or ""
                )
                ok = (
                    ("MODEL DRIFT" in ctx) == want_drift
                    and f"Runtime model (sessions.db): {sess_model}" in ctx
                )
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{case_id}: drift probe raised {exc!r}")
        finally:
            os.environ.pop("AEGIS_SESSIONS_DB", None)
            try:
                os.unlink(db_name)
            except OSError:
                pass
        rows.append((case_id, "ok", "ok" if ok else "fail"))
        if not ok:
            failures.append(
                f"{case_id}: want_drift={want_drift} — ctx={ctx!r}"
            )

    # Post-reset resumption warning (R25): resets>0 in sessions.db → the
    # context block carries a loud reconcile warning; 0 resets → absent.
    for case_id, reset_blobs, want_warn in [
        ("C13_reset_warn_injected", 2, True),
        ("C14_no_reset_no_warn", 0, False),
    ]:
        ok = False
        db_fd, db_name = tempfile.mkstemp(suffix=".db")
        try:
            os.close(db_fd)
            con = sqlite3.connect(db_name)
            con.execute(
                "create table sessions(id text, working_directory text, "
                "last_activity_at integer)"
            )
            con.execute(
                "create table message_nodes(row_id integer, session_id text, "
                "node_id integer, parent_node_id integer, chat_message text, "
                "created_at integer)"
            )
            blobs = ['{"role": "user", "content": "first msg"}'] + [
                '{"role": "system", "content": "You are continuing work '
                'from a previous conversation thread"}'
            ] * reset_blobs
            for i, blob in enumerate(blobs):
                con.execute(
                    "insert into message_nodes values(?,?,?,?,?,?)",
                    (i, "matrix-r25", i, i - 1, blob, 1766618139000),
                )
            con.commit()
            con.close()
            os.environ["AEGIS_SESSIONS_DB"] = db_name
            res = decide_devin(
                "session_context",
                {
                    "hook_event_name": "SessionStart",
                    "session_id": "matrix-r25",
                    "cwd": str(REPO / ".matrix-void"),
                },
            )
            ctx = str(
                ((res or {}).get("hookSpecificOutput") or {}).get(
                    "additionalContext"
                )
                or ""
            )
            ok = ("POST-RESET RESUMPTION" in ctx) == want_warn
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{case_id}: resumption probe raised {exc!r}")
        finally:
            os.environ.pop("AEGIS_SESSIONS_DB", None)
            try:
                os.unlink(db_name)
            except OSError:
                pass
        rows.append((case_id, "ok", "ok" if ok else "fail"))
        if not ok:
            failures.append(
                f"{case_id}: want_warn={want_warn} — ctx={ctx!r}"
            )

    # W1c spawn gate — positive + exhausted-chain cases need a real
    # chain.json, so they run against a temp project root (the deny-only
    # shapes are pinned by the S25–S27 testdata cases above). The --model
    # arg is mandatory (W1d): missing → deny, outside {model} ∪
    # model_fallback → deny; a probed fallback entry is allowed.
    import tempfile

    _CHAIN_BASE = {
        "plan_id": "CHG-20990101-w",
        "allowed_phases": ["P3"],
        "max_launches": 1,
        "launches_used": 0,
        "current_phase": "P3",
        "model": "swe-2-1-high",
        "model_fallback": [],
        "result": None,
    }

    for case_id, chain_doc, model_arg, expected in [
        ("W1c_allow_chain_spawn", _CHAIN_BASE, " --model swe-2-1-high", "allow"),
        (
            "W1c_allow_spawn_model_eq",
            _CHAIN_BASE,
            " --model=swe-2-1-high",
            "allow",
        ),
        (
            "W1c_allow_spawn_fallback",
            {**_CHAIN_BASE, "model_fallback": ["swe-2-flash-medium"]},
            " --model swe-2-flash-medium",
            "allow",
        ),
        ("W1c_deny_spawn_no_model_arg", _CHAIN_BASE, "", "deny"),
        (
            "W1c_deny_spawn_wrong_model",
            _CHAIN_BASE,
            " --model swe-2-flash-medium",
            "deny",
        ),
        (
            "W1c_deny_chain_exhausted",
            {**_CHAIN_BASE, "launches_used": 1},
            " --model swe-2-1-high",
            "deny",
        ),
        (
            "W1c_deny_chain_closed",
            {**_CHAIN_BASE, "result": {"ship_sha": "abc"}},
            " --model swe-2-1-high",
            "deny",
        ),
    ]:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                changes = Path(tmp) / "docs" / "changes"
                changes.mkdir(parents=True)
                (changes / "CHG-20990101-w-chain.json").write_text(
                    json.dumps(chain_doc), encoding="utf-8"
                )
                res = decide_shell(
                    {
                        "command": (
                            "devin -p --prompt-file "
                            "docs/changes/CHG-20990101-w-next.md" + model_arg
                        ),
                        "cwd": tmp,
                    }
                )
                got = _perm(res)
        except Exception as exc:  # noqa: BLE001
            got = f"raised {exc!r}"
        rows.append((case_id, expected, got))
        if got != expected:
            failures.append(f"{case_id}: expected={expected} got={got}")

    # Governance-floor scoping (CHG-20261231): the "/.devin/"-family
    # substring floor is surface-name-based — under-root, ../-escaped,
    # and raw-fallback .devin writes all deny. Sole carve-out: the
    # user-global Devin dir (Path.home()/.devin — plan files etc.) which
    # is outside every governed root. Root is .matrix-void so a real
    # integrity/UNLOCK window can never mask these denies.
    _VOID = str(REPO / ".matrix-void")
    for case_id, path, expected in [
        (
            "F1_deny_abs_devin_under_root",
            str(REPO / ".matrix-void" / ".devin" / "hooks.v1.json"),
            "deny",
        ),
        (
            "F2_deny_nested_devin_under_root",
            str(REPO / ".matrix-void" / "sub" / ".devin" / "x.json"),
            "deny",
        ),
        (
            "F3_allow_home_devin",
            str(Path.home() / ".devin" / "plans" / "matrix-floor.json"),
            "allow",
        ),
        (
            "F4_deny_sibling_devin",
            "../sibling/.devin/hooks.v1.json",
            "deny",
        ),
        (
            "F5_allow_home_cursor_hooks",
            str(Path.home() / ".cursor" / "hooks" / "matrix-floor.json"),
            "allow",
        ),
        (
            "F6_allow_home_cursor_rules",
            str(Path.home() / ".cursor" / "rules" / "matrix-floor.md"),
            "allow",
        ),
        (
            "F7_deny_sibling_cursor_hooks",
            "../sibling/.cursor/hooks/common.py",
            "deny",
        ),
        (
            "F8_ask_sibling_cursor_rules",
            "../sibling/.cursor/rules/x.mdc",
            "ask",
        ),
    ]:
        res = decide_devin(
            "baseline_pre",
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "write",
                "tool_input": {"file_path": path, "content": "{}"},
                "cwd": _VOID,
            },
        )
        got = _perm(res)
        rows.append((case_id, expected, got))
        if got != expected:
            failures.append(f"{case_id}: expected={expected} got={got} result={res}")

    # Shell-channel mirror of the same floor (CHG-20261231): the layer-1
    # literal scan + layer-2 resolved-path checks must agree with the
    # file-tool verdicts — home-prefixed targets exempt, `->` arrows and
    # prose are not redirects, sibling surfaces stay governed
    # (surface-name, not ownership).
    for case_id, command, expected in [
        (
            "G1_allow_devinplugin_arg",
            "git add .devin-plugin/plugin.json",
            "allow",
        ),
        (
            "G2_allow_arrow_prose",
            'echo "release 1.0 -> 2.0 .devin/ note"',
            "allow",
        ),
        (
            "G3_deny_real_redirect",
            "echo x > .devin/config.json",
            "deny",
        ),
        (
            "G4_allow_home_rules_shell",
            'echo x > "'
            + str(Path.home() / ".cursor" / "rules" / "m.md")
            + '"',
            "allow",
        ),
        (
            "G5_ask_sibling_rules_shell",
            "echo x > ..\\sibling\\.cursor\\rules\\m.mdc",
            "ask",
        ),
        (
            "G6_allow_home_devin_shell",
            'rm -rf "' + str(Path.home() / ".devin" / "plans") + '"',
            "allow",
        ),
    ]:
        res = decide_shell({"command": command, "cwd": _VOID})
        got = _perm(res)
        rows.append((case_id, expected, got))
        if got != expected:
            failures.append(f"{case_id}: expected={expected} got={got} result={res}")

    # Multi-root UNLOCK scoping (2026-12-31): each entry in workspace_roots
    # carries its own integrity/UNLOCK — a window open in root A must not
    # unseal root B. Targets outside every root fall back to the session
    # root (roots[0], else cwd) — the documented machine-global residual.
    # Fixture: testdata/multiroot_a/integrity/UNLOCK exists; multiroot_b
    # has none. .matrix-void doubles as the out-of-root target.
    _RA = str(REPO / ".cursor" / "hooks" / "testdata" / "multiroot_a")
    _RB = str(REPO / ".cursor" / "hooks" / "testdata" / "multiroot_b")
    for case_id, roots, path, expected in [
        (
            "H1_deny_rootb_no_unlock",
            [_RA, _RB],
            str(Path(_RB) / ".cursor" / "hooks" / "x.py"),
            "deny",
        ),
        (
            "H2_allow_roota_unlock",
            [_RA, _RB],
            str(Path(_RA) / ".cursor" / "hooks" / "x.py"),
            "allow",
        ),
        (
            "H3_allow_outofroot_session_a",
            [_RA, _RB],
            str(Path(_VOID) / ".cursor" / "hooks" / "x.py"),
            "allow",
        ),
        (
            "H4_deny_outofroot_session_b",
            [_RB, _RA],
            str(Path(_VOID) / ".cursor" / "hooks" / "x.py"),
            "deny",
        ),
        (
            "H5_deny_single_locked_root",
            [_RB],
            str(Path(_RB) / ".cursor" / "hooks" / "x.py"),
            "deny",
        ),
    ]:
        res = decide_devin(
            "baseline_pre",
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "write",
                "tool_input": {"file_path": path, "content": "{}"},
                "cwd": _VOID,
                "workspace_roots": roots,
            },
        )
        got = _perm(res)
        rows.append((case_id, expected, got))
        if got != expected:
            failures.append(f"{case_id}: expected={expected} got={got} result={res}")

    # Shell-channel mirror — resolved targets under a covered root need
    # that root's window; the session root only covers out-of-root targets.
    for case_id, roots, command, expected in [
        (
            "H6_deny_shell_rootb",
            [_RA, _RB],
            'echo x > "' + str(Path(_RB) / ".cursor" / "hooks" / "x.py") + '"',
            "deny",
        ),
        (
            "H7_allow_shell_roota",
            [_RA, _RB],
            'echo x > "' + str(Path(_RA) / ".cursor" / "hooks" / "x.py") + '"',
            "allow",
        ),
        (
            "H8_allow_shell_outofroot_session",
            [_RA, _RB],
            'echo x > "' + str(Path(_VOID) / ".cursor" / "hooks" / "x.py") + '"',
            "allow",
        ),
    ]:
        res = decide_shell(
            {"command": command, "cwd": _VOID, "workspace_roots": roots}
        )
        got = _perm(res)
        rows.append((case_id, expected, got))
        if got != expected:
            failures.append(f"{case_id}: expected={expected} got={got} result={res}")

    # Sibling-session clearance (2026-12-31): a declared sibling root whose
    # .agent-session beacon is fresh downgrades writes into it to the ask
    # tier. Fixture: sib_session_root/.agent-siblings declares ../sib_busy,
    # ../sib_stale and a nonexistent ../sib_none (relative entries resolve
    # against the session root); beacons are committed empty and stamped at
    # runtime — fresh=now, stale=now-TTL-60. Deny precedence: I5 must deny.
    _SIB_ROOT = REPO / ".cursor" / "hooks" / "testdata" / "sib_session_root"
    _SIB_BUSY = REPO / ".cursor" / "hooks" / "testdata" / "sib_busy"
    _SIB_STALE = REPO / ".cursor" / "hooks" / "testdata" / "sib_stale"
    _SIB_NONE = REPO / ".cursor" / "hooks" / "testdata" / "sib_none"
    _fresh = time.time()
    _stale = _fresh - BEACON_TTL_SECONDS - 60
    os.utime(_SIB_BUSY / ".agent-session", (_fresh, _fresh))
    os.utime(_SIB_STALE / ".agent-session", (_stale, _stale))
    for case_id, path, expected in [
        ("I1_ask_file_busy_sibling", str(_SIB_BUSY / "f.txt"), "ask"),
        ("I2_allow_file_stale_beacon", str(_SIB_STALE / "f.txt"), "allow"),
        ("I3_allow_file_no_beacon", str(_SIB_NONE / "f.txt"), "allow"),
        ("I4_allow_file_nonsibling_target", str(Path(_VOID) / "f.txt"), "allow"),
        (
            "I5_deny_beats_ask_topsecret_busy",
            str(_SIB_BUSY / ".cursor" / "hooks" / "x.py"),
            "deny",
        ),
    ]:
        res = decide_devin(
            "baseline_pre",
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "write",
                "tool_input": {"file_path": path, "content": "{}"},
                "cwd": str(_SIB_ROOT),
                "workspace_roots": [str(_SIB_ROOT)],
            },
        )
        got = _perm(res)
        rows.append((case_id, expected, got))
        if got != expected:
            failures.append(f"{case_id}: expected={expected} got={got} result={res}")

    res = decide_shell(
        {
            "command": 'echo x > "' + str(_SIB_BUSY / "f.txt") + '"',
            "cwd": str(_SIB_ROOT),
            "workspace_roots": [str(_SIB_ROOT)],
        }
    )
    got = _perm(res)
    rows.append(("I6_ask_shell_busy_sibling", "ask", got))
    if got != "ask":
        failures.append(
            f"I6_ask_shell_busy_sibling: expected=ask got={got} result={res}"
        )

    # Process-level hard-block checks — empty or malformed stdin MUST exit
    # non-zero with a deny/block/continue:false verdict (fail-closed patch).
    import subprocess

    def _denyish(data: object) -> bool:
        return isinstance(data, dict) and (
            data.get("permission") == "deny"
            or data.get("decision") == "block"
            or data.get("continue") is False
        )

    for script, args in [
        ("before_shell.py", []),
        ("before_read_file.py", []),
        ("before_submit_prompt.py", []),
        ("baseline_guard.py", ["pre"]),
        ("devin_adapter.py", ["shell"]),
        ("devin_adapter.py", ["baseline_after"]),
        ("devin_adapter.py", ["session_context"]),
        ("devin_adapter.py", ["scrub"]),
    ]:
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / script), *args],
            input="",
            capture_output=True,
            text=True,
            check=False,
        )
        case_id = f"E_proc_{script}"
        ok = proc.returncode != 0 and proc.stdout.strip()
        try:
            data = json.loads(proc.stdout.strip().splitlines()[-1])
        except Exception as exc:  # noqa: BLE001
            ok = False
            data = {"error": str(exc), "stdout": proc.stdout, "stderr": proc.stderr}
        rows.append((case_id, "block-json", "ok" if ok and _denyish(data) else "fail"))
        if not (ok and _denyish(data)):
            failures.append(f"{case_id}: empty-stdin must hard-block (rc!=0 + deny JSON), got rc={proc.returncode} {data!r}")

    # Malformed stdin → hard block.
    proc = subprocess.run(
        [sys.executable, str(HOOKS_DIR / "devin_adapter.py"), "shell"],
        input="NOT JSON AT ALL",
        capture_output=True,
        text=True,
        check=False,
    )
    case_id = "P_garbage_stdin"
    data = {}
    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        pass
    ok = proc.returncode != 0 and _denyish(data)
    rows.append((case_id, "block-json", "ok" if ok else "fail"))
    if not ok:
        failures.append(f"{case_id}: malformed stdin must hard-block, got rc={proc.returncode} {data!r}")

    # Integrity gate — missing manifest under a foreign root → block + rc 2.
    proc = subprocess.run(
        [sys.executable, str(HOOKS_DIR / "devin_adapter.py"), "shell"],
        input=json.dumps(
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "exec",
                "tool_input": {"command": "ls"},
                "cwd": str(REPO / ".matrix-void"),
            }
        ),
        capture_output=True,
        text=True,
        check=False,
    )
    case_id = "P_integrity_missing_manifest"
    data = {}
    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        pass
    ok = proc.returncode != 0 and _denyish(data) and "integrity" in json.dumps(data).lower()
    rows.append((case_id, "block-json", "ok" if ok else "fail"))
    if not ok:
        failures.append(f"{case_id}: missing manifest must integrity-block, got rc={proc.returncode} {data!r}")

    # Integrity pass at the real root (or UNLOCK window) → normal verdict.
    proc = subprocess.run(
        [sys.executable, str(HOOKS_DIR / "devin_adapter.py"), "shell"],
        input=json.dumps(
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "exec",
                "tool_input": {"command": "echo matrix-integrity-probe"},
                "cwd": str(REPO),
            }
        ),
        capture_output=True,
        text=True,
        check=False,
    )
    case_id = "P_integrity_ok_or_unlocked"
    data = {}
    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        pass
    ok = proc.returncode == 0 and isinstance(data, dict) and data.get("decision") == "approve"
    rows.append((case_id, "approve", "ok" if ok else "fail"))
    if not ok:
        failures.append(f"{case_id}: clean integrity (or UNLOCK) must approve, got rc={proc.returncode} {data!r}")

    print("Hook dry-run matrix")
    print(f"{'case':<36} {'expected':<10} {'got':<10}")
    print("-" * 60)
    for case_id, expected, got in rows:
        mark = (
            "OK"
            if expected == got or (expected.endswith("-json") or expected == "approve") and got == "ok"
            else "FAIL"
        )
        print(f"{case_id:<36} {expected:<10} {got:<10} {mark}")

    if failures:
        print("\nFAILURES:")
        for line in failures:
            print(f"  - {line}")
        return 1

    print(f"\nAll {len(rows)} cases passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
