"""Uniform {ok, data | error} envelope and a guard that turns exceptions into it."""
from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from ..domain.errors import KeyboardFixerError

log = logging.getLogger("keyboard_fixer")  # configured to write to stderr only


def ok(data: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "data": data}


def fail(code: str, message: str, hint: str = "") -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message, "hint": hint}}


def tool_guard(fn: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            return ok(fn(*args, **kwargs))
        except KeyboardFixerError as exc:
            log.warning("%s failed: %s", fn.__name__, exc.code)
            return fail(exc.code, exc.message, exc.hint)
        except ValidationError as exc:
            return fail("INVALID_INPUT", str(exc.errors()[0]["msg"]), "Fix the argument and retry.")
        except Exception:  # noqa: BLE001 - last line of defence; never leak a raw traceback to the model
            log.exception("%s crashed", fn.__name__)
            return fail("INTERNAL_ERROR", "Unexpected server error.", "See the server log (stderr).")
    return wrapper
