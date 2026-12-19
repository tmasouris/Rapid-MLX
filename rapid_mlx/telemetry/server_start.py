"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

import errno
import threading
from collections.abc import Iterator
from contextlib import contextmanager

_FAILURE_STAGES = frozenset(
    {"resolve", "download", "preflight", "prepare", "engine_start", "bind"}
)

_EXIT_REASONS = frozenset(
    {
        "user_interrupt",
        "declined_download",
        "usage_error",
        "port_in_use",
        "memory_refused",
        "exception",
    }
)

_EXIT_REASON_ATTR = "_rapid_mlx_exit_reason"

_lock = threading.Lock()

_attempted = False

_terminal = False

_current_failure_stage = "resolve"


def attempted(model_ref: object = None, *, load_policy: object = None) -> None:
    global _attempted
    with _lock:
        _attempted = True


def ready() -> None:
    global _terminal
    with _lock:
        _terminal = True


def failed(
    failure_stage: object,
    *,
    port_explicit: bool | None = None,
    exit_reason: object = None,
    exc: BaseException | None = None,
) -> None:
    global _terminal
    if isinstance(failure_stage, str) and failure_stage in _FAILURE_STAGES:
        with _lock:
            _terminal = True


def load_policy(model_ref: object, *, lazy_load: bool = False) -> str:
    """Return the actual pre-bind model-loading policy for a serve lane."""
    if lazy_load:
        return "lazy"
    try:
        from rapid_mlx.telemetry.model_events import model_type

        if model_type(model_ref) in {"audio", "image-gen", "video-gen"}:
            return "lazy"
    except BaseException:
        pass
    return "eager"


def set_failure_stage(failure_stage: str) -> None:
    """Select the stage used by the outer entrypoint exception guard."""
    global _current_failure_stage
    if failure_stage in _FAILURE_STAGES:
        _current_failure_stage = failure_stage


@contextmanager
def failure_stage(stage: str) -> Iterator[None]:
    """Emit ``failed(stage)`` if a startup boundary exits exceptionally."""
    global _current_failure_stage
    previous = _current_failure_stage
    set_failure_stage(stage)
    try:
        yield
    except BaseException as exc:
        fail_current(exc)
        raise
    finally:
        _current_failure_stage = previous


def set_exit_reason(reason: object, *, exc: BaseException) -> None:
    """Bind an approved reason to the specific exception that ends startup.

    The reason travels on the exception object itself, so it cannot leak to
    or be overwritten by any other failure, including a concurrent one.
    """
    try:
        if isinstance(reason, str) and reason in _EXIT_REASONS:
            setattr(exc, _EXIT_REASON_ATTR, reason)
    except BaseException:  # pragma: no cover - defensive telemetry boundary
        pass


def exit_reason_for(exc: BaseException | None) -> str:
    """Classify startup failures without inspecting their messages."""
    try:
        bound = getattr(exc, _EXIT_REASON_ATTR, None)
        if isinstance(bound, str) and bound in _EXIT_REASONS:
            return bound
        if isinstance(exc, KeyboardInterrupt):
            return "user_interrupt"
        from rapid_mlx.memory_budget import MetalPreflightError

        seen: set[int] = set()
        current = exc
        for _ in range(32):
            if current is None or id(current) in seen:
                break
            seen.add(id(current))
            if isinstance(current, MetalPreflightError):
                return "memory_refused"
            if isinstance(current, OSError) and current.errno == errno.EADDRINUSE:
                return "port_in_use"
            if current.__cause__ is not None:
                current = current.__cause__
            elif current.__suppress_context__:
                break
            else:
                current = current.__context__
    except BaseException:  # pragma: no cover - defensive telemetry boundary
        return "exception"
    return "exception"


def current_failure_stage() -> str:
    return _current_failure_stage


def terminal_recorded() -> bool:
    with _lock:
        return _terminal


def startup_in_progress() -> bool:
    with _lock:
        return _attempted and not _terminal


def fail_current(exc: BaseException | None = None) -> None:
    if isinstance(exc, SystemExit) and exc.code in (None, 0):
        return
    failed(_current_failure_stage, exc=exc)
