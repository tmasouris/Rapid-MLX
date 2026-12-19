"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

import errno
import json
import re
import socket
import subprocess
import urllib.error
from collections.abc import Callable, Iterator
from pathlib import Path

from rapid_mlx.runtime.optional_runtime import (
    MissingServingExtraError,
    OptionalRuntimeMissing,
)

_EXCEPTION_CHAIN_LIMIT = 32


def _closed_failure_stage(value: object) -> str | None:
    """Return ``value`` when it is a registry-known failure stage, else ``None``.

    The closed set lives with the server-start emitter (single source, same
    enum as ``server_start_state``). Anything else is dropped rather than
    guessed: an invalid stage must be omitted, not leak a free string.
    """
    if not isinstance(value, str) or not value:
        return None
    from rapid_mlx.telemetry.server_start import _FAILURE_STAGES

    return value if value in _FAILURE_STAGES else None


def size_bucket(size_bytes: int | None) -> str:
    """Map checkpoint bytes to the registry's closed GiB scale."""
    if (
        not isinstance(size_bytes, int)
        or isinstance(size_bytes, bool)
        or size_bytes < 0
    ):
        return "unknown"
    gib = 1024**3
    for upper, token in (
        (gib, "lt_1gb"),
        (2 * gib, "1_2gb"),
        (4 * gib, "2_4gb"),
        (8 * gib, "4_8gb"),
        (16 * gib, "8_16gb"),
        (32 * gib, "16_32gb"),
        (64 * gib, "32_64gb"),
    ):
        if size_bytes < upper:
            return token
    return "64gb_plus"


def _exception_text(exc: BaseException) -> str:
    """Return exception text without allowing a hostile ``__str__`` to escape."""
    try:
        return str(exc)
    except BaseException:
        return ""


_PULL_PREFLIGHT_CLASSES = frozenset({"unsupported_format", "unsupported_architecture"})


def _pull_exception_chain(
    exc: BaseException, *, follow_context: bool = False
) -> Iterator[BaseException]:
    """Follow causes, optionally including unsuppressed context for telemetry."""
    current: BaseException | None = exc
    seen: set[int] = set()
    for _ in range(_EXCEPTION_CHAIN_LIMIT):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        yield current
        try:
            cause = current.__cause__
            current = (
                current.__context__
                if cause is None and follow_context and not current.__suppress_context__
                else cause
            )
        except BaseException:
            break


def pull_failure_subtype(exc: BaseException) -> str:
    """Refine ``other`` pull failures using only types and closed status ranges.

    No message, URL, model reference, or arbitrary preflight value is emitted.
    """
    from huggingface_hub.errors import HfHubHTTPError, HFValidationError

    from rapid_mlx._mirror import MirrorOnlyPullError, ResumableDownloadError
    from rapid_mlx.byom.preflight import PreflightRejectedError

    for current in _pull_exception_chain(exc, follow_context=True):
        if isinstance(current, PreflightRejectedError):
            return (
                "insufficient_memory"
                if current.failure_class == "insufficient_memory"
                else "preflight_rejected"
            )
        if isinstance(current, HFValidationError):
            return "invalid_model_ref"
        if isinstance(current, MirrorOnlyPullError):
            return "mirror_only"
        if isinstance(current, ResumableDownloadError):
            return "resumable_download"
        status = None
        if isinstance(current, HfHubHTTPError):
            status = getattr(current.response, "status_code", None)
        elif isinstance(current, urllib.error.HTTPError):
            status = current.code
        else:
            continue
        if isinstance(status, int):
            if 500 <= status < 600:
                return "http_server_error"
            if 400 <= status < 500:
                return "http_client_error"
        return "http_error"
    return "unknown"


def pull_error_class(exc: BaseException, *, follow_context: bool = False) -> str:
    """Classify a pull exception without putting its message on the wire.

    An ``HfHubHTTPError`` for a 401/403 response is ``gated``; other HTTP
    responses, including 5xx, are ``other`` because the server answered.
    ``network`` is reserved for failures to obtain a response.
    Behavioral callers follow explicit causes only; telemetry may opt into
    unsuppressed context with ``follow_context=True``.
    """
    import httpx
    from huggingface_hub.errors import HfHubHTTPError, OfflineModeIsEnabled
    from huggingface_hub.utils import (
        GatedRepoError,
        LocalEntryNotFoundError,
        RepositoryNotFoundError,
    )
    from requests import exceptions as requests_exceptions

    from rapid_mlx.byom.preflight import PreflightRejectedError

    for current in _pull_exception_chain(exc, follow_context=follow_context):
        if isinstance(current, PreflightRejectedError) and (
            current is exc or follow_context
        ):
            return (
                current.failure_class
                if current.failure_class in _PULL_PREFLIGHT_CLASSES
                else "other"
            )
        if isinstance(current, GatedRepoError):
            return "gated"
        if isinstance(current, HfHubHTTPError) and getattr(
            current.response, "status_code", None
        ) in (401, 403):
            return "gated"
        if isinstance(current, urllib.error.HTTPError):
            if current.code in (401, 403):
                return "gated"
            if current.code == 404:
                return "not_found"
            return "other"
        if isinstance(current, RepositoryNotFoundError):
            return "not_found"
        if isinstance(current, OSError) and current.errno == errno.ENOSPC:
            return "disk_full"
        if isinstance(
            current,
            (
                LocalEntryNotFoundError,
                OfflineModeIsEnabled,
                requests_exceptions.ConnectionError,
                requests_exceptions.ConnectTimeout,
                requests_exceptions.ReadTimeout,
                httpx.TransportError,
                socket.gaierror,
                urllib.error.URLError,
                TimeoutError,
            ),
        ):
            return "network"
    return "other"


def find_optional_runtime_missing(
    exc: BaseException,
) -> OptionalRuntimeMissing | None:
    """Find a typed optional-runtime failure on the explicit cause chain."""
    current: BaseException | None = exc
    seen: set[int] = set()
    for _ in range(_EXCEPTION_CHAIN_LIMIT):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        if isinstance(current, OptionalRuntimeMissing):
            return current
        try:
            current = current.__cause__
        except BaseException:
            break
    return None


def _typed_lane_backend_classes() -> tuple[type[BaseException], ...]:
    """Typed generative-lane backend failures, resolved lazily and fail-soft.

    The video lanes raise their own backend errors while the engine object is
    being constructed (config validation, pinned-revision checks), which is a
    real serve failure — but none of them is an ``OptionalRuntimeMissing`` (a
    missing extra preflights earlier and types itself) or a load boundary.
    Import lazily so the no-MLX unit lane never pulls video modules.
    """
    classes: list[type[BaseException]] = []
    try:
        from rapid_mlx.video.engine import VideoBackendUnavailableError

        classes.append(VideoBackendUnavailableError)
    except Exception:  # noqa: BLE001 - classification must never raise
        pass
    try:
        from rapid_mlx.video.wan import WanBackendError

        classes.append(WanBackendError)
    except Exception:  # noqa: BLE001 - classification must never raise
        pass
    try:
        from rapid_mlx.video.ltx25 import LTX25BackendError

        classes.append(LTX25BackendError)
    except Exception:  # noqa: BLE001 - classification must never raise
        pass
    return tuple(classes)


def serve_error_class(exc: BaseException, *, model_ref: object = None) -> str:
    """Reduce loader failures to the registry's closed serve categories."""
    try:
        from rapid_mlx.byom.preflight import PreflightRejectedError

        if isinstance(exc, PreflightRejectedError):
            # Closed by construction: unsupported_format,
            # unsupported_architecture or insufficient_memory.
            return exc.failure_class
        if find_optional_runtime_missing(exc) is not None:
            return "missing_extra"
        from huggingface_hub.errors import (
            EntryNotFoundError,
            HfHubHTTPError,
            HFValidationError,
            LocalEntryNotFoundError,
        )
        from huggingface_hub.utils import RepositoryNotFoundError

        from rapid_mlx.memory_budget import MetalPreflightError
        from rapid_mlx.model_aliases import DraftModelNotServableError
        from rapid_mlx.model_load_errors import (
            IncompatibleWeights,
            IncompleteCheckpoint,
            InvalidModelConfig,
            QuantizationMismatch,
            TokenizerLoadFailed,
        )
        from rapid_mlx.request import (
            ENGINE_ABORT_CODE_INSUFFICIENT_MEMORY,
            classify_engine_abort,
        )

        chain: list[BaseException] = []
        current: BaseException | None = exc
        seen: set[int] = set()
        for _ in range(_EXCEPTION_CHAIN_LIMIT):
            if current is None:
                break
            if id(current) in seen:
                break
            seen.add(id(current))
            chain.append(current)
            current = current.__cause__

        # Explicit load-boundary types are authoritative across the
        # cause chain. A generic outer wrapper may mention memory or corruption
        # while merely relaying one of these more precise failures.
        for current in chain:
            if isinstance(current, PreflightRejectedError):
                return current.failure_class
            if isinstance(current, MissingServingExtraError):
                return "missing_extra"
            if isinstance(current, MetalPreflightError):
                return "insufficient_memory"
            if isinstance(current, InvalidModelConfig):
                return "invalid_config"
            if isinstance(current, TokenizerLoadFailed):
                return "tokenizer_load_failed"
            if isinstance(current, IncompleteCheckpoint):
                # Missing shards/tensors in the download itself, not a
                # model/weights mismatch.
                return "corrupt_weights"
            if isinstance(current, IncompatibleWeights):
                from rapid_mlx.local_serve_diagnostics import local_serve_diagnostic

                local_detail = local_serve_diagnostic(exc, model_ref)
                if (
                    local_detail is not None
                    and local_detail[0] == "quantization_mismatch"
                ):
                    return "quantization_mismatch"
                return "incompatible_weights"
            if isinstance(current, QuantizationMismatch):
                return "quantization_mismatch"
            if isinstance(current, DraftModelNotServableError):
                # A draft-only checkpoint cannot be a primary under any
                # mlx-lm: its dedicated MTP model_type is unsupported there.
                return "unsupported_architecture"

        # Existing typed availability failures are authoritative too. Inspect
        # the full explicit cause chain before consulting message text so an
        # outer relay that happens to mention memory or corruption cannot
        # overwrite the concrete Hub/file failure beneath it. An
        # ``EntryNotFoundError`` is a missing FILE inside an existing repo:
        # same availability outcome. ``LocalEntryNotFoundError`` is excluded —
        # it is also a ``FileNotFoundError`` and must keep origin/main's
        # local-path decision below (``local_path_missing`` for a local ref).
        if any(
            isinstance(
                current,
                (
                    HfHubHTTPError,
                    RepositoryNotFoundError,
                    EntryNotFoundError,
                ),
            )
            and not isinstance(current, LocalEntryNotFoundError)
            for current in chain
        ):
            return "download_failed"
        # A malformed model reference can never resolve: name it instead of
        # letting the generic ValueError text markers miss it.
        if any(isinstance(current, HFValidationError) for current in chain):
            return "invalid_model_ref"
        if any(isinstance(current, _typed_lane_backend_classes()) for current in chain):
            return "backend_load_failed"
        for current in chain:
            # A missing Hub shard is an availability failure; a missing path or
            # shard under a user-supplied local model is not a download failure.
            # ModuleNotFoundError is handled separately below because mlx-lm
            # uses it for an unknown architecture module.
            if (
                isinstance(current, NotADirectoryError)
                and isinstance(model_ref, str)
                and Path(model_ref).suffix == ".safetensors"
                and isinstance(current.filename, str)
                and Path(current.filename).expanduser().absolute()
                == Path(model_ref).expanduser().absolute() / "config.json"
            ):
                # Preserve the existing single-file loader classification.
                # The new preflight uses the file itself as filename instead.
                return "corrupt_weights"
            if isinstance(
                current, (FileNotFoundError, NotADirectoryError)
            ) and not isinstance(current, ModuleNotFoundError):
                from rapid_mlx.local_model_path import is_local_model_ref

                if is_local_model_ref(model_ref):
                    return "local_path_missing"
                return "download_failed"
            if isinstance(current, ModuleNotFoundError):
                missing = current.name or ""
                if missing.startswith("mlx_lm.models."):
                    return "unsupported_architecture"
                text = _exception_text(current)
                if re.fullmatch(
                    r"No module named ['\"]mlx_lm\.models\.[^'\"]+['\"]", text
                ):
                    return "unsupported_architecture"

        # Text markers are deliberately last: they are less precise than the
        # typed load, Hub, and file boundaries above.
        for current in chain:
            if classify_engine_abort(current) == ENGINE_ABORT_CODE_INSUFFICIENT_MEMORY:
                return "insufficient_memory"
            text = _exception_text(current)
            if isinstance(current, ValueError):
                # mlx-lm/utils.py::_get_classes translates the module import failure
                # to exactly ``ValueError: Model type <X> not supported.``.
                if re.fullmatch(r"Model type .+ not supported\.?", text):
                    return "unsupported_architecture"
                if "does not recognize this architecture" in text:
                    return "unsupported_architecture"
            name = type(current).__name__.lower()
            if isinstance(current, RuntimeError) and re.fullmatch(
                r"\[read\] Unable to read \d+ bytes from file\.", text
            ):
                from rapid_mlx.local_serve_diagnostics import truncated_local_weights

                if truncated_local_weights(model_ref):
                    return "corrupt_weights"
            if isinstance(current, RuntimeError) and re.search(
                r"\bMetal (?:device|command buffer|library|allocation)\b",
                text,
                re.IGNORECASE,
            ):
                return "backend_load_failed"
            if isinstance(current, RuntimeError) and re.fullmatch(
                r"\[safetensor\] unsupported dtype .+", text
            ):
                # A tensor dtype this backend cannot hold, not a damaged file.
                return "incompatible_weights"
            if "safetensor" in name or any(
                marker in text.lower()
                for marker in ("safetensor", "corrupt", "checksum", "size mismatch")
            ):
                return "corrupt_weights"
        from rapid_mlx.local_serve_diagnostics import local_serve_diagnostic

        local_detail = local_serve_diagnostic(exc, model_ref)
        if local_detail is not None:
            return local_detail[0]
    except BaseException:
        return "other"
    return "other"


_STARTUP_EXCEPTION_SUBTYPES = {
    ("jinja2.exceptions", "TemplateError"): "template_error",
    ("safetensors_rust", "SafetensorError"): "safetensors_error",
    ("safetensors._safetensors_rust", "SafetensorError"): "safetensors_error",
    ("huggingface_hub.errors", "HfHubHTTPError"): "hub_error",
    ("huggingface_hub.utils._errors", "HfHubHTTPError"): "hub_error",
    ("httpx", "TimeoutException"): "timeout_error",
    ("httpx", "HTTPError"): "network_error",
    ("requests.exceptions", "Timeout"): "timeout_error",
    ("requests.exceptions", "RequestException"): "network_error",
    ("rapid_mlx.errors", "PagedCacheUnsupportedLayoutError"): "cache_layout",
    ("concurrent.futures._base", "CancelledError"): "cancelled_error",
    ("asyncio.exceptions", "CancelledError"): "cancelled_error",
}


def _explicit_cause_chain(exc: BaseException) -> list[BaseException]:
    chain: list[BaseException] = []
    current: BaseException | None = exc
    seen: set[int] = set()
    for _ in range(_EXCEPTION_CHAIN_LIMIT):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        chain.append(current)
        try:
            current = current.__cause__
        except BaseException:
            break
    return chain


def serve_failure_subtype(exc: BaseException) -> str:
    """Classify an unclassified serve failure by boundary, then exception type.

    Prefer an explicitly recorded startup boundary over the exception type.
    Never inspect messages, filenames, model references, or traceback frames.
    """
    chain = _explicit_cause_chain(exc)

    from rapid_mlx.engine_startup_errors import startup_boundary_for

    for cause in chain:
        if boundary := startup_boundary_for(cause):
            return boundary
    return _exception_subtype(chain)


def serve_failure_exception(exc: BaseException) -> str | None:
    """Exception-type token for a failure whose subtype is a startup boundary.

    A boundary such as ``cache_setup`` names the step that failed but hides
    whether it was a bad value, an unsupported cache layout or the runtime
    giving up. Returns ``None`` when the subtype already is the exception type.
    """
    chain = _explicit_cause_chain(exc)
    from rapid_mlx.engine_startup_errors import startup_boundary_for

    if not any(startup_boundary_for(cause) for cause in chain):
        return None
    return _exception_subtype(chain)


def _exception_subtype(chain: list[BaseException]) -> str:
    for cause in chain:
        for cls in type(cause).__mro__:
            subtype = _STARTUP_EXCEPTION_SUBTYPES.get(
                (cls.__module__, cls.__qualname__)
            )
            if subtype is not None:
                return subtype

    for failure_type, subtype in (
        (json.JSONDecodeError, "config_parse"),
        (subprocess.TimeoutExpired, "timeout_error"),
        (TimeoutError, "timeout_error"),
        (subprocess.SubprocessError, "subprocess_error"),
        (NotImplementedError, "not_implemented"),
        (SystemExit, "system_exit"),
        (ImportError, "import_error"),
        (OSError, "io_error"),
        (TypeError, "type_error"),
        (MemoryError, "memory_error"),
        (KeyError, "key_error"),
        (AttributeError, "attribute_error"),
        (AssertionError, "assertion_error"),
        (ValueError, "value_error"),
        (RuntimeError, "runtime_error"),
    ):
        if any(isinstance(cause, failure_type) for cause in chain):
            return subtype
    return "unknown"


def model_type(alias_or_path: object) -> str:
    """Derive the registry model type from catalog modality metadata."""
    if not isinstance(alias_or_path, str):
        return "other"
    try:
        from rapid_mlx.model_aliases import resolve_profile

        profile = resolve_profile(alias_or_path)
        if profile is None:
            from rapid_mlx.audio.registry import resolve_audio_alias

            return (
                "audio" if resolve_audio_alias(alias_or_path) is not None else "other"
            )
        modality = profile.modality
        if modality == "text":
            return "vlm" if profile.supports_image_input else "llm"
        closed_modalities = {
            "embedding": "embedding",
            "image-gen": "image-gen",
            "video-gen": "video-gen",
            "text-diffusion": "text-diffusion",
        }
        return closed_modalities.get(modality, "other")
    except Exception:
        pass
    return "other"


def emit_model_ref_checked(result: dict, *, ref_form: str | None) -> None:
    return None


def emit_model_pulled(
    model_ref: object, source: object, size_bytes: int | None
) -> None:
    return None


def emit_model_pull_failed(
    exc: BaseException,
    *,
    model_ref: object = None,
    source: object = None,
    size_bytes: int | None = None,
) -> None:
    return None


def emit_model_imported(source: object, bits: object) -> None:
    return None


def emit_model_import_failed(error_class: object, source: object, bits: object) -> None:
    return None


def emit_model_served(
    engine: object,
    alias_or_path: object,
    auto_selected: bool,
    *,
    on_complete: Callable[[bool], None] | None = None,
) -> bool:
    return False


def emit_model_serve_failed(
    exc: BaseException,
    *,
    engine: object = None,
    alias_or_path: object = None,
    auto_selected: bool = False,
    extra_recovery: object = None,
    failure_stage: object = None,
) -> None:
    return None
