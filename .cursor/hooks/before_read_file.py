#!/usr/bin/env python3
"""beforeReadFile — deny Agent reads of .env / credentials files."""

from __future__ import annotations

import sys
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
if str(_HOOKS) not in sys.path:
    sys.path.insert(0, str(_HOOKS))

from common import allow, deny, emit, is_secret_file, read_stdin_json  # noqa: E402


def decide(payload: dict) -> dict:
    file_path = payload.get("file_path") or ""
    if is_secret_file(file_path):
        return deny(
            f"Denied: Agent must not read secret file '{file_path}'. "
            "Do not @.env or paste secrets into chat.",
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
        emit(
            deny(
                f"before_read_file hook error; denying for safety: {exc}",
            )
        )
        return 0


if __name__ == "__main__":
    sys.exit(main())
