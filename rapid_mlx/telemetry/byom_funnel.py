"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

from collections.abc import Iterable

PREFLIGHT_OUTCOMES = frozenset({"passed", "refused", "no_verdict", "skipped", "cached"})

SUGGESTION_KINDS = frozenset({"mlx_build", "catalog", "none"})

SUPPORT_REQUEST_OUTCOMES = frozenset(
    {
        "not_eligible",
        "sent",
        "declined",
        "no_answer",
        "non_interactive",
        "busy",
        "unreachable",
    }
)


def begin(refs: Iterable[object], *, ref_form: str | None = None) -> None:
    return None


def set_preflight(outcome: str) -> None:
    return None


def note_refusal(
    *,
    suggestion: object,
    support_request: object,
    suggested_refs: Iterable[object] = (),
) -> None:
    return None


def note_emitted(props: object, accepted: object) -> None:
    return None


def props_for(model_ref: object, *, failed: bool) -> dict[str, object]:
    return {}
