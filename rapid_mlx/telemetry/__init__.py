# SPDX-License-Identifier: Apache-2.0
"""Compatibility API for builds with telemetry permanently disabled."""

from rapid_mlx.telemetry.state import (
    ConsentState,
    consent_source,
    get_consent_state,
    get_or_create_client_id,
    is_enabled,
    read_client_id,
    record_consent,
    reset_state,
)

__all__ = [
    "ConsentState",
    "consent_source",
    "get_consent_state",
    "get_or_create_client_id",
    "is_enabled",
    "record_consent",
    "read_client_id",
    "reset_state",
]
