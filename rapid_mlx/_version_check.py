"""Local installation helpers. Remote version checks are disabled."""

from __future__ import annotations

import os
import re
import sys
import sysconfig
from importlib.metadata import PackageNotFoundError, distribution
from importlib.metadata import version as pkg_version
from pathlib import Path

USER_AGENT = "rapid-mlx-cli"
CACHE_TTL_SECONDS = 24 * 3600  # 24h
_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
# ``X.Y.Z.devN`` (and other dotted-suffix builds like ``.postN``) keep the
# old ``major.minor.patch``-only behavior: they parse to the base tuple so
# dev builds compare exactly as before. Attached ``rc`` is handled below.
_DOTTED_SUFFIX_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)\.\S+$")
_RC_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)rc(\d+)$")


def _explicitly_disabled() -> bool:
    return True


def _disabled() -> bool:
    return True


def _parse_version(
    s: str,
) -> tuple[int, int, int, int | float] | None:
    """Parse a version into a comparison-capable tuple, or None.

    Returns ``(major, minor, patch, prerelease)`` where ``prerelease`` is
    the release-candidate number for an attached ``X.Y.ZrcN`` (e.g.
    ``0.13.0rc1`` → ``(0, 13, 0, 1)``) or ``inf`` for everything else that
    parses to a clean base version — a final release (``0.13.0``) or a
    dotted-suffix build (``0.13.0.dev1`` / ``0.13.0.post1``), which keep
    their historical ``major.minor.patch``-only behavior. The
    ``prerelease`` element makes any ``X.Y.ZrcN`` sort BELOW the matching
    ``X.Y.Z`` final, so an rc user reports as behind once the final ships,
    while a `devN` build stays exactly as it always was (equal to its base
    final, no new warning / no regression). Completely malformed strings
    (``0.13``, ``abc``, attached alpha/beta/``+local``) return None — those
    releases stay silent. Stdlib only (no packaging dependency); a leading
    ``v`` is tolerated.
    """
    s = s.strip()
    m = _RC_VERSION_RE.match(s)
    if m is not None:
        return (
            int(m.group(1)),
            int(m.group(2)),
            int(m.group(3)),
            int(m.group(4)),
        )
    # Final, or dotted-suffix (dev/post) build → base tuple + inf.
    m = _VERSION_RE.match(s) or _DOTTED_SUFFIX_RE.match(s)
    if m is not None:
        return (
            int(m.group(1)),
            int(m.group(2)),
            int(m.group(3)),
            float("inf"),
        )
    return None


def _python_supports(
    requires_python: str | None, version_info=sys.version_info
) -> bool:
    if not requires_python:
        return True
    try:
        from packaging.specifiers import InvalidSpecifier, SpecifierSet
    except ImportError:
        return True
    try:
        return SpecifierSet(requires_python).contains(
            ".".join(str(part) for part in version_info[:3]), prereleases=True
        )
    except InvalidSpecifier:
        return True


class ReleaseInfo:
    __slots__ = ("latest", "requires_python", "brew_stable")

    def __init__(
        self,
        latest: str,
        requires_python: str | None = None,
        brew_stable: str | None = None,
    ):
        self.latest = latest
        self.requires_python = requires_python
        self.brew_stable = brew_stable


def get_release_info(
    force_refresh: bool = False, *, need_brew: bool = False
) -> ReleaseInfo | None:
    return None


def _installed_version() -> str | None:
    try:
        return pkg_version("rapid-mlx")
    except PackageNotFoundError:
        return None


def get_latest_version(force_refresh: bool = False) -> str | None:
    """Return the latest GitHub release version, or None."""
    return None


def staleness_warning(*, allow_non_tty: bool = False) -> str | None:
    return None


def format_staleness_warning(installed: str, latest: str) -> str:
    """Format the shared one-line CLI and server update notice."""
    return (
        f"⚠ rapid-mlx {installed} is behind latest {latest} — "
        f"run `rapid-mlx upgrade` to pick up new model aliases / flags."
    )


def print_staleness_warning_if_any(*, allow_non_tty: bool = False) -> str | None:
    return None


def prompt_upgrade_if_available() -> bool:
    return False


class InstallInfo:
    """Detected install method + the right upgrade command to run.

    ``upgrade_argv`` is the form actually executed (``subprocess.run`` with
    no shell), avoiding the injection risk from interpolating
    ``sys.executable`` (or any other path that might contain spaces) into a
    shell-parsed string. ``upgrade_command`` is the cosmetic form printed
    to the user before they confirm.

    Plain class (not dataclass) so the module stays stdlib-only — staleness
    helper is loaded on every CLI startup, so we keep its import surface
    minimal.
    """

    __slots__ = ("method", "upgrade_command", "upgrade_argv", "binary_path")

    def __init__(
        self,
        method: str,
        upgrade_command: str,
        upgrade_argv: list[str],
        binary_path: str | None = None,
    ) -> None:
        self.method = method  # brew, uv, pipx, pip, install_sh, or unknown
        self.upgrade_command = upgrade_command
        self.upgrade_argv = upgrade_argv
        self.binary_path = binary_path


def install_method_label(info: InstallInfo) -> str:
    if info.method == "pip" and "--user" in info.upgrade_argv:
        return "pip --user"
    return {
        "brew": "Homebrew",
        "install_sh": "one-line installer",
        "uv": "uv tool",
        "pipx": "pipx",
        "pip": "pip",
    }.get(info.method, "unknown")


def python_upgrade_instructions(info: InstallInfo, requires_python: str) -> list[str]:
    bounds = re.findall(r"(?:^|,)\s*(>=|>|==)\s*(\d+)\.(\d+)(\.\*)?", requires_python)
    versions = [
        (int(major), int(minor) + (op == ">"))
        for op, major, minor, wildcard in bounds
        if op != "==" or wildcard
    ]
    minor = ".".join(map(str, max(versions))) if versions else "3.12"
    try:
        from packaging.specifiers import SpecifierSet

        spec = SpecifierSet(requires_python)
        for candidate in range(10, 31):
            if any(
                spec.contains(f"3.{candidate}.{patch}", prereleases=False)
                for patch in range(31)
            ):
                minor = f"3.{candidate}"
                break
    except (ImportError, ValueError):
        pass
    installer = "curl -fsSL https://rapidmlx.com/install.sh | bash"
    if info.method == "brew":
        return ["brew upgrade rapid-mlx"]
    if info.method == "install_sh":
        return [
            installer,
            f"It rebuilds ~/.rapid-mlx on Python {minor}; your settings and downloaded models are kept.",
        ]
    if info.method == "uv":
        return [f"uv tool upgrade --python {minor} rapid-mlx"]
    if info.method == "pipx":
        return [
            f"Install Python {minor} first, e.g. `brew install python@{minor}`",
            f"pipx reinstall --python python{minor} rapid-mlx",
        ]
    if info.method == "unknown" and info.upgrade_command.startswith("sudo pipx "):
        return [f"sudo pipx reinstall --global --python python{minor} rapid-mlx"]
    venv = f"~/.venvs/rapid-mlx-py{minor.replace('.', '')}"
    return [
        f"Install Python {minor} or newer (e.g. `brew install python@{minor}`), then reinstall Rapid-MLX with it, e.g. in a new environment:",
        f"python{minor} -m venv {venv} && {venv}/bin/pip install rapid-mlx",
        f"Add {venv}/bin to PATH (or call it directly); remove the old environment only after the new one works.",
        f"or use the one-line installer: `{installer}`",
    ]


def _upgrade_block(
    installed: str, release: ReleaseInfo, info: InstallInfo
) -> str | None:
    if info.method != "brew" and not _python_supports(release.requires_python):
        return "python"
    if info.method == "brew" and release.brew_stable:
        current, stable = _parse_version(installed), _parse_version(release.brew_stable)
        if current is not None and stable is not None and stable <= current:
            return "brew_lag"
    return None


def format_python_floor_warning(
    installed: str, latest: str, requires_python: str, info: InstallInfo
) -> str:
    del installed
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    lines = [
        f"⚠ rapid-mlx {latest} requires Python {requires_python}; this install runs Python {version}, so `rapid-mlx upgrade` cannot move it."
    ]
    lines.extend(
        f"  {line}" for line in python_upgrade_instructions(info, requires_python)
    )
    return "\n".join(lines)


def _normalize_version(version: str) -> tuple[tuple[int, ...], str] | None:
    match = re.match(r"(\d+(?:\.\d+)*)(.*)", version.strip().lower().removeprefix("v"))
    if match is None:
        return None
    release = [int(component) for component in match[1].split(".")]
    while len(release) > 1 and release[-1] == 0:
        release.pop()
    aliases = {
        "alpha": "a",
        "beta": "b",
        "c": "rc",
        "pre": "rc",
        "preview": "rc",
    }
    suffix = re.sub(
        r"^[._-]?(alpha|beta|preview|pre|rc|dev|post|a|b|c)",
        lambda label: aliases.get(label[1], label[1]),
        match[2],
    )
    return tuple(release), suffix


def _versions_equal(installed: str, target: str) -> bool:
    """Compare exact releases without dropping prerelease or build suffixes."""
    try:
        from packaging.version import Version
    except ImportError:
        normalized = _normalize_version(installed)
        return normalized is not None and normalized == _normalize_version(target)
    try:
        return bool(Version(installed) == Version(target))
    except ValueError:
        return False


def _version_satisfies_target(installed: str, target: str) -> bool:
    """Accept the target or a newer release appropriate for its release channel."""
    try:
        from packaging.version import Version
    except ImportError:
        if _versions_equal(installed, target):
            return True
        normalized_installed = _normalize_version(installed)
        normalized_target = _normalize_version(target)
        return bool(
            normalized_installed is not None
            and normalized_target is not None
            and not normalized_installed[1]
            and normalized_installed[0] > normalized_target[0]
        )
    try:
        installed_version = Version(installed)
        target_version = Version(target)
    except ValueError:
        return False
    return bool(
        installed_version == target_version
        or (
            installed_version > target_version
            and (target_version.is_prerelease or not installed_version.is_prerelease)
        )
    )


def installed_version_in_fresh_process(info: InstallInfo) -> str | None:
    import subprocess

    if (
        info.binary_path
        and os.access(info.binary_path, os.X_OK)
        and _launcher_belongs_to_running_install(info.binary_path)
    ):
        argv = [info.binary_path, "--version"]
        pattern = r"\brapid-mlx\s+(\d+(?:\.\d+)*\S*)"
    else:
        import site

        extra_paths = []
        if sys.prefix == sys.base_prefix and site.ENABLE_USER_SITE:
            extra_paths.append(site.getusersitepackages())
        argv = [
            sys.executable,
            "-I",
            "-c",
            "import sys, importlib.metadata as m; "
            "d = next(m.distributions(name='rapid-mlx', path=sys.argv[1:] + sys.path), None); "
            "print(d.version if d else '')",
            *extra_paths,
        ]
        pattern = r"^\s*(\S+)\s*$"
    try:
        result = subprocess.run(
            argv, capture_output=True, text=True, timeout=60, check=False
        )
        if result.returncode:
            return None
        matches = re.findall(pattern, result.stdout, re.MULTILINE)
        version = matches[-1] if matches else None
        return version if version and _versions_equal(version, version) else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def launcher_interpreter(first_line: str, second_line: str) -> str | None:
    """Return the interpreter declared by a console-script launcher."""
    if not first_line.startswith("#!"):
        return None
    if re.fullmatch(r"#!/bin/sh(?:\s+-)?\s*", first_line):
        match = re.match(
            r"^'''exec' (?:'([^']+)'|\"([^\"]+)\"|(\S+)) \"\$0\" \"\$@\"",
            second_line,
        )
        if match and match.group(2) and any(c in match.group(2) for c in "$`\\"):
            return None
        return (
            next((group for group in match.groups() if group), None) if match else None
        )
    parts = first_line[2:].strip().split(maxsplit=1)
    return parts[0] if parts else None


def _python_environment(path: str) -> str:
    """Identify the venv containing an interpreter, or its resolved executable."""
    try:
        current = os.path.abspath(path)
        for _ in range(40):
            directory = os.path.realpath(os.path.dirname(current))
            root = os.path.dirname(directory)
            if os.path.isfile(os.path.join(root, "pyvenv.cfg")):
                return os.path.normcase(root)
            if not os.path.islink(current):
                break
            target = os.readlink(current)
            if not os.path.isabs(target):
                target = os.path.join(os.path.dirname(current), target)
            current = os.path.abspath(target)
    except OSError:
        pass
    return os.path.normcase(os.path.realpath(path))


def _launcher_belongs_to_running_install(binary: str) -> bool:
    """Prove that a PATH launcher is owned by this interpreter's install.

    A same-name launcher elsewhere on PATH is not evidence about the imported
    distribution. The launcher must resolve to the active interpreter even
    when its lexical path is inside that interpreter's scripts directory: a
    stale symlink there may still target a Homebrew or pipx installation.
    """
    try:
        dist = distribution("rapid-mlx")
        if not any(entry.name == "rapid-mlx" for entry in dist.entry_points):
            return False
    except (PackageNotFoundError, OSError, ValueError):
        return False

    resolved = Path(os.path.realpath(binary))
    try:
        with resolved.open("rb") as launcher:
            first_line = launcher.readline(4096).decode("utf-8", "replace")
            second_line = launcher.readline(4096).decode("utf-8", "replace")
    except OSError:
        return False
    shebang = launcher_interpreter(first_line, second_line)
    if not shebang:
        return False
    return _python_environment(shebang) == _python_environment(sys.executable)


def _externally_managed() -> bool:
    try:
        return (Path(sysconfig.get_path("stdlib")) / "EXTERNALLY-MANAGED").is_file()
    except OSError:
        return False


def detect_install_method() -> InstallInfo:
    """Detect how rapid-mlx was installed and return the right upgrade command.

    Detection order:
      1. brew — ``rapid-mlx`` realpath under ``/Cellar/rapid-mlx``,
         ``/opt/homebrew/`` (macOS) or ``/home/linuxbrew/`` (Linux brew)
         triggers ``brew upgrade rapid-mlx`` (now in homebrew/core).
      2. install.sh — realpath under the install.sh venv at
         ``~/.rapid-mlx/`` upgrades via that environment's Python/pip.
      3. uv / pipx — realpath in that tool manager's isolated environment
         triggers its native upgrade command.
      4. pip (default) — uses ``sys.executable -m pip install --upgrade``
         so the upgrade lands in the same env that's currently running
         the CLI.
    """
    import importlib.util
    import shlex
    import shutil

    path_binary = shutil.which("rapid-mlx")
    binary = (
        path_binary
        if path_binary is not None and _launcher_belongs_to_running_install(path_binary)
        else None
    )
    if binary:
        normalized = os.path.realpath(binary)
        brew_markers = ("/Cellar/rapid-mlx", "/opt/homebrew/", "/home/linuxbrew/")
        if any(m in normalized for m in brew_markers):
            return InstallInfo(
                method="brew",
                upgrade_command="brew upgrade rapid-mlx",
                upgrade_argv=["brew", "upgrade", "rapid-mlx"],
                binary_path=binary,
            )
        # install.sh creates ``~/.rapid-mlx`` (venv) and symlinks its entry
        # point into ``~/.local/bin``. uv, pipx, and ``pip install --user``
        # use that SAME bin directory, so the launcher path is not evidence of
        # ownership. Only the resolved target identifies an install.sh venv.
        rapid_mlx_dir = os.path.normcase(os.path.realpath(Path.home() / ".rapid-mlx"))
        try:
            is_install_sh = (
                os.path.commonpath([os.path.normcase(normalized), rapid_mlx_dir])
                == rapid_mlx_dir
            )
        except ValueError:
            is_install_sh = False
        if is_install_sh:
            # Upgrade the existing environment through its package manager.
            # Never fetch and execute mutable website shell scripts here.
            argv = [sys.executable, "-m", "pip", "install", "--upgrade", "rapid-mlx"]
            if importlib.util.find_spec("pip") is None and (uv := shutil.which("uv")):
                argv = [
                    uv,
                    "pip",
                    "install",
                    "--python",
                    sys.executable,
                    "--upgrade",
                    "rapid-mlx",
                ]
            return InstallInfo(
                method="install_sh",
                upgrade_command=shlex.join(argv),
                upgrade_argv=argv,
                binary_path=binary,
            )

        # uv and pipx both resolve their shared-bin launcher into a manager-owned
        # venv. Require three signals before dispatching a manager command:
        # known/configured root, exact ``rapid-mlx/bin/rapid-mlx`` target, and
        # that manager's metadata receipt. A coincidentally named ordinary venv
        # must fall back to the running interpreter instead.
        def _is_managed_entry(venv: Path, receipt: str) -> bool:
            expected = venv / "bin" / "rapid-mlx"
            return (
                os.path.normcase(normalized)
                == os.path.normcase(os.path.realpath(expected))
                and (venv / receipt).is_file()
            )

        uv_tool_dir = os.environ.get("UV_TOOL_DIR")
        if uv_tool_dir:
            uv_roots = [Path(uv_tool_dir).expanduser()]
        else:
            data_home = os.environ.get("XDG_DATA_HOME")
            uv_data = (
                Path(data_home).expanduser()
                if data_home
                else Path.home() / ".local/share"
            )
            uv_roots = [uv_data / "uv" / "tools"]
        if any(
            _is_managed_entry(root / "rapid-mlx", "uv-receipt.toml")
            for root in uv_roots
        ):
            return InstallInfo(
                method="uv",
                upgrade_command="uv tool upgrade rapid-mlx",
                upgrade_argv=["uv", "tool", "upgrade", "rapid-mlx"],
                binary_path=binary,
            )

        global_pipx_home = Path(
            os.environ.get("PIPX_GLOBAL_HOME", "/opt/pipx")
        ).expanduser()
        if _is_managed_entry(
            global_pipx_home / "venvs" / "rapid-mlx", "pipx_metadata.json"
        ):
            return InstallInfo(
                method="unknown",
                upgrade_command="sudo pipx upgrade --global rapid-mlx",
                upgrade_argv=[],
                binary_path=binary,
            )

        pipx_home = os.environ.get("PIPX_HOME")
        if pipx_home:
            pipx_homes = [Path(pipx_home).expanduser()]
        else:
            data_home = os.environ.get("XDG_DATA_HOME")
            pipx_homes = [
                Path.home() / ".local/pipx",
                Path.home() / ".local/share/pipx",
            ]
            if data_home:
                pipx_homes.insert(0, Path(data_home).expanduser() / "pipx")
            if sys.platform == "darwin":
                pipx_homes.insert(0, Path.home() / "Library/Application Support/pipx")
        if any(
            _is_managed_entry(home / "venvs" / "rapid-mlx", "pipx_metadata.json")
            for home in pipx_homes
        ):
            return InstallInfo(
                method="pipx",
                upgrade_command="pipx upgrade rapid-mlx",
                upgrade_argv=["pipx", "upgrade", "rapid-mlx"],
                binary_path=binary,
            )

    import site

    import rapid_mlx

    user_site = Path(os.path.realpath(site.getusersitepackages()))
    package_file = Path(os.path.realpath(rapid_mlx.__file__))
    is_user = sys.prefix == sys.base_prefix and user_site in package_file.parents
    argv = [sys.executable, "-m", "pip", "install"]
    if is_user and _externally_managed():
        argv.append("--break-system-packages")
    if is_user:
        argv.append("--user")
    argv.extend(["--upgrade", "rapid-mlx"])
    return InstallInfo(
        method="pip",
        upgrade_command=shlex.join(argv),
        upgrade_argv=argv,
        binary_path=binary,
    )
