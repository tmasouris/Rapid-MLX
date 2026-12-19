"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from rapid_mlx.telemetry import state

BUCKET_SPECS: tuple[tuple[int, str], ...] = (
    (1, "1"),
    (2, "2"),
    (3, "3_4"),
    (5, "5_9"),
    (10, "10_19"),
    (20, "20_49"),
    (50, "50_99"),
    (100, "100_199"),
    (200, "200_499"),
    (500, "500_999"),
    (1000, "1000_plus"),
)

BUCKETS: tuple[str, ...] = tuple(name for _, name in BUCKET_SPECS)

DAY_BUCKETS: tuple[str, ...] = ("0", "1", "2-6", "7-29", "30+")


@dataclass(frozen=True)
class BucketCrossing:
    """A milestone worth one ``inference_bucket_reached``-style event.

    ``bucket_source`` follows Orca: ``crossed_now`` when the increment
    itself moved the counter into a new bucket, ``observed_existing``
    when this install already had a counter at that bucket before we
    started tracking buckets for it (so the milestone is real but we
    cannot claim we watched it happen).

    ``observed_existing`` is **unreachable from rows this module writes**
    — every counter it creates starts at zero with its bucket tracked
    from the first increment. It is kept deliberately, for the case the
    name describes: a ``counters`` row that arrives with a count already
    past a threshold and no ``last_bucket``, which is what a future
    import, backfill or schema migration would produce. Emitting such a
    milestone as ``crossed_now`` would be a lie about when it happened.
    """

    key: str
    count: int
    bucket: str
    bucket_source: str


def db_path() -> Path:
    """Resolved at call time so ``HOME`` overrides in tests take effect."""
    return state._default_telemetry_dir() / "telemetry.db"


def bucket_for(count: int) -> str | None:
    """Orca's bucket for ``count``, or ``None`` below the first bucket."""
    bucket: str | None = None
    for minimum, name in BUCKET_SPECS:
        if count >= minimum:
            bucket = name
    return bucket


def record(key: str) -> BucketCrossing | None:
    return None


def claim_active_day(utc_date: date | datetime | str | None = None) -> bool:
    return False


def note_model_served(model_id: str) -> int:
    return 0


def first_run_date(now: datetime | None = None) -> str | None:
    return None


def days_since_first_run_bucket(now: datetime | None = None) -> str | None:
    return None
