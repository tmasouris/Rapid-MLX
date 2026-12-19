"""Runtime network policy for the private distribution."""

import ipaddress
import os
import socket
import sys

_pull = False
_addresses: set[str] = set()
_resolve = socket.getaddrinfo


def _local(host):
    if isinstance(host, bytes):
        host = host.decode("ascii")
    if host in ("localhost", "localhost."):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _model_host(host):
    if isinstance(host, bytes):
        host = host.decode("ascii")
    return (
        _pull
        and isinstance(host, str)
        and (host == "huggingface.co" or host.endswith((".huggingface.co", ".hf.co")))
    )


def _getaddrinfo(host, port, *args, **kwargs):
    results = _resolve(host, port, *args, **kwargs)
    if _model_host(host) and port in (443, "443"):
        _addresses.update(address[0] for *_, address in results)
    return results


def _audit(event, args):
    if event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
        host = args[0]
        if host is None or _local(host) or _model_host(host):
            return
    elif event in ("socket.connect", "socket.sendto", "socket.sendmsg", "socket.bind"):
        address = args[1]
        if not isinstance(address, tuple) or _local(address[0]):
            return
        if (
            event == "socket.connect"
            and _pull
            and address[1] == 443
            and address[0] in _addresses
        ):
            return
    elif event == "subprocess.Popen":
        executable = os.path.basename(os.fsdecode(args[0]))
        if executable not in {
            "curl",
            "wget",
            "gh",
            "git",
            "brew",
            "pip",
            "pip3",
            "uv",
            "uvx",
            "npx",
            "ssh",
            "cloudflared",
            "ngrok",
        }:
            return
    else:
        return
    raise PermissionError("External networking disabled in this Rapid-MLX build")


def install():
    socket.getaddrinfo = _getaddrinfo
    sys.addaudithook(_audit)


def set_pull(active):
    global _pull
    _addresses.clear()
    _pull = active
