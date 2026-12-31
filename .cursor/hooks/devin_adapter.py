#!/usr/bin/env python3
"""Devin .devin/hooks.v1.json adapter — reuses the Cursor-hook decide() gates.

Subcommands (argv[1]):
  shell          PreToolUse exec                    -> before_shell.decide
                 (+ Live bare-pm2 -> sudo -u example-app rewrite via updatedInput)
  read           PreToolUse read                    -> before_read_file.decide
  baseline_pre   PreToolUse write|edit|apply_patch  -> baseline_guard pre
  baseline_after PostToolUse write|edit|apply_patch -> baseline_guard after
  prompt         UserPromptSubmit                   -> before_submit_prompt.decide
  session_context SessionStart | PostCompaction
                 -> additionalContext: machine detect + origin/main HEAD +
                    active plan anchor(s). Compact family (PreCompact,
                    PostCompact, ContextInput) accepts NO stdout object —
                    silent exit 0 only.
                 AEGIS_HOOK_DEBUG=1 logs raw payloads to
                    %TEMP%/aegis-hook-debug.jsonl
  scrub          PostToolUse (all tools)            -> updatedToolOutput with
                    secrets redacted (value-only; never truncates);
                    also records seen tool names to
                    integrity/seen-tools.txt (coverage-drift detector)

Stdin: Devin hook payload (hook_event_name, tool_name, tool_input, ...).
Session cwd: payload "cwd" (matrix fixtures) -> DEVIN_PROJECT_DIR /
CLAUDE_PROJECT_DIR env -> os.getcwd().

Verdict map (owner-locked 2026-10-18): deny -> decision block; ask ->
advisory approve with an "OWNER CONFIRM REQUIRED" reason; allow -> approve.

Hardening patch 2026-10-26 (audit AUDIT-2026-10-26):
- write_to_process stdin is now gated (kind stdin_scan, before_shell rules).
- exec tool_input.workdir is folded into cwd/roots for live detection.
- read matcher covers grep/notebook_read/find_file_by_name/code_search/
  mcp_read_resource; run_subagent + mcp_call_tool go through kind scan.
- Empty/malformed hook payload -> hard block, exit 2 (fail-closed).
- Startup integrity check: every gate file in integrity/manifest.sha256 must
  hash-match or ALL kinds block. Owner maintenance flag: integrity/UNLOCK.
- Governance write-floor: shell write-ops and write/edit/apply_patch/
  notebook_edit touching .devin/, .cursor/hooks/, integrity/, or the
  quality baseline are denied while UNLOCK is absent.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
if str(_HOOKS) not in sys.path:
    sys.path.insert(0, str(_HOOKS))

import baseline_guard  # noqa: E402
import before_read_file  # noqa: E402
import before_shell  # noqa: E402
import before_submit_prompt  # noqa: E402
from common import (  # noqa: E402
    chain_authorized_models,
    emit,
    is_bare_pm2,
    is_quality_baseline_path,
    is_ratchet_baseline_path,
    is_restricted_path,
    mentions_live_db,
    project_root_from_payload,
    read_stdin_json,
    references_secret_file,
    session_is_live,
    session_is_local,
    touch_session_beacon,
    unlock_active,
    write_session_beacon,
)

_PATCH_FILE_RE = re.compile(
    r"^\*\*\*\s*(?:Update|Add|Delete)\s+File:\s*(\S+)", re.MULTILINE
)

# Bare `pm2` at the start of a command segment (after &&, ||, ;, | or at
# command start), optionally wrapped in a bare `sudo`. Matches `pm2 …` and
# `sudo pm2 …`, but NOT `sudo -u example-app pm2 …` (the `-u` breaks the match)
# and NOT `echo pm2` (pm2 is an argument, not the segment command).
_PM2_SEG_START_RE = re.compile(r"^(\s*)(?:sudo\s+)?pm2\b", re.IGNORECASE)
_SEG_SPLIT_RE = re.compile(r"(&&|\|\||;|\|)")

# Secret material inside tool output — value-only redaction, never truncates.
_SCRUB_RES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?i)\b([A-Z][A-Z0-9_]*"
            r"(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD|CREDENTIAL|PASS|PWD)"
            r"[A-Z0-9_]*\s*=\s*)\S+"
        ),
        r"\1[REDACTED]",
    ),
    (
        # YAML / loose "key: value" form (no quotes) — postgres password: x
        re.compile(
            r"(?i)\b([A-Z][A-Z0-9_]*"
            r"(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD|CREDENTIAL|PASS|PWD)"
            r"[A-Z0-9_]*\s*:\s*)[^\s,}\]]+"
        ),
        r"\1[REDACTED]",
    ),
    (
        # URI-embedded credentials — postgres://user:pass@host, redis://:pw@
        re.compile(r"\b([a-z][a-z0-9+.-]*://[^/\s:@]+:)[^/\s@]+(@)"),
        r"\1[REDACTED]\2",
    ),
    (
        re.compile(
            r"(?i)\b("
            r"(?:DATABASE_URL|REDIS_URL|BROKER_URL|CELERY_BROKER_URL)"
            r"\s*=\s*)\S+"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r'(?i)("(?:access_token|refresh_token|api_key|client_secret|'
            r'secret|password|token)"\s*:\s*")[^"]*'
        ),
        r"\1[REDACTED]",
    ),
    (re.compile(r"sk-[A-Za-z0-9]{16,}"), "[REDACTED]"),
    (re.compile(r"AIza[0-9A-Za-z\-_]{16,}"), "[REDACTED]"),
    (
        re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._\-]{16,}"),
        r"\1[REDACTED]",
    ),
    (
        re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_\w{20,}|xox[baprs]-\S+"),
        "[REDACTED]",
    ),
    (
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?"
            r"-----END [A-Z ]*PRIVATE KEY-----"
        ),
        "[REDACTED PRIVATE KEY]",
    ),
)

_PHASE_LABEL_RE = re.compile(r"^P\d+$")
_PENDING_STATUS_RE = re.compile(r"(?i)(?:pending|in[\s_-]*progress)\.?$")
_TABLE_SEP_RE = re.compile(r"^[\s:|-]+$")
# Owner-action sweep (CHG-20261226 P2): canonical open Status is a *prefix*
# match (``pending``/``blocked`` then a word boundary — ``pending (external)``
# counts, ``done local — commit pending`` does not); the row must also name
# the owner somewhere (scope/status convention from docs/changes/README.md).
_OWNER_STATUS_RE = re.compile(r"(?i)^(?:pending|blocked)\b")
_OWNER_WORD_RE = re.compile(r"(?i)\bowner\b")
_CHG_DATE_RE = re.compile(r"^CHG-(\d{4})(\d{2})(\d{2})-")
_OWNER_ACTION_HEADINGS = ("## Phases", "## External gate")

_KINDS = {
    "shell",
    "read",
    "baseline_pre",
    "baseline_after",
    "prompt",
    "session_context",
    "scrub",
    "stdin_scan",
    "scan",
    "ungated_ask",
}
_FAIL_OPEN_KINDS = {"baseline_after", "prompt", "session_context", "scrub"}


def _session_cwd(payload: dict) -> str:
    cwd = str(payload.get("cwd") or "")
    if cwd:
        return cwd
    return (
        os.environ.get("DEVIN_PROJECT_DIR")
        or os.environ.get("CLAUDE_PROJECT_DIR")
        or os.getcwd()
    )


def _session_payload(payload: dict) -> dict:
    cwd = _session_cwd(payload)
    roots = payload.get("workspace_roots") or [cwd]
    return {"cwd": cwd, "workspace_roots": [str(r) for r in roots]}


def _tool_input(payload: dict) -> dict:
    ti = payload.get("tool_input")
    return dict(ti) if isinstance(ti, dict) else {}


def _internal_shell(payload: dict) -> dict:
    ti = _tool_input(payload)
    out = _session_payload(payload)
    out["command"] = str(ti.get("command") or "")
    # tool_input.workdir is the command's effective cwd — folding it into the
    # session payload makes `sed -i` with workdir=/var/www/example-app detectable
    # as a Live write instead of slipping through as a Local command.
    workdir = str(ti.get("workdir") or "").strip()
    if workdir:
        session_cwd = out["cwd"]
        out["cwd"] = workdir
        roots = list(out["workspace_roots"])
        for extra in (workdir, session_cwd):
            if extra and extra not in roots:
                roots.append(extra)
        out["workspace_roots"] = roots
    return out


_READ_PATH_KEYS = (
    "file_path",
    "path",
    "notebook_path",
    "resource_uri",
    "search_folder_absolute_uri",
    "search_folder",
)


def _internal_read(payload: dict) -> dict:
    ti = _tool_input(payload)
    target = ""
    for key in _READ_PATH_KEYS:
        if ti.get(key):
            target = str(ti[key])
            break
    if target.startswith("file://"):
        target = target[7:]
    return {"file_path": target}


def _internal_write(payload: dict) -> dict:
    ti = _tool_input(payload)
    path = str(ti.get("file_path") or ti.get("path") or "")
    internal_ti = dict(ti)
    if path:
        internal_ti["path"] = path
    content = ti.get("contents", ti.get("content"))
    if content is not None:
        internal_ti["contents"] = str(content)
    out = _session_payload(payload)
    out["tool_name"] = str(payload.get("tool_name") or "")
    out["tool_input"] = internal_ti
    return out


def _baseline_target_path(tool_input: dict) -> str:
    raw = str(
        tool_input.get("file_path")
        or tool_input.get("path")
        or tool_input.get("notebook_path")
        or ""
    )
    if raw:
        return raw
    # apply_patch has no file_path — pull target paths out of the patch text.
    patch = str(tool_input.get("patch") or tool_input.get("input") or "")
    for match in _PATCH_FILE_RE.finditer(patch):
        if is_quality_baseline_path(match.group(1)) or is_ratchet_baseline_path(
            match.group(1)
        ):
            return match.group(1)
    return ""


def _internal_after(payload: dict) -> dict:
    """Synthesize Cursor-style {file_path, edits} via `git show HEAD:`.

    Devin PostToolUse carries no edit pairs; the baseline file is tracked, so
    HEAD is the pre-edit truth. A single pseudo-edit (old=HEAD blob,
    new=current file) lets decide_after_file_edit reverse-apply and revert.
    """
    tool_input = _tool_input(payload)
    raw_path = _baseline_target_path(tool_input)
    if not raw_path:
        return {"file_path": "", "edits": []}
    root = Path(_session_cwd(payload))
    p = Path(raw_path)
    if not p.is_absolute():
        p = root / raw_path
    if not (is_quality_baseline_path(str(p)) or is_ratchet_baseline_path(str(p))):
        return {"file_path": str(p), "edits": []}
    try:
        new_text = p.read_text(encoding="utf-8")
    except OSError:
        return {"file_path": str(p), "edits": []}
    rel = os.path.relpath(str(p), str(root)).replace("\\", "/")
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "show", f"HEAD:{rel}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=4,
        )
    except (OSError, subprocess.SubprocessError):
        return {"file_path": str(p), "edits": []}
    if proc.returncode != 0:
        return {"file_path": str(p), "edits": []}
    old_text = proc.stdout
    if old_text == new_text:
        return {"file_path": str(p), "edits": []}
    return {
        "file_path": str(p),
        "edits": [{"old_string": old_text, "new_string": new_text}],
    }


def _restricted_targets(tool_input: dict) -> list[str]:
    """File targets of a PostToolUse write/edit — direct path keys plus
    apply_patch `*** File:` targets."""
    targets: list[str] = []
    for key in ("file_path", "path", "notebook_path"):
        val = tool_input.get(key)
        if val:
            targets.append(str(val))
            break
    patch = str(tool_input.get("patch") or tool_input.get("input") or "")
    targets.extend(m.group(1) for m in _PATCH_FILE_RE.finditer(patch))
    return targets


def _log_restricted_op(root: Path, tool_name: str, paths: list[str]) -> None:
    """Witness ledger for RESTRICTED writes (CHG-20261227 follow-up).

    The ask tier can degrade to advisory at runtime (silent approve was
    observed live), so the hook writes its own tamper-proof trail to
    ``integrity/restricted-ops.log`` — a file the agent cannot reach
    (``integrity/`` is TOP SECRET). Fail-open: logging never blocks."""
    if not paths:
        return
    try:
        log = Path(root) / "integrity" / "restricted-ops.log"
        stamp = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
        with log.open("a", encoding="utf-8") as fh:
            for p in paths:
                fh.write(
                    json.dumps(
                        {"ts": stamp, "tool": tool_name, "path": p},
                        ensure_ascii=True,
                    )
                    + "\n"
                )
    except OSError:
        pass


def _log_gate_event(root: Path, kind: str, payload: dict, verdict: dict) -> None:
    """Gate-decision ledger (Standing backlog item, owner directive
    2026-12-28 — batched into this UNLOCK window per its own trigger).

    One JSONL line per deny/ask verdict to ``integrity/gate-events.jsonl``
    — value-only fields (ts, kind, decision, tool, cwd); never the reason
    text or tool input, which can embed command paths or secrets. Later
    analysis ranks R-residuals by measured fire-count × blast (the
    R-residual hook-graduation triage depends on this data). Fail-open:
    logging never affects the verdict. Bounded: rotates once past ~2 MB.
    """
    decision = str(verdict.get("decision") or "")
    if decision not in ("block", "ask"):
        return
    try:
        log = Path(root) / "integrity" / "gate-events.jsonl"
        try:
            if log.stat().st_size > 2_000_000:
                log.replace(log.with_name("gate-events.1.jsonl"))
        except OSError:
            pass
        stamp = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
        with log.open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "ts": stamp,
                        "kind": kind,
                        "decision": decision,
                        "tool": str(payload.get("tool_name") or ""),
                        "cwd": str(root),
                    },
                    ensure_ascii=True,
                )
                + "\n"
            )
    except OSError:
        pass


def _rewrite_pm2_segments(command: str) -> str:
    """Prefix segment-leading `pm2`/`sudo pm2` with `sudo -u example-app`.

    Split on &&, ||, ; and | so only the command word of each segment is
    rewritten — `echo pm2` (pm2 as argument) and `sh -c 'pm2 …'` (quoted)
    are left for the normal deny path.
    """
    parts = _SEG_SPLIT_RE.split(command)
    out: list[str] = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append(part)
            continue
        m = _PM2_SEG_START_RE.match(part)
        if m:
            out.append(f"{m.group(1)}sudo -u example-app pm2{part[m.end():]}")
        else:
            out.append(part)
    return "".join(out)


def _rewrite_bare_pm2_live(internal: dict) -> str:
    """Return the sudo-rewritten command on Live, else ""."""
    command = str(internal.get("command") or "")
    if not command or not session_is_live(internal):
        return ""
    if not is_bare_pm2(command):
        return ""
    rewritten = _rewrite_pm2_segments(command)
    return rewritten if rewritten != command else ""


def _scrub_text(text: str) -> str:
    for rx, repl in _SCRUB_RES:
        text = rx.sub(repl, text)
    return text


_SEEN_TOOLS_CAP = 200

# Mirrors the "Deliberately ungated" table in docs/hook-surface-map.md —
# names here are known-open surfaces; anything ELSE reaching a call with
# no PreToolUse matcher is a new ungated runtime tool (the matcher-
# staleness residual made visible). Keep in sync with that doc.
_DECLARED_UNGATED_TOOLS = frozenset(
    {
        "webfetch",
        "web_search",
        "add_workspace_directory",
        "request_scope",
        "browser_preview",
        "read_page_content",
        "skill",
        "todo_write",
        "ask_user_question",
        "get_output",
        "read_subagent",
        "kill_shell",
        "mcp_list_tools",
        "mcp_list_servers",
        "close_browser_preview",
    }
)


def _record_seen_tool(root: Path, tool_name: str) -> None:
    """PostToolUse catch-all records every tool name the runtime reports
    to hooks — the empirical inventory the coverage detector diffs
    against the PreToolUse matchers. Deduped append (~one line per tool),
    size-capped, fail-open: recording never affects the verdict. Caveat:
    a tool the runtime never reports to ANY hook stays invisible here —
    this detects tools that reach the hook bus, not tools that bypass it.
    """
    name = tool_name.strip()
    if not name:
        return
    try:
        log = Path(root) / "integrity" / "seen-tools.txt"
        try:
            existing = set(
                log.read_text(encoding="utf-8", errors="replace").split()
            )
        except OSError:
            existing = set()
        if name in existing or len(existing) >= _SEEN_TOOLS_CAP:
            return
        with log.open("a", encoding="utf-8") as fh:
            fh.write(name + "\n")
    except OSError:
        pass


def _gated_tool_names(root: Path) -> set[str]:
    """Tool names inside `.devin/hooks.v1.json` PreToolUse matchers —
    regex alternations like `^(a|b|c)$` and `^x$` reduce to their literal
    tool words. Missing/unparseable config -> empty set (detector then
    reports every seen tool — correctly loud on a config gone missing)."""
    cfg = Path(root) / ".devin" / "hooks.v1.json"
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    names: set[str] = set()
    for entry in data.get("PreToolUse") or []:
        matcher = str((entry or {}).get("matcher") or "")
        names.update(re.findall(r"[a-zA-Z][a-zA-Z0-9_]*", matcher))
    return names


def _tool_coverage_line(root: Path) -> str:
    """Coverage-drift detector (checklist item 4, register matcher-
    staleness row): names in integrity/seen-tools.txt that sit in no
    PreToolUse matcher and are not declared-ungated are new ungated
    runtime tools — silent when clean, one loud line when drift exists."""
    try:
        seen = {
            l.strip()
            for l in (
                Path(root) / "integrity" / "seen-tools.txt"
            ).read_text(encoding="utf-8", errors="replace").splitlines()
            if l.strip() and not l.startswith("#")
        }
    except OSError:
        return ""
    if not seen:
        return ""
    drift = sorted(
        seen - _gated_tool_names(root) - _DECLARED_UNGATED_TOOLS
    )
    if not drift:
        return ""
    return (
        "TOOL COVERAGE DRIFT: tool(s) " + ", ".join(drift) + " reached a "
        "call but sit in no PreToolUse matcher and are not declared-"
        "ungated — add a matcher or declare them "
        "(docs/hook-surface-map.md)."
    )


def _scrub_decide(payload: dict) -> dict:
    _record_seen_tool(
        Path(_session_cwd(payload)), str(payload.get("tool_name") or "")
    )
    resp = payload.get("tool_response")
    if not isinstance(resp, dict):
        return {"decision": "approve"}
    out = resp.get("output")
    err = resp.get("error")
    out = out if isinstance(out, str) else ""
    err = err if isinstance(err, str) else ""
    so, se = _scrub_text(out), _scrub_text(err)
    if so == out and se == err:
        return {"decision": "approve"}
    updated: dict[str, object] = {"output": so}
    if "error" in resp or se:
        updated["error"] = se or None
    return {
        "decision": "approve",
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "updatedToolOutput": updated,
        },
    }


def _git_head(root: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "origin/main",
             "--format=%h %s"],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    if proc.returncode != 0:
        return "unavailable"
    return (proc.stdout or "").strip()[:80] or "unavailable"


def _git_ahead_count(root: Path) -> int:
    """Commits on local HEAD not yet on origin/main; -1 on any failure
    (never blocks the context block). Unpushed work is part of the
    system's real stand — a fresh agent must see the delta."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-list", "--count", "origin/main..HEAD"],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return -1
    if proc.returncode != 0:
        return -1
    try:
        return int((proc.stdout or "").strip())
    except ValueError:
        return -1


def _phases_section_rows(text: str) -> list[list[str]]:
    """Table-cell rows under every ``## Phases*`` section only.

    The old scan matched ``| Pn |`` rows in ANY table — a ``## Plan
    progress`` row whose last cell ended "pending" would false-positive.
    Mirrors conftest ``_anchor_section_rows``: ``## Phases (queue…)``
    suffixes count; ``## Phase table`` variants do not (same as gate)."""
    rows: list[list[str]] = []
    in_section = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_section = line.startswith("## Phases")
            continue
        if in_section and line.lstrip().startswith("|"):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows


def _pending_phase_labels(text: str) -> list[str]:
    """``P\\d+`` labels whose ``## Phases`` Status cell is pending/open.

    Status is located by header name (mirrors conftest
    ``_anchor_phases_rows``) so column-order variants — ``Verify`` vs
    ``Verify (one command)``, ``Child anchor``/``elevated`` columns, the
    woo ``Commit`` column — all resolve the same. Merged ``Pn+Pm`` and
    custom labels stay invisible to the signal, matching the gate's
    ``P\\d+``-only contract. Tables without a ``status`` header are
    skipped (conservative)."""
    header: list[str] | None = None
    pending: list[str] = []
    for cells in _phases_section_rows(text):
        if _TABLE_SEP_RE.match("|".join(cells)):
            continue
        if header is None:
            lowered = [c.lower() for c in cells]
            if "status" in lowered:
                header = lowered
            continue
        if not cells or not _PHASE_LABEL_RE.match(cells[0]):
            continue
        status_idx = header.index("status")
        status = cells[status_idx] if len(cells) > status_idx else ""
        if _PENDING_STATUS_RE.match(status):
            pending.append(cells[0])
    return pending


def _owner_action_labels(text: str) -> list[str]:
    """Labels of owner-side open rows across ``## Phases*``/``## External gate*``.

    ALL labels count here (``G1``, ``polish``…) — the ``P\\d+`` contract is
    for the active-anchor signal, not this sweep. A row surfaces when its
    Status cell opens with ``pending``/``blocked`` AND any cell names
    ``owner`` — matching the README convention (canonical Status, owner in
    Scope). Header resets per section; tables without a ``status`` header
    are skipped."""
    labels: list[str] = []
    in_section = False
    header: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            in_section = any(
                line.startswith(h) for h in _OWNER_ACTION_HEADINGS
            )
            header = None
            continue
        if not (in_section and line.lstrip().startswith("|")):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if _TABLE_SEP_RE.match("|".join(cells)):
            continue
        if header is None:
            lowered = [c.lower() for c in cells]
            if "status" in lowered:
                header = lowered
            continue
        if not cells[0] or cells[0].lower() == "phase":
            continue
        status_idx = header.index("status")
        status = cells[status_idx] if len(cells) > status_idx else ""
        if _OWNER_STATUS_RE.match(status) and _OWNER_WORD_RE.search(
            " ".join(cells)
        ):
            labels.append(cells[0])
    return labels


def _plan_age_days(name: str) -> str:
    """`` (~Nd)`` from the ``CHG-YYYYMMDD`` filename date — deterministic,
    no git call (anchor filenames carry the packet date by contract)."""
    m = _CHG_DATE_RE.match(name)
    if not m:
        return ""
    try:
        days = (
            datetime.datetime.now(datetime.UTC).date()
            - datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        ).days
    except ValueError:
        return ""
    return f" (~{days}d)" if days > 0 else ""


def _scan_plan_anchors(root: Path) -> tuple[list[str], list[str]]:
    """Single pass over ``docs/changes/*-plan.md`` → (active-anchor lines,
    owner-action lines). One read per file serves both sweeps; each list
    caps at 3 entries (context block stays bounded)."""
    changes = root / "docs" / "changes"
    if not changes.is_dir():
        return [], []
    active: list[str] = []
    owner: list[str] = []
    plans = sorted(changes.glob("*-plan.md"), key=lambda p: p.name, reverse=True)
    for plan in plans:
        if len(active) >= 3 and len(owner) >= 3:
            break
        if plan.name.startswith("_"):
            # ``_``-prefixed files (_template-plan.md) are fixtures, never
            # scanned — same skip as conftest check_anchor_consistency.
            continue
        try:
            text = plan.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if len(active) < 3:
            pending = _pending_phase_labels(text)
            if pending:
                active.append(
                    f"docs/changes/{plan.name} (pending: {', '.join(pending)})"
                )
        if len(owner) < 3:
            labels = _owner_action_labels(text)
            if labels:
                shown = ", ".join(labels[:8])
                if len(labels) > 8:
                    shown += f" +{len(labels) - 8} more"
                owner.append(f"{plan.stem}{_plan_age_days(plan.name)}: {shown}")
    return active, owner


def _scan_followup_backlogs(root: Path) -> list[str]:
    """Unchecked `- [ ]` items under `## Follow-up backlog` sections.

    Completed anchors (all phases `done`) drop out of the active-anchor
    sweep, so residual work would be invisible to a fresh session without
    this surface. Same scan family + `_`-prefix skip + 3-entry cap as
    _scan_plan_anchors; the heading is the contract."""
    changes = root / "docs" / "changes"
    if not changes.is_dir():
        return []
    out: list[str] = []
    for plan in sorted(changes.glob("*-plan.md"), key=lambda p: p.name, reverse=True):
        if len(out) >= 3:
            break
        if plan.name.startswith("_"):
            continue
        try:
            text = plan.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        in_section = False
        open_items = 0
        for line in text.splitlines():
            if line.startswith("## "):
                in_section = line.lstrip("# ").startswith("Follow-up backlog")
                continue
            if in_section and re.match(r"\s*-\s*\[\s*\]", line):
                open_items += 1
        if open_items:
            out.append(f"{plan.stem} ({open_items} open)")
    return out


def _scan_standing_backlog(root: Path) -> int:
    """Open `## Standing backlog` items whose trigger is NOT an
    `integrity/UNLOCK` window — a bare count, never the row text.

    UNLOCK-triggered rows resurface deterministically via the UNLOCK
    step-2 batch check, so counting them here is noise habituation.
    Event/measured/signal triggers (a dependency release, ledger days,
    a recon hit) have no such surface — this count is their only
    session-visible reminder. An item's trigger text may sit on a
    continuation line, so the whole `- [ ]` block is the filter unit."""
    register = root / "docs" / "ops" / "agent-ops-risk-register.md"
    try:
        text = register.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    in_section = False
    block: list[str] = []
    open_items = 0

    def _flush() -> None:
        nonlocal open_items
        if block and "UNLOCK" not in "\n".join(block):
            open_items += 1
        block.clear()

    for line in text.splitlines():
        if line.startswith("## "):
            if in_section:
                break
            in_section = "Standing backlog" in line
            continue
        if not in_section:
            continue
        box = re.match(r"\s*-\s*\[(.)\]", line)
        if box:
            _flush()
            if box.group(1).strip() == "":
                block.append(line)
        elif block:
            block.append(line)
    _flush()
    return open_items


def _worktree_change_count(root: Path) -> int:
    """Sibling-awareness probe: ``git status --porcelain`` line count, one
    bounded call. -1 on any failure (never blocks the context block)."""
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return -1
    if proc.returncode != 0:
        return -1
    return sum(1 for line in (proc.stdout or "").splitlines() if line.strip())


def _active_plan_lines(root: Path) -> list[str]:
    return _scan_plan_anchors(root)[0]


_RESET_MARKER = "continuing work from a previous conversation thread"


def _sessions_db_path() -> Path | None:
    """Devin CLI session store — read-only. AEGIS_SESSIONS_DB overrides for
    tests/debugging."""
    cands: list[Path] = []
    env = os.environ.get("AEGIS_SESSIONS_DB")
    if env:
        cands.append(Path(env))
    appdata = os.environ.get("APPDATA")
    if appdata:
        cands.append(Path(appdata) / "devin" / "cli" / "sessions.db")
    cands.append(
        Path.home() / "AppData" / "Roaming" / "devin" / "cli" / "sessions.db"
    )
    for c in cands:
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    return None


def _chat_depth_line(payload: dict) -> tuple[str, int]:
    """(context-depth line, reset count) for the injection block — how many
    resets and nodes this chat has run through, plus sibling sessions on
    this repo. Everything fails open: no db, no session_id, locked file →
    ("", 0). """
    sid = str(payload.get("session_id") or "").strip()
    if not sid:
        return "", 0
    db_path = _sessions_db_path()
    if db_path is None:
        return "", 0
    model = ""
    try:
        import sqlite3

        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=1)
        try:
            blobs = con.execute(
                "select chat_message, created_at from message_nodes "
                "where session_id=? order by node_id",
                (sid,),
            ).fetchall()
            siblings = con.execute(
                "select id from sessions where working_directory=? and id!=? "
                "and last_activity_at > ? order by last_activity_at desc limit 3",
                (
                    str(Path(_session_cwd(payload))),
                    sid,
                    int(datetime.datetime.now().timestamp() * 1000)
                    - 48 * 3600 * 1000,
                ),
            ).fetchall()
            # Runtime model — the spawn/--model truth (self-report is a
            # hint; sessions.db is the launch record). Nested try: an
            # older sessions.db without the column must not kill the line.
            try:
                r = con.execute(
                    "select model from sessions where id=?", (sid,)
                ).fetchone()
                model = str(r[0]) if r and r[0] else ""
            except Exception:  # noqa: BLE001
                model = ""
        finally:
            con.close()
    except Exception:
        return "", 0
    resets = sum(1 for b, _ in blobs if _RESET_MARKER in (b or ""))
    first_ts = None
    for blob, ts in blobs:
        if '"role": "user"' in (blob or ""):
            first_ts = ts
            break
    since = ""
    if first_ts:
        try:
            v = int(first_ts)
            dt = datetime.datetime.fromtimestamp(v / 1000 if v > 1e12 else v)
            since = f" since {dt:%Y-%m-%d %H:%M}"
        except (OSError, ValueError, OverflowError):
            pass
    line = (
        f"Chat depth: session {sid} — {resets} context reset(s), "
        f"{len(blobs)} nodes{since}. Cross-session questions → trace "
        f"sessions.db message_nodes where session_id={sid}."
    )
    if siblings:
        line += " Sibling session(s) on this repo: " + ", ".join(
            s[0] for s in siblings
        ) + "."
    if model:
        line += f" Runtime model (sessions.db): {model}."
        line += _chain_model_drift(blobs, model, payload)
    return line, resets


_CHAIN_REF_RE = re.compile(
    r"docs/changes/([\w.-]+?)-(?:chain|next)\.(?:json|md)"
)


def _chain_model_drift(blobs: list, model: str, payload: dict) -> str:
    """Chain-hop guard: when this session's first prompt names a live
    docs/changes/<id>-chain.json, the sessions.db model must sit inside
    that chain's authorized set — a mismatch means the launch ran on the
    wrong model (spawn ignored --model, or the flag was absent) and the
    hop must hard-stop, not work. Fails open (no signal → no warning);
    only the FIRST user blob is scanned so a regular session merely
    discussing chains does not flag itself."""
    root = Path(_session_cwd(payload))
    first_blob = ""
    for blob, _ in blobs:
        if '"role": "user"' in (blob or ""):
            first_blob = blob or ""
            break
    if not first_blob:
        return ""
    warns: list[str] = []
    for pid in list(dict.fromkeys(_CHAIN_REF_RE.findall(first_blob)))[:5]:
        path = root / "docs" / "changes" / f"{pid}-chain.json"
        if not path.is_file():
            continue
        try:
            chain = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if chain.get("result") is not None:
            continue
        if model not in chain_authorized_models(chain):
            warns.append(pid)
    if not warns:
        return ""
    return (
        " WARNING: MODEL DRIFT — sessions.db reports model=" + model
        + " but chain(s) " + ", ".join(warns) + " authorize a different "
        "set. Hard-stop: do no chain work, report to the owner — the "
        "launch ran on an unauthorized model."
    )


def _context_block(payload: dict) -> str:
    cwd = _session_cwd(payload)
    probe = {
        "cwd": cwd,
        "workspace_roots": payload.get("workspace_roots") or [cwd],
    }
    lines = ["[AEGIS SESSION CONTEXT — session_context hook]"]
    if session_is_live(probe):
        lines.append(
            "Machine: LIVE (/var/www/example-app). PROCEED=no — no tracked writes, "
            "commits, or migrate. Allowlisted terminal as `sudo -u example-app` "
            "+ APPROVED_SHA redeploy only."
        )
    else:
        lines.append(
            f"Machine: LOCAL ({cwd}). Tracked writes need owner proceed — "
            "one phase per chat; run the pre-commit/pre-push gate."
        )
    lines.append(f"origin/main HEAD: {_git_head(Path(cwd))}")
    # Surface owner-maintenance state — an agent-created UNLOCK cannot hide
    # itself: every SessionStart/PostCompact injection reports it loudly.
    try:
        if unlock_active(Path(cwd)):
            lines.append(
                "WARNING: integrity/UNLOCK present — governance write-floor "
                "and integrity check are OFF until it is removed."
            )
    except OSError:
        pass
    depth, resets = _chat_depth_line(payload)
    if depth:
        lines.append(depth)
    if resets > 0:
        lines.append(
            "POST-RESET RESUMPTION: the carryover summary is "
            "hint-not-truth — reconcile git log/status + the anchor's "
            "last filled progress row (the last proven state) before the "
            "first edit or state claim (register R25)."
        )
    anchors, owner_actions = _scan_plan_anchors(Path(cwd))
    if anchors:
        lines.append(
            "Active plan anchor(s): "
            + "; ".join(anchors)
            + " — read before coding; anchor is source of truth."
        )
    else:
        lines.append("Active plan anchor: none detected under docs/changes/.")
    if owner_actions:
        lines.append(
            "Owner action(s) pending: "
            + "; ".join(owner_actions)
            + " — owner-side steps; agents cannot close these."
        )
    ahead = _git_ahead_count(Path(cwd))
    if ahead > 0:
        lines.append(
            f"Local ahead of origin/main: {ahead} commit(s) — ship/stamp "
            "with next push."
        )
    backlogs = _scan_followup_backlogs(Path(cwd))
    if backlogs:
        lines.append(
            "Follow-up backlog: "
            + "; ".join(backlogs)
            + " — triggers inside: fire ⇒ propose UNLOCK window (R20)."
        )
    standing = _scan_standing_backlog(Path(cwd))
    if standing:
        lines.append(
            f"Standing backlog: {standing} non-UNLOCK-triggered open — "
            "scan docs/ops/agent-ops-risk-register.md on domain touch."
        )
    dirty = _worktree_change_count(Path(cwd))
    if dirty > 0:
        lines.append(
            f"Worktree: {dirty} changed file(s) — sibling check: "
            "commit explicit paths only, never -A/-a."
        )
    drift = _tool_coverage_line(Path(cwd))
    if drift:
        lines.append(drift)
    return "\n".join(lines)


def _session_context_decide(payload: dict) -> dict | None:
    ev = str(payload.get("hook_event_name") or "")
    # Verified live (devin 3000.18.13, E:\hooktest probe): the compact
    # family — PreCompact/PostCompact/ContextInput — validates stdout as
    # the CompactOutput enum; ANY JSON object (decision, hookSpecificOutput,
    # or a named variant) is rejected as "invalid <event> JSON output".
    # Only empty stdout + exit 0 is accepted. PostCompaction is a separate
    # legacy event that still fires (carries `summary`) and DOES accept
    # hookSpecificOutput+additionalContext — it is the real re-injection
    # path. None = emit nothing.
    if ev not in ("SessionStart", "PostCompaction"):
        return None
    # Live-session beacon: (re)write <root>/.agent-session on session
    # boundaries. File I/O only — compact events still reject stdout.
    write_session_beacon(project_root_from_payload(payload))
    return {
        "hookSpecificOutput": {
            "hookEventName": ev,
            "additionalContext": _context_block(payload),
        }
    }


def _translate(result: dict) -> dict:
    perm = result.get("permission")
    if perm in ("deny", "ask"):
        reason = str(result.get("user_message") or "Denied by Aegis hook policy.")
        extra = result.get("agent_message")
        if extra:
            reason = f"{reason}\n{extra}"
        if perm == "deny":
            return {"decision": "block", "reason": reason}
        if result.get("strict"):
            # RESTRICTED tier — a real owner approve-click, not advisory.
            return {"decision": "ask", "reason": reason}
        return {"decision": "approve", "reason": f"OWNER CONFIRM REQUIRED - {reason}"}
    if "continue" in result:
        if result.get("continue"):
            return {"decision": "approve"}
        reason = str(result.get("user_message") or "Blocked by Aegis hook policy.")
        return {"decision": "block", "reason": reason}
    return {"decision": "approve"}


def decide(kind: str, payload: dict) -> dict:
    if kind == "shell":
        internal = _internal_shell(payload)
        rewritten = _rewrite_bare_pm2_live(internal)
        if rewritten:
            internal["command"] = rewritten
            result = _translate(before_shell.decide(internal))
            if result.get("decision") == "approve":
                result["hookSpecificOutput"] = {
                    "hookEventName": "PreToolUse",
                    "updatedInput": {"command": rewritten},
                }
            return result
        return _translate(before_shell.decide(internal))
    if kind == "stdin_scan":
        # write_to_process: stdin to a running shell IS a command — run it
        # through the same before_shell rules (secret files, governance
        # write-floor, live-write deny, bare pm2).
        ti = _tool_input(payload)
        internal = _session_payload(payload)
        internal["command"] = str(
            ti.get("text_input") or ti.get("bytes_input") or ""
        )
        return _translate(before_shell.decide(internal))
    if kind == "scan":
        # run_subagent / mcp_call_tool: no file path to check, so scan the
        # serialized input for secret-file or live-DB references.
        blob = json.dumps(_tool_input(payload), ensure_ascii=True)
        internal = _session_payload(payload)
        if references_secret_file(blob) or (
            session_is_local(internal) and mentions_live_db(blob)
        ):
            return {
                "decision": "block",
                "reason": "Denied: tool input references secret files "
                "(.env*, *credentials*.json) or the live DB.",
            }
        return {"decision": "approve"}
    if kind == "ungated_ask":
        # computer / browser_tab carry no file path — the whole channel is
        # RESTRICTED: an approve-click on every call (owner-confirmed; these
        # tools bypass every path-based floor by design).
        return {
            "decision": "ask",
            "reason": "RESTRICTED channel — computer/browser_tab bypass all "
            "hook floors; owner approve-click required per call.",
        }
    if kind == "session_context":
        return _session_context_decide(payload)
    if kind == "scrub":
        return _scrub_decide(payload)
    if kind == "read":
        return _translate(before_read_file.decide(_internal_read(payload)))
    if kind == "prompt":
        return _translate(before_submit_prompt.decide(payload))
    if kind == "baseline_pre":
        return _translate(baseline_guard.decide_pre_tool_use(_internal_write(payload)))
    if kind == "baseline_after":
        baseline_guard.decide_after_file_edit(_internal_after(payload))
        root = Path(_session_cwd(payload))
        restricted = [
            t
            for t in _restricted_targets(_tool_input(payload))
            if is_restricted_path(t, root)
        ]
        _log_restricted_op(
            root, str(payload.get("tool_name") or ""), restricted
        )
        return {"decision": "approve"}
    return {"decision": "approve"}


def _integrity_violation(root: Path) -> str:
    """Verify every gate file against integrity/manifest.sha256.

    Returns "" when clean (or when the owner's integrity/UNLOCK flag is
    present — manual maintenance window). Any missing manifest, missing
    file, malformed line, or hash mismatch returns a violation string.
    """
    try:
        if unlock_active(root):
            return ""
    except OSError:
        pass
    manifest = root / "integrity" / "manifest.sha256"
    try:
        lines = manifest.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "integrity/manifest.sha256 missing"
    checked = 0
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            return f"integrity manifest malformed line: {line[:60]!r}"
        want, rel = parts[0].lower(), parts[1].lstrip("* ").strip()
        target = root / rel
        try:
            got = hashlib.sha256(target.read_bytes()).hexdigest()
        except OSError:
            return f"governance file missing: {rel}"
        if got != want:
            return f"integrity mismatch: {rel}"
        checked += 1
    if not checked:
        return "integrity manifest empty"
    return ""


def main() -> int:
    kind = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lower()
    try:
        payload = read_stdin_json()  # exits 2 on empty/malformed input
        if kind == "session_context" and os.environ.get("AEGIS_HOOK_DEBUG"):
            try:
                dbg = Path(os.environ.get("TEMP") or "/tmp")
                dbg = dbg / "aegis-hook-debug.jsonl"
                with dbg.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
            except OSError:
                pass
        if kind not in _KINDS:
            emit({"decision": "approve"})
            return 0
        # Busy beacon heartbeat: every gated call refreshes mtime so a
        # sibling repo can see this session is live (any verdict counts).
        touch_session_beacon(project_root_from_payload(payload))
        violation = _integrity_violation(Path(_session_cwd(payload)))
        if violation:
            out = {
                "decision": "block",
                "reason": (
                    f"Governance integrity failure: {violation}. "
                    "Owner: create integrity/UNLOCK to service the "
                    "gates, then regenerate integrity/manifest.sha256."
                ),
            }
            _log_gate_event(Path(_session_cwd(payload)), kind, payload, out)
            emit(out)
            return 2
        out = decide(kind, payload)
        if out is not None:
            _log_gate_event(Path(_session_cwd(payload)), kind, payload, out)
            emit(out)
        return 0
    except Exception as exc:  # noqa: BLE001
        if kind == "session_context":
            # Compact-family events reject any stdout object — fail-open
            # must also be silent here.
            return 0
        if kind in _FAIL_OPEN_KINDS:
            emit({"decision": "approve"})
        else:
            out = {
                "decision": "block",
                "reason": (
                    f"devin_adapter '{kind}' hook error; "
                    f"blocking for safety: {exc}"
                ),
            }
            try:
                _log_gate_event(
                    Path(_session_cwd(payload)), kind, payload, out
                )
            except Exception:  # noqa: BLE001
                pass
            emit(out)
        return 0


if __name__ == "__main__":
    sys.exit(main())
