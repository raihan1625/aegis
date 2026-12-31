"""Executable genericization transform for the Aegis kit (CHG-20261229).

Aegis = mirone_governance_blueprint (verbatim MirOne mirror) + this
declared transform. The substitution/exemption tables below are the
machine-readable half of docs/genericization-map.md — keep them in sync.

Usage:
    python scripts/genericize.py --source <blueprint_root> --target . --check
        Exit 0 when transform(source) == target for every non-exempt file,
        resolved through the declared dispositions: RENAMES (target path
        re-mapped), MOVED_VERBATIM (target must exist under
        docs/rule-examples/ carrying MOVED_BANNER), DELETED_PATHS (target
        must be absent), and EDITORIAL_FILES (diff reported, not failed).
        Anything outside those dispositions prints as unexplained drift.
    python scripts/genericize.py --target . --apply --scope p2 [--dry-run]
        In-place pass: transform every non-exempt file under the scope
        prefixes and apply the scope's file/dir renames. Used for the P2
        surface edits (blueprint tree absent on this clone).
    python scripts/genericize.py --source <blueprint_root> --target . --apply
        Blueprint sync mode: write transform(source) files into target.

Ordering contract: PRE_SUBS run first so Class-B tokens that share the
`mirone-` prefix (e.g. pm2 process `mirone-app` → `example-app`) are not
eaten by the brand `mirone-` → `aegis-` sub; the case-preserving bare-word
net runs last for residual brand references.
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

# --- Guard subs: Class B tokens containing `mirone-` — must precede the
# brand `mirone-` → `aegis-` rule or they'd wrongly become `aegis-*`.
PRE_SUBS: tuple[tuple[str, str], ...] = (
    ("mirone-app", "example-app"),  # pm2 process name (Class B)
    # Deploy-identity `mirone-` assets the brand sub would wrongly send to
    # `aegis-*` (learned P3 — class confusion fixed editorially).
    ("mirone-socket.js", "example-app-socket.js"),
    ("nginx-mirone.conf", "nginx-example-app.conf"),
    ("mirone-woo-courier-bridge", "example-app-woo-courier-bridge"),
    ("mirone-woo-bridge", "example-app-woo-bridge"),
)

# --- Class A: brand tokens (product identity) -----------------------------
BRAND_SUBS: tuple[tuple[str, str], ...] = (
    ("mirone-", "aegis-"),
    ("MIRONE SESSION CONTEXT", "AEGIS SESSION CONTEXT"),
    ("MIRONE-SYNC", "AEGIS-SYNC"),
    ("MIRONE_HOOK_DEBUG", "AEGIS_HOOK_DEBUG"),
    ("MIRONE_SESSIONS_DB", "AEGIS_SESSIONS_DB"),
    ("MIRONE_PYTHON", "AEGIS_PYTHON"),
    ("MIRONE_FORBID_UNEXPECTED_SKIPS", "AEGIS_FORBID_UNEXPECTED_SKIPS"),
    ("mirone-hook-debug.jsonl", "aegis-hook-debug.jsonl"),
)

# --- Class B: deployment placeholders (consumer parameterization) ---------
# Both escaped (JSON / python-source `\\`) and single-backslash path forms
# are listed; the escaped forms must precede their single-backslash twins.
DEPLOY_SUBS: tuple[tuple[str, str], ...] = (
    ("/var/www/mirone", "/var/www/example-app"),
    ("E:\\\\Project-1", "E:\\\\example-app"),
    ("e:\\\\project-1", "e:\\\\example-app"),
    ("f:\\\\project-1", "f:\\\\example-app"),
    ("E:\\Project-1", "E:\\example-app"),
    ("E:/Project-1", "E:/example-app"),
    ("e:/project-1", "e:/example-app"),
    ("e:\\project-1", "e:\\example-app"),
    ("f:/project-1", "f:/example-app"),
    ("f:\\project-1", "f:\\example-app"),
    ("mirone_ai_db", "example_app_db"),
    ("mirone_pgvector_db", "example_app_pgvector_db"),
    ("mironeadmin", "example_app_admin"),
    ("mirone_local", "example_app_local"),
    ("mirone\\.online", "example-app\\.test"),  # regex text
    ("mirone.online", "example-app.test"),
    ("sudo\\s+-u\\s+mirone", "sudo\\s+-u\\s+example-app"),  # regex text
    ("sudo -u mirone", "sudo -u example-app"),
    ("user mirone", "user example-app"),  # "run pm2 as user mirone"
    ("as mirone", "as example-app"),  # "redeploy as mirone"
    ("pm2_as_mirone", "pm2_as_example_app"),  # case/fixture identifiers
    ("PM2_AS_MIRONE_RE", "PM2_AS_APP_RE"),
    # Deploy-identity forms the bare net either misses (`_` defeats \b) or
    # misclassifies as kit brand (learned P3 — these were editorial fixes).
    ("whoami)\" != \"mirone\"", "whoami)\" != \"example-app\""),
    ("as `mirone`", "as `example-app`"),
    ("user `mirone`", "user `example-app`"),
    ("`mirone` daemon", "`example-app` daemon"),
    ("MirOne post-deploy", "example-app post-deploy"),
    ("mirone_pgdata", "example_app_pgdata"),
    ("mirone_pg16_rehearsal", "example_app_pg16_rehearsal"),
    ("mirone_smoke_", "example_app_smoke_"),
    ("MIRONE_RELEASE_ID", "EXAMPLE_APP_RELEASE_ID"),
    ("MIRONE_READ_ONLY", "EXAMPLE_APP_READ_ONLY"),
    ("mirone_source", "example_app_source"),
    ("mirone_oms", "example_app_oms"),
    ("mirone_service_lead", "example_app_service_lead"),
    ("wp-json/mirone/", "wp-json/example-app/"),
)

# --- Shipped reply-language default + identity residual (packaging) -----
# MirOne/blueprint keep the upstream owner's বাংলা লিপি reply contract as
# canonical (it is the real preference there); the kit ships a mirror-owner
# flexible default — no hardcoded language, so nothing leaks into
# un-parameterized installs (learned 2026-12-31 demo install; the install
# skill §2 pins a fixed contract only when the owner asks). Full-sentence
# literals only, so rule-examples doctrine text elsewhere is untouched.
# `mirone_governance_blueprint` survives the bare net (underscores defeat
# \b) — map it to a neutral name.
LANG_SUBS: tuple[tuple[str, str], ...] = (
    (
        "Agent prose (analysis, status, plans, handoff) is written in "
        "**বাংলা লিপি** — never romanized Banglish; owner may type "
        "Banglish. Code, commands, paths, identifiers stay English.",
        "Agent prose (analysis, status, plans, handoff) mirrors the "
        "owner's language. Code, commands, paths, identifiers stay "
        "English.",
    ),
    (
        "- **Bengali script (বাংলা লিপি), never romanized Banglish** — "
        "analysis,\n  status, plans, discussion, and handoff prose in "
        "actual Bengali script.\n  Owner may write Banglish; agent "
        "reads it fine and replies in বাংলা লিপি.",
        "- **Mirror the owner's language** — analysis, status, plans,\n"
        "  discussion, and handoff prose follow the language the owner\n"
        "  writes in. A fixed contract (e.g. one script only) is an\n"
        "  install-time pin, not the kit default.",
    ),
    ("বাংলা লিপি reply contract", "the reply-language contract"),
    (
        "verify-first, Bengali reasoning, senior-level framing",
        "verify-first, mirrors the owner's language, senior-level "
        "framing",
    ),
    ("mirone_governance_blueprint/", "governance-blueprint/"),
)

# Case-preserving bare-word net for residual brand references left after
# the ordered subs above (`mirone`→`aegis`, `MirOne`→`Aegis`,
# `MIRONE`→`AEGIS`). Never touches identifiers (`pm2_as_mirone`-style are
# handled by explicit subs; `_` defeats \b).
BARE_MIRONE_RE = re.compile(r"\b(mirone|MirOne|MIRONE)\b")


def _bare_sub(match: re.Match[str]) -> str:
    word = match.group(0)
    if word.isupper():
        return "AEGIS"
    if word[0].isupper():
        return "Aegis"
    return "aegis"


# --- Exemptions (verbatim, never transformed) ------------------------------
EXEMPT_PATHS: tuple[str, ...] = (
    "docs/ops/agent-ops-risk-register.md",
    "AUDIT-2026-10-26.md",
    "reference/",
    ".github/quality-baseline.mirone-example.json",
    "NOTICE",
    "docs/board/",
    "docs/founder/",
    "docs/roadmap.md",
    "docs/provenance.md",
    "docs/extraction-map.md",
    "docs/alignment-contract.md",
    "docs/disproof-strategy.md",
    "docs/genericization-map.md",
    "docs/changes/CHG-20261229-genericization-plan.md",
    # Relocated verbatim worked-examples (P3) — banner/PII edits only.
    "docs/rule-examples/",
    "scripts/genericize.py",  # the transform must not transform itself
)

# Files whose remaining diffs are declared editorial blocks (map E1–E13 plus
# the P2/P3 editorial decisions recorded in the plan anchor — PII removal,
# product-name placeholder fixes, dead-link pruning, rule-examples path
# updates). Keyed by SOURCE rel path; reported as expected, not drift.
EDITORIAL_FILES: tuple[str, ...] = (
    ".cursorrules",
    "README-INSTALL.md",
    "SECURITY.md",
    "environment.example.yaml",
    ".github/workflows/pytest.yml",
    "scripts/redeploy.sh",
    "scripts/post_deploy_smoke.sh",
    "docs/cursorrules-live-ops.md",
    # P3 editorial: rule-examples relocation + reference-stack note.
    "AGENTS.md",
    ".agent.md",
    ".cursor/rules/mirone-short-command.mdc",
    # P3 editorial: `C:\Users\ABC` -> `C:\Users\<you>` machine-path placeholder.
    ".cursor/rules/mirone-phase-lifecycle.mdc",
    # P3 editorial: skill titles name the deployed product, not the kit brand.
    ".cursor/skills/mirone-live-incident/SKILL.md",
    ".cursor/skills/mirone-live-redeploy/SKILL.md",
    # Same title fix applied in the sealed .devin/ twins (UNLOCK 2026-12-29).
    ".devin/skills/mirone-live-incident/SKILL.md",
    ".devin/skills/mirone-live-redeploy/SKILL.md",
    # P2 editorial: C6 fixture inlined (testdata/fake_ws runtime cwd).
    ".cursor/hooks/run_matrix.py",
    # P3 editorial: PII removal + rule-examples refs + non-shipped doc links.
    "docs/advisor-truth-doctrine.md",
    "docs/domain-ownership.md",
    "docs/enterprise-change-workflow.md",
    "docs/incident-runbook.md",
    "docs/owner-collab-doctrine.md",
    # P7a editorial: upstream privileged-flag name -> generic placeholder.
    "docs/system-feature-control-workflow.md",
    # Blueprint copy is a verbatim mirror of MirOne's app baseline; aegis
    # ships a small generic starter instead — declared divergence.
    ".github/quality-baseline.json",
)

# Source rel -> target rel for files relocated verbatim (plus the declared
# worked-example banner, MOVED_BANNER) instead of transformed. The moved
# copies live under the exempt `docs/rule-examples/` tree.
MOVED_VERBATIM: dict[str, str] = {
    ".cursor/rules/architecture-roadmap.mdc": "docs/rule-examples/architecture-roadmap.mdc",
    ".cursor/rules/celery-queues.mdc": "docs/rule-examples/celery-queues.mdc",
    ".cursor/rules/domain-boundaries.mdc": "docs/rule-examples/domain-boundaries.mdc",
    ".cursor/rules/feature-gates.mdc": "docs/rule-examples/feature-gates.mdc",
    ".cursor/rules/frontend-delivery.mdc": "docs/rule-examples/frontend-delivery.mdc",
    ".cursor/rules/merchant-language-core.mdc": "docs/rule-examples/merchant-language-core.mdc",
    ".cursor/rules/meta-webhook-security.mdc": "docs/rule-examples/meta-webhook-security.mdc",
    ".cursor/rules/payment-idempotency.mdc": "docs/rule-examples/payment-idempotency.mdc",
    "docs/architecture-roadmap.md": "docs/rule-examples/architecture-roadmap.md",
    "docs/domain-boundary-map.md": "docs/rule-examples/domain-boundary-map.md",
}

# Banner marker every moved-verbatim file must carry (both the .mdc rule
# banner and the .md companion-doc variant start with this prefix).
MOVED_BANNER = "> **Worked example — reference deployment"

# Source files deliberately absent from the target (declared deletions).
DELETED_PATHS: tuple[str, ...] = (
    # P2: C6 matrix case builds the event inline pointing at testdata/fake_ws;
    # the old fixture carried a real machine path.
    ".cursor/hooks/testdata/devin_session_fake_ws.json",
)

# --- Phase scopes (map §Per-file disposition) ------------------------------
SCOPES: dict[str, tuple[str, ...]] = {
    "p2": (
        ".cursor/hooks/",
        ".devin/",
        "scripts/pre_push_gate.py",
        "scripts/git-hooks/",
    ),
    "p3": (
        ".cursor/rules/",
        ".cursor/skills/",
        "AGENTS.md",
        ".agent.md",
        ".cursorrules",
        "docs/",
        "README-INSTALL.md",
        ".github/workflows/",
        "environment.example.yaml",
        "SECURITY.md",
        "scripts/redeploy.sh",
        "scripts/post_deploy_smoke.sh",
    ),
}

# File/dir renames per scope — name and content move in lockstep (same
# commit) per the anchor invariant.
RENAMES: dict[str, tuple[tuple[str, str], ...]] = {
    "p2": (
        (
            ".cursor/hooks/testdata/shell_allow_pm2_as_mirone.json",
            ".cursor/hooks/testdata/shell_allow_pm2_as_example_app.json",
        ),
        (
            ".cursor/hooks/testdata/shell_deny_local_mirone_ai_db.json",
            ".cursor/hooks/testdata/shell_deny_local_example_app_db.json",
        ),
        (".devin/skills/mirone-evidence-pack", ".devin/skills/aegis-evidence-pack"),
        (".devin/skills/mirone-live-incident", ".devin/skills/aegis-live-incident"),
        (".devin/skills/mirone-live-redeploy", ".devin/skills/aegis-live-redeploy"),
        (".devin/skills/mirone-plan-complete", ".devin/skills/aegis-plan-complete"),
    ),
    "p3": (
        (
            ".cursor/rules/mirone-agent-security.mdc",
            ".cursor/rules/aegis-agent-security.mdc",
        ),
        (
            ".cursor/rules/mirone-enterprise-change.mdc",
            ".cursor/rules/aegis-enterprise-change.mdc",
        ),
        (
            ".cursor/rules/mirone-short-command.mdc",
            ".cursor/rules/aegis-short-command.mdc",
        ),
        (
            ".cursor/rules/mirone-phase-lifecycle.mdc",
            ".cursor/rules/aegis-phase-lifecycle.mdc",
        ),
        (
            ".cursor/skills/mirone-evidence-pack",
            ".cursor/skills/aegis-evidence-pack",
        ),
        (
            ".cursor/skills/mirone-live-incident",
            ".cursor/skills/aegis-live-incident",
        ),
        (
            ".cursor/skills/mirone-live-redeploy",
            ".cursor/skills/aegis-live-redeploy",
        ),
        (
            ".cursor/skills/mirone-plan-complete",
            ".cursor/skills/aegis-plan-complete",
        ),
    ),
}

TEXT_SUFFIXES = {".py", ".md", ".mdc", ".json", ".yml", ".yaml", ".sh", ".txt", ""}


def _is_exempt(rel: str) -> bool:
    return any(rel == e or rel.startswith(e) for e in EXEMPT_PATHS)


def _is_editorial(rel: str) -> bool:
    return any(rel == e or rel.startswith(e) for e in EDITORIAL_FILES)


def _in_scope(rel: str, prefixes: tuple[str, ...]) -> bool:
    return any(rel == p or rel.startswith(p) for p in prefixes)


def _target_rel(rel: str) -> str:
    """Resolve a source rel path through declared file/dir renames."""
    for scope_pairs in RENAMES.values():
        for old, new in scope_pairs:
            if rel == old:
                return new
            if rel.startswith(old.rstrip("/") + "/"):
                return new + rel[len(old):]
    return MOVED_VERBATIM.get(rel, rel)


def transform(text: str) -> str:
    for old, new in PRE_SUBS + BRAND_SUBS + DEPLOY_SUBS + LANG_SUBS:
        text = text.replace(old, new)
    return BARE_MIRONE_RE.sub(_bare_sub, text)


# Runtime basenames the diff must never see — volatile state, not shipped
# content: .agent-session beacons are (re)stamped by hook runs (fresh
# pid/timestamp every session), so any two copies always differ.
RUNTIME_BASENAMES = frozenset({".agent-session"})


def _iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if (
            p.is_file()
            and ".git" not in p.parts
            and "__pycache__" not in p.parts
            and p.name not in RUNTIME_BASENAMES
        ):
            yield p


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _write(path: Path, text: str) -> None:
    # newline="" keeps LF bytes — the integrity manifest hashes raw bytes
    # and must never see CRLF translation on a Windows worktree.
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def check(source: Path, target: Path) -> int:
    drift: list[str] = []
    editorial: list[str] = []
    renamed: list[str] = []
    moved: list[str] = []
    deleted: list[str] = []
    checked = 0
    for src in _iter_files(source):
        rel = src.relative_to(source).as_posix()
        if _is_exempt(rel) or src.suffix not in TEXT_SUFFIXES:
            continue
        checked += 1
        if rel in DELETED_PATHS:
            if (target / rel).exists():
                drift.append(f"{rel}: declared-deleted but still present")
            else:
                deleted.append(rel)
            continue
        tgt_rel = _target_rel(rel)
        if rel in MOVED_VERBATIM:
            dst = target / tgt_rel
            if not dst.exists():
                drift.append(f"{rel}: moved target {tgt_rel} missing")
            elif MOVED_BANNER not in _read(dst):
                drift.append(f"{rel}: {tgt_rel} lacks the worked-example banner")
            else:
                moved.append(rel)
            continue
        try:
            want = transform(_read(src))
            got = _read(target / tgt_rel)
        except OSError as exc:
            drift.append(f"{rel}: unreadable ({exc})")
            continue
        if want == got:
            if tgt_rel != rel:
                renamed.append(rel)
            continue
        label = f"{rel} -> {tgt_rel}" if tgt_rel != rel else rel
        (editorial if _is_editorial(rel) else drift).append(label)
    for rel in editorial:
        print(f"EDITORIAL  {rel}")
    for rel in drift:
        print(f"DRIFT      {rel}")
        try:
            diff = difflib.unified_diff(
                transform(_read(source / rel.split(" -> ")[0])).splitlines(),
                _read(target / _target_rel(rel.split(" -> ")[0])).splitlines(),
                f"transform(blueprint)/{rel}", f"aegis/{rel}", lineterm="", n=2,
            )
            for line in list(diff)[:40]:
                print(f"           {line}")
        except OSError:
            pass
    print(
        f"\n{checked} files checked: {len(drift)} unexplained drift, "
        f"{len(editorial)} declared-editorial, {len(renamed)} renamed-verified, "
        f"{len(moved)} moved-verbatim, {len(deleted)} declared-deleted"
    )
    return 1 if drift else 0


def _apply_renames(target: Path, scope: str, dry_run: bool) -> int:
    count = 0
    for old_rel, new_rel in RENAMES.get(scope, ()):
        src, dst = target / old_rel, target / new_rel
        if not src.exists() or dst.exists():
            continue
        count += 1
        print(f"{'WOULD-RENAME' if dry_run else 'RENAME'}  {old_rel} -> {new_rel}")
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dst)
    return count


def apply_transform(
    target: Path, scope: str, dry_run: bool, source: Path | None, diff: bool = False
) -> int:
    wrote = 0
    prefixes = SCOPES[scope]
    if source is not None:
        candidates = (
            (src, src.relative_to(source).as_posix(), _read(src))
            for src in _iter_files(source)
        )
    else:
        candidates = (
            (p, p.relative_to(target).as_posix(), _read(p))
            for p in _iter_files(target)
        )
    for src_path, rel, old_text in candidates:
        if _is_exempt(rel) or src_path.suffix not in TEXT_SUFFIXES:
            continue
        if source is None and not _in_scope(rel, prefixes):
            continue
        new_text = transform(old_text)
        if new_text == old_text:
            continue
        wrote += 1
        print(f"{'WOULD-WRITE' if dry_run else 'WROTE'} {rel}")
        if dry_run and diff:
            for line in list(
                difflib.unified_diff(
                    old_text.splitlines(), new_text.splitlines(),
                    f"a/{rel}", f"b/{rel}", lineterm="", n=2,
                )
            )[:60]:
                print(f"           {line}")
        if not dry_run:
            dst = (target / rel) if source is not None else src_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            _write(dst, new_text)
    renamed = _apply_renames(target, scope, dry_run)
    print(f"\n{wrote} files {'would change' if dry_run else 'written'}, "
          f"{renamed} renames")
    return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", type=Path, help="blueprint mirror root")
    ap.add_argument("--target", type=Path, default=Path("."), help="aegis repo root")
    ap.add_argument("--check", action="store_true", help="verify transform(source)==target")
    ap.add_argument("--apply", action="store_true", help="write transformed files")
    ap.add_argument(
        "--scope",
        choices=sorted(SCOPES),
        default="p2",
        help="phase scope for --apply (default: p2)",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="with --apply: preview changes without writing",
    )
    ap.add_argument(
        "--diff",
        action="store_true",
        help="with --apply --dry-run: print per-file unified diffs",
    )
    args = ap.parse_args()
    if args.check:
        if args.source is None:
            ap.error("--check needs --source <blueprint_root>")
        return check(args.source, args.target)
    if args.apply:
        if args.source is None and args.scope not in SCOPES:
            ap.error("in-place --apply needs a known --scope")
        return apply_transform(
            args.target, args.scope, args.dry_run, args.source, args.diff
        )
    ap.error("pass --check or --apply")


if __name__ == "__main__":
    raise SystemExit(main())
