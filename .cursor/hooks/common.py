"""Shared helpers for Aegis Cursor project hooks (CHG-20261009 P2)."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LIVE_MARKERS = ("/var/www/example-app",)
LOCAL_MARKERS = (
    "e:/example-app",
    "e:\\example-app",
    "f:/example-app",
    "f:\\example-app",
)

SECRET_FILE_BASENAME_RE = re.compile(
    r"^(?:\.env(?:\..+)?|.*credentials.*\.json)$",
    re.IGNORECASE,
)

# Live DB name / URL fragments — deny on Local shell only.
LIVE_DB_RE = re.compile(
    r"example_app_db|example_app_admin@|example_app_pgvector_db",
    re.IGNORECASE,
)

# Write-ish shell ops when cwd/command targets Live.
LIVE_WRITE_RE = re.compile(
    r"(?:^|[\s;&|])(?:"
    r"git\s+(?:add|commit|push|restore|checkout|reset|rebase|merge|cherry-pick|stash)|"
    r"flask\s+db\s+(?:migrate|upgrade|downgrade)|"
    r"npm\s+run\s+build:css|"
    r"sed\s+-i|"
    r"tee\b|"
    r"python(?:3)?\s+[^\n]*\b(?:rewrite|write|migrate)\b|"
    r">\s*|>>\s*"
    r")",
    re.IGNORECASE,
)

PM2_RE = re.compile(r"(?:^|[\s;&|])pm2\b", re.IGNORECASE)
PM2_AS_APP_RE = re.compile(
    r"sudo\s+-u\s+example-app(?:\s+-i)?(?:\s+--)?(?:\s+[^\s]+)*\s+pm2\b|"
    r"sudo\s+-u\s+example-app\s+-i\b",
    re.IGNORECASE,
)

# Live default-deny allowlist (≤ docs/cursorrules-live-ops.md § Live incident).
# pm2 only via sudo -u example-app, and only read-only subcommands.
_LIVE_SHELL_INJECTION_RE = re.compile(
    r"[|`$]|>>?|\$\(|\brm\b|\bchmod\b|\bchown\b|\bmv\b|\btee\b|\bsed\s+-i",
    re.IGNORECASE,
)
_LIVE_CD_PART_RE = re.compile(r"^cd\s+/var/www/example-app/?$", re.IGNORECASE)
_LIVE_SHELL_PART_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"^sudo\s+-u\s+example-app\s+-i$", re.IGNORECASE),
    re.compile(
        r"^sudo\s+-u\s+example-app(?:\s+-i)?(?:\s+--)?\s+pm2\s+status$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^sudo\s+-u\s+example-app(?:\s+-i)?(?:\s+--)?\s+pm2\s+monit$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^sudo\s+-u\s+example-app(?:\s+-i)?(?:\s+--)?\s+pm2\s+describe"
        r"(?:\s+[\w.@%\-]+)?$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^sudo\s+-u\s+example-app(?:\s+-i)?(?:\s+--)?\s+pm2\s+logs"
        r"(?:\s+[\w.@%\-]+)?"
        r"(?:\s+(?:--lines=\d+|--lines\s+\d+|-\d+|--nostream))*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^curl\s+(?:-[A-Za-z]+\s+)*https?://127\.0\.0\.1:8000/health$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^curl\s+(?:-[A-Za-z]+\s+)*https://example-app\.test/health$",
        re.IGNORECASE,
    ),
    re.compile(r"^git\s+status(?:\s+(?:--short|-sb|-s))*$", re.IGNORECASE),
    re.compile(
        r"^git\s+rev-parse(?:\s+(?:HEAD|--short|--verify))*(?:\s+HEAD)?$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^git\s+log(?:\s+(?:-\d+|-n\s*\d+|--oneline|--no-pager))*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^git\s+restore(?:\s+(?:--\s+)?(?!\.env\b)[^\s;|&]+)+$",
        re.IGNORECASE,
    ),
    re.compile(r"^bash\s+scripts/post_deploy_smoke\.sh$", re.IGNORECASE),
    re.compile(
        r"^bash\s+scripts/verify_ops_foundation\.sh(?:\s+--[\w-]+)*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^python(?:3)?\s+scripts/diagnose_celery_worker_fast\.py$",
        re.IGNORECASE,
    ),
    re.compile(r"^pwd$", re.IGNORECASE),
    re.compile(r"^df\s+-h$", re.IGNORECASE),
    re.compile(
        r"^ls(?:\s+-[a-zA-Z]+)*(?:\s+\.(?:/[^\s;|&]*)?)?$",
        re.IGNORECASE,
    ),
)
_LIVE_REDEPLOY_RE = re.compile(
    r"^(?:cd\s+/var/www/example-app/?\s*(?:&&|;)\s*)?"
    r"APPROVED_SHA=[0-9a-fA-F]{40}\s+"
    r"(?:ALLOW_DEPLOY_WITHOUT_BACKUP=true\s+)?"
    r"(?:DEPLOY_EXCEPTION_REASON=\S+\s+)?"
    r"(?:DEPLOY_EXCEPTION_UNTIL=\S+\s+)?"
    r"(?:SKIP_DEPLOY_BACKUP=true\s+)?"
    r"bash\s+scripts/redeploy\.sh$",
    re.IGNORECASE,
)

# Shell tokens that reference secret files — deny in any session context.
# Mirrors SECRET_FILE_BASENAME_RE semantics for command text: matches .env*
# and *credentials*.json when they appear as a token (not inside a word like
# `my.env` or `environment`, but yes inside quotes, paths, =assignments).
SHELL_SECRET_TOKEN_RE = re.compile(
    r"(?<![\w.-])(?:\.env(?:\.[\w.-]+)?|[\w.-]*credentials[\w.-]*\.json)"
    r"(?![\w.-])",
    re.IGNORECASE,
)

# Clear secret paste patterns for beforeSubmitPrompt (fail-open otherwise).
CLEAR_SECRET_PASTE_RE = re.compile(
    r"(?:SECRET_KEY|VERIFY_TOKEN|META_APP_SECRET|DATABASE_URL)\s*=\s*\S+"
    r"|sk-[A-Za-z0-9]{20,}"
    r"|AIza[0-9A-Za-z\-_]{20,}",
    re.IGNORECASE,
)

BASELINE_REL = Path(".github") / "quality-baseline.json"

# Governance self-protection surface (PATCH 2026-10-26). Write-ops or file
# edits landing on these paths are denied unless the owner has created
# integrity/UNLOCK (a manual, untracked maintenance flag) — that closes the
# "agent rewrites its own gates" bypass.
GOV_PATH_RE = re.compile(
    r"(?i)(?:\.devin[/\\]|\.cursor[/\\]hooks|integrity[/\\]|"
    r"quality-baseline\.json|scripts[/\\]git-hooks|"
    r"scripts[/\\]pre_push_gate\.py)"
)
# RESTRICTED class (owner-confirmed CHG-20261227): policy-layer files the
# agent may still touch, but every write needs an on-screen owner
# approve-click (decision "ask") instead of a UNLOCK window. TOP SECRET stays
# the GOV_PATH_RE/is_governance_path surface (deny without UNLOCK).
RESTRICTED_PATH_RE = re.compile(
    r"(?i)(?:\.cursor[/\\]rules(?:[/\\]|$)|(?:^|[/\\])AGENTS\.md$|"
    r"(?:^|[/\\])\.agent\.md$|(?:^|[/\\])\.cursorrules$)"
)
RESTRICTED_BASENAMES = frozenset({"agents.md", ".agent.md", ".cursorrules"})
FLAG_BASENAMES = frozenset({"unlock", "manifest.sha256"})
# `>` counts as a write-op only when it is a real redirect — arrows and
# comparisons in prose (`a -> b`, `x >= y`, `a => b`) are not redirects
# (over-deny learned 2026-12-31: `0.1.0 -> 0.2.2` in a commit message
# tripped the layer-1 governance scan).
GOV_WRITE_OP_RE = re.compile(
    r"(?i)(?:(?<![-=<])>>?|(?:^|[\s;&|])(?:rm|del|erase|mv|move|cp|copy|"
    r"tee|truncate|chmod|attrib|dd|install|mkdir|rmdir|rd|touch|"
    r"sed\s+-i|perl\s+-[pi]e|python3?\s+-c|py\s+-c|node\s+-e|ruby\s+-e|"
    r"new-item|ni\b|set-content|out-file|add-content|notepad)\b)"
)
PATCH_TARGET_RE = re.compile(
    r"^\*\*\*\s*(?:Update|Add|Delete)\s+File:\s*(\S+)", re.MULTILINE
)
PATCH_DELETE_RE = re.compile(
    r"^\*\*\*\s*Delete\s+File:\s*(\S+)", re.MULTILINE
)
# Null/fd redirects write nothing (`ls X 2>/dev/null`, `cmd 2>&1`, `> nul`)
# — stripping them before the layer-1 literal scan makes the deny
# verb-aware: read ops over governance tokens pass, while real redirect
# targets still die at the layer-2 resolved-path check or at layer-1 when
# a non-null redirect remains (follow-up backlog CHG-20261227).
_NOOP_REDIRECT_RE = re.compile(
    r"\d*(?:>>?|&>)\s*(?:/dev/null\b|nul\b|&\d)"
    # a `>` closed by a quote/backtick/paren/newline/EOL has no target — it
    # is prose (`<bot@x>` trailer, `a -> b` tail, inline-code `` `>` ``)
    # not a redirect
    r"|\d*(?:>>?|&>)(?=\s*[\"'`)\n]|$)",
    re.IGNORECASE,
)
# Tenant-scope ratchet baseline (tests/baseline-tenant-scope.json) —
# direction-gated like quality-baseline: file-tool writes may only shrink
# `sites` (resolved-site removal); growth whitelists real scope misses so
# it is denied. Shell writes get no direction check and deny outright
# (post-hardening P4, 2026-12-27 — supersedes the literal manifest-seal
# plan; sealing would have taxed every legit shrink with an UNLOCK window).
RATCHET_FILE_RE = re.compile(r"(?i)baseline-tenant-scope\.json")
GOV_UNLOCK_REL = Path("integrity") / "UNLOCK"
GOV_MANIFEST_REL = Path("integrity") / "manifest.sha256"

# Auto-chain spawn gate (W1c / R3 tier-2): `devin … --prompt-file` headless
# launches are authorized only by docs/changes/<id>-chain.json — the kill
# switch is the owner deleting/renaming that file, so the hook re-checks
# it on every spawn instead of trusting the chain's self-check.
DEVIN_PROMPT_FILE_RE = re.compile(
    r"(?i)\bdevin(?:\.exe)?(?=[\s\"'])[^|;&\n]*?"
    r"--prompt-file[\s\"',=]+[\"']?([^\s\"',)]+)"
)
# `--model swe-2-1-high` / `--model=swe-2-1-high` — a chain spawn missing
# the flag silently inherits the account default (Flash Medium ran the
# first P4 hop), so the gate requires it explicitly.
DEVIN_MODEL_ARG_RE = re.compile(r"--model(?:=|\s+)['\"]?([A-Za-z0-9._-]+)")


def chain_authorized_models(chain: dict) -> set[str]:
    """Models a chain contract authorizes: `model` plus every real entry
    of `model_fallback` (`"none"`/empty = no authorized degrade)."""
    allowed = {str(chain.get("model") or "swe-2-1-high")}
    for fb in chain.get("model_fallback") or []:
        fb_s = str(fb)
        if fb_s and fb_s != "none":
            allowed.add(fb_s)
    return allowed


def emit(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=True) + "\n")


def allow(**extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"permission": "allow"}
    out.update(extra)
    return out


def deny(user_message: str, agent_message: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "permission": "deny",
        "user_message": user_message,
    }
    if agent_message:
        out["agent_message"] = agent_message
    return out


def ask(user_message: str, agent_message: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "permission": "ask",
        "user_message": user_message,
    }
    if agent_message:
        out["agent_message"] = agent_message
    return out


def ask_strict(user_message: str, agent_message: str | None = None) -> dict[str, Any]:
    """RESTRICTED tier — a real owner approve-click, not the advisory
    approve+reason downgrade that plain ``ask`` gets in the Devin adapter."""
    out = ask(user_message, agent_message)
    out["strict"] = True
    return out


def read_stdin_json() -> dict[str, Any]:
    """Read the hook payload. Empty/malformed input is a HARD BLOCK (exit 2) —
    silently approving on garbage turned fail_closed hooks into fail-open.
    """
    raw = sys.stdin.read()
    data: Any = None
    if raw and str(raw).strip():
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = None
    if not isinstance(data, dict):
        emit(
            {
                "decision": "block",
                "permission": "deny",
                "continue": False,
                "reason": "governance hook: empty or malformed payload; "
                "blocking for safety (fail-closed).",
                "user_message": "governance hook: empty or malformed payload; "
                "blocking for safety (fail-closed).",
            }
        )
        sys.exit(2)
    return data


def normalize_path(path: str | None) -> str:
    if not path:
        return ""
    return path.replace("\\", "/").rstrip("/").lower()


def is_live_path(path: str | None) -> bool:
    norm = normalize_path(path)
    return any(marker in norm for marker in LIVE_MARKERS)


def is_local_path(path: str | None) -> bool:
    norm = normalize_path(path)
    return any(marker in norm for marker in LOCAL_MARKERS)


def session_is_live(payload: dict[str, Any]) -> bool:
    cwd = payload.get("cwd") or ""
    roots = payload.get("workspace_roots") or []
    if is_live_path(cwd):
        return True
    for root in roots:
        if is_live_path(str(root)):
            return True
    return False


def session_is_local(payload: dict[str, Any]) -> bool:
    if session_is_live(payload):
        return False
    cwd = payload.get("cwd") or ""
    roots = payload.get("workspace_roots") or []
    if is_local_path(cwd):
        return True
    for root in roots:
        if is_local_path(str(root)):
            return True
    # Default: treat unknown non-Live as Local (harder gates for DB name).
    return True


def is_secret_file(file_path: str | None) -> bool:
    if not file_path:
        return False
    # Separator-normalized basename: Path().name treats "\" literally on
    # POSIX, so Windows-style paths would skip the deny on Linux/macOS
    # runtimes (caught by integrity CI, 2026-12-31). Same normalization
    # already used at the patch-parser line below.
    name = Path(str(file_path).replace("\\", "/")).name
    return bool(SECRET_FILE_BASENAME_RE.match(name))


def references_secret_file(command: str) -> bool:
    return bool(SHELL_SECRET_TOKEN_RE.search(command or ""))


def command_targets_live(command: str, cwd: str | None) -> bool:
    if is_live_path(cwd):
        return True
    return "/var/www/example-app" in (command or "").replace("\\", "/")


def is_live_write_command(command: str) -> bool:
    return bool(LIVE_WRITE_RE.search(command or ""))


def is_bare_pm2(command: str) -> bool:
    """True when ANY `pm2` token lacks a preceding `sudo -u example-app` in its
    own command segment. `sudo -u example-app pm2 x && pm2 y` is bare (2nd call).
    """
    text = command or ""
    if not PM2_RE.search(text):
        return False
    for seg in re.split(r"&&|\|\||;|\|", text):
        lowered = seg.lower()
        for m in re.finditer(r"\bpm2\b", lowered):
            if "sudo -u example-app" not in lowered[: m.start()]:
                return True
    return False


def mentions_live_db(command: str) -> bool:
    return bool(LIVE_DB_RE.search(command or ""))


def is_git_commit_or_push(command: str) -> bool:
    return bool(
        re.search(r"(?:^|[\s;&|])git\s+(?:commit|push)\b", command or "", re.IGNORECASE)
    )


def _live_shell_part_allowed(part: str) -> bool:
    text = (part or "").strip()
    if not text:
        return False
    return any(pat.fullmatch(text) for pat in _LIVE_SHELL_PART_RES)


def is_live_shell_allowed(command: str) -> bool:
    """True when a Live-session command matches the read-only ops allowlist."""
    text = (command or "").strip()
    if not text or "\n" in text or "\r" in text:
        return False
    if _LIVE_SHELL_INJECTION_RE.search(text):
        return False
    parts = [p.strip() for p in re.split(r"\s*(?:&&|;)\s*", text) if p.strip()]
    if not parts:
        return False
    idx = 0
    if _LIVE_CD_PART_RE.fullmatch(parts[0]):
        idx = 1
        if idx >= len(parts):
            return True
    if idx >= len(parts):
        return False
    return all(_live_shell_part_allowed(part) for part in parts[idx:])


def is_live_redeploy_command(command: str) -> bool:
    """Owner-named APPROVED_SHA redeploy — ask, never silent allow."""
    text = (command or "").strip()
    if not text or "\n" in text or "\r" in text:
        return False
    if _LIVE_SHELL_INJECTION_RE.search(text):
        return False
    return bool(_LIVE_REDEPLOY_RE.fullmatch(text))


def _count_leaf_findings(obj: Any) -> int:
    """Count baseline finding entries (dict keys or list lengths under gate sections)."""
    if isinstance(obj, dict):
        if "counts" in obj and isinstance(obj["counts"], dict):
            return sum(int(v) for v in obj["counts"].values() if isinstance(v, (int, float)))
        if "paths" in obj and isinstance(obj["paths"], list):
            return len(obj["paths"])
        if "ids" in obj and isinstance(obj["ids"], list):
            return len(obj["ids"])
        if "advisories" in obj and isinstance(obj["advisories"], list):
            return len(obj["advisories"])
        if "keys" in obj and isinstance(obj["keys"], list):
            return len(obj["keys"])
        # Fallback: sum nested finding containers; ignore coverage floor here.
        total = 0
        for key, val in obj.items():
            if key == "coverage":
                continue
            total += _count_leaf_findings(val)
        return total
    if isinstance(obj, list):
        return len(obj)
    return 0


def baseline_raise_reason(old_text: str, new_text: str) -> str | None:
    """Return deny reason if new baseline raises counts or coverage floor."""
    try:
        old = json.loads(old_text) if old_text.strip() else {}
        new = json.loads(new_text) if new_text.strip() else {}
    except json.JSONDecodeError:
        return None

    old_cov = old.get("coverage") or {}
    new_cov = new.get("coverage") or {}
    old_floor = int(old_cov.get("floor_percent") or 0)
    new_floor = int(new_cov.get("floor_percent") or 0)
    if new_floor > old_floor:
        return (
            f"Denied: coverage.floor_percent raise {old_floor} → {new_floor} "
            "(freeze; never raise)."
        )

    # domain_floors is frozen for agent writes in BOTH directions — a raise
    # is a push-DoS (every push fails the floor), a lower is gate weakening.
    old_df = old_cov.get("domain_floors") or {}
    new_df = new_cov.get("domain_floors") or {}
    for key in sorted(set(old_df) | set(new_df)):
        old_v, new_v = old_df.get(key), new_df.get(key)
        if old_v == new_v:
            continue
        try:
            direction = "raise" if new_v > old_v else "lower"
        except TypeError:
            direction = "change"
        return (
            f"Denied: coverage.domain_floors.{key} {direction} "
            f"{old_v} → {new_v} (frozen both directions; owner edits only)."
        )

    # zero_line_files may only shrink — growth whitelists new zero-coverage
    # files and weakens the same gate the floors protect.
    old_zero = set(old_cov.get("zero_line_files") or [])
    added_zero = sorted(set(new_cov.get("zero_line_files") or []) - old_zero)
    if added_zero:
        return (
            f"Denied: coverage.zero_line_files grew {added_zero} "
            "(shrink only after green gate)."
        )

    # Every other coverage key (_defer, _note, future owner markers) is an
    # owner-only surface — the agent must not move its own ratchet markers.
    handled = {"floor_percent", "domain_floors", "zero_line_files"}
    for key in sorted((set(old_cov) | set(new_cov)) - handled):
        if old_cov.get(key) != new_cov.get(key):
            return (
                f"Denied: coverage.{key} is an owner-only marker "
                "(agent writes frozen)."
            )

    for section in sorted(set(list(old.keys()) + list(new.keys()))):
        if section == "coverage":
            continue
        old_n = _count_leaf_findings(old.get(section))
        new_n = _count_leaf_findings(new.get(section))
        if new_n > old_n:
            return (
                f"Denied: quality-baseline section '{section}' finding count "
                f"raised {old_n} → {new_n} (shrink only after green gate)."
            )
    return None


def is_ratchet_baseline_path(file_path: str | None) -> bool:
    if not file_path:
        return False
    return bool(RATCHET_FILE_RE.search(normalize_path(file_path)))


def ratchet_sites_growth_reason(old_text: str, new_text: str) -> str | None:
    """Deny reason when the tenant-scope baseline grows `sites` or moves
    any other key. Removing resolved sites shrinks the ratchet — allowed."""
    try:
        old = json.loads(old_text) if old_text.strip() else {}
        new = json.loads(new_text) if new_text.strip() else {}
    except json.JSONDecodeError:
        return None
    added = sorted(set(new.get("sites") or []) - set(old.get("sites") or []))
    if added:
        return (
            f"Denied: baseline-tenant-scope sites grew by {len(added)} "
            f"(first: {added[0][:80]}) — baseline additions whitelist real "
            "tenant-scope misses; owner review required."
        )
    for key in sorted(set(old) | set(new)):
        if key == "sites":
            continue
        if old.get(key) != new.get(key):
            return (
                f"Denied: baseline-tenant-scope.{key} is an owner-only "
                "marker — agent writes shrink `sites` only."
            )
    return None


def ratchet_write_blocked(command: str, root: Path | None, cwd: Path | None = None, roots: list | None = None) -> bool:
    """Shell write-op → tenant-scope ratchet baseline → deny. File tools
    are direction-gated (baseline_guard shrink-only); shell has no
    direction check, so any write verb or resolved target lands a deny —
    same reason quality-baseline sits on the TOP SECRET surface."""
    text = command or ""
    if (
        GOV_WRITE_OP_RE.search(_NOOP_REDIRECT_RE.sub(" ", text))
        and RATCHET_FILE_RE.search(text)
        and not unlock_active(root)
    ):
        return True
    base = cwd or root
    for _op, target in _write_targets(text):
        resolved = _resolve_write_target(target, base)
        if resolved is None:
            continue
        if unlock_active(root_covering(str(resolved), roots) or root):
            continue
        if is_ratchet_baseline_path(str(resolved)):
            return True
    return False


def is_quality_baseline_path(file_path: str | None) -> bool:
    if not file_path:
        return False
    norm = normalize_path(file_path)
    return norm.endswith("/.github/quality-baseline.json") or norm.endswith(
        "quality-baseline.json"
    )


def project_root_from_payload(payload: dict[str, Any]) -> Path | None:
    roots = payload.get("workspace_roots") or []
    if roots:
        return Path(str(roots[0]))
    cwd = payload.get("cwd")
    if cwd:
        return Path(str(cwd))
    return None


def load_baseline_text(root: Path | None) -> str:
    if root is None:
        return ""
    path = root / BASELINE_REL
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def unlock_active(root: Path | None) -> bool:
    """Owner maintenance flag — exists only while a human is servicing the
    governance layer. Agents cannot create it once the floor is active."""
    if root is None:
        return False
    try:
        return (Path(root) / GOV_UNLOCK_REL).is_file()
    except OSError:
        return False


def root_covering(file_path: str | None, roots: list | None) -> Path | None:
    """The workspace root containing file_path, else None.

    Callers fall back to the session root — that preserves the documented
    single-root / machine-global UNLOCK semantics for out-of-root targets
    (sibling repos outside workspace_roots still ride the session window).
    Multi-root workspaces get per-repo windows: a target under root B is
    governed by B's integrity/UNLOCK, not the session's (2026-12-31)."""
    norm = normalize_path(file_path)
    if not norm:
        return None
    for r in roots or []:
        rn = normalize_path(str(r)).rstrip("/")
        if rn and (norm == rn or norm.startswith(rn + "/")):
            return Path(str(r))
    return None


# Sibling-session clearance (2026-12-31): two agents on two repos sharing
# the governance kernel collided silently — a busy sibling declares itself
# through an untracked beacon, and writes under a busy sibling root drop
# to the ask tier (owner approve-click = clearance). Deny precedence is
# preserved: TOP SECRET denies run before any sibling ask.
AGENT_SESSION_REL = Path(".agent-session")
AGENT_SIBLINGS_REL = Path(".agent-siblings")
BEACON_TTL_SECONDS = 2700


def write_session_beacon(root: Path | None) -> None:
    """SessionStart/PostCompaction: (re)write <root>/.agent-session as the
    live-session beacon. OSError-guarded — beacon I/O must never break a
    verdict or a hook emission."""
    if root is None:
        return
    try:
        payload = {
            "started": datetime.now(timezone.utc).isoformat(),
            "pid": os.getpid(),
        }
        (Path(root) / AGENT_SESSION_REL).write_text(
            json.dumps(payload), encoding="utf-8"
        )
    except OSError:
        pass


def touch_session_beacon(root: Path | None) -> None:
    """Refresh beacon mtime on every gated call — busy means emitting."""
    if root is None:
        return
    try:
        os.utime(Path(root) / AGENT_SESSION_REL, None)
    except OSError:
        pass


def sibling_roots(root: Path | None) -> list[Path]:
    """Declared sibling roots from <root>/.agent-siblings — one root per
    line, '#' comments and blank lines skipped. Untracked machine-local
    file; the kit ships nothing so machine topology never enters git.
    Relative entries resolve against root."""
    out: list[Path] = []
    if root is None:
        return out
    try:
        text = (Path(root) / AGENT_SIBLINGS_REL).read_text(encoding="utf-8")
    except OSError:
        return out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        p = Path(line)
        out.append(p if p.is_absolute() else (Path(root) / p).resolve())
    return out


def sibling_busy_root(file_path: str | None, siblings: list | None) -> Path | None:
    """The declared sibling root containing file_path whose beacon is
    fresh (< BEACON_TTL_SECONDS), else None. Stale or absent beacons
    leave the target inert."""
    norm = normalize_path(file_path)
    if not norm:
        return None
    now = time.time()
    for sib in siblings or []:
        sn = normalize_path(str(sib)).rstrip("/")
        if not sn or not (norm == sn or norm.startswith(sn + "/")):
            continue
        try:
            mtime = (Path(sib) / AGENT_SESSION_REL).stat().st_mtime
        except OSError:
            continue
        if now - mtime < BEACON_TTL_SECONDS:
            return Path(sib)
    return None


def sibling_write_asked(command: str, root: Path | None, cwd: Path | None = None) -> Path | None:
    """Shell write-op whose resolved target sits under a declared sibling
    root with a live beacon -> that root. Same target-resolution loop as
    governance_write_blocked; callers run all deny tiers first."""
    siblings = sibling_roots(root)
    if not siblings:
        return None
    base = cwd or root
    for _op, target in _write_targets(command or ""):
        resolved = _resolve_write_target(target, base)
        if resolved is None:
            continue
        busy = sibling_busy_root(str(resolved), siblings)
        if busy is not None:
            return busy
    return None


def sibling_file_asked(file_path: str | None, root: Path | None) -> Path | None:
    """File-tool write target under a busy declared sibling -> that root."""
    return sibling_busy_root(file_path, sibling_roots(root))


# User-global agent config dirs (Devin plan files/extensions, Cursor
# user rules/hooks/config) — outside every governed root; the path floor
# must not seal them (over-deny learned 2026-12-30: C:\Users\<you>\.devin\
# plans\* denied in Code mode; ~/.cursor family added 2026-12-31).
_HOME_EXEMPT_PREFIXES = (
    normalize_path(str(Path.home())) + "/.devin/",
    normalize_path(str(Path.home())) + "/.cursor/",
)
# Layer-1 literal scans regex raw command text, so they need the textual
# form too: a command naming a home-prefixed path is exempt the same way
# (sibling/non-home surfaces still fire — the floor is surface-name-based).
_HOME_TOKEN_RE = re.compile(
    re.escape(normalize_path(str(Path.home()))).replace("/", r"[/\\]")
    + r"[^\s'\";&|]*",
    re.IGNORECASE,
)


def _home_exempt(abs_norm: str) -> bool:
    return bool(abs_norm) and any(
        abs_norm.startswith(pre) for pre in _HOME_EXEMPT_PREFIXES
    )


def is_governance_path(file_path: str | None, root: Path | None = None) -> bool:
    """True for paths under the protected surface: `.devin/`,
    `.cursor/hooks/`, `integrity/`. The quality baseline is deliberately NOT
    here — baseline_guard handles it (deny raise / allow shrink); the path
    floor only needs to stop its deletion, which is covered separately."""
    if not file_path:
        return False
    p = Path(str(file_path))
    rel = ""
    if root is not None:
        try:
            base = p if p.is_absolute() else Path(root) / p
            rel = normalize_path(os.path.relpath(str(base), str(root)))
        except (OSError, ValueError):
            rel = ""
    abs_norm = ""
    if root is not None:
        try:
            abs_norm = normalize_path(str(base))
        except (OSError, ValueError):
            abs_norm = ""
    if not rel:
        rel = normalize_path(str(file_path))
        if p.is_absolute() and not abs_norm:
            abs_norm = rel
    top = rel[2:] if rel.startswith("./") else rel
    # The "/…/" substring checks exist for absolute-path bypass — a full
    # path like <root>/.devin/x written when it cannot be relativized must
    # still deny, and the same surface sealed inside ANOTHER root (../…)
    # denies too: the floor is surface-name-based, not ownership-based.
    # Sole carve-out: the user-global Devin dir (Path.home()/.devin —
    # plan files, extensions) which sits outside every governed root.
    in_scope = not _home_exempt(abs_norm)
    return (
        top == ".devin"
        or top.startswith(".devin/")
        or top == ".cursor/hooks"
        or top.startswith(".cursor/hooks/")
        or top == "integrity"
        or top.startswith("integrity/")
        or top == "scripts/pre_push_gate.py"
        or top == "scripts/git-hooks"
        or top.startswith("scripts/git-hooks/")
        or (in_scope and "/.devin/" in rel)
        or (in_scope and "/.cursor/hooks/" in rel)
        or (in_scope and "/integrity/" in rel)
        or (in_scope and "/scripts/git-hooks/" in rel)
        or (in_scope and rel.endswith("/scripts/pre_push_gate.py"))
    )


def is_restricted_path(file_path: str | None, root: Path | None = None) -> bool:
    """RESTRICTED class surface: `.cursor/rules/` plus the root pointer files
    (`AGENTS.md`, `.agent.md`, `.cursorrules`). Writes ask the owner on
    screen — no UNLOCK needed; UNLOCK open still short-circuits via the
    blocked() wrapper. Sole carve-out (same as the TOP SECRET floor):
    `Path.home()/.cursor/` is user-personal config, not a governed
    surface — checked on the normalized absolute path."""
    if not file_path:
        return False
    p = Path(str(file_path))
    rel = ""
    if root is not None:
        try:
            base = p if p.is_absolute() else Path(root) / p
            rel = normalize_path(os.path.relpath(str(base), str(root)))
        except (OSError, ValueError):
            rel = ""
    abs_norm = ""
    if root is not None:
        try:
            abs_norm = normalize_path(str(base))
        except (OSError, ValueError):
            abs_norm = ""
    if not rel:
        rel = normalize_path(str(file_path))
        if p.is_absolute() and not abs_norm:
            abs_norm = rel
    top = rel[2:] if rel.startswith("./") else rel
    name = top.rsplit("/", 1)[-1].lower()
    in_scope = not _home_exempt(abs_norm)
    return (
        top == ".cursor/rules"
        or top.startswith(".cursor/rules/")
        or (in_scope and "/.cursor/rules/" in rel)
        or name in RESTRICTED_BASENAMES
    )


def patch_targets(text: str) -> list[str]:
    return [m.group(1) for m in PATCH_TARGET_RE.finditer(text or "")]


_SEGMENT_SPLIT_RE = re.compile(r"&&|\|\||[;&|]+")
_REDIR_TARGET_RE = re.compile(r"\d*(?:(?<![-=<])>>?|&>)\s*([^\s;&|<>]+)")
_OP_LINE_RE = re.compile(
    r"^(?:[A-Za-z_]\w*=\S+\s+)*(?:sudo\s+)?"
    r"(tee|cp|mv|copy|move|install|rm|del|erase|rmdir|rd|touch|mkdir|md|"
    r"ni|new-item|set-content|out-file|add-content|truncate|dd)\b(.*)",
    re.IGNORECASE,
)
_DELETE_OPS = frozenset({"rm", "del", "erase", "rmdir", "rd"})
_COPY_OPS = frozenset({"cp", "mv", "copy", "move", "install"})


def _write_targets(command: str) -> list[tuple[str, str]]:
    """Best-effort (op, target) pairs from a shell command — op is
    ``modify``/``create`` or ``delete``. Inline-code ops (``python -c``,
    ``node -e``, heredocs) are intentionally not parsed; the literal-token
    check in ``governance_write_blocked`` still covers paths embedded in
    them."""
    out: list[tuple[str, str]] = []
    for seg in _SEGMENT_SPLIT_RE.split(command or ""):
        seg = seg.strip()
        if not seg:
            continue
        for m in _REDIR_TARGET_RE.finditer(seg):
            out.append(("modify", m.group(1)))
        m = _OP_LINE_RE.match(seg)
        if not m:
            continue
        op, rest = m.group(1).lower(), m.group(2)
        toks = [t for t in rest.split() if t and not t.startswith("-")]
        if op == "dd":
            mm = re.search(r"(?:^|\s)of=([^\s]+)", rest)
            if mm:
                out.append(("modify", mm.group(1)))
            continue
        if not toks:
            continue
        if op in _DELETE_OPS:
            out.extend(("delete", t) for t in toks)
        else:
            # create/modify ops: the destination is the last positional arg
            out.append(("modify", toks[-1]))
    return out


def _resolve_write_target(target: str, cwd: Path | None) -> Path | None:
    t = (target or "").strip().strip("'\"")
    if not t or t.startswith("$") or t == "-":
        return None
    try:
        p = Path(t)
        if not p.is_absolute() and cwd is not None:
            p = cwd / p
        return p
    except (OSError, ValueError):
        return None


def devin_chain_spawn_blocked(command: str, root: Path | None) -> str | None:
    """`devin … --prompt-file <id>-next.md` → allow only when the matching
    docs/changes/<id>-chain.json exists and still authorizes a launch
    (result null, launches_used < max_launches). Everything else denies —
    the owner's kill switch (delete/rename chain.json) lands here, not in
    the spawned session's self-check. UNLOCK does not bypass this: the
    window is for sealed-file maintenance, not spawn authorization."""
    m = DEVIN_PROMPT_FILE_RE.search(command or "")
    if not m:
        return None
    if root is None:
        return "Denied: devin --prompt-file spawn — project root unknown."
    name = Path(m.group(1).replace("\\", "/")).name
    if not name.endswith("-next.md"):
        return (
            "Denied: devin --prompt-file spawn must target "
            "docs/changes/<id>-next.md (auto-chain prompt file) — ad-hoc "
            "headless spawns are not authorized."
        )
    plan_id = name[: -len("-next.md")]
    chain_path = root / "docs" / "changes" / f"{plan_id}-chain.json"
    if not chain_path.is_file():
        return (
            f"Denied: no docs/changes/{plan_id}-chain.json — auto-chain "
            "spawns need a live chain contract (kill switch = owner "
            "deletes/renames this file)."
        )
    try:
        chain = json.loads(chain_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return f"Denied: {plan_id}-chain.json unreadable — fail closed."
    if chain.get("result") is not None:
        return f"Denied: chain {plan_id} already closed (result set)."
    try:
        used = int(chain.get("launches_used") or 0)
        maxl = int(chain.get("max_launches") or 0)
    except (TypeError, ValueError):
        return f"Denied: {plan_id}-chain.json launch counters invalid — fail closed."
    if used >= maxl:
        return (
            f"Denied: chain {plan_id} launches_used={used} >= "
            f"max_launches={maxl}."
        )
    model_m = DEVIN_MODEL_ARG_RE.search(command or "")
    if not model_m:
        return (
            "Denied: devin --prompt-file spawn must pass --model "
            "<chain.json model | model_fallback entry> — the account "
            "default is never an authorized hop model."
        )
    allowed = chain_authorized_models(chain)
    actual = model_m.group(1)
    if actual not in allowed:
        return (
            f"Denied: --model {actual} is not in chain {plan_id} "
            f"authorized models {sorted(allowed)} — walk model_fallback "
            "through the launch probe first."
        )
    return None


def _under_root(p: Path, root: Path | None) -> bool:
    if root is None:
        return False
    try:
        return p.is_relative_to(root)
    except (OSError, ValueError):
        return False


def governance_write_blocked(command: str, root: Path | None, cwd: Path | None = None, roots: list | None = None) -> bool:
    """Shell write-op → TOP SECRET surface → deny. Two layers:
    (1) literal token match (covers inline-code strings), (2) resolved-path
    match — relative write targets resolved against the effective cwd
    (workdir-folded), so `workdir=integrity` + `echo>UNLOCK` dies the same
    way the literal form does. Bare-name UNLOCK/manifest.sha256 create/modify
    under the project root is denied even when the target isn't itself a
    governance path (closes the stdin_scan/interactive-shell hole); deleting
    UNLOCK stays allowed — the agent must be able to close windows.
    UNLOCK is per-root: a resolved target under another workspace root
    needs that root's window; out-of-root targets fall back to the session
    root (documented machine-global residual, 2026-12-31)."""
    text = command or ""
    scan = _HOME_TOKEN_RE.sub(" ", text)
    if (
        GOV_WRITE_OP_RE.search(_NOOP_REDIRECT_RE.sub(" ", scan))
        and GOV_PATH_RE.search(scan)
        and not unlock_active(root)
    ):
        return True
    base = cwd or root
    for op, target in _write_targets(text):
        resolved = _resolve_write_target(target, base)
        if resolved is None:
            continue
        if unlock_active(root_covering(str(resolved), roots) or root):
            continue
        if is_governance_path(str(resolved), root):
            if op == "delete" and resolved.name.lower() == "unlock":
                continue  # window close is the agent's job
            return True
        if (
            op != "delete"
            and resolved.name.lower() in FLAG_BASENAMES
            and _under_root(resolved, root)
        ):
            return True
    return False


def governance_write_restricted(command: str, root: Path | None, cwd: Path | None = None, roots: list | None = None) -> bool:
    """Shell write-op → RESTRICTED surface (`.cursor/rules/`, pointer files)
    → owner approve-click. Same resolved-path logic as the TOP SECRET floor."""
    text = command or ""
    scan = _HOME_TOKEN_RE.sub(" ", text)
    if (
        GOV_WRITE_OP_RE.search(_NOOP_REDIRECT_RE.sub(" ", scan))
        and RESTRICTED_PATH_RE.search(scan)
        and not unlock_active(root)
    ):
        return True
    base = cwd or root
    for _op, target in _write_targets(text):
        resolved = _resolve_write_target(target, base)
        if resolved is None:
            continue
        if unlock_active(root_covering(str(resolved), roots) or root):
            continue
        if is_restricted_path(str(resolved), root):
            return True
    return False


def governance_path_blocked(file_path: str | None, root: Path | None, roots: list | None = None) -> bool:
    if unlock_active(root_covering(file_path, roots) or root):
        return False
    return is_governance_path(file_path, root)


def restricted_path_blocked(file_path: str | None, root: Path | None, roots: list | None = None) -> bool:
    if unlock_active(root_covering(file_path, roots) or root):
        return False
    return is_restricted_path(file_path, root)
