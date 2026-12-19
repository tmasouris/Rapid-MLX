"""Local compatibility helpers; telemetry is disabled."""

from __future__ import annotations

import os
import re
from urllib.request import getproxies

LOCAL = "<local>"

CUSTOM = "<custom>"

_SENTINELS: frozenset[str] = frozenset({LOCAL, CUSTOM})

_MAX_ID_LEN = 96

_MODEL_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}(?:/[A-Za-z0-9._-]{1,64})?$")

_HF_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}/[A-Za-z0-9._-]{1,64}$")

_HF_TOKEN_ENV_VARS: tuple[str, ...] = (
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
    "HUGGINGFACE_HUB_TOKEN",
    "HF_API_TOKEN",
)

_HF_NETWORK_OVERRIDE_ENV_VARS: frozenset[str] = frozenset(
    {
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
    }
)

_CANONICAL_HF_ENDPOINT = "https://huggingface.co"


def hub_endpoint_is_canonical() -> bool:
    """Whether the configured Hub endpoint names the canonical Hub.

    ``huggingface_hub`` routes every request through ``constants.ENDPOINT``
    (seeded from ``HF_ENDPOINT``), so an operator can point the whole
    library at an internal registry or a mirror. Both remaining
    ``note_hub_fetch`` call sites inherit that — which makes their
    "anonymous success" evidence about *that* host, not about public
    readability on huggingface.co.

    This checks configuration, not the connected peer. Call
    :func:`_hub_connection_can_prove_public` before recording proof.

    Fail-closed: anything we cannot read, or cannot recognise as the canonical
    endpoint, answers ``False``.
    """
    raw = ""
    try:
        from huggingface_hub import constants as hf_constants

        raw = getattr(hf_constants, "ENDPOINT", "") or ""
    except Exception:
        raw = ""
    if not raw:
        raw = os.environ.get("HF_ENDPOINT") or ""
    if not isinstance(raw, str):
        # A non-str ``ENDPOINT`` is a library state we cannot read. The
        # docstring above promises ``False`` for that, so return it here
        # instead of raising ``AttributeError`` into a caller's blanket
        # handler and relying on that handler to keep us fail-closed.
        return False
    normalised = raw.strip().rstrip("/").lower()
    if not normalised:
        # Neither set: huggingface_hub's own default is the canonical Hub.
        return True
    return normalised == _CANONICAL_HF_ENDPOINT


def _hub_connection_can_prove_public() -> bool:
    """Whether ambient Hub networking is safe enough to mint public proof.

    A canonical endpoint string alone does not establish which peer served a
    request. Proxies can terminate TLS, and custom CA bundles can make their
    certificates trusted. Refuse proof whenever either is configured rather
    than pinning a certificate chain that Hugging Face may legitimately
    rotate.

    This is intentionally a conservative configuration check, not peer
    verification. It cannot detect hosts-file or split-horizon DNS overrides
    backed by a certificate trusted by the machine's default trust store.
    """
    try:
        for name, value in os.environ.items():
            if name.upper() in _HF_NETWORK_OVERRIDE_ENV_VARS and value.strip():
                return False
        # HTTPX obtains proxies through urllib, which also includes macOS and
        # Windows system proxy settings. Checking only environment variables
        # would miss the common corporate configuration on those platforms.
        proxies = getproxies()
        if any(proxies.get(scheme) for scheme in ("http", "https", "all")):
            return False
        return hub_endpoint_is_canonical()
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception:
        return False


def hf_auth_state() -> bool | None:
    """Tri-state look at the ambient Hub credentials.

    * ``True``  — a token is visible to this process.
    * ``False`` — definitively no token.
    * ``None``  — **cannot tell**: no ``huggingface_hub`` to ask, or the
      token file would not read.

    The three answers are deliberately distinct. "Cannot tell" must be
    fail-closed on the *read* side (:func:`hf_auth_in_use`) but must NOT
    be treated as evidence on the *write* side: a momentary probe failure
    is not a reason to latch the process or to delete proof that another
    process earned (see :func:`note_hub_fetch`).
    """
    for var in _HF_TOKEN_ENV_VARS:
        if (os.environ.get(var) or "").strip():
            return True
    try:
        from huggingface_hub import get_token
    except Exception:
        return None
    try:
        return bool(get_token())
    except Exception:
        return None


def hf_auth_in_use() -> bool:
    """Whether a Hugging Face token is or has been available to this process.

    Fail-closed: "cannot tell" answers ``True`` — "assume authenticated" —
    because the only thing this answer gates is permission to report a
    repo id.

    A *positively observed* token **latches** for the life of the process.
    A token that was visible at load time may have opened a gated repo
    whose weights are now resident; dropping ``HF_TOKEN`` from the
    environment afterwards must not turn that repo into a reportable
    public name. "Cannot tell" does not latch — it is not an observation.
    """
    global _auth_seen
    if _auth_seen:
        return True
    try:
        state = hf_auth_state()
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception:
        # The module's never-raise contract reaches here too: a probe that
        # explodes is the definition of "cannot tell", so fail closed.
        return True
    if state is True:
        _auth_seen = True
        return True
    return state is None


def _revoke_proof(repo_id: str) -> None:
    return None


def note_hub_fetch(repo_id: str) -> None:
    return None


def is_proven_public(repo_id: str) -> bool:
    return False


def _looks_local(ref: str) -> bool:
    from rapid_mlx.telemetry.redact import normalize_model_path

    if normalize_model_path(ref) == LOCAL:
        return True
    try:
        return os.path.exists(ref)
    except (OSError, ValueError):
        return True


def _capped(value: str) -> str:
    """Pattern + length cap — the last gate before a value can be reported."""
    if len(value) > _MAX_ID_LEN or not _MODEL_ID_RE.match(value):
        return CUSTOM
    return value


def telemetry_model_id(model_ref: object) -> str:
    return CUSTOM


def engine_telemetry_id(engine: object) -> str:
    return CUSTOM


def served_model_id(requested: object = None) -> str:
    return CUSTOM
