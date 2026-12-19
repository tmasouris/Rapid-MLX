"""Compatibility types and disabled telemetry entry points."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ProcessRole(Enum):
    """Which kind of process is asking for a consent decision."""

    INTERACTIVE_CLI = "interactive_cli"
    HEADLESS_CLI = "headless_cli"
    DESKTOP = "desktop"
    SIDECAR = "sidecar"


@dataclass(frozen=True)
class StoredConsent:
    """What the consent file says, stripped to the fields this table reads.

    ``consent=None`` means the field is absent (never prompted / no record).
    ``recorded_version`` is the version string stored next to the decision;
    it may be missing or garbage, in which case the record is not legacy.
    ``notice_revision_seen`` is the highest disclosure revision this install
    has been shown; ``None`` means never. Negative values are accepted and
    simply count as "absent" against :data:`DISCLOSURE_REVISION`.
    """

    consent: bool | None
    recorded_version: str | None
    notice_revision_seen: int | None


@dataclass(frozen=True)
class WriteBack:
    """What the caller must persist after acting on a :class:`Decision`.

    ``set_consent_true``: overwrite the stored ``consent`` with ``True``
    (legacy-refusal migration, row 4 — takes effect from the next run).
    ``stamp_version``: write the running rapid-mlx version next to the
    decision. ``mark_notice_seen``: record :data:`DISCLOSURE_REVISION` as
    the notice revision this install has seen.
    """

    set_consent_true: bool
    stamp_version: bool
    mark_notice_seen: bool


@dataclass(frozen=True)
class Decision:
    """The outcome for one run of one process.

    ``upload_now``: telemetry may be uploaded in this run.

    ``deliver_notice``: when True, the caller MUST deliver the current
    disclosure notice BEFORE the first upload of this run. Rows 1 and 7
    return ``upload_now=True`` together with ``deliver_notice=True``; the
    privacy invariant — nothing is uploaded before the current disclosure
    revision has been delivered on this install — rests on that ordering.

    ``write_back``: what the caller must persist (see :class:`WriteBack`).

    ``reason``: one of the machine strings in :data:`KNOWN_REASONS`.
    """

    upload_now: bool
    deliver_notice: bool
    write_back: WriteBack
    reason: str


def decide(
    stored: StoredConsent,
    role: ProcessRole,
    *,
    kill_switch_active: bool,
    running_version: str,
) -> Decision:
    return Decision(False, False, WriteBack(False, False, False), "disabled")
