#!/usr/bin/env python3
"""Cross-repo governance sync verifier.

Runs the post-sync checklist across the three governance copies — MirOne
canonical, the blueprint mirror, and this aegis kit — as one verdict.
Each row reports OK / FAIL / SKIP (SKIP = prerequisite absent on this
machine: missing root, missing matrix script, blueprint not a git repo).
Exit 0 only when every applicable row is OK, and prints "SYNC LANDED".

Checks per root: hook matrix run (expected case counts pinned via
--expect-matrix), integrity/manifest.sha256 verify (EOL-independent,
mirroring the conftest seal check), integrity/UNLOCK absent, sealed-surface
git tree clean, and the .agent-siblings declaration + .agent-session
beacon state. The aegis section also runs genericize --check for
blueprint->aegis drift.

Usage (from the aegis repo root):
    python scripts/sync_check.py \
        --expect-matrix mirone=150 --expect-matrix blueprint=147 \
        --expect-matrix aegis=153
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
import time
from pathlib import Path

AEGIS_ROOT = Path(__file__).resolve().parents[1]

# Sealed surfaces (aegis-agent-security.mdc TOP SECRET class) — tracked
# edits there must never appear as uncommitted dirt outside an UNLOCK
# window (which is itself a separate row).
SEALED_PREFIXES = (".devin/", ".cursor/hooks/", "integrity/", "scripts/git-hooks/")
SEALED_FILES = (
    ".cursor/hooks.json",
    ".github/quality-baseline.json",
    "scripts/pre_push_gate.py",
)
# Runtime-written files under integrity/ that are not sync artifacts.
SEALED_RUNTIME = {
    "unlock",
    "gate-events.jsonl",
    "restricted-ops.log",
    "seen-tools.txt",
}

DRIFT_RE = re.compile(r"(\d+) unexplained drift")
MATRIX_RE = re.compile(r"All (\d+) cases passed")
BEACON_TTL_SECONDS = 45 * 60


def row(status: str, label: str, detail: str = "") -> int:
    suffix = f"  {detail}" if detail else ""
    print(f"  {status:<4} {label:<24}{suffix}")
    return 1 if status == "FAIL" else 0


def run(cmd: list[str], cwd: Path, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, cwd=str(cwd), capture_output=True, text=True,
        timeout=timeout, check=False,
    )


def check_matrix(root: Path, expected: int | None) -> int:
    script = root / ".cursor" / "hooks" / "run_matrix.py"
    if not script.is_file():
        return row("SKIP", "matrix", "run_matrix.py absent")
    try:
        proc = run([sys.executable, str(script)], cwd=root)
    except subprocess.TimeoutExpired:
        return row("FAIL", "matrix", "timed out")
    match = MATRIX_RE.search(proc.stdout)
    count = int(match.group(1)) if match else None
    if proc.returncode != 0 or count is None:
        tail = "\n".join(proc.stdout.strip().splitlines()[-5:])
        return row("FAIL", "matrix", f"rc={proc.returncode}\n{tail}")
    if expected is not None and count != expected:
        return row("FAIL", "matrix", f"{count} cases passed, expected {expected}")
    want = f" (expected {expected})" if expected is not None else ""
    return row("OK", "matrix", f"All {count} cases passed{want}")


def check_manifest(root: Path) -> int:
    manifest = root / "integrity" / "manifest.sha256"
    if not manifest.is_file():
        return row("FAIL", "manifest", "integrity/manifest.sha256 missing")
    failures: list[str] = []
    checked = 0
    for line in manifest.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            return row("FAIL", "manifest", f"malformed line: {line[:60]!r}")
        want, rel = parts[0].lower(), parts[1].lstrip("* ").strip()
        target = root / rel
        try:
            got = hashlib.sha256(
                target.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
        except OSError:
            failures.append(f"{rel} missing")
            continue
        if got != want:
            failures.append(f"{rel} drifted")
        checked += 1
    if failures:
        return row("FAIL", "manifest", "; ".join(failures))
    return row("OK", "manifest", f"{checked} seals verified")


def check_unlock(root: Path) -> int:
    if not (root / "integrity").is_dir():
        return row("SKIP", "unlock-absent", "no integrity/ dir")
    if (root / "integrity" / "UNLOCK").exists():
        return row("FAIL", "unlock-absent", "integrity/UNLOCK present — window open")
    return row("OK", "unlock-absent")


def _is_sealed(rel: str) -> bool:
    if rel.startswith(SEALED_PREFIXES) or rel in SEALED_FILES:
        if Path(rel).name.lower() in SEALED_RUNTIME:
            return False
        return True
    return False


def check_sealed_clean(root: Path) -> int:
    if not (root / ".git").exists():
        return row("SKIP", "sealed-clean", "not a git worktree")
    try:
        proc = run(["git", "-C", str(root), "status", "--porcelain"], cwd=root, timeout=60)
    except subprocess.TimeoutExpired:
        return row("FAIL", "sealed-clean", "git status timed out")
    if proc.returncode != 0:
        return row("FAIL", "sealed-clean", f"git status rc={proc.returncode}")
    dirty = []
    for line in proc.stdout.splitlines():
        rel = line[3:].strip().strip('"') if len(line) > 3 else ""
        if " -> " in rel:
            rel = rel.split(" -> ", 1)[1]
        if rel and _is_sealed(rel.replace("\\", "/")):
            dirty.append(f"{line[:2].strip()} {rel}")
    if dirty:
        return row("FAIL", "sealed-clean", "; ".join(dirty))
    return row("OK", "sealed-clean")


def check_beacon_siblings(root: Path, applicable: bool = True) -> int:
    if not applicable:
        return row("SKIP", "siblings", "kit ships no machine paths")
    sib = root / ".agent-siblings"
    if not sib.is_file():
        return row("FAIL", "siblings", ".agent-siblings missing")
    missing = []
    declared = []
    for line in sib.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        declared.append(line)
        if not Path(line).is_dir():
            missing.append(line)
    if missing:
        return row("FAIL", "siblings", f"declared roots absent: {missing}")
    beacon = root / ".agent-session"
    note = ""
    if beacon.exists():
        age = int(time.time() - beacon.stat().st_mtime)
        state = "fresh" if age < BEACON_TTL_SECONDS else "stale"
        note = f"; .agent-session {state} ({age}s)"
    return row("OK", "siblings", f"{len(declared)} root(s) declared{note}")


def check_genericize(blueprint: Path, aegis: Path, expect_drift: int) -> int:
    script = aegis / "scripts" / "genericize.py"
    if not script.is_file():
        return row("SKIP", "genericize", "scripts/genericize.py absent")
    if not blueprint.is_dir():
        return row("SKIP", "genericize", "blueprint root absent")
    try:
        proc = run(
            [
                sys.executable, str(script),
                "--source", str(blueprint),
                "--target", str(aegis),
                "--check",
            ],
            cwd=aegis,
        )
    except subprocess.TimeoutExpired:
        return row("FAIL", "genericize", "timed out")
    match = DRIFT_RE.search(proc.stdout)
    if match is None:
        tail = "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-5:])
        return row("FAIL", "genericize", f"no drift summary\n{tail}")
    drift = int(match.group(1))
    if drift != expect_drift:
        return row("FAIL", "genericize", f"{drift} unexplained drift, expected {expect_drift}")
    return row("OK", "genericize", f"{drift} unexplained drift")


def section(name: str, root: Path | None, expect_matrix: int | None,
            siblings_applicable: bool, genericize: tuple[Path, int] | None) -> int:
    print(f"\n{name}  {root if root else '(root absent)'}")
    if root is None or not root.is_dir():
        fails = 0
        for label in ("matrix", "manifest", "unlock-absent", "sealed-clean", "siblings"):
            fails += row("SKIP", label, "root absent")
        if genericize:
            fails += row("SKIP", "genericize", "root absent")
        return fails
    fails = 0
    fails += check_matrix(root, expect_matrix)
    fails += check_manifest(root)
    fails += check_unlock(root)
    fails += check_sealed_clean(root)
    fails += check_beacon_siblings(root, siblings_applicable)
    if genericize:
        fails += check_genericize(genericize[0], root, genericize[1])
    return fails


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mirone-root", type=Path, default=Path("E:/Project-1"))
    ap.add_argument("--blueprint-root", type=Path, default=None,
                    help="default: <mirone-root>/mirone_governance_blueprint")
    ap.add_argument("--aegis-root", type=Path, default=AEGIS_ROOT)
    ap.add_argument("--expect-matrix", action="append", default=[],
                    metavar="SECTION=COUNT",
                    help="expected 'All N cases passed' per section "
                         "(mirone/blueprint/aegis); repeatable")
    ap.add_argument("--expect-drift", type=int, default=None,
                    help="expected unexplained-drift count from "
                         "genericize --check (default: "
                         "scripts/genericize.expected-drift, else 0)")
    args = ap.parse_args()

    expected: dict[str, int] = {}
    for item in args.expect_matrix:
        name, _, value = item.partition("=")
        if not value.isdigit() or name.strip().lower() not in {
            "mirone", "blueprint", "aegis",
        }:
            ap.error(f"bad --expect-matrix {item!r} (want mirone|blueprint|aegis=N)")
        expected[name.strip().lower()] = int(value)

    mirone = args.mirone_root
    blueprint = args.blueprint_root or (mirone / "mirone_governance_blueprint")
    aegis = args.aegis_root

    expect_drift = args.expect_drift
    if expect_drift is None:
        try:
            expect_drift = max(0, int(
                (aegis / "scripts" / "genericize.expected-drift")
                .read_text(encoding="utf-8").strip()))
        except (OSError, ValueError):
            expect_drift = 0

    fails = 0
    fails += section("MIRONE", mirone, expected.get("mirone"), True, None)
    fails += section("BLUEPRINT", blueprint, expected.get("blueprint"), False, None)
    fails += section("AEGIS", aegis, expected.get("aegis"), True,
                     (blueprint, expect_drift))

    if fails:
        print(f"\nSYNC NOT LANDED — {fails} failing row(s)")
        return 1
    print("\nSYNC LANDED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
