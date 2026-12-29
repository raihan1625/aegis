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
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, NamedTuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import conftest  # noqa: E402

REPORTS = ROOT / 'quality-reports'
FORBID_SKIPS_ENV = 'AEGIS_FORBID_UNEXPECTED_SKIPS'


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


STEPS = [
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


def main() -> int:
    total = len(STEPS)
    print(
        f'pre-push gate: {total} steps (CI parity); a failure blocks the push',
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
