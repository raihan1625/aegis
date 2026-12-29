#!/usr/bin/env python3
"""beforeSubmitPrompt — soft block clear secret pastes; fail-open otherwise."""

from __future__ import annotations

import sys
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
if str(_HOOKS) not in sys.path:
    sys.path.insert(0, str(_HOOKS))

from common import CLEAR_SECRET_PASTE_RE, emit, read_stdin_json  # noqa: E402


def decide(payload: dict) -> dict:
    prompt = payload.get("prompt") or ""
    if CLEAR_SECRET_PASTE_RE.search(prompt):
        return {
            "continue": False,
            "user_message": (
                "Blocked: prompt looks like a secret paste "
                "(SECRET_KEY=/VERIFY_TOKEN=/API key). Remove secrets and resend."
            ),
        }
    return {"continue": True}


def main() -> int:
    try:
        payload = read_stdin_json()
        if not payload:
            emit({"continue": True})
            return 0
        emit(decide(payload))
        return 0
    except Exception:
        emit({"continue": True})
        return 0


if __name__ == "__main__":
    sys.exit(main())
