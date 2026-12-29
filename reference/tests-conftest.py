"""CI quality gates and shared pytest hooks.

The workflow calls the ``check_*`` functions. They read
``.github/quality-baseline.json`` and fail when a new violation appears.
Legacy findings stay in that file. ``coverage.floor_percent`` is the Local-measured
floor (never raised to hide regressions); coverage evidence fails below that floor.
``coverage.zero_line_files`` records the files currently measured at 0% lines; a
file outside that set dropping to zero fails the gate, so concentration can only
shrink (floor raises stay owner-manual).
``coverage.domain_floors`` records per-domain line floors measured the same way;
a domain below its floor fails the gate (absent or empty = off).

``write_quality_baseline`` rewrites the artifact from the current tree. Run it
only when the owner accepts today's findings as the new legacy set.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import pytest

from tests.domain_registry import DOMAINS, MODULE_DOMAIN

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = ROOT / '.github' / 'quality-baseline.json'
REPORTS = ROOT / 'quality-reports'
BOUNDARY_PREFIXES = ('app.services', 'app.tasks')
_ANSI = re.compile(r'\x1b\[[0-9;]*m')
_UNEXPECTED_SKIPS: list[str] = []


def pytest_configure(config):
    config.addinivalue_line(
        'markers', 'unit: in-process test with no database or network'
    )
    config.addinivalue_line('markers', 'integration: test that needs Postgres or Redis')
    config.addinivalue_line(
        'markers',
        'external_contract: test that locks a provider or script contract',
    )
    # xdist workers own a private _UNEXPECTED_SKIPS list. Aliasing it into
    # workeroutput ships every skip back to the controller at workerfinished,
    # so MIRONE_FORBID_UNEXPECTED_SKIPS keeps failing under `-n` too.
    workeroutput = getattr(config, 'workeroutput', None)
    if workeroutput is not None:
        workeroutput['unexpected_skips'] = _UNEXPECTED_SKIPS


def pytest_testnodedown(node, error):
    output = getattr(node, 'workeroutput', None) or {}
    for line in output.get('unexpected_skips') or ():
        if line not in _UNEXPECTED_SKIPS:
            _UNEXPECTED_SKIPS.append(line)


@pytest.fixture(scope='session')
def repo_root():
    return ROOT


@pytest.fixture(autouse=True)
def _block_outbound_ops_alerts(monkeypatch):
    """Keep ops alerts in-process during tests.

    The alert pipeline (handler -> dedupe -> fingerprint -> severity) still
    runs end-to-end; only the real outbound transports (Telegram POST and
    SMTP send) are replaced. A test that verifies alert behavior patches
    these same seams (or ``send_ops_alert``) itself, so intent is preserved.
    """
    from app.services import admin_service, ops_alert_service

    monkeypatch.setattr(
        admin_service,
        'assign_task_to_telegram_bot',
        lambda *_args, **_kwargs: False,
    )
    monkeypatch.setattr(
        ops_alert_service,
        '_send_alert_email',
        lambda *_args, **_kwargs: None,
    )


def _remember_skip(nodeid, report):
    if any(item.startswith(f'{nodeid}:') for item in _UNEXPECTED_SKIPS):
        return
    reason = ''
    longrepr = getattr(report, 'longrepr', None)
    if isinstance(longrepr, tuple) and len(longrepr) >= 3:
        reason = str(longrepr[2])
    elif longrepr is not None:
        reason = str(longrepr).splitlines()[0][:300]
    _UNEXPECTED_SKIPS.append(f'{nodeid}: {reason}'.rstrip())


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.skipped and report.when in {'setup', 'call'}:
        _remember_skip(item.nodeid, report)


def pytest_collectreport(report):
    if report.skipped:
        _remember_skip(report.nodeid or '<collection>', report)


def pytest_collection_finish(session):
    findings = collect_utcnow()
    if findings:
        raise pytest.UsageError(
            'utcnow ratchet — use app.utils.bd_time.utc_now():\n  '
            + '\n  '.join(findings[:40])
        )


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    if os.environ.get('MIRONE_FORBID_UNEXPECTED_SKIPS') != '1':
        return
    if _UNEXPECTED_SKIPS and session.exitstatus == 0 and exitstatus == 0:
        session.exitstatus = 1


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    if os.environ.get('MIRONE_FORBID_UNEXPECTED_SKIPS') != '1' or not _UNEXPECTED_SKIPS:
        return
    terminalreporter.write_sep('=', 'unexpected skips')
    for line in _UNEXPECTED_SKIPS:
        terminalreporter.write_line(line)
    terminalreporter.write_line(
        'MIRONE_FORBID_UNEXPECTED_SKIPS=1 and this run skipped tests.',
    )


def _run(cmd, timeout):
    return subprocess.run(
        cmd,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=timeout,
        check=False,
        env={**os.environ, 'NO_COLOR': '1', 'RUFF_NO_CACHE': '1'},
    )


def _rel(path):
    candidate = Path(path)
    try:
        candidate = candidate.resolve().relative_to(ROOT)
    except (OSError, ValueError):
        candidate = Path(path)
    return candidate.as_posix()


def _baseline():
    try:
        data = json.loads(BASELINE_PATH.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f'quality baseline is unreadable: {exc}') from exc
    if data.get('version') != 1:
        raise RuntimeError('quality baseline version is not 1')
    return data


def _tool_error(name, proc):
    detail = (proc.stderr or proc.stdout or '').strip()
    return RuntimeError(f'{name} failed with exit {proc.returncode}: {detail[-2000:]}')


def _fail_new_counts(label, current, allowed):
    fresh = []
    for key in sorted(current):
        previous = int(allowed.get(key, 0))
        if current[key] > previous:
            fresh.append(f'{key} ({current[key]} > {previous})')
    if not fresh:
        print(f'{label}: no new findings')
        return 0
    print(f'{label}: {len(fresh)} new finding keys')
    for line in fresh[:40]:
        print(line)
    if len(fresh) > 40:
        print(f'... {len(fresh) - 40} more')
    return 1


def _fail_new_names(label, current, allowed):
    fresh = sorted(current - allowed)
    if not fresh:
        print(f'{label}: no new findings')
        return 0
    print(f'{label}: {len(fresh)} new findings')
    for line in fresh[:40]:
        print(line)
    if len(fresh) > 40:
        print(f'... {len(fresh) - 40} more')
    return 1


def _json_from_output(proc, name):
    text = proc.stdout or ''
    starts = [index for index in (text.find('{'), text.find('[')) if index >= 0]
    if not starts:
        raise _tool_error(name, proc)
    return json.loads(text[min(starts) :])


def _guard(fn):
    try:
        return fn()
    except (
        OSError,
        RuntimeError,
        subprocess.TimeoutExpired,
        json.JSONDecodeError,
        SyntaxError,
        UnicodeError,
    ) as exc:
        print(exc)
        return 1


_AUDIT_RETRY_ATTEMPTS = 3
_AUDIT_RETRY_DELAY = 5


def _audit_with_retry(name, collect):
    for attempt in range(_AUDIT_RETRY_ATTEMPTS):
        try:
            return collect()
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            if attempt + 1 == _AUDIT_RETRY_ATTEMPTS:
                raise
            print(f'{name}: attempt {attempt + 1} failed ({str(exc)[:160]}); retrying')
            time.sleep(_AUDIT_RETRY_DELAY)
    raise RuntimeError(f'{name}: audit produced no result')


def collect_ruff_lint():
    proc = _run(
        [
            sys.executable,
            '-m',
            'ruff',
            'check',
            'app',
            'tests',
            '--isolated',
            '--target-version',
            'py312',
            '--output-format',
            'json',
            '--color',
            'never',
            '--no-cache',
        ],
        timeout=180,
    )
    if proc.returncode not in {0, 1}:
        raise _tool_error('ruff check', proc)
    if proc.returncode == 1 and not (proc.stdout or '').strip():
        raise _tool_error('ruff check', proc)
    counts = Counter()
    for item in (
        _json_from_output(proc, 'ruff check') if (proc.stdout or '').strip() else []
    ):
        path = _rel(item['filename'])
        code = item.get('code') or item.get('name') or 'UNKNOWN'
        message = item.get('message') or ''
        if code == 'F811':
            # F811 embeds the original binding's line number in the message;
            # drop it so inserts above a bankrupted finding stop minting a
            # false "new" key on an unchanged violation.
            message = re.sub(r' from line \d+', '', message)
        counts[f'{path}|{code}|{message}'] += 1
    return dict(counts)


def collect_ruff_format():
    proc = _run(
        [
            sys.executable,
            '-m',
            'ruff',
            'format',
            '--check',
            'app',
            'tests',
            '--isolated',
            '--target-version',
            'py312',
            '--config',
            "format.quote-style = 'single'",
            '--output-format',
            'concise',
            '--color',
            'never',
            '--no-cache',
        ],
        timeout=180,
    )
    if proc.returncode not in {0, 1}:
        raise _tool_error('ruff format', proc)
    paths = []
    for raw in (proc.stdout or '').splitlines():
        line = _ANSI.sub('', raw).strip()
        match = re.match(r'^(?P<path>.+):\d+:\d+: unformatted:', line)
        if match:
            paths.append(_rel(match.group('path')))
    return sorted(set(paths))


def check_ruff_lint():
    def run():
        return _fail_new_counts(
            'ruff', collect_ruff_lint(), _baseline()['ruff_lint']['counts']
        )

    return _guard(run)


def check_ruff_format():
    def run():
        current = set(collect_ruff_format())
        allowed = set(_baseline()['ruff_format']['paths'])
        return _fail_new_names('ruff format', current, allowed)

    return _guard(run)


def _bandit_fingerprint(item):
    lines = []
    for line in (item.get('code') or '').splitlines():
        parts = line.strip().split(None, 1)
        if parts and parts[0].isdigit():
            lines.append(parts[1] if len(parts) > 1 else '')
        else:
            lines.append(line.strip())
    digest = hashlib.sha256('\n'.join(lines).strip().encode()).hexdigest()[:16]
    return f'{_rel(item["filename"])}|{item["test_id"]}|{digest}'


def collect_bandit():
    proc = _run(
        [
            sys.executable,
            '-m',
            'bandit',
            '-r',
            'app',
            '-ll',
            '-ii',
            '-f',
            'json',
            '-q',
        ],
        timeout=180,
    )
    if proc.returncode not in {0, 1}:
        raise _tool_error('bandit', proc)
    payload = _json_from_output(proc, 'bandit')
    counts = Counter(_bandit_fingerprint(item) for item in payload.get('results') or [])
    return dict(counts)


def check_bandit():
    def run():
        return _fail_new_counts(
            'bandit', collect_bandit(), _baseline()['bandit']['counts']
        )

    return _guard(run)


def _module_file(module):
    relative = Path(*module.split('.'))
    direct = ROOT / relative.with_suffix('.py')
    if direct.is_file():
        return direct
    package = ROOT / relative / '__init__.py'
    if package.is_file():
        return package
    return None


def _signature_typed(fn):
    args = fn.args
    named = [*args.posonlyargs, *args.args, *args.kwonlyargs]
    for index, arg in enumerate(named):
        if index == 0 and arg.arg in {'self', 'cls'}:
            continue
        if arg.annotation is None:
            return False
    if args.vararg is not None and args.vararg.annotation is None:
        return False
    if args.kwarg is not None and args.kwarg.annotation is None:
        return False
    return fn.returns is not None


def _class_gaps(module, cls):
    gaps = []
    seen = set()
    for stmt in cls.body:
        if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if stmt.name.startswith('_') and stmt.name != '__init__':
            continue
        if stmt.name in seen:
            continue
        seen.add(stmt.name)
        if not _signature_typed(stmt):
            gaps.append(f'{module}:{cls.name}.{stmt.name}')
    return gaps


def _reexport(stmt, name):
    if isinstance(stmt, ast.ImportFrom) and stmt.module and not stmt.level:
        for alias in stmt.names:
            if alias.name != '*' and (alias.asname or alias.name) == name:
                return stmt.module, alias.name
    if isinstance(stmt, ast.Assign):
        for target in stmt.targets:
            if (
                isinstance(target, ast.Name)
                and target.id == name
                and isinstance(stmt.value, ast.Name)
            ):
                return None, stmt.value.id
    if (
        isinstance(stmt, ast.AnnAssign)
        and isinstance(stmt.target, ast.Name)
        and stmt.target.id == name
        and isinstance(stmt.value, ast.Name)
    ):
        return None, stmt.value.id
    return None


def _is_data_binding(stmt, name):
    """Constants and containers are not callable boundaries."""
    if isinstance(stmt, ast.Assign):
        targets = stmt.targets
        value = stmt.value
    elif isinstance(stmt, ast.AnnAssign):
        targets = [stmt.target]
        value = stmt.value
    else:
        return False
    owns = any(isinstance(target, ast.Name) and target.id == name for target in targets)
    if not owns:
        return False
    return not isinstance(value, (ast.Lambda, ast.Name))


def _public_callable_gaps(module, cache):
    if module not in cache:
        path = _module_file(module)
        if path is None:
            cache[module] = None
        else:
            cache[module] = ast.parse(path.read_text(encoding='utf-8'))
    tree = cache[module]
    if tree is None:
        return [f'unresolved:{module}']
    gaps = []
    for stmt in tree.body:
        if isinstance(
            stmt, (ast.FunctionDef, ast.AsyncFunctionDef)
        ) and not stmt.name.startswith('_'):
            if not _signature_typed(stmt):
                gaps.append(f'{module}:{stmt.name}')
        elif isinstance(stmt, ast.ClassDef) and not stmt.name.startswith('_'):
            gaps.extend(_class_gaps(module, stmt))
    return gaps


def _untyped_keys(module, name, seen, cache):
    token = (module, name)
    if token in seen:
        return [f'unresolved:{module}:{name}']
    seen.add(token)
    if module not in cache:
        path = _module_file(module)
        if path is None:
            cache[module] = None
        else:
            cache[module] = ast.parse(path.read_text(encoding='utf-8'))
    tree = cache[module]
    if tree is None:
        return [f'unresolved:{module}:{name}']
    for stmt in tree.body:
        if (
            isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
            and stmt.name == name
        ):
            if _signature_typed(stmt):
                return []
            return [f'{module}:{name}']
        if isinstance(stmt, ast.ClassDef) and stmt.name == name:
            return _class_gaps(module, stmt)
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id == name
                    and isinstance(stmt.value, ast.Lambda)
                ):
                    return [f'{module}:{name}']
        exported = _reexport(stmt, name)
        if exported is not None:
            next_module, next_name = exported
            if next_module is None:
                return _untyped_keys(module, next_name, seen, cache)
            return _untyped_keys(next_module, next_name, seen, cache)
        if _is_data_binding(stmt, name):
            return []
    submodule = f'{module}.{name}'
    if _module_file(submodule) is not None:
        return _public_callable_gaps(submodule, cache)
    return [f'unresolved:{module}:{name}']


def _boundary_module(module):
    return module in {'app.services', 'app.tasks'} or module.startswith(
        ('app.services.', 'app.tasks.'),
    )


def collect_untyped_boundaries():
    keys = []
    seen_imports = set()
    cache = {}
    for path in sorted((ROOT / 'app' / 'routes').glob('*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
                continue
            if not _boundary_module(node.module):
                continue
            for alias in node.names:
                if alias.name == '*':
                    keys.append(f'unresolved:{node.module}:*')
                    continue
                token = (node.module, alias.name)
                if token in seen_imports:
                    continue
                seen_imports.add(token)
                keys.extend(_untyped_keys(node.module, alias.name, set(), cache))
    return sorted(set(keys))


def check_typed_boundary():
    def run():
        current = set(collect_untyped_boundaries())
        allowed = set(_baseline()['typed_boundary']['untyped'])
        return _fail_new_names('typed boundary', current, allowed)

    return _guard(run)


# --- tenant-scope ratchet (CHG-20261213-agent-trust-hardening P2) ------------
#
# Flags NEW query callsites on `user_id`-keyed models that do not constrain
# `user_id` in the same statement (or in a follow-up `.filter` on the assigned
# variable). Legacy sites live in ``tests/baseline-tenant-scope.json`` — NOT
# in the governance-locked quality baseline. ``db.session.get`` /
# ``get_or_404`` primary-key lookups are exempt (ownership is verified
# separately); anything else unscoped is a candidate cross-tenant leak.

_TENANT_SCOPE_BASELINE = ROOT / 'tests' / 'baseline-tenant-scope.json'
_SCOPE_EXEMPT_METHODS = {'get', 'get_or_404', 'first_or_404'}
_SCOPE_STMT_TYPES = (
    ast.Expr,
    ast.Assign,
    ast.AnnAssign,
    ast.AugAssign,
    ast.Return,
    ast.Assert,
    ast.Raise,
    ast.Delete,
)


def _tenant_models():
    names = set()
    for path in sorted((ROOT / 'app' / 'models').glob('*.py')):
        try:
            tree = ast.parse(path.read_text(encoding='utf-8'))
        except (OSError, SyntaxError, UnicodeError):
            continue
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            for stmt in node.body:
                if isinstance(stmt, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == 'user_id' for t in stmt.targets
                ):
                    names.add(node.name)
                    break
                if (
                    isinstance(stmt, ast.AnnAssign)
                    and isinstance(stmt.target, ast.Name)
                    and stmt.target.id == 'user_id'
                ):
                    names.add(node.name)
                    break
    return names


def _mentions_user_id(node):
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and sub.id == 'user_id':
            return True
        if isinstance(sub, ast.Attribute) and sub.attr == 'user_id':
            return True
        if isinstance(sub, ast.keyword) and sub.arg == 'user_id':
            return True
    return False


def _tenant_query_models(node, models):
    found = set()
    for sub in ast.walk(node):
        if (
            isinstance(sub, ast.Attribute)
            and sub.attr == 'query'
            and isinstance(sub.value, ast.Name)
            and sub.value.id in models
        ):
            found.add(sub.value.id)
        elif (
            isinstance(sub, ast.Call)
            and isinstance(sub.func, ast.Attribute)
            and sub.func.attr == 'query'
            and sub.args
            and isinstance(sub.args[0], ast.Name)
            and sub.args[0].id in models
        ):
            found.add(sub.args[0].id)
    return found


def _has_exempt_lookup(node):
    for sub in ast.walk(node):
        if (
            isinstance(sub, ast.Call)
            and isinstance(sub.func, ast.Attribute)
            and sub.func.attr in _SCOPE_EXEMPT_METHODS
        ):
            return True
    return False


def _scoped_after_assign(scope, var):
    for sub in ast.walk(scope):
        if (
            isinstance(sub, ast.Call)
            and isinstance(sub.func, ast.Attribute)
            and isinstance(sub.func.value, ast.Name)
            and sub.func.value.id == var
            and _mentions_user_id(sub)
        ):
            return True
    return False


def _iter_scope_exprs(scope):
    stack = list(getattr(scope, 'body', []))
    while stack:
        node = stack.pop()
        if isinstance(node, _SCOPE_STMT_TYPES):
            yield node
        elif isinstance(node, (ast.If, ast.While)):
            yield node.test
            stack.extend(node.body)
            stack.extend(node.orelse)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            yield node.iter
            stack.extend(node.body)
            stack.extend(node.orelse)
        elif isinstance(node, ast.Try):
            stack.extend(node.body)
            stack.extend(node.orelse)
            stack.extend(node.finalbody)
            for handler in node.handlers:
                stack.extend(handler.body)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            stack.extend(node.body)
        elif isinstance(node, ast.Match):
            for case in node.cases:
                stack.extend(case.body)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        else:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.stmt):
                    stack.append(child)


def _scope_site_key(rel, func_name, model, node):
    digest = hashlib.sha1(
        ast.dump(node, annotate_fields=False).encode('utf-8')
    ).hexdigest()[:12]
    return f'{rel}::{func_name}::{model}::{digest}'


def collect_tenant_scope_sites():
    models = _tenant_models()
    sites = set()
    for path in sorted((ROOT / 'app').rglob('*.py')):
        rel = path.relative_to(ROOT).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding='utf-8'))
        except (OSError, SyntaxError, UnicodeError):
            sites.add(f'{rel}::<unparsed file>::-')
            continue
        scopes = [tree] + [
            node
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        for scope in scopes:
            func_name = getattr(scope, 'name', '<module>')
            for expr in _iter_scope_exprs(scope):
                hits = _tenant_query_models(expr, models)
                if not hits or _mentions_user_id(expr) or _has_exempt_lookup(expr):
                    continue
                if (
                    isinstance(expr, ast.Assign)
                    and len(expr.targets) == 1
                    and isinstance(expr.targets[0], ast.Name)
                    and _scoped_after_assign(scope, expr.targets[0].id)
                ):
                    continue
                for model in sorted(hits):
                    sites.add(_scope_site_key(rel, func_name, model, expr))
    return sorted(sites)


def _tenant_scope_baseline():
    try:
        data = json.loads(_TENANT_SCOPE_BASELINE.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f'tenant scope baseline unreadable: {exc}') from exc
    if data.get('version') != 1:
        raise RuntimeError('tenant scope baseline version is not 1')
    return set(data.get('sites', []))


def check_tenant_scope():
    def run():
        current = set(collect_tenant_scope_sites())
        allowed = _tenant_scope_baseline()
        resolved = allowed - current
        if resolved:
            print(f'tenant scope: {len(resolved)} baseline sites resolved')
        return _fail_new_names('tenant scope', current, allowed)

    return _guard(run)


def check_diff_coverage():
    """New-code coverage floor vs origin/main (diff-cover).

    Runs after the suite writes ``quality-reports/coverage.xml``. Pushes with
    no diff (docs-only / already-synced) pass trivially. When ``origin/main``
    cannot be fetched the check warns and passes — the floor applies only
    when the comparison can actually run.
    """

    def run():
        cov = REPORTS / 'coverage.xml'
        if not cov.exists():
            raise RuntimeError('coverage.xml missing — the suite step must run first')
        fetch = subprocess.run(
            ['git', 'fetch', 'origin', 'main', '--quiet'],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if fetch.returncode != 0:
            print('diff coverage: origin/main unreachable — skipped (warn)')
            return 0
        proc = subprocess.run(
            [
                sys.executable,
                '-m',
                'diff_cover.diff_cover_tool',
                str(cov),
                '--compare-branch=origin/main',
                '--fail-under=70',
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        out = ((proc.stdout or '') + (proc.stderr or '')).strip()
        if proc.returncode != 0:
            print(out[-2000:])
            print('diff coverage: new-code coverage below 70% floor')
            return 1
        for line in out.splitlines():
            if 'Coverage:' in line or 'Diff Coverage' in line:
                print(f'diff coverage: {line.strip()}')
        return 0

    return _guard(run)


def _assigned(stmt):
    if (
        isinstance(stmt, ast.Assign)
        and len(stmt.targets) == 1
        and isinstance(stmt.targets[0], ast.Name)
    ):
        return stmt.targets[0].id, stmt.value
    if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
        return stmt.target.id, stmt.value
    return None, None


def _down_revision(node):
    if isinstance(node, ast.Constant) and node.value is None:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value:
        return (node.value,)
    if isinstance(node, (ast.Tuple, ast.List)):
        parents = []
        for elt in node.elts:
            if (
                not isinstance(elt, ast.Constant)
                or not isinstance(elt.value, str)
                or not elt.value
            ):
                return 'invalid'
            parents.append(elt.value)
        return tuple(parents)
    return 'invalid'


def migration_contract_errors():
    versions = ROOT / 'migrations' / 'versions'
    revisions = {}
    errors = []
    for path in sorted(versions.glob('*.py')):
        try:
            tree = ast.parse(path.read_text(encoding='utf-8'))
        except (OSError, SyntaxError, UnicodeError) as exc:
            errors.append(f'{path.name}: {exc}')
            continue
        found = {}
        for stmt in tree.body:
            name, value = _assigned(stmt)
            if name not in {'revision', 'down_revision'}:
                continue
            if name in found:
                errors.append(f'{path.name}: duplicate {name}')
            found[name] = value
        functions = {
            stmt.name
            for stmt in tree.body
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        if 'upgrade' not in functions or 'downgrade' not in functions:
            errors.append(f'{path.name}: upgrade() and downgrade() are required')
        revision_node = found.get('revision')
        if not isinstance(revision_node, ast.Constant) or not isinstance(
            revision_node.value, str
        ):
            errors.append(f'{path.name}: revision must be a string')
            continue
        revision = revision_node.value
        if revision in revisions:
            errors.append(f'{path.name}: duplicate revision {revision}')
        if 'down_revision' not in found or found['down_revision'] is None:
            errors.append(f'{path.name}: down_revision is required')
            continue
        parents = _down_revision(found['down_revision'])
        if parents == 'invalid':
            errors.append(
                f'{path.name}: down_revision must be a string, tuple, or None'
            )
            continue
        revisions[revision] = parents

    children = set()
    for revision, parents in revisions.items():
        for parent in parents or ():
            if parent not in revisions:
                errors.append(f'{revision}: missing parent {parent}')
            children.add(parent)
    heads = sorted(set(revisions) - children)
    roots = sorted(revision for revision, parents in revisions.items() if not parents)
    if len(heads) != 1:
        errors.append(f'expected one Alembic head, found {heads}')
    if len(roots) != 1:
        errors.append(f'expected one Alembic root, found {roots}')

    visiting = set()
    visited = set()

    def _cycle(node):
        if node in visiting:
            return True
        if node in visited or node not in revisions:
            return False
        visiting.add(node)
        for parent in revisions[node] or ():
            if _cycle(parent):
                return True
        visiting.remove(node)
        visited.add(node)
        return False

    for revision in revisions:
        if _cycle(revision):
            errors.append(f'cycle includes {revision}')
            break
    return errors


def check_migration_contract():
    errors = migration_contract_errors()
    if errors:
        print('migration contract failed')
        for line in errors:
            print(line)
        return 1
    print('migration contract: one head, one root, upgrade and downgrade present')
    return 0


def _repo_migration_head():
    """Single Alembic head revision parsed from migrations/versions files."""
    versions = ROOT / 'migrations' / 'versions'
    revisions = {}
    for path in sorted(versions.glob('*.py')):
        try:
            tree = ast.parse(path.read_text(encoding='utf-8'))
        except (OSError, SyntaxError, UnicodeError):
            continue
        found = {}
        for stmt in tree.body:
            name, value = _assigned(stmt)
            if name in {'revision', 'down_revision'}:
                found[name] = value
        revision_node = found.get('revision')
        if not isinstance(revision_node, ast.Constant) or not isinstance(
            revision_node.value, str
        ):
            continue
        parents = _down_revision(found.get('down_revision'))
        revisions[revision_node.value] = parents if parents != 'invalid' else None
    children = set()
    for parents in revisions.values():
        for parent in parents or ():
            children.add(parent)
    heads = sorted(set(revisions) - children)
    return heads[0] if len(heads) == 1 else None


def _migrations_in_push():
    """Migration files added by commits not yet on origin/main."""
    proc = _run(
        [
            'git',
            'diff',
            '--name-only',
            '--diff-filter=A',
            'origin/main...HEAD',
            '--',
            'migrations/versions',
        ],
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            'git diff origin/main...HEAD failed; fetch origin before pushing'
        )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _database_url():
    url = (os.environ.get('DATABASE_URL') or '').strip()
    if url:
        return url
    try:
        for line in (ROOT / '.env').read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line.startswith('DATABASE_URL='):
                return line.split('=', 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ''


def check_local_migration_state():
    """Fail-closed: a push that adds migrations must prove they apply locally.

    Skips cleanly when the push adds no migration files (Docker not required
    for docs/code-only pushes). Otherwise the local ``mirone_local`` database
    must already sit at the repo head — an unreachable or stale database is a
    failure, never a skip. The check verifies state; it never mutates the DB.
    """

    def run():
        added = _migrations_in_push()
        if not added:
            print('local migration state: no new migration files in this push')
            return 0
        head = _repo_migration_head()
        url = _database_url()
        if not url:
            print(
                'local migration state: DATABASE_URL unset (.env missing?); '
                'cannot verify new migrations:'
            )
            for line in added:
                print(f'  pending: {line}')
            return 1
        try:
            from sqlalchemy import create_engine, text

            engine = create_engine(url, connect_args={'connect_timeout': 5})
            with engine.connect() as conn:
                current = conn.execute(
                    text('SELECT version_num FROM alembic_version')
                ).scalar()
        except Exception as exc:  # noqa: BLE001 — any connect/read error fails closed
            print(
                f'local migration state: DB unreachable ({type(exc).__name__}); '
                'run `flask db upgrade` on mirone_local before pushing:'
            )
            for line in added:
                print(f'  pending: {line}')
            return 1
        if current != head:
            print(
                f'local migration state: alembic_version={current} != repo head '
                f'{head}; run `flask db upgrade` on mirone_local before pushing:'
            )
            for line in added:
                print(f'  pending: {line}')
            return 1
        print(
            f'local migration state: mirone_local at head {head}; '
            f'{len(added)} new migration file(s) verified'
        )
        return 0

    return _guard(run)


def _static_assets_in_push():
    """Static js/css files changed by commits not yet on origin/main."""
    proc = _run(
        [
            'git',
            'diff',
            '--name-only',
            'origin/main...HEAD',
            '--',
            'static/js',
            'static/css',
            'static/style.css',
        ],
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            'git diff origin/main...HEAD failed; fetch origin before pushing'
        )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


_ASSET_SRC_RE = re.compile(r'([\w./-]+\.(?:js|css))(?:\?v=([0-9]+(?:\.[0-9]+)*))?')


def _pin_key(value):
    return tuple(int(part) for part in value.split('.'))


def _pin_str(pin):
    return '.'.join(str(part) for part in pin)


def _buster_state(ref):
    """Map static asset basename -> pinned ?v max + bare references at a git ref."""
    proc = _run(
        [
            'git',
            'grep',
            '-h',
            '-e',
            r'\.js',
            '-e',
            r'\.css',
            ref,
            '--',
            'templates',
        ],
        timeout=30,
    )
    if proc.returncode not in {0, 1}:
        raise RuntimeError(f'git grep {ref} failed; cannot verify cache-busters')
    pinned = {}
    unpinned = set()
    for line in (proc.stdout or '').splitlines():
        for match in _ASSET_SRC_RE.finditer(line):
            name = match.group(1).rsplit('/', 1)[-1]
            if match.group(2):
                pin = _pin_key(match.group(2))
                pinned[name] = max(pinned.get(name, ()), pin)
            else:
                unpinned.add(name)
    return pinned, unpinned


def check_static_asset_version_bump():
    """Fail-closed: changed static js/css must ship a bumped ?v= cache-buster.

    Browsers/CDN cache on the query pin — a changed engine under an old pin
    silently serves stale assets to returning visitors (live #demo incident).
    Skips cleanly when the push touches no static/js, static/css or
    static/style.css files.
    """

    def run():
        changed = _static_assets_in_push()
        if not changed:
            print(
                'static asset cache-buster: no static/js or static/css '
                'files in this push'
            )
            return 0
        pinned, unpinned = _buster_state('HEAD')
        old_pinned, _old_unpinned = _buster_state('origin/main')
        problems = []
        for path in changed:
            name = path.rsplit('/', 1)[-1]
            if name in unpinned:
                problems.append(f'  {path}: referenced in templates/ without ?v= pin')
            elif name in pinned:
                old = old_pinned.get(name)
                if old is not None and pinned[name] <= old:
                    problems.append(
                        f'  {path}: ?v={_pin_str(pinned[name])} not bumped over '
                        f'origin/main ?v={_pin_str(old)}'
                    )
        if problems:
            print(
                'static asset cache-buster: stale or missing ?v= pin — '
                'bump it in the referencing template:'
            )
            for line in problems:
                print(line)
            return 1
        print(
            f'static asset cache-buster: {len(changed)} static asset file(s) verified'
        )
        return 0

    return _guard(run)


def _parse_version(value):
    numbers = []
    for part in value.split('.')[:3]:
        digits = ''
        for char in part:
            if char.isdigit():
                digits += char
            else:
                break
        numbers.append(int(digits or '0'))
    while len(numbers) < 3:
        numbers.append(0)
    return tuple(numbers)


def _version_satisfies(spec, version):
    spec = spec.strip()
    if spec.startswith('^'):
        base = _parse_version(spec[1:])
        current = _parse_version(version)
        if current < base:
            return False
        if base[0] > 0:
            return current[0] == base[0]
        if base[1] > 0:
            return current[0] == 0 and current[1] == base[1]
        return current[0] == 0 and current[1] == 0 and current[2] == base[2]
    if spec.startswith('~'):
        base = _parse_version(spec[1:])
        current = _parse_version(version)
        return current >= base and current[0] == base[0] and current[1] == base[1]
    if spec[:1].isdigit():
        return version == spec
    return False


def _tailwind_lock():
    package = json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))
    spec = (package.get('devDependencies') or {}).get('tailwindcss')
    lock = json.loads((ROOT / 'package-lock.json').read_text(encoding='utf-8'))
    locked = ((lock.get('packages') or {}).get('node_modules/tailwindcss') or {}).get(
        'version'
    )
    if not spec or not locked:
        raise RuntimeError('package.json and the lockfile must both name tailwindcss')
    if not _version_satisfies(spec, locked):
        raise RuntimeError(f'lockfile tailwindcss {locked} does not satisfy {spec}')
    return spec, locked


def _sha256_file(path):
    data = path.read_bytes().replace(b'\r\n', b'\n')
    return hashlib.sha256(data).hexdigest()


def _rebuild_tailwind(dest):
    cli = ROOT / 'node_modules' / 'tailwindcss' / 'lib' / 'cli.js'
    if not cli.is_file():
        raise RuntimeError('tailwindcss CLI is missing; run npm ci first')
    proc = _run(
        [
            'node',
            str(cli),
            '-c',
            'tailwind.config.js',
            '-i',
            'static/src/tailwind-input.css',
            '-o',
            str(dest),
            '--minify',
        ],
        timeout=180,
    )
    if proc.returncode != 0:
        raise _tool_error('tailwindcss', proc)


def tailwind_hashes():
    _tailwind_lock()
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / 'tailwind.min.css'
        _rebuild_tailwind(dest)
        rebuilt = _sha256_file(dest)
    committed = _sha256_file(ROOT / 'static' / 'tailwind.min.css')
    return committed, rebuilt


def check_tailwind_drift():
    def run():
        spec, locked = _tailwind_lock()
        committed, rebuilt = tailwind_hashes()
        print(f'tailwindcss {locked} satisfies {spec}')
        if committed == rebuilt:
            print('tailwind css matches the lockfile build')
            return 0
        known = _baseline()['tailwind_css']
        if (
            committed == known['committed_sha256']
            and rebuilt == known['rebuilt_sha256']
        ):
            print('tailwind css matches the recorded drift baseline')
            return 0
        print('tailwind css drift')
        print(f'committed {committed}')
        print(f'rebuilt   {rebuilt}')
        return 1

    return _guard(run)


def _npm_command(*args):
    if os.name == 'nt':
        return ['cmd', '/c', 'npm ' + ' '.join(args)]
    return ['npm', *args]


def collect_npm_advisories():
    def attempt():
        proc = _run(_npm_command('audit', '--json'), timeout=180)
        try:
            data = _json_from_output(proc, 'npm audit')
        except (json.JSONDecodeError, RuntimeError) as exc:
            raise _tool_error('npm audit', proc) from exc
        if proc.returncode not in {0, 1}:
            raise _tool_error('npm audit', proc)
        advisories = set()
        for info in (data.get('vulnerabilities') or {}).values():
            for item in info.get('via') or []:
                if not isinstance(item, dict):
                    continue
                url = item.get('url') or ''
                if 'GHSA-' in url:
                    advisories.add(url.rstrip('/').rsplit('/', 1)[-1])
        return advisories

    return _audit_with_retry('npm audit', attempt)


def check_npm_audit():
    def run():
        current = collect_npm_advisories()
        allowed = set(_baseline()['npm_audit']['advisories'])
        return _fail_new_names('npm audit', current, allowed)

    return _guard(run)


def collect_pip_audit_ids():
    def attempt():
        proc = _run(
            [
                sys.executable,
                '-m',
                'pip_audit',
                '-r',
                'requirements.txt',
                '--no-deps',
                '--disable-pip',
                '--format',
                'json',
                '--progress-spinner',
                'off',
                '--desc',
                'off',
                '--timeout',
                '60',
            ],
            timeout=600,
        )
        if proc.returncode not in {0, 1}:
            raise _tool_error('pip-audit', proc)
        try:
            payload = _json_from_output(proc, 'pip-audit')
        except (json.JSONDecodeError, RuntimeError) as exc:
            raise _tool_error('pip-audit', proc) from exc
        dependencies = (
            payload.get('dependencies') if isinstance(payload, dict) else payload
        )
        ids = set()
        for dep in dependencies or []:
            name = dep.get('name') or ''
            version = dep.get('version') or ''
            for vuln in dep.get('vulns') or []:
                vuln_id = vuln.get('id')
                if vuln_id:
                    ids.add(f'{name}=={version} {vuln_id}')
        return ids

    return _audit_with_retry('pip-audit', attempt)


def check_pip_audit():
    def run():
        current = collect_pip_audit_ids()
        allowed = set(_baseline()['pip_audit']['ids'])
        return _fail_new_names('pip-audit', current, allowed)

    return _guard(run)


def _coverage_source_prefix(root):
    sources = [
        node.text.strip()
        for node in root.findall('./sources/source')
        if node.text and node.text.strip()
    ]
    return Path(sources[0]).name if sources else ''


def _coverage_class_relpath(cls, prefix):
    """coverage.xml ``<class>`` filename -> repo-relative path."""
    filename = (cls.attrib.get('filename') or '').replace('\\', '/')
    if not filename:
        return ''
    if os.path.isabs(filename):
        return _rel(filename)
    if prefix and not filename.startswith(f'{prefix}/'):
        return f'{prefix}/{filename}'
    return filename


def _coverage_zero_line_files(tree):
    """Repo-relative paths whose coverage.xml class entry measures 0% lines."""
    root = tree.getroot()
    prefix = _coverage_source_prefix(root)
    zero = set()
    for cls in root.iter('class'):
        filename = _coverage_class_relpath(cls, prefix)
        if not filename or not list(cls.iter('line')):
            continue
        try:
            if float(cls.attrib.get('line-rate', '1')) != 0.0:
                continue
        except ValueError:
            continue
        zero.add(filename)
    return zero


def _coverage_domain_rates(tree):
    """Line-weighted line coverage per domain -> {domain: (covered, total)}.

    Each ``app/<dir>/<name>.py`` class entry maps to its ``<dir>/<name>``
    module key; files outside the domain map (``app/__init__.py``,
    ``utils/**``, ``cli/**``, top-level plumbing, …) count toward ``kernel``
    per map §1.
    """
    root = tree.getroot()
    prefix = _coverage_source_prefix(root)
    totals = {}
    for cls in root.iter('class'):
        filename = _coverage_class_relpath(cls, prefix)
        if not filename.startswith('app/') or not filename.endswith('.py'):
            continue
        covered = 0
        lines = 0
        for line in cls.iter('line'):
            lines += 1
            try:
                if int(line.attrib.get('hits', '0')) > 0:
                    covered += 1
            except ValueError:
                continue
        if not lines:
            continue
        domain = MODULE_DOMAIN.get(filename[len('app/') : -len('.py')], 'kernel')
        hits, total = totals.get(domain, (0, 0))
        totals[domain] = (hits + covered, total + lines)
    return totals


def check_coverage_evidence():
    def run():
        junit = REPORTS / 'junit.xml'
        coverage = REPORTS / 'coverage.xml'
        if not junit.is_file() or not coverage.is_file():
            print('junit.xml and coverage.xml are required evidence')
            return 1
        suite = ET.parse(junit).getroot()
        if suite.tag == 'testsuite':
            tests = int(suite.attrib.get('tests', '0'))
        else:
            tests = sum(
                int(node.attrib.get('tests', '0'))
                for node in suite.findall('testsuite')
            )
        if tests <= 0:
            print('junit report contains no tests')
            return 1
        coverage_tree = ET.parse(coverage)
        rate = float(coverage_tree.getroot().attrib['line-rate'])
        percent = rate * 100
        floor = _baseline()['coverage']['floor_percent']
        print(f'junit tests: {tests}')
        if floor is None:
            print(f'coverage: {percent:.2f}% (floor not enforced)')
        else:
            print(f'coverage: {percent:.2f}% (floor {floor})')
        summary = os.environ.get('GITHUB_STEP_SUMMARY')
        if summary:
            with open(summary, 'a', encoding='utf-8') as handle:
                handle.write(f'- JUnit tests: {tests}\n')
                if floor is None:
                    handle.write(f'- Coverage: {percent:.2f}% (floor not enforced)\n')
                else:
                    handle.write(f'- Coverage: {percent:.2f}% (floor {floor})\n')
        failed = False
        if floor is not None and percent + 0.05 < float(floor):
            print('coverage is below the recorded floor')
            failed = True
        domain_floors = _baseline()['coverage'].get('domain_floors') or {}
        domain_rates = _coverage_domain_rates(coverage_tree)
        for stale in sorted(set(domain_floors) - set(DOMAINS)):
            print(f'coverage domain floor names no known domain: {stale}')
        for domain in DOMAINS:
            covered, total = domain_rates.get(domain, (0, 0))
            if not total:
                print(f'coverage domain {domain}: no measured lines')
                continue
            rate_percent = covered * 100 / total
            domain_floor = domain_floors.get(domain)
            if domain_floor is None:
                print(f'coverage domain {domain}: {rate_percent:.2f}% (floor not set)')
                continue
            print(
                f'coverage domain {domain}: {rate_percent:.2f}% (floor {domain_floor})'
            )
            if rate_percent + 0.05 < float(domain_floor):
                print(f'coverage domain {domain} is below its recorded floor')
                failed = True
        zero_files = _coverage_zero_line_files(coverage_tree)
        allowed_zero = set(_baseline()['coverage'].get('zero_line_files') or [])
        for stale in sorted(allowed_zero - zero_files):
            print(f'coverage zero list entry now covered (safe to drop): {stale}')
        if _fail_new_names('coverage zero-line files', zero_files, allowed_zero):
            failed = True
        return 1 if failed else 0

    return _guard(run)


GOVERNANCE_MANIFEST_PATH = ROOT / 'integrity' / 'manifest.sha256'


def _governance_manifest_entries():
    """Parse integrity/manifest.sha256 -> {repo-relative path: sha256 hex}."""
    entries = {}
    for raw in GOVERNANCE_MANIFEST_PATH.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        digest, marker, path = line.partition(' ')
        path = path.lstrip(' *')
        if not marker or not re.fullmatch(r'[0-9a-f]{64}', digest) or not path:
            raise RuntimeError(f'unparseable manifest line: {raw!r}')
        entries[path] = digest
    return entries


def _governance_seal_paths():
    """Gate files the manifest must seal (top-level hook/config surface)."""
    sealed = set()
    groups = [
        (ROOT / '.cursor' / 'hooks').glob('*.py'),
        [ROOT / '.cursor' / 'hooks.json'],
        (ROOT / '.devin').glob('*.json'),
    ]
    for group in groups:
        for path in group:
            sealed.add(path.relative_to(ROOT).as_posix())
    return sealed


def check_integrity_manifest():
    """Fail when governance gate files drift from their sealed sha256 set.

    Worktree bytes are hashed after CRLF->LF normalization so the check is
    EOL independent: a Windows Local worktree (autocrlf), Linux CI, and the
    Live checkout all agree on the canonical content the seal covers. The
    seal itself broke once when the manifest was regenerated over a CRLF
    worktree — blob content is LF, so every LF checkout failed
    ``sha256sum -c`` and Devin-runtime gating went dead-on-arrival.

    Also fails closed when a gate file exists without a manifest entry
    (seal silently weakened) or an entry names a missing file (seal
    silently broken).
    """

    def run():
        if not GOVERNANCE_MANIFEST_PATH.is_file():
            print('integrity/manifest.sha256 is missing')
            return 1
        entries = _governance_manifest_entries()
        if not entries:
            print('integrity/manifest.sha256 lists no files')
            return 1
        failed = False
        for path, digest in sorted(entries.items()):
            target = ROOT / path
            if not target.is_file():
                print(f'manifest entry has no file: {path}')
                failed = True
                continue
            actual = hashlib.sha256(
                target.read_bytes().replace(b'\r\n', b'\n')
            ).hexdigest()
            if actual != digest:
                print(f'seal drift: {path}')
                failed = True
        for path in sorted(_governance_seal_paths() - set(entries)):
            print(f'gate file not sealed by manifest: {path}')
            failed = True
        if not failed:
            print(f'governance manifest: {len(entries)} seals verified')
        return 1 if failed else 0

    return _guard(run)


_UTCNOW_RE = re.compile(r'\.utcnow\b')
# Scans living code only: migrations/ is frozen history and this file holds the
# pattern literal itself.
_UTCNOW_SKIP = {'tests/conftest.py'}


def collect_utcnow():
    """utcnow call sites — utc_now() (bd_time) is the only naive-UTC clock."""
    findings = []
    paths = sorted(ROOT.glob('*.py'))
    for dirname in ('app', 'tests'):
        paths.extend(sorted((ROOT / dirname).rglob('*.py')))
    for path in paths:
        rel = _rel(path)
        if rel in _UTCNOW_SKIP or '__pycache__' in path.parts:
            continue
        for lineno, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if _UTCNOW_RE.search(line):
                findings.append(f'{rel}:{lineno}: {line.strip()[:100]}')
    return findings


def check_utcnow():
    def run():
        return _fail_new_names('utcnow', set(collect_utcnow()), set())

    return _guard(run)


def write_quality_baseline():
    """Replace the baseline with the current tree. This accepts today's findings."""
    spec, locked = _tailwind_lock()
    committed, rebuilt = tailwind_hashes()
    zero_line_files = []
    coverage_xml = REPORTS / 'coverage.xml'
    if coverage_xml.is_file():
        try:
            zero_line_files = sorted(_coverage_zero_line_files(ET.parse(coverage_xml)))
        except (OSError, ET.ParseError):
            zero_line_files = []
    payload = {
        'version': 1,
        'coverage': {
            'floor_percent': None,
            'zero_line_files': zero_line_files,
        },
        'ruff_lint': {'counts': collect_ruff_lint()},
        'ruff_format': {'paths': collect_ruff_format()},
        'bandit': {'counts': collect_bandit()},
        'typed_boundary': {'untyped': collect_untyped_boundaries()},
        'pip_audit': {'ids': sorted(collect_pip_audit_ids())},
        'npm_audit': {'advisories': sorted(collect_npm_advisories())},
        'tailwind_css': {
            'committed_sha256': committed,
            'rebuilt_sha256': rebuilt,
            'locked_version': locked,
            'spec': spec,
        },
    }
    BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BASELINE_PATH.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
    print(f'wrote {BASELINE_PATH}')


# ---------------------------------------------------------------------------
# Governance consistency gates (CHG-20261225-agent-ops-consolidation P2)

RULE_PAYLOAD_LIMIT = 16384  # runtime always-on injection cap, bytes
RULES_DIR = ROOT / '.cursor' / 'rules'
_CURSOR_SKILLS = ROOT / '.cursor' / 'skills'
_DEVIN_SKILLS = ROOT / '.devin' / 'skills'
_PLAN_ANCHORS = ROOT / 'docs' / 'changes'
_SHA_RE = re.compile(r'\b[0-9a-f]{7,40}\b')


def _always_apply_rule_files():
    """`.mdc` files whose frontmatter pins `alwaysApply: true`."""
    for path in sorted(RULES_DIR.glob('*.mdc')):
        text = path.read_text(encoding='utf-8', errors='replace')
        parts = text.split('---', 2)
        if len(parts) < 3 or 'alwaysApply: true' not in parts[1]:
            continue
        yield path


def check_rule_payload_size():
    """Fail-closed: always-on rule files must fit the injection cap.

    Agent runtimes inject ``alwaysApply: true`` ``.mdc`` files into every
    session but truncate each file at 16,384 bytes — every section past
    the cap silently never reaches the model (``mirone-short-command.mdc``
    lost ~8.2KB including the handoff template and plan-complete rules,
    CHG-20261225)."""

    def run():
        oversized = []
        scanned = 0
        for path in _always_apply_rule_files():
            scanned += 1
            size = len(path.read_bytes())
            if size > RULE_PAYLOAD_LIMIT:
                label = (
                    str(path.relative_to(ROOT))
                    if path.is_relative_to(ROOT)
                    else str(path)
                )
                oversized.append(f'  {label}: {size} bytes')
        if oversized:
            print(
                'rule payload size: always-on rules exceed the 16,384-byte '
                'injection cap — the runtime truncates them:'
            )
            for line in oversized:
                print(line)
            return 1
        print(f'rule payload size: {scanned} always-on rule file(s) within cap')
        return 0

    return _guard(run)


def _normalized_eol_text(path):
    """File text with all line endings folded to ``\\n`` (CRLF/CR safe)."""
    return (
        path.read_text(encoding='utf-8', errors='replace')
        .replace('\r\n', '\n')
        .replace('\r', '\n')
    )


def check_skill_parity():
    """Fail-closed: .cursor/skills and .devin/skills copies must not drift.

    Two manually-synced copies of each SKILL.md exist (one per runtime);
    ``.devin/**`` is agent-deny so no write-path sync can catch a
    divergence silently — a check is the only guard. Compared
    CRLF-normalized: Windows checkouts differ by line endings only."""

    def run():
        names = set()
        for base in (_CURSOR_SKILLS, _DEVIN_SKILLS):
            if base.is_dir():
                names.update(p.name for p in base.iterdir() if p.is_dir())
        problems = []
        for name in sorted(names):
            cursor = _CURSOR_SKILLS / name / 'SKILL.md'
            devin = _DEVIN_SKILLS / name / 'SKILL.md'
            if not cursor.is_file() or not devin.is_file():
                problems.append(f'  {name}: SKILL.md missing on one side')
                continue
            if _normalized_eol_text(cursor) != _normalized_eol_text(devin):
                problems.append(f'  {name}: SKILL.md content differs between runtimes')
        if problems:
            print('skill parity: .cursor/skills ↔ .devin/skills drift:')
            for line in problems:
                print(line)
            return 1
        print(f'skill parity: {len(names)} skill(s) identical across runtimes')
        return 0

    return _guard(run)


_ANCHOR_PHASE_LABEL_RE = re.compile(r'^P\d+$')
_ANCHOR_OPEN_STATUS_RE = re.compile(r'(?i)(?:pending|in[\s_-]*progress)\.?$')
_ANCHOR_TABLE_SEP_RE = re.compile(r'^[\s:|-]+$')


def _anchor_table_cells(line):
    return [cell.strip() for cell in line.strip().strip('|').split('|')]


def _anchor_section_rows(text, heading):
    """Table-cell rows under every ``## <heading>*`` section."""
    rows = []
    in_section = False
    for line in text.splitlines():
        if line.startswith('## '):
            in_section = line.startswith(heading)
            continue
        if in_section and line.lstrip().startswith('|'):
            rows.append(_anchor_table_cells(line))
    return rows


def _anchor_unpushed_rows(text):
    """``(phase, sha)`` pairs: Plan progress rows marked not-pushed."""
    rows = []
    for cells in _anchor_section_rows(text, '## Plan progress'):
        if len(cells) < 3:
            continue
        phase, sha_cell, pushed = cells[0], cells[1], cells[2].lower()
        pushed = pushed.lstrip('*_` ')
        if not phase.startswith('P') or not pushed.startswith('no'):
            continue
        for sha in _SHA_RE.findall(sha_cell):
            rows.append((phase, sha))
    return rows


def _anchor_odd_pushed_rows(text):
    """``(phase, sha)`` pairs: ``Pushed?`` cells outside the ``yes*``/``no*``
    vocabulary (``pending push`` class — CHG-20261226 P2). The unpushed-row
    check cannot read them; when the SHA is already on origin/main the cell
    is a stale claim, flagged by the origin comparison in the main check.
    ``(this commit)`` placeholders carry no SHA and stay unverifiable."""
    rows = []
    for cells in _anchor_section_rows(text, '## Plan progress'):
        if len(cells) < 3:
            continue
        phase, sha_cell, pushed = cells[0], cells[1], cells[2].lower()
        pushed = pushed.lstrip('*_` ')
        if not phase.startswith('P'):
            continue
        if pushed.startswith(('yes', 'no')):
            continue
        for sha in _SHA_RE.findall(sha_cell):
            rows.append((phase, sha))
    return rows


def _anchor_phases_rows(text):
    """``(label, status, commit)`` for ``P\\d+`` rows in ``## Phases``.

    Status/Commit columns are located by header name — anchors carry
    column-order variants (``Verify`` vs ``Verify (one command)``, extra
    ``child anchor``/``elevated`` columns, woo ``Commit`` column). Custom
    labels (``R1``, ``B-P1``, ``P4+``, merged ``P1+P2``) stay invisible,
    matching the hook's ``P\\d+`` row contract."""
    header = None
    out = []
    for cells in _anchor_section_rows(text, '## Phases'):
        if _ANCHOR_TABLE_SEP_RE.match('|'.join(cells)):
            continue
        lowered = [cell.lower() for cell in cells]
        if header is None:
            if 'status' in lowered:
                header = lowered
            continue
        if not cells or not _ANCHOR_PHASE_LABEL_RE.match(cells[0]):
            continue
        status_idx = header.index('status')
        commit_idx = header.index('commit') if 'commit' in header else -1
        out.append(
            (
                cells[0],
                cells[status_idx] if len(cells) > status_idx else '',
                cells[commit_idx] if 0 <= commit_idx < len(cells) else '',
            )
        )
    return out


def _anchor_cell_has_commit(cell):
    """Committed-work evidence: a SHA or the ``(this commit)`` placeholder."""
    return bool(_SHA_RE.search(cell)) or '(this commit)' in cell.lower()


def _anchor_covered_labels(text):
    """``P\\d+`` labels with committed-work evidence in Plan progress rows
    (merged ``Pn+Pm`` labels split to cover each)."""
    covered = set()
    for cells in _anchor_section_rows(text, '## Plan progress'):
        if len(cells) < 2 or not _anchor_cell_has_commit(cells[1]):
            continue
        covered.update(
            label
            for label in cells[0].split('+')
            if _ANCHOR_PHASE_LABEL_RE.match(label)
        )
    return covered


def _anchor_stale_status(text):
    """``(label, status)`` — open ``P\\d+`` phases with committed-work proof.

    The session signal reads ``## Phases`` Status cells, so a phase still
    marked ``pending``/``in progress`` while a covering Plan-progress row
    (merged ``Pn+Pm`` labels split to cover each) or the row's own
    ``Commit`` cell (woo format — those anchors have no progress table)
    records committed work is a stale cell: it re-injects a finished phase
    as an active anchor. Open-status matching mirrors the hook — a FULL
    match on pending/in-progress (``done local — commit pending`` and
    ``pending — owner`` do not qualify; see _anchor_decorated_status)."""
    covered = _anchor_covered_labels(text)
    stale = []
    for label, status, commit in _anchor_phases_rows(text):
        if not _ANCHOR_OPEN_STATUS_RE.match(status):
            continue
        if label in covered or _anchor_cell_has_commit(commit):
            stale.append((label, status))
    return stale


def _anchor_decorated_status(text):
    """``(label, status)`` — ``P\\d+`` Status cells hiding ``pending``
    mid-cell (``done local — commit pending`` class, CHG-20261226 P2).

    The open-status regex is a full match by construction, so decorated
    cells are invisible to BOTH the session signal and the stale-status
    check — yet they still claim pending state. When committed-work
    evidence exists the cell is a plain lie and gets flagged; without
    evidence it stays accepted (the vocabulary contract asks canonical
    Status, but a decorated cell for genuinely-open work is a README
    fix, not a gate failure)."""
    covered = _anchor_covered_labels(text)
    out = []
    for label, status, commit in _anchor_phases_rows(text):
        if _ANCHOR_OPEN_STATUS_RE.match(status):
            continue  # open cells are the stale-status check's job
        if 'pending' not in status.lower():
            continue
        if label in covered or _anchor_cell_has_commit(commit):
            out.append((label, status))
    return out


def check_anchor_consistency():
    """Fail-closed: anchor Status/progress cells must not lie about state.

    R16: plan anchors are the declared source of truth — a progress row
    claiming ``Pushed? = no`` for a commit already on ``origin/main``
    misleads the next session into re-doing work or misreading plan state
    (the CHG-20261213 audit found ~70 such rows).

    CHG-20261225-agent-ops-signal-hardening: the session-context hook
    reads ``## Phases`` Status cells — a ``P\\d+`` row still claiming
    ``pending``/``in progress`` while committed-work evidence exists is a
    stale cell that re-injects finished work as an active anchor."""

    def run():
        rows = []
        odd_pushed = []
        stale_status = []
        decorated_status = []
        for path in sorted(_PLAN_ANCHORS.glob('*-plan.md')):
            if path.name.startswith('_'):
                continue
            text = path.read_text(encoding='utf-8', errors='replace')
            for phase, sha in _anchor_unpushed_rows(text):
                rows.append((path.name, phase, sha))
            for phase, sha in _anchor_odd_pushed_rows(text):
                odd_pushed.append((path.name, phase, sha))
            for phase, status in _anchor_stale_status(text):
                stale_status.append((path.name, phase, status))
            for phase, status in _anchor_decorated_status(text):
                decorated_status.append((path.name, phase, status))
        exit_code = 0
        if stale_status:
            print(
                'anchor consistency: `## Phases` Status still reads '
                'pending/in progress but committed-work evidence exists '
                '(progress row or Commit cell) — flip Status to done:'
            )
            for name, phase, status in stale_status:
                print(f'  {name}: {phase} status={status!r}')
            exit_code = 1
        else:
            print('anchor consistency: no stale Status cells')
        if decorated_status:
            print(
                'anchor consistency: `## Phases` Status hides "pending" '
                'mid-cell while committed-work evidence exists — the '
                'open-status check is a full match so these stay '
                'invisible; use canonical Status '
                '(pending/in progress/done/blocked/superseded):'
            )
            for name, phase, status in decorated_status:
                print(f'  {name}: {phase} status={status!r}')
            exit_code = 1
        else:
            print('anchor consistency: no decorated Status cells')
        if not rows and not odd_pushed:
            print('anchor consistency: no unpushed phase rows')
            return exit_code
        proc = _run(['git', 'rev-list', 'origin/main'], timeout=120)
        if proc.returncode != 0:
            raise RuntimeError(
                'git rev-list origin/main failed; fetch origin before pushing'
            )
        on_origin = set(proc.stdout.split())
        stale = [
            (name, phase, sha)
            for name, phase, sha in rows
            if any(full.startswith(sha) for full in on_origin)
        ]
        odd_stale = [
            (name, phase, sha)
            for name, phase, sha in odd_pushed
            if any(full.startswith(sha) for full in on_origin)
        ]
        if stale:
            print(
                'anchor consistency: phase rows claim "not pushed" but the '
                'commit is already on origin/main — stamp the anchor:'
            )
            for name, phase, sha in stale:
                print(f'  {name}: {phase} @ {sha}')
            exit_code = 1
        if odd_stale:
            print(
                'anchor consistency: `Pushed?` cell uses non-vocabulary '
                'text (not yes*/no*) but the commit is already on '
                'origin/main — stamp `yes…`:'
            )
            for name, phase, sha in odd_stale:
                print(f'  {name}: {phase} @ {sha}')
            exit_code = 1
        if not stale and not odd_stale:
            print(
                f'anchor consistency: {len(rows)} unpushed row(s) verified '
                'absent from origin/main'
            )
        return exit_code

    return _guard(run)
