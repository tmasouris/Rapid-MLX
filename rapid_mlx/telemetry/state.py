"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ENV_VAR = "RAPID_MLX_TELEMETRY"

DO_NOT_TRACK_ENV = "DO_NOT_TRACK"

CI_ENV_VARS = (
    "CI",
    "GITHUB_ACTIONS",
    "GITLAB_CI",
    "CIRCLECI",
    "TRAVIS",
    "BUILDKITE",
    "JENKINS_URL",
    "TEAMCITY_VERSION",
)

CURRENT_CONSENT_SCHEMA_VERSION = 2


@dataclass(frozen=True)
class ResetItemResult:
    """Outcome for one persisted item handled by :func:`reset_state`."""

    existed: bool
    succeeded: bool
    error_types: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResetStateResult:
    """Structured, path-free result for a best-effort telemetry reset."""

    consent_file: ResetItemResult
    consent_lock: ResetItemResult
    client_id: ResetItemResult
    byom_suggestion_ledger: ResetItemResult = ResetItemResult(False, True)
    activation_markers: tuple[ResetItemResult, ...] = ()
    activation_marker_scan: ResetItemResult = ResetItemResult(False, True)
    client_id_rotation_errors: tuple[str, ...] = ()

    @property
    def incomplete(self) -> bool:
        return any(
            item.existed and not item.succeeded
            for item in (
                self.consent_file,
                self.consent_lock,
                self.client_id,
                self.byom_suggestion_ledger,
                self.activation_marker_scan,
                *self.activation_markers,
            )
        ) or bool(self.client_id_rotation_errors)

    @property
    def found_state(self) -> bool:
        return any(
            item.existed
            for item in (
                self.consent_file,
                self.consent_lock,
                self.client_id,
                self.byom_suggestion_ledger,
                *self.activation_markers,
            )
        )


def _default_telemetry_dir() -> Path:
    """Resolved at call time so ``HOME`` overrides in tests take effect."""
    return Path.home() / ".rapid-mlx"


def client_id_path() -> Path:
    return _default_telemetry_dir() / "telemetry-client-id"


def consent_path() -> Path:
    return _default_telemetry_dir() / "telemetry-consent.yaml"


@dataclass(frozen=True)
class ConsentState:
    """The on-disk record of the user's opt-in answer.

    ``consent=False`` is meaningfully different from "no file exists":
    the former means the user was prompted and said no (don't re-prompt),
    the latter means we still owe them the first-run disclosure.
    """

    consent: bool
    prompted_at: str  # ISO-8601 UTC, "Z" suffix
    prompted_version: str  # rapid-mlx version that showed the prompt
    # Defaults to the OLDEST schema (1), not the current one: a ConsentState
    # built without an explicit version is treated as the most conservative
    # (re-promptable) record. Only ``record_consent`` — the one place that
    # actually captures a fresh opt-in — stamps ``CURRENT_CONSENT_SCHEMA_VERSION``
    # explicitly. Defaulting to CURRENT here would let a partially-constructed
    # or legacy record read as "already consented under the newest disclosure"
    # and silently bypass the re-consent gate.
    schema_version: int = 1


def get_consent_state() -> ConsentState | None:
    return None


def record_consent(consent: bool, *, rapid_mlx_version: str) -> ConsentState:
    return ConsentState(False, "", "")


def get_or_create_client_id() -> str:
    return ""


def read_client_id() -> str | None:
    return None


def session_id() -> str:
    return ""


def rotate_client_id() -> str:
    return ""


def _validate_activation_kind(kind: str) -> None:
    """Reject any ``kind`` not on the fixed allowlist BEFORE it reaches a path.

    Defense in depth: ``kind`` is interpolated into a filename, so an
    unvalidated value with ``../`` (or a separator) could escape
    ``~/.rapid-mlx`` and have ``claim_activation_marker`` create dirs/files
    outside it. Validating here keeps the state layer safe regardless of
    whether the caller is Python or the desktop. Imported lazily to keep state
    import-light.
    """
    from rapid_mlx.telemetry.activation_spec import ACTIVATION_KINDS

    if kind not in ACTIVATION_KINDS:
        raise ValueError(f"unknown activation kind: {kind!r}")


def activation_marker_path(kind: str) -> Path:
    """Path to the once-per-install marker for an activation ``kind``.

    One file per kind so ``first_inference`` / ``model_pull`` /
    ``agent_setup`` are claimed independently. Kept beside the consent /
    client-id files under ``~/.rapid-mlx/``. ``kind`` is validated against the
    allowlist so no caller-controlled string can be interpolated into a path
    that escapes the telemetry dir.
    """
    _validate_activation_kind(kind)
    return _default_telemetry_dir() / f"activation_seen_{kind}"


def claim_activation_marker(kind: str) -> bool:
    return False


def reset_state() -> ResetStateResult:
    missing = ResetItemResult(False, True)
    return ResetStateResult(missing, missing, missing)


def _env_kill_switch_reason() -> str | None:
    return "disabled"


def _env_kill_switch_active() -> bool:
    return True


def set_cli_kill_switch(active: bool) -> None:
    return None


def is_enabled(*, cli_no_telemetry: bool = False) -> bool:
    return False


def consent_source(*, cli_no_telemetry: bool = False) -> str:
    return "disabled"


_cli_kill_switch_active = True
