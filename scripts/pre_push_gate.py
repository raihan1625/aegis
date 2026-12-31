#!/usr/bin/env python
"""Mandatory local pre-push gate — CI-parity ladder plus the full test suite.

Runs the same ``tests.conftest`` check_* gates the GitHub Actions pytest
workflow runs (``.github/workflows/pytest.yml``), in workflow order, then the
full ``tests/`` suite with JUnit + coverage evidence exactly like CI. Wired to
``git push`` through ``scripts/git-hooks/pre-push``; enable once per clone:

    git config core.hooksPath scripts/git-hooks

Every step must exit 0 — a failure blocks the push. There is no bypass flag;
``git push --no-verify`` and weakening the hook are forbidden by
``.cursor/rules/aegis-short-command.mdc``. Interpreter selection lives in the
hook (``AEGIS_PYTHON`` → ``venv/`` → ``.venv/`` → ``python``); run this script
with the project interpreter.

``check_local_migration_state`` is a local-only addition the pre-push rules
require: it fails closed when a push adds migrations while ``example_app_local`` is
unreachable or behind the repo head. The workflow's shell-syntax and exec-mode
steps re-validate tracked files that do not change per commit; they stay
CI-only, and ``tests/test_pre_push_gate_contract.py`` locks the same property
for the hook itself.

Two run modes, selected by the presence of ``tests/conftest.py``. On a
consumer repo that ported ``reference/tests-conftest.py`` the full CI-parity
ladder runs. On the Aegis kit repo itself — and on consumer clones before
they port conftest — the kit ladder runs instead: hook/config JSON parse,
the hook behavior matrix, the integrity manifest verify, UNLOCK-absent,
and the blueprint->kit drift ratchet. Kit mode exists because the kit repo
has no ``tests/`` package; arming ``core.hooksPath`` there previously hit an
ImportError, which is also what a consumer without conftest would see
(register row: kit clone never ran its own shipped gate).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, NamedTuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

class _MissingConftest:
    """Attribute placeholder so the consumer STEPS table can be built even
    when ``tests/conftest.py`` was never ported — every entry fails closed."""

    def __getattr__(self, name: str) -> Callable[[], int]:
        def _missing() -> int:
            print(f'{name}: tests/conftest.py not ported — kit mode active')
            return 1

        return _missing


if (ROOT / 'tests' / 'conftest.py').is_file():
    from tests import conftest  # noqa: E402
else:
    conftest = _MissingConftest()  # noqa: E402

REPORTS = ROOT / 'quality-reports'
FORBID_SKIPS_ENV = 'AEGIS_FORBID_UNEXPECTED_SKIPS'
BLUEPRINT_ROOT_ENV = 'AEGIS_BLUEPRINT_ROOT'
EXPECT_DRIFT_ENV = 'AEGIS_EXPECT_DRIFT'
DRIFT_FILE = ROOT / 'scripts' / 'genericize.expected-drift'
DEFAULT_BLUEPRINT_ROOT = Path('E:/Project-1/mirone_governance_blueprint')


def _pip_check() -> int:
    try:
        proc = subprocess.run(
            [sys.executable, '-m', 'pip', 'check'],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=180,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f'pip check: {exc}')
        return 1
    if proc.returncode == 0:
        print('pip check: no broken requirements')
        return 0
    print(((proc.stdout or '') + (proc.stderr or '')).strip()[-2000:])
    return 1


def pytest_command() -> list[str]:
    """Full-suite argv mirroring the workflow's "Run pytest" step."""
    return [
        sys.executable,
        '-B',
        '-m',
        'pytest',
        'tests/',
        '--ignore=venv',
        '--ignore=.venv',
        '--ignore-glob=**/venv/**',
        '--ignore-glob=**/.venv/**',
        f'--junitxml={REPORTS / "junit.xml"}',
        '--cov=app',
        f'--cov-report=xml:{REPORTS / "coverage.xml"}',
        '--cov-report=term',
    ]


def pytest_env() -> dict[str, str]:
    """Suite env mirroring the workflow's pytest step."""
    return {**os.environ, FORBID_SKIPS_ENV: '1'}


def _full_pytest() -> int:
    REPORTS.mkdir(exist_ok=True)
    for name in ('junit.xml', 'coverage.xml'):
        (REPORTS / name).unlink(missing_ok=True)
    try:
        proc = subprocess.run(
            pytest_command(), cwd=ROOT, env=pytest_env(), check=False
        )
    except OSError as exc:
        print(f'pytest: {exc}')
        return 1
    return proc.returncode


class Step(NamedTuple):
    name: str
    label: str
    run: Callable[[], int]


def _json_lint() -> int:
    names = [
        '.devin/hooks.v1.json',
        '.devin/config.json',
        '.cursor/hooks.json',
        '.github/quality-baseline.json',
    ]
    for rel in names:
        try:
            json.loads((ROOT / rel).read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            print(f'json lint: {rel}: {exc}')
            return 1
    print(f'json lint: {len(names)} config files parse')
    return 0


def _run_matrix() -> int:
    script = ROOT / '.cursor' / 'hooks' / 'run_matrix.py'
    if not script.is_file():
        print('run_matrix: .cursor/hooks/run_matrix.py missing')
        return 1
    proc = subprocess.run(
        [sys.executable, str(script)], cwd=ROOT, check=False
    )
    return proc.returncode


def _manifest_verify() -> int:
    manifest = ROOT / 'integrity' / 'manifest.sha256'
    if not manifest.is_file():
        print('manifest: integrity/manifest.sha256 missing')
        return 1
    failures: list[str] = []
    checked = 0
    for line in manifest.read_text(
        encoding='utf-8', errors='replace'
    ).splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            print(f'manifest: malformed line: {line[:60]!r}')
            return 1
        want, rel = parts[0].lower(), parts[1].lstrip('* ').strip()
        try:
            got = hashlib.sha256(
                (ROOT / rel).read_bytes().replace(b'\r\n', b'\n')
            ).hexdigest()
        except OSError:
            failures.append(f'{rel} missing')
            continue
        if got != want:
            failures.append(f'{rel} drifted')
        checked += 1
    if failures:
        print('manifest: ' + '; '.join(failures))
        return 1
    print(f'manifest: {checked} seals verified')
    return 0


def _unlock_absent() -> int:
    if (ROOT / 'integrity' / 'UNLOCK').exists():
        print('unlock: integrity/UNLOCK present — maintenance window open')
        return 1
    print('unlock: window closed')
    return 0


def _expected_drift() -> int:
    raw = os.environ.get(EXPECT_DRIFT_ENV)
    if raw is not None:
        try:
            return max(0, int(raw))
        except ValueError:
            print(f'genericize: bad {EXPECT_DRIFT_ENV}={raw!r}; using file')
    try:
        return max(0, int(DRIFT_FILE.read_text(encoding='utf-8').strip()))
    except (OSError, ValueError):
        return 0


def _genericize_check() -> int:
    script = ROOT / 'scripts' / 'genericize.py'
    if not script.is_file():
        print('genericize: scripts/genericize.py not present — SKIP')
        return 0
    candidates = []
    env_root = os.environ.get(BLUEPRINT_ROOT_ENV)
    if env_root:
        candidates.append(Path(env_root))
    candidates.append(DEFAULT_BLUEPRINT_ROOT)
    source = next(
        (p for p in candidates if (p / '.cursor' / 'hooks').is_dir()),
        None,
    )
    if source is None:
        print('genericize: no blueprint root reachable — SKIP')
        return 0
    proc = subprocess.run(
        [
            sys.executable,
            str(script),
            '--source',
            str(source),
            '--target',
            str(ROOT),
            '--check',
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=300,
        check=False,
    )
    out = (proc.stdout or '') + (proc.stderr or '')
    match = re.search(r'(\d+) unexplained drift', out)
    if match is None:
        print(out.strip()[-3000:])
        print('genericize: no drift summary in output — FAIL')
        return proc.returncode or 1
    count = int(match.group(1))
    expected = _expected_drift()
    lines = out.strip().splitlines()
    print(f'genericize: {lines[-1] if lines else ""}')
    if count > expected:
        print(
            f'genericize: {count} unexplained drift > expected {expected} '
            f'({DRIFT_FILE.name} / {EXPECT_DRIFT_ENV}) — FAIL'
        )
        return 1
    if count < expected:
        print(
            f'genericize: {count} < expected {expected} — '
            f'ratchet {DRIFT_FILE.name} down'
        )
    return 0


KIT_STEPS = [
    Step('json_lint', 'hook/config JSON parse', _json_lint),
    Step('run_matrix', 'hook behavior matrix', _run_matrix),
    Step('manifest_verify', 'integrity manifest', _manifest_verify),
    Step('unlock_absent', 'UNLOCK window closed', _unlock_absent),
    Step(
        'genericize_check',
        'blueprint drift ratchet',
        _genericize_check,
    ),
]


CONSUMER_STEPS = [
    Step('pip_check', 'dependency consistency (pip check)', _pip_check),
    Step(
        'check_pip_audit',
        'audit Python dependencies (pip-audit)',
        conftest.check_pip_audit,
    ),
    Step(
        'check_integrity_manifest',
        'governance integrity manifest',
        conftest.check_integrity_manifest,
    ),
    Step('check_ruff_lint', 'ruff lint', conftest.check_ruff_lint),
    Step('check_ruff_format', 'ruff format', conftest.check_ruff_format),
    Step('check_bandit', 'bandit', conftest.check_bandit),
    Step('check_typed_boundary', 'typed boundary', conftest.check_typed_boundary),
    Step('check_tenant_scope', 'tenant scope ratchet', conftest.check_tenant_scope),
    Step(
        'check_migration_contract',
        'migration contract',
        conftest.check_migration_contract,
    ),
    Step(
        'check_local_migration_state',
        'local migration state (pre-push only)',
        conftest.check_local_migration_state,
    ),
    Step(
        'check_npm_audit',
        'audit Node dependencies (npm audit)',
        conftest.check_npm_audit,
    ),
    Step(
        'check_tailwind_drift',
        'tailwind css drift',
        conftest.check_tailwind_drift,
    ),
    Step(
        'check_static_asset_version_bump',
        'static asset cache-buster (pre-push only)',
        conftest.check_static_asset_version_bump,
    ),
    Step(
        'check_rule_payload_size',
        'always-on rule payload size (pre-push only)',
        conftest.check_rule_payload_size,
    ),
    Step(
        'check_skill_parity',
        'runtime skill parity (pre-push only)',
        conftest.check_skill_parity,
    ),
    Step(
        'check_anchor_consistency',
        'plan anchor push-state (pre-push only)',
        conftest.check_anchor_consistency,
    ),
    Step('pytest', 'full pytest suite', _full_pytest),
    Step(
        'check_coverage_evidence',
        'coverage evidence',
        conftest.check_coverage_evidence,
    ),
    Step(
        'check_diff_coverage',
        'diff coverage floor (vs origin/main)',
        conftest.check_diff_coverage,
    ),
]

HAS_CONFTEST = not isinstance(conftest, _MissingConftest)
STEPS = CONSUMER_STEPS if HAS_CONFTEST else KIT_STEPS


def main() -> int:
    total = len(STEPS)
    mode = 'CI parity' if HAS_CONFTEST else 'kit'
    print(
        f'pre-push gate [{mode}]: {total} steps; a failure blocks the push',
        flush=True,
    )
    started = time.monotonic()
    for index, step in enumerate(STEPS, 1):
        banner = f'[{index}/{total}] {step.label}'
        print(f'\n=== {banner} ' + '=' * max(0, 70 - len(banner)), flush=True)
        step_start = time.monotonic()
        status = step.run()
        elapsed = int(time.monotonic() - step_start)
        if status:
            print(
                f'=== {banner} — FAIL ({elapsed}s); push blocked ===',
                flush=True,
            )
            return status
        print(f'=== {banner} — PASS ({elapsed}s) ===', flush=True)
    print(
        f'\npre-push gate: all {total} steps PASS '
        f'in {int(time.monotonic() - started)}s',
        flush=True,
    )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
