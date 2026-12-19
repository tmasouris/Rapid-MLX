import socket

import pytest

from rapid_mlx import _network_policy as policy
from rapid_mlx import _version_check
from rapid_mlx.telemetry import consent_runtime, state
from rapid_mlx.telemetry.track import track


def test_reporting_stays_off(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("RAPID_MLX_TELEMETRY", "1")
    state.record_consent(True, rapid_mlx_version="1.0")
    assert not state.is_enabled()
    assert not consent_runtime.upload_allowed()
    assert not state.get_or_create_client_id()
    assert not track("app_opened", {})
    assert _version_check.get_latest_version(force_refresh=True) is None
    assert not list(tmp_path.iterdir())


def test_loopback_only():
    assert socket.getaddrinfo("127.0.0.1", 8000)
    with pytest.raises(PermissionError):
        socket.getaddrinfo("example.invalid", 443)
    with pytest.raises(PermissionError):
        policy._audit("socket.connect", (None, ("192.0.2.1", 443)))


def test_pull_scope(monkeypatch):
    address = ("192.0.2.1", 443)
    monkeypatch.setattr(policy, "_resolve", lambda *_: [(2, 1, 6, "", address)])
    policy.set_pull(True)
    try:
        with pytest.raises(PermissionError):
            policy._audit("socket.getaddrinfo", ("huggingface.co.example.invalid", 443))
        socket.getaddrinfo("huggingface.co", 443)
        policy._audit("socket.connect", (None, address))
        with pytest.raises(PermissionError):
            policy._audit("socket.connect", (None, (address[0], 80)))
    finally:
        policy.set_pull(False)
    with pytest.raises(PermissionError):
        policy._audit("socket.connect", (None, address))
