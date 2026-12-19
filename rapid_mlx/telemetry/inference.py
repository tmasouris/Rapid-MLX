"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

from collections.abc import AsyncIterable, AsyncIterator
from typing import Any

_MODEL_TYPES = frozenset(
    {
        "llm",
        "vlm",
        "embedding",
        "rerank",
        "image-gen",
        "video-gen",
        "text-diffusion",
        "audio",
        "other",
    }
)


def model_type_token(source: object | None) -> str:
    """Classify a resolved engine/profile into the registry vocabulary."""
    try:
        if source is None:
            return "other"
        if isinstance(source, str):
            return source if source in _MODEL_TYPES else "other"

        modality = getattr(source, "modality", None)
        if modality == "text":
            return "vlm" if getattr(source, "supports_image_input", False) else "llm"
        if isinstance(modality, str) and modality in _MODEL_TYPES - {
            "llm",
            "vlm",
            "other",
        }:
            return modality
        if getattr(source, "is_image_gen", False):
            return "image-gen"
        if getattr(source, "is_video_gen", False):
            return "video-gen"
        if getattr(source, "is_embedding", False):
            return "embedding"
        if getattr(source, "is_audio", False):
            return "audio"
        return "vlm" if getattr(source, "is_mllm", False) else "llm"
    except Exception:
        return "other"


_ABORT_CODE_CLASSES = {
    "insufficient_memory": "insufficient_memory",
    "engine_aborted": "engine_aborted",
    # A GPU-hold stop is a kind of engine abort; counting it under the
    # existing class keeps the upload schema unchanged.
    "gpu_interrupted": "engine_aborted",
    "model_replacement": "model_replaced",
}


def classify_inference_failure(
    exc: BaseException | None, *, abort_first: bool = True
) -> str:
    """Map a failed request's exception onto the closed ``inference_error_class``.

    Mirrors the decisions the routes already make, through the SAME predicates
    (``rapid_mlx.request``), in the SAME order as the calling handler:

    * ``abort_first=True`` (chat, completions, stream wrappers): engine abort
      category first, then chat-template, media-input and per-batch-cap
      errors -- the chat handler's order.
    * ``abort_first=False`` (the anthropic and non-stream /v1/responses
      handlers): those handlers test the template / media / batch-cap
      predicates BEFORE anything else, so an abort whose text matches one is
      answered as that 400 and must be classified as it; the abort category
      applies only after them.

    The exception text is read here, inside the process, but only a registry
    enum value is ever returned — never ``str(exc)``. Total: any unexpected
    input or internal failure yields ``"other"``.
    """
    try:
        if exc is None:
            return "other"
        from rapid_mlx import request as request_module

        def abort_class() -> str | None:
            if isinstance(exc, request_module.InferenceAbortedError):
                code = request_module.inference_aborted_error_code(exc)
                return _ABORT_CODE_CLASSES.get(code, "other")
            return None

        if abort_first:
            aborted = abort_class()
            if aborted is not None:
                return aborted
        if request_module.is_chat_template_error(exc):
            return "template_error"
        if request_module.is_media_input_error(exc):
            return "media_input_invalid"
        if request_module.is_batch_cap_error(exc):
            return "prompt_too_large"
        return abort_class() or "other"
    except Exception:
        return "other"


def emit_completed_request(
    *,
    model: str,
    endpoint: str,
    caller_agent: str | None,
    caller_client: str | None,
    result: str,
    error_class: str | None = None,
) -> None:
    return None


def emit_capability_rejected(
    capability: str,
    *,
    reject_reason: str | None = None,
    model_type: str = "other",
    model: str | None = None,
    caller_agent: str | None = None,
    caller_client: str | None = None,
) -> None:
    return None


async def emit_failed_on_stream_error(
    source: AsyncIterable[Any],
    *,
    model: str,
    endpoint: str,
    caller_agent: str | None,
    caller_client: str | None,
    failure_latch: list[bool] | None = None,
) -> AsyncIterator[Any]:
    try:
        async for item in source:
            yield item
    except Exception:
        if failure_latch is not None:
            failure_latch[:] = [True]
        raise


def request_caller_headers(request: Any | None) -> tuple[str | None, str | None]:
    return (None, None)
