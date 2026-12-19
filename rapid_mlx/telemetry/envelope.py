"""Compatibility types and disabled telemetry entry points."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime


def build_batch_item(
    event_name: str,
    props: Mapping[str, object],
    common: Mapping[str, object],
    *,
    occurred_at: datetime | None = None,
) -> dict[str, object] | None:
    return None


def build_batch(
    items: Sequence[Mapping[str, object]], api_key: str
) -> dict[str, object] | None:
    return None
