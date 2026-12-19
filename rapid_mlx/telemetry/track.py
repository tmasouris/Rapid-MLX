"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

from collections.abc import Mapping

from rapid_mlx.telemetry.consent_decision import ProcessRole


def _surface_from_role(role: ProcessRole | None = None) -> str | None:
    """Return the surface implied by a desktop-owned process role."""
    try:
        from rapid_mlx.telemetry import consent_runtime

        resolved_role = consent_runtime.detect_role() if role is None else role
        if resolved_role is ProcessRole.DESKTOP or (
            resolved_role is ProcessRole.SIDECAR
            and consent_runtime.is_desktop_sidecar()
        ):
            return "desktop"
    except Exception:
        return None
    return None


def set_surface_for_role(role: ProcessRole | None = None) -> bool:
    return False


def _upload_allowed() -> bool:
    return False


def _enqueue_accepted(accepted: object) -> bool:
    return False


def would_accept(
    event: str, props: Mapping[str, object], *, nth_model_served: int | None = None
) -> None:
    return None


def track(
    event: str, props: Mapping[str, object], *, nth_model_served: int | None = None
) -> bool:
    return False


def start_lifecycle(surface: str, command: str | None = None) -> None:
    return None


def emit_active_day(*, _store: object = None) -> None:
    return None
