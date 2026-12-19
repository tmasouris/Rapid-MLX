"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

import os
import sys
from typing import Final

from rapid_mlx._parent_watchdog import ENV_VAR as _WATCHDOG_PPID_ENV
from rapid_mlx.telemetry.consent_decision import (
    Decision,
    ProcessRole,
    StoredConsent,
    WriteBack,
)

_PROCESS_ROLE_ENV: Final = "RAPID_MLX_PROCESS_ROLE"

_DESKTOP_SIDECAR_ROLE_VALUE: Final = "desktop-sidecar"


def read_stored_consent() -> StoredConsent | None:
    return None


def detect_role() -> ProcessRole:
    """Classify this process for the decision table.

    Order matters:

    1. ``RAPID_MLX_PROCESS_ROLE=desktop-sidecar`` — explicit supervisor
       declaration (honoured now; T12 makes the desktop set it).
    2. ``RAPID_MLX_WATCHDOG_PPID`` set to an integer greater than one — the
       desktop spawn helper and every Python spawner (``cli.py``, ``run``,
       ``share``, ``bench``) stamp it for the parent-watchdog. Empty,
       malformed, zero, negative, and PID 1 values fall through.
    3. Both stdin and stderr are ttys — interactive CLI.
    4. Otherwise — headless CLI. ``DESKTOP`` is never produced by Python;
       it is the Swift app itself.
    """
    if is_desktop_sidecar():
        return ProcessRole.SIDECAR
    ppid_raw = os.environ.get(_WATCHDOG_PPID_ENV, "").strip()
    if ppid_raw:
        try:
            ppid = int(ppid_raw)
        except ValueError:
            pass
        else:
            if ppid > 1:
                return ProcessRole.SIDECAR
    try:
        stdin_isatty = bool(sys.stdin is not None and sys.stdin.isatty())
        stderr_isatty = bool(sys.stderr is not None and sys.stderr.isatty())
    except (AttributeError, OSError, ValueError):
        stdin_isatty = stderr_isatty = False
    if stdin_isatty and stderr_isatty:
        return ProcessRole.INTERACTIVE_CLI
    return ProcessRole.HEADLESS_CLI


def is_desktop_sidecar() -> bool:
    """Return whether the Desktop explicitly owns this Python sidecar."""
    return os.environ.get(_PROCESS_ROLE_ENV, "").strip() == _DESKTOP_SIDECAR_ROLE_VALUE


def kill_switch_active() -> bool:
    return True


def resolve(role: ProcessRole | None = None) -> Decision:
    return Decision(False, False, WriteBack(False, False, False), "disabled")


def refresh_decision() -> Decision:
    return resolve()


def deliver_notice_if_needed(
    decision: Decision | None = None, *, long_lived: bool = False
) -> bool:
    return False


def notice_was_delivered() -> bool:
    return False


def apply_write_back(write_back: WriteBack | None = None) -> bool:
    return False


def upload_allowed() -> bool:
    return False


def startup(*, role: ProcessRole | None = None, long_lived: bool = False) -> Decision:
    return resolve(role)
