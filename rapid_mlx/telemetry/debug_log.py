"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations


def debug_enabled() -> bool:
    return False


def _log(message: str) -> None:
    return None
