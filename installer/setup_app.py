"""Animated cross-platform setup for Heretic Studio.

AGPL-3.0-or-later. This installer does not vendor p-e-w/heretic core source.
``heretic-llm`` is an optional external CLI: https://github.com/p-e-w/heretic

Processes are started with ``shell=False`` and an argv list. Install paths and
payload paths are confined with ``Path.resolve()``. Release bytes are accepted
only over HTTPS and only when they match ``SHA256SUMS.txt``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import threading
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping
from urllib.parse import urlparse

VERSION = "0.3.2"
UPSTREAM_HERETIC = "https://github.com/p-e-w/heretic"
LOCALE_CODES = ("en", "ko-KR", "ja", "zh-CN", "de", "es", "fr", "pt-BR")
# Linux GUI backend record.
# Chosen extra: pyside6 (pip requirement pywebview[pyside6]).
# License: PySide6 is LGPL-3.0, which this AGPL-3.0-or-later installer may depend on.
# Rejected: pywebview[qt], because that extra installs PyQt6 (GPL-3.0-only).
# Importing PySide6 shows that the pip extra is present. It does not show that
# the OS GUI libraries opened a window. If the extra cannot be pinned, setup
# names the GTK system packages and rolls back.
LINUX_WEBVIEW_EXTRA = "pyside6"
LINUX_WEBVIEW_REQUIREMENT = "pywebview[pyside6]>=5.3,<7"
_OTHER_WEBVIEW_REQUIREMENT = "pywebview>=5.3,<7"
_BASE_RUNTIME_PROBE = "import fastapi, uvicorn, pydantic, httpx, cryptography, webview"
_LINUX_RUNTIME_PROBE = _BASE_RUNTIME_PROBE + ", PySide6"
# Importing the Cocoa backend loads PyObjC. A pure-Python webview import does not.
_COCOA_BACKEND_PROBE = "import webview.platforms.cocoa"
_LINUX_GTK_GUIDANCE = (
    "pywebview[pyside6] is unavailable. Install GTK packages python3-gi, "
    "python3-gi-cairo, gir1.2-gtk-3.0, and gir1.2-webkit2-4.1, then retry. "
    "PyQt6 (pywebview[qt], GPL-3.0) is not used. Setup was rolled back."
)
_DEST_EXISTS = "The install folder already exists. Choose another path or uninstall first."
PAYLOAD_ENTRIES = (
    "heretic_studio.html",
    "desktop.py",
    "LICENSE",
    "README.md",
    "RELEASE_NOTES.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "run_desktop.bat",
    "run_desktop.sh",
    "build_pyinstaller.spec",
    "backend",
    "locales",
    "installer/setup_ui.html",
    "installer/setup_app.py",
    "installer/linux-install.sh",
    "installer/brand/heretic-studio.png",
    "installer/brand/heretic-studio.ico",
    "installer/brand/heretic-studio.icns",
)
_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"hf_[A-Za-z0-9]{10,}"), "hf_[REDACTED]"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "ghp_[REDACTED]"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "github_pat_[REDACTED]"),
    (re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
)
_SUM_LINE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(\S.*?)\s*$")
_FETCH_CAP = 512 * 1024 * 1024
Runner = Callable[[list[str]], int]
ShortcutWriter = Callable[[Path, Path], None]


class InstallError(Exception):
    """Recoverable setup failure. The message is safe to show in the UI."""


class PathEscapeError(InstallError):
    """A path resolved outside the directory it was allowed to use."""


class InstallCancelled(InstallError):
    """The operator cancelled the setup. Temporary files were removed."""


class CancelToken:
    def __init__(self) -> None:
        self._flag = False
        self._lock = threading.Lock()

    def cancel(self) -> None:
        with self._lock:
            self._flag = True

    def checkpoint(self) -> None:
        with self._lock:
            cancelled = self._flag
        if cancelled:
            raise InstallCancelled("Installation cancelled. Temporary files were removed.")


@dataclass
class InstallRequest:
    source_root: Path
    dest: Path
    files: list[str]
    required_bytes: int
    free_bytes: int | None = None
    platform_name: str = "linux"
    home: Path | None = None
    environ: Mapping[str, str] | None = None
    desktop: bool = False
    start_menu: bool = False
    app_launcher: bool = False
    install_heretic_llm: bool = False
    accept_license: bool = False
    cancel: CancelToken | None = None
    runner: Runner | None = None
    shortcut_writer: ShortcutWriter | None = None
    python_exe: str = sys.executable
    python_version: tuple[int, int] = (sys.version_info[0], sys.version_info[1])
    sums_text: str | None = None
    allowed_root: Path | None = None
    applications_writable: bool = False
    on_progress: Callable[[str, int, str], None] | None = None


@dataclass
class InstallResult:
    dest: Path
    payload_dir: Path
    shortcuts: list[Path] = field(default_factory=list)
    manifest: Path | None = None
    platform_name: str = "linux"


@dataclass
class _ShortcutRestore:
    """Bytes or symlink target captured before a launcher path is replaced.

    ``mode`` is ``stat.S_IMODE`` of a regular file. Symlinks store only the
    target and the link kind, never the target file's permissions.
    """

    path: Path
    kind: str
    payload: bytes = b""
    target: str = ""
    mode: int | None = None


def redact(text: str) -> str:
    """Mask token-shaped substrings before they reach a log or an error."""
    if not text:
        return text
    sanitized = text
    for pattern, replacement in _SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


def resolve_inside(base_dir: Path, candidate: str | Path, *, follow_symlinks: bool = True) -> Path:
    """Resolve ``candidate`` and refuse anything outside ``base_dir``.

    ``follow_symlinks=False`` keeps the final path entry in place so a shortcut
    symlink can be removed without treating its target as the path to delete.
    """
    base_resolved = base_dir.resolve()
    target = Path(candidate)
    if target.is_absolute():
        parent = target.parent
        name = target.name
    else:
        parent = base_resolved / target.parent
        name = target.name
    if follow_symlinks:
        resolved = (parent / name).resolve()
    else:
        resolved = parent.resolve() / name
    if not resolved.is_relative_to(base_resolved):
        raise PathEscapeError("Path escapes the allowed directory.")
    return resolved


def normalize_destination(raw: str, *, allowed_root: Path | None = None) -> Path:
    """Resolve a user install path and refuse ``..`` or symlink escapes."""
    if not isinstance(raw, str) or not raw.strip() or "\x00" in raw:
        raise InstallError("Install path is empty or invalid.")
    path = Path(raw.strip())
    if any(part == ".." for part in path.parts):
        raise PathEscapeError("Install path cannot contain '..'.")
    if not path.is_absolute():
        raise InstallError("Install path must be absolute.")
    current = Path(path.parts[0])
    for part in path.parts[1:]:
        current = current / part
        if current.exists() and current.is_symlink():
            raise PathEscapeError("Install path cannot pass through a symlink.")
    resolved = path.resolve()
    if allowed_root is not None:
        return resolve_inside(allowed_root, resolved)
    return resolved


def verify_sha256_digest(data: bytes, expected_hex: str) -> bool:
    """Constant-time SHA-256 check. Same rule as ``backend.security``."""
    cleaned = expected_hex.strip().lower()
    if len(cleaned) != 64 or any(char not in "0123456789abcdef" for char in cleaned):
        return False
    actual = hashlib.sha256(data).hexdigest().lower()
    return secrets.compare_digest(actual, cleaned)


def parse_sha256sums(text: str) -> dict[str, str]:
    """Parse GNU ``SHA256SUMS.txt`` lines. Names that climb out are rejected."""
    found: dict[str, str] = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _SUM_LINE.match(line)
        if not match:
            raise InstallError(f"Malformed SHA256SUMS.txt at line {lineno}.")
        name = match.group(2).strip()
        parts = Path(name).parts
        if (
            not name
            or "\\" in name
            or name.startswith("/")
            or ":" in name
            or any(part == ".." for part in parts)
        ):
            raise InstallError(f"Refusing unsafe checksum name at line {lineno}.")
        found[name] = match.group(1).lower()
    if not found:
        raise InstallError("SHA256SUMS.txt is empty.")
    return found


def read_sha256sums_file(path: Path) -> str:
    """Read a bundle ``SHA256SUMS.txt`` as LF text.

    This manifest verifies the source payload bytes that setup copies.
    A release workflow writes a separate checksum list from the published
    installer files. A missing or empty manifest is an error. CRLF and CR
    line endings are normalized to LF before the text is parsed or returned.
    """
    if path.is_symlink() or not path.is_file():
        raise InstallError("SHA256SUMS.txt is missing. Setup was rolled back.")
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise InstallError("SHA256SUMS.txt is missing. Setup was rolled back.") from exc
    text = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n").decode("utf-8")
    if "\r" in text:
        text = text.replace("\r", "")
    if not text.endswith("\n"):
        text += "\n"
    parse_sha256sums(text)
    return text


def webview_requirement(platform_name: str) -> str:
    """Pip requirement for the Studio GUI runtime on ``platform_name``."""
    if platform_name != "linux":
        return _OTHER_WEBVIEW_REQUIREMENT
    if LINUX_WEBVIEW_EXTRA != "pyside6":
        raise InstallError(_LINUX_GTK_GUIDANCE)
    return LINUX_WEBVIEW_REQUIREMENT


def runtime_probe(platform_name: str) -> str:
    """Import check for the runtime. Linux also imports the chosen GUI backend."""
    if platform_name == "linux":
        return _LINUX_RUNTIME_PROBE
    return _BASE_RUNTIME_PROBE


def assert_https_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise InstallError("Release assets must be fetched over HTTPS.")
    return url


def urllib_fetch(url: str, timeout: float = 60) -> bytes:
    """Download one HTTPS URL. Redirects are refused so the scheme cannot change."""
    assert_https_url(url)

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
            raise InstallError("Redirects are not followed for release downloads.")

    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": f"HereticStudioSetup/{VERSION}"})
    try:
        with opener.open(request, timeout=timeout) as response:
            assert_https_url(response.geturl())
            chunks: list[bytes] = []
            total = 0
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                total += len(block)
                if total > _FETCH_CAP:
                    raise InstallError("Release asset is larger than 512 MiB.")
                chunks.append(block)
    except InstallError:
        raise
    except Exception as exc:
        raise InstallError("Could not download the release asset.") from exc
    return b"".join(chunks)


def download_verified(
    *,
    url: str,
    dest: Path,
    member_name: str,
    sums_text: str,
    fetch: Callable[[str], bytes] | None = None,
) -> Path:
    """Save ``url`` to ``dest`` only when its SHA-256 matches ``sums_text``.

    On a mismatch or a write error the partial file is deleted and nothing is
    published at ``dest``.
    """
    assert_https_url(url)
    if any(part == ".." for part in Path(member_name).parts):
        raise PathEscapeError("Checksum member escapes the download directory.")
    partial = dest.with_name(dest.name + ".partial")
    published = False
    try:
        data = fetch(url) if fetch is not None else urllib_fetch(url)
        partial.parent.mkdir(parents=True, exist_ok=True)
        if partial.is_symlink():
            partial.unlink()
        partial.write_bytes(data)
        sums = parse_sha256sums(sums_text)
        expected = sums.get(member_name)
        if expected is None or not verify_sha256_digest(data, expected):
            raise InstallError(
                f"SHA-256 mismatch for {member_name}. Download aborted and rolled back."
            )
        os.replace(partial, dest)
        published = True
        return dest
    except Exception:
        if partial.exists() and not published:
            try:
                partial.unlink()
            except OSError:
                pass
        raise


def load_locale(locales_dir: Path, code: str) -> dict:
    """Read one allowlisted ``locales/*.json`` file. Other names are rejected."""
    if code not in LOCALE_CODES:
        raise InstallError("Unsupported locale.")
    path = resolve_inside(locales_dir, f"{code}.json")
    if path.parent.resolve() != locales_dir.resolve() or path.suffix != ".json":
        raise PathEscapeError("Locale path escapes the locales directory.")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(f"Could not read locale {code}.") from exc


def default_install_dir(
    platform_name: str,
    *,
    home: Path,
    environ: Mapping[str, str],
    applications_writable: bool = False,
) -> Path:
    if platform_name == "win32":
        local = environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        return Path(local) / "Programs" / "HereticStudio"
    if platform_name == "darwin":
        if applications_writable:
            return Path("/Applications") / "Heretic Studio.app"
        return home / "Applications" / "Heretic Studio.app"
    # The app lives beside the setup bootstrap, not inside it.
    return home / ".local" / "share" / "heretic-studio" / "app"


def gui_runtime_dir(home: Path | None = None) -> Path:
    """Private setup GUI runtime. This is not the installation destination."""
    root = Path.home() if home is None else home
    return root / ".local" / "share" / "heretic-studio" / "setup-gui"


def free_bytes_at(path: Path) -> int:
    current = path
    while not current.exists():
        if current.parent == current:
            break
        current = current.parent
    return int(shutil.disk_usage(current).free)


def run_argv(argv: list[str], runner: Runner | None = None, env: Mapping[str, str] | None = None) -> int:
    """Run a command. ``shell`` is never enabled, and ``argv`` must be a list."""
    if (
        not isinstance(argv, list)
        or not argv
        or not all(isinstance(item, str) and item and "\x00" not in item for item in argv)
    ):
        raise InstallError("Commands must be a non-empty argv list.")
    if runner is not None:
        return int(runner(list(argv)))
    completed = subprocess.run(
        list(argv),
        shell=False,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    return int(completed.returncode)


def heretic_llm_argv(python_exe: str) -> list[str]:
    if not python_exe or any(char in python_exe for char in "\x00\n\r"):
        raise InstallError("Python executable path is invalid.")
    return [python_exe, "-m", "pip", "install", "--disable-pip-version-check", "--upgrade", "heretic-llm"]


def venv_interpreter(venv_dir: Path, platform_name: str) -> Path:
    """Path of the interpreter a newly created virtual environment will contain."""
    if platform_name == "win32":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def resolve_python_exe(
    *,
    frozen: bool | None = None,
    executable: str | None = None,
    which: Callable[[str], str | None] | None = None,
    platform_name: str | None = None,
) -> str:
    """Return a real Python interpreter.

    A frozen setup executable is not a Python runtime. Studio and pip must not
    be started with ``sys.executable`` in that case.
    """
    is_frozen = bool(getattr(sys, "frozen", False) if frozen is None else frozen)
    current = executable if executable is not None else sys.executable
    if not is_frozen:
        return current
    finder = which or shutil.which
    host = platform_name or sys.platform
    names = ("python", "python3", "py") if host == "win32" else ("python3", "python")
    current_path = Path(current).resolve()
    for name in names:
        found = finder(name)
        if not found:
            continue
        if Path(found).resolve() == current_path:
            continue
        return found
    raise InstallError(
        "Python 3.10 or newer was not found. The setup executable cannot run Studio or pip."
    )


def launch_argv(payload_dir: Path, platform_name: str) -> list[str]:
    """Launch Studio with the install runtime, never with the setup executable."""
    script = resolve_inside(payload_dir, "desktop.py")
    runtime = venv_interpreter(payload_dir / ".venv", platform_name)
    frozen = sys.executable if getattr(sys, "frozen", False) else None
    if frozen and runtime.resolve() == Path(frozen).resolve():
        raise InstallError("Refusing to use the setup executable as Python.")
    return [str(runtime), str(script)]


def launch_env(
    payload_dir: Path,
    platform_name: str,
    base: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Put the install runtime's executable directory first on PATH.

    ``heretic`` installed into that runtime is then visible to Studio.
    """
    runtime = venv_interpreter(payload_dir / ".venv", platform_name)
    env = dict(os.environ if base is None else base)
    current = env.get("PATH", "")
    prefix = str(runtime.parent)
    env["PATH"] = prefix if not current else prefix + os.pathsep + current
    return env


def studio_exec(runtime: Path, script: Path) -> str:
    """Desktop Exec line that prepends the runtime bin directory to PATH."""
    bindir = runtime.parent
    for path in (bindir, runtime, script):
        if any(char in str(path) for char in "\n\r\"'"):
            raise InstallError("Launcher path is invalid.")
    return (
        "sh -c 'export PATH=\"$1:$PATH\"; exec \"$2\" \"$3\"' "
        f'sh "{bindir}" "{runtime}" "{script}"'
    )


def prepare_gui_runtime(
    *,
    python_exe: str,
    runner: Runner | None,
    venv_parent: Path,
    platform_name: str | None = None,
    frozen_executable: str | None = None,
) -> Path:
    """Create a private venv that can import pywebview."""
    frozen = frozen_executable if frozen_executable is not None else (
        sys.executable if getattr(sys, "frozen", False) else None
    )
    if frozen and Path(python_exe).resolve() == Path(frozen).resolve():
        raise InstallError("Refusing to use the setup executable as Python.")
    host = platform_name or sys.platform
    venv_dir = venv_parent / "setup-gui"
    code = run_argv([python_exe, "-m", "venv", str(venv_dir)], runner=runner)
    if code != 0:
        raise InstallError("Could not prepare the setup GUI runtime.")
    runtime = venv_interpreter(venv_dir, host)
    code = run_argv(
        [
            str(runtime),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            webview_requirement(host),
        ],
        runner=runner,
    )
    if code != 0:
        raise InstallError("Could not install pywebview for the setup window.")
    if host == "linux":
        code = run_argv([str(runtime), "-c", "import webview, PySide6"], runner=runner)
        if code != 0:
            raise InstallError("Could not import the PySide6 GUI backend for the setup window.")
    if host == "darwin":
        code = run_argv([str(runtime), "-c", _COCOA_BACKEND_PROBE], runner=runner)
        if code != 0:
            raise InstallError("Could not import the Cocoa GUI backend for the setup window.")
    return runtime


def _cocoa_backend_ready(python_exe: str, runner: Runner | None) -> bool:
    """True when ``python_exe`` can load PyObjC's Cocoa modules."""
    return run_argv([python_exe, "-c", _COCOA_BACKEND_PROBE], runner=runner) == 0


def provision_macos_cocoa(
    *,
    python_exe: str,
    runner: Runner | None,
    venv_parent: Path,
    platform_name: str | None = None,
    frozen_executable: str | None = None,
) -> Path:
    """Return an interpreter whose Cocoa backend imports, or raise.

    The returned interpreter is the target machine's Python when that
    interpreter can already load Cocoa. Otherwise it is a virtualenv built
    by that same Python. This does not open the setup window.
    """
    host = sys.platform if platform_name is None else platform_name
    if host != "darwin":
        raise InstallError("The Cocoa GUI backend is only provisioned on macOS.")
    frozen = frozen_executable if frozen_executable is not None else (
        sys.executable if getattr(sys, "frozen", False) else None
    )
    if frozen and Path(python_exe).resolve() == Path(frozen).resolve():
        raise InstallError("Refusing to use the setup executable as Python.")
    if _cocoa_backend_ready(python_exe, runner):
        return Path(python_exe)
    return prepare_gui_runtime(
        python_exe=python_exe,
        runner=runner,
        venv_parent=venv_parent,
        platform_name="darwin",
        frozen_executable=frozen_executable,
    )


def _provision_macos_cocoa_cli() -> int:
    """Print the Cocoa-capable interpreter. The caller opens setup afterwards."""
    if sys.platform != "darwin":
        print("The Cocoa GUI backend is only provisioned on macOS.", file=sys.stderr)
        return 1
    try:
        runtime = provision_macos_cocoa(
            python_exe=sys.executable,
            runner=None,
            venv_parent=gui_runtime_dir().parent,
        )
    except InstallError as exc:
        print(redact(str(exc)), file=sys.stderr)
        return 1
    print(str(runtime))
    return 0


def ensure_gui_runtime(
    *,
    python_exe: str,
    runner: Runner | None,
    venv_parent: Path,
    importer: Callable[[], object] | None = None,
    platform_name: str | None = None,
    frozen_executable: str | None = None,
) -> Path | None:
    """Return a replacement interpreter when the GUI backend is not ready.

    ``None`` means the current interpreter can import pywebview and, on
    macOS, the Cocoa backend. A successful pure-Python import is not enough
    on macOS.
    """
    host = sys.platform if platform_name is None else platform_name
    load = importer or _load_webview
    try:
        load()
    except ImportError:
        if host == "darwin":
            return provision_macos_cocoa(
                python_exe=python_exe,
                runner=runner,
                venv_parent=venv_parent,
                platform_name="darwin",
                frozen_executable=frozen_executable,
            )
        return prepare_gui_runtime(
            python_exe=python_exe,
            runner=runner,
            venv_parent=venv_parent,
            platform_name=platform_name,
            frozen_executable=frozen_executable,
        )
    if host == "darwin" and not _cocoa_backend_ready(python_exe, runner):
        return provision_macos_cocoa(
            python_exe=python_exe,
            runner=runner,
            venv_parent=venv_parent,
            platform_name="darwin",
            frozen_executable=frozen_executable,
        )
    return None


def _load_webview() -> object:
    try:
        import webview
    except ImportError:
        webview = None
    if webview is not None:
        return webview
    # A macOS vendor tree carries PyObjC extensions from the build machine.
    if sys.platform == "darwin":
        raise ImportError("pywebview is not installed")
    vendor = bundle_root() / "vendor"
    if vendor.is_dir() and str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))
    import webview  # type: ignore[no-redef]
    return webview


def windows_shortcut_argv(
    lnk: Path,
    target: Path,
    python_exe: Path | None = None,
    icon: Path | None = None,
) -> list[str]:
    paths = [lnk, target] if python_exe is None else [lnk, target, python_exe]
    if icon is not None:
        paths.append(icon)
    for path in paths:
        if any(char in str(path) for char in ("'", "\n", "\r", '"')):
            raise InstallError("Shortcut path contains unsupported characters.")
    launch = target if python_exe is None else python_exe
    arguments = "" if python_exe is None else f"$s.Arguments = '\"{target}\"'; "
    icon_line = "" if icon is None else f"$s.IconLocation = '{icon},0'; "
    script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{lnk}'); "
        f"$s.TargetPath = '{launch}'; "
        f"{arguments}"
        f"{icon_line}"
        f"$s.WorkingDirectory = '{target.parent}'; "
        "$s.Save()"
    )
    return [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        script,
    ]


def reveal_argv(path: Path, platform_name: str) -> list[str]:
    target = str(path.resolve())
    if any(char in target for char in "\x00\n\r"):
        raise InstallError("Path is invalid.")
    if platform_name == "win32":
        return ["explorer.exe", target]
    if platform_name == "darwin":
        return ["open", target]
    return ["xdg-open", target]


def _checkpoint(token: CancelToken | None) -> None:
    if token is not None:
        token.checkpoint()


def _progress(request: InstallRequest, phase: str, pct: int, line: str) -> None:
    if request.on_progress is not None:
        request.on_progress(phase, pct, line)


def _iter_payload(source_root: Path, entries: list[str]) -> list[Path]:
    root = source_root.resolve()
    relatives: list[Path] = []
    for entry in entries:
        src = resolve_inside(root, entry)
        if src.is_file():
            relatives.append(src.relative_to(root))
            continue
        if not src.is_dir():
            raise InstallError(f"Missing payload file: {entry}")
        for dirpath, dirnames, filenames in os.walk(src):
            dirnames[:] = [name for name in dirnames if name not in {"__pycache__", ".git"}]
            for name in filenames:
                if name.endswith(".pyc"):
                    continue
                file_path = Path(dirpath) / name
                safe = resolve_inside(root, file_path.relative_to(root))
                relatives.append(safe.relative_to(root))
    return relatives


def _copy_payload(source_root: Path, staging: Path, relatives: list[Path], token: CancelToken | None) -> None:
    root = source_root.resolve()
    stage = staging.resolve()
    for relative in relatives:
        _checkpoint(token)
        src = resolve_inside(root, relative)
        dest = resolve_inside(stage, relative)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest = resolve_inside(stage, relative)
        shutil.copyfile(src, dest)


def _verify_tree(staging: Path, relatives: list[Path], sums_text: str) -> None:
    """Check staged payload bytes against the payload manifest.

    A missing manifest entry, an empty manifest, or a digest mismatch aborts
    the install. The caller rolls back only the directory and shortcuts this
    run created.
    """
    sums = parse_sha256sums(sums_text)
    stage = staging.resolve()
    for relative in relatives:
        key = relative.as_posix()
        expected = sums.get(key)
        data = resolve_inside(stage, relative).read_bytes()
        if expected is None:
            raise InstallError(
                f"SHA256SUMS.txt is missing {key}. Install aborted and rolled back."
            )
        if not verify_sha256_digest(data, expected):
            raise InstallError(f"SHA-256 mismatch for {key}. Install aborted and rolled back.")


def _shortcut_roots(platform_name: str, home: Path, environ: Mapping[str, str]) -> dict[str, Path]:
    desktop = Path(environ["HERETIC_DESKTOP"]) if environ.get("HERETIC_DESKTOP") else home / "Desktop"
    if platform_name == "win32":
        appdata = Path(environ["APPDATA"]) if environ.get("APPDATA") else home / "AppData" / "Roaming"
        start = appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        launcher = start
    elif platform_name == "darwin":
        start = home / "Applications"
        launcher = home / "Applications"
    else:
        data_home = Path(environ["XDG_DATA_HOME"]) if environ.get("XDG_DATA_HOME") else home / ".local" / "share"
        start = data_home / "applications"
        launcher = data_home / "applications"
    return {"desktop": desktop, "start_menu": start, "app_launcher": launcher}


def _brand_icon(payload: Path, name: str) -> Path | None:
    candidate = payload / "installer" / "brand" / name
    return candidate if candidate.is_file() else None


def _desktop_entry(name: str, exec_arg: str, workdir: Path, icon: Path | None = None) -> str:
    if any(char in exec_arg for char in "\n\r"):
        raise InstallError("Launcher path is invalid.")
    icon_line = ""
    if icon is not None:
        if any(char in str(icon) for char in "\n\r"):
            raise InstallError("Launcher path is invalid.")
        icon_line = f"Icon={icon}\n"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={name}\n"
        f"Exec={exec_arg}\n"
        f"Path={workdir}\n"
        f"{icon_line}"
        "Terminal=false\n"
        "Categories=Development;\n"
    )


def _unlink_leaf_symlink(path: Path) -> None:
    """Remove a final symlink without following it to another launcher."""
    if path.is_symlink():
        path.unlink()


def shortcut_fingerprint(path: Path) -> dict[str, str]:
    """Identity of one launcher file. Uninstall deletes it only when this still matches."""
    if path.is_symlink():
        return {"kind": "symlink", "target": os.readlink(path)}
    if path.is_file():
        return {
            "kind": "file",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    raise InstallError("Shortcut is not a file or symlink.")


def _capture_shortcut(path: Path) -> _ShortcutRestore:
    """Remember a launcher path before it is replaced. Directories are refused."""
    if path.is_symlink():
        return _ShortcutRestore(path, "symlink", target=os.readlink(path))
    if path.exists() and path.is_dir():
        raise InstallError("Refusing to replace a directory with a shortcut.")
    if path.exists():
        mode = stat.S_IMODE(path.lstat().st_mode)
        return _ShortcutRestore(path, "file", payload=path.read_bytes(), mode=mode)
    return _ShortcutRestore(path, "absent")


def _restore_file_mode(path: Path, mode: int) -> None:
    """Put a regular file's permission bits back. Failure is not success."""
    try:
        path.chmod(mode)
    except OSError as exc:
        raise OSError("Could not restore shortcut permissions.") from exc
    if os.name == "posix" and stat.S_IMODE(path.lstat().st_mode) != mode:
        raise OSError("Could not restore shortcut permissions.")


def _restore_shortcut(item: _ShortcutRestore) -> None:
    """Put back one launcher. A directory is left in place.

    Regular files get their captured mode after the bytes. Symlinks are
    recreated without chmod so the target file's mode is left alone.
    """
    path = item.path
    if path.exists() and path.is_dir() and not path.is_symlink():
        return
    if item.kind == "absent":
        if path.is_symlink() or path.exists():
            path.unlink()
        return
    if path.is_symlink() or path.exists():
        path.unlink()
    if item.kind == "symlink":
        path.symlink_to(item.target)
        return
    path.write_bytes(item.payload)
    if item.mode is None:
        raise OSError("Could not restore shortcut permissions.")
    _restore_file_mode(path, item.mode)


def _require_stored_executable_bit() -> bool:
    """Unix hosts keep the mode chmod just set. Windows does not."""
    return os.name == "posix"


def _desktop_mode_executable(path: Path) -> bool:
    return bool(path.stat().st_mode & 0o111)


def _grant_linux_desktop_executable(path: Path) -> None:
    """Make a Desktop launcher executable before its ownership fingerprint.

    Application-menu entries are not passed here. A missing execute bit after
    chmod is a failure on hosts that store Unix modes.
    """
    try:
        path.chmod(path.stat().st_mode | 0o755)
    except OSError as exc:
        raise InstallError("Linux Desktop shortcut is not executable.") from exc
    if _require_stored_executable_bit() and not _desktop_mode_executable(path):
        raise InstallError("Linux Desktop shortcut is not executable.")


def _write_shortcut(
    path: Path,
    target: Path,
    *,
    platform_name: str,
    runner: Runner | None,
    shortcut_writer: ShortcutWriter | None,
    runtime: Path,
    desktop_executable: bool = False,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _unlink_leaf_symlink(path)
    if path.exists() and path.is_dir():
        raise InstallError("Refusing to replace a directory with a shortcut.")
    if path.suffix == ".desktop":
        path.write_text(
            _desktop_entry(
                "Heretic Studio",
                studio_exec(runtime, target),
                target.parent,
                _brand_icon(target.parent, "heretic-studio.png"),
            ),
            encoding="utf-8",
        )
        if desktop_executable:
            _grant_linux_desktop_executable(path)
        return
    if platform_name == "darwin":
        if path.exists():
            path.unlink()
        path.symlink_to(target)
        return
    if shortcut_writer is not None:
        shortcut_writer(path, target)
        return
    launcher = _write_windows_launcher(target.parent, runtime, target)
    code = run_argv(
        windows_shortcut_argv(path, launcher, icon=_brand_icon(target.parent, "heretic-studio.ico")),
        runner=runner,
    )
    if code != 0 or not path.exists():
        raise InstallError("Could not create the Windows shortcut.")


def apply_shortcuts(
    request: InstallRequest,
    payload_dir: Path,
    dest: Path,
    runtime: Path,
    created: list[Path] | None = None,
    restores: list[_ShortcutRestore] | None = None,
) -> tuple[list[Path], list[Path]]:
    home = request.home or Path.home()
    environ = request.environ or {}
    roots = _shortcut_roots(request.platform_name, home, environ)
    target = resolve_inside(payload_dir, "desktop.py")
    if created is None:
        created = []
    if restores is None:
        restores = []
    plans: list[tuple[str, Path]] = []
    if request.desktop:
        filename = "Heretic Studio.lnk" if request.platform_name == "win32" else "heretic-studio.desktop"
        if request.platform_name == "darwin":
            filename = "Heretic Studio"
        plans.append(("desktop", roots["desktop"] / filename))
    if request.start_menu and request.platform_name == "win32":
        plans.append(("start_menu", roots["start_menu"] / "Heretic Studio.lnk"))
    if request.app_launcher:
        if request.platform_name == "win32":
            plans.append(("app_launcher", roots["app_launcher"] / "Heretic Studio Launcher.lnk"))
        elif request.platform_name == "darwin":
            if dest.resolve() != (home / "Applications" / "Heretic Studio.app").resolve():
                plans.append(("app_launcher", roots["app_launcher"] / "Heretic Studio.app"))
        else:
            plans.append(("app_launcher", roots["app_launcher"] / "heretic-studio.desktop"))
    for kind, path in plans:
        safe = resolve_inside(roots[kind], path, follow_symlinks=False)
        link_target = dest if request.platform_name == "darwin" else target
        if not safe.is_symlink() and safe.exists() and safe.is_dir():
            raise InstallError("Refusing to replace a directory with a shortcut.")
        restores.append(_capture_shortcut(safe))
        _write_shortcut(
            safe,
            link_target,
            platform_name=request.platform_name,
            runner=request.runner,
            shortcut_writer=request.shortcut_writer,
            runtime=runtime,
            desktop_executable=kind == "desktop" and request.platform_name not in {"win32", "darwin"},
        )
        created.append(safe)
    return created, [roots[name] for name in ("desktop", "start_menu", "app_launcher")]


def _arrange_macos_bundle(dest: Path) -> Path:
    """Move a staged payload into a ``.app`` bundle and return the resource dir."""
    resources = dest / "Contents" / "Resources"
    macos = dest / "Contents" / "MacOS"
    resources.mkdir(parents=True, exist_ok=True)
    macos.mkdir(parents=True, exist_ok=True)
    for child in list(dest.iterdir()):
        if child.name in {"Contents", _OWNER_MARKER}:
            continue
        target = resolve_inside(resources, child.name)
        if target.exists():
            raise InstallError("macOS bundle layout collided with an existing file.")
        child.rename(target)
    launcher = macos / "launch"
    launcher.write_text(
        "#!/bin/bash\n"
        'ROOT="$(cd "$(dirname "$0")/../Resources" && pwd)"\n'
        'export PATH="$ROOT/.venv/bin:$PATH"\n'
        'exec "$ROOT/.venv/bin/python" "$ROOT/desktop.py"\n',
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    icon_src = resources / "installer" / "brand" / "heretic-studio.icns"
    icon_key = ""
    if icon_src.is_file():
        shutil.copyfile(icon_src, resources / "HereticStudio.icns")
        icon_key = "<key>CFBundleIconFile</key><string>HereticStudio</string>\n"
    plist = dest / "Contents" / "Info.plist"
    plist.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        "<plist version=\"1.0\"><dict>\n"
        "<key>CFBundleName</key><string>Heretic Studio</string>\n"
        "<key>CFBundleDisplayName</key><string>Heretic Studio</string>\n"
        "<key>CFBundleIdentifier</key><string>design.scarlel96.heretic-studio</string>\n"
        "<key>CFBundleVersion</key><string>0.3.2</string>\n"
        "<key>CFBundleShortVersionString</key><string>0.3.2</string>\n"
        "<key>CFBundleExecutable</key><string>launch</string>\n"
        f"{icon_key}"
        "<key>CFBundlePackageType</key><string>APPL</string>\n"
        "<key>LSMinimumSystemVersion</key><string>11.0</string>\n"
        "<key>NSHighResolutionCapable</key><true/>\n"
        "</dict></plist>\n",
        encoding="utf-8",
    )
    return resources


def _write_windows_launcher(payload: Path, runtime: Path, script: Path) -> Path:
    """Start Studio with the runtime bin directory ahead of PATH."""
    launcher = payload / "launch-studio.cmd"
    bindir = runtime.parent
    launcher.write_text(
        "@echo off\r\n"
        f"set \"PATH={bindir};%PATH%\"\r\n"
        f"\"{runtime}\" \"{script}\"\r\n",
        encoding="utf-8",
    )
    return launcher


def _write_windows_uninstall(dest: Path) -> None:
    """Uninstall with a Python outside the folder that is about to be deleted."""
    (dest / "uninstall.cmd").write_text(
        "@echo off\r\n"
        "setlocal EnableExtensions\r\n"
        "set \"ROOT=%~dp0\"\r\n"
        "set \"OUTSIDE=\"\r\n"
        "for %%N in (py.exe python.exe python3.exe) do (\r\n"
        "  if not defined OUTSIDE (\r\n"
        "    for /f \"delims=\" %%F in ('where %%N 2^>nul') do (\r\n"
        "      if not defined OUTSIDE (\r\n"
        "        echo %%~fF| findstr /I /L /C:\"%ROOT%\" >nul\r\n"
        "        if errorlevel 1 set \"OUTSIDE=%%~fF\"\r\n"
        "      )\r\n"
        "    )\r\n"
        "  )\r\n"
        ")\r\n"
        "if not defined OUTSIDE (\r\n"
        "  echo A Python interpreter outside this installation is required to uninstall. 1>&2\r\n"
        "  exit /b 1\r\n"
        ")\r\n"
        "\"%OUTSIDE%\" \"%ROOT%installer\\setup_app.py\" --uninstall \"%ROOT%.\"\r\n",
        encoding="utf-8",
    )


def _interpreter_inside(install_dir: Path, executable: str | None = None) -> bool:
    exe = Path(sys.executable if executable is None else executable)
    try:
        exe.resolve().relative_to(install_dir.resolve())
    except ValueError:
        return False
    return True


_OWNER_MARKER = ".heretic-setup-owned"


def _passes_through_symlink(path: Path) -> bool:
    if path.is_absolute():
        current = Path(path.anchor)
        parts = path.parts[1:]
    else:
        current = Path()
        parts = path.parts
    for part in parts:
        current = current / part
        if current.is_symlink():
            return True
    return False


def _mark_owned(path: Path) -> str:
    if path.is_symlink() or _passes_through_symlink(path):
        raise InstallError("Refusing to use a symlink as the staging directory.")
    token = secrets.token_hex(16)
    marker = path / _OWNER_MARKER
    if marker.is_symlink():
        raise InstallError("Refusing to use a symlink as the staging directory.")
    marker.write_text(token, encoding="utf-8")
    return token


def _owned_directory(path: Path, token: str | None) -> bool:
    if not token or path.is_symlink() or _passes_through_symlink(path) or not path.is_dir():
        return False
    marker = path / _OWNER_MARKER
    if marker.is_symlink() or not marker.is_file():
        return False
    try:
        recorded = marker.read_text(encoding="utf-8")
    except OSError:
        return False
    return secrets.compare_digest(recorded, token)


def _remove_owned_dir(path: Path, token: str | None) -> None:
    """Delete a directory only when this run created it and it is not a symlink."""
    if path.parent == path:
        raise InstallError("Refusing to delete a filesystem root.")
    if not _owned_directory(path, token):
        return
    shutil.rmtree(path)


def _safe_rmtree(path: Path) -> None:
    if path.parent == path or _passes_through_symlink(path):
        raise InstallError("Refusing to delete through a symlink.")
    if path.is_symlink():
        raise InstallError("Refusing to delete through a symlink.")
    if not path.exists():
        return
    if not path.is_dir():
        path.unlink()
        return
    shutil.rmtree(path)


def _rollback(
    staging: Path | None,
    dest: Path | None,
    restores: list[_ShortcutRestore],
    committed: bool,
    token: str | None,
) -> None:
    for item in restores:
        try:
            _restore_shortcut(item)
        except OSError:
            continue
    if committed and dest is not None:
        _remove_owned_dir(dest, token)
    elif staging is not None:
        _remove_owned_dir(staging, token)


def _create_private_staging(dest: Path) -> tuple[Path, str]:
    """Create a new staging directory. Never delete a path this run did not create."""
    parent = dest.parent
    parent.mkdir(parents=True, exist_ok=True)
    if parent.is_symlink() or _passes_through_symlink(parent):
        raise InstallError("Install path cannot pass through a symlink.")
    for _ in range(8):
        candidate = parent / f".{dest.name}.{secrets.token_hex(8)}.partial"
        if candidate.exists() or candidate.is_symlink():
            continue
        try:
            candidate.mkdir(exist_ok=False)
        except FileExistsError:
            continue
        if candidate.is_symlink() or not candidate.is_dir():
            raise InstallError("Refusing to use a symlink as the staging directory.")
        return candidate, _mark_owned(candidate)
    raise InstallError("Could not create a private staging directory.")


def _provision_backend(request: InstallRequest, payload_dir: Path) -> Path:
    """Create the Studio runtime from ``backend/requirements.txt`` before success."""
    requirements = payload_dir / "backend" / "requirements.txt"
    if requirements.is_symlink() or _passes_through_symlink(requirements) or not requirements.is_file():
        raise InstallError("backend/requirements.txt is missing. Setup was rolled back.")
    requirements = resolve_inside(payload_dir, "backend/requirements.txt")
    frozen = sys.executable if getattr(sys, "frozen", False) else None
    if frozen and Path(request.python_exe).resolve() == Path(frozen).resolve():
        raise InstallError("Refusing to use the setup executable as Python.")
    venv_dir = payload_dir / ".venv"
    if venv_dir.exists() or venv_dir.is_symlink() or _passes_through_symlink(venv_dir):
        raise InstallError("Refusing to replace an existing runtime directory. Setup was rolled back.")
    code = run_argv([request.python_exe, "-m", "venv", str(venv_dir)], runner=request.runner)
    if code != 0:
        raise InstallError("Could not create the Heretic Studio runtime. Setup was rolled back.")
    runtime = venv_interpreter(venv_dir, request.platform_name)
    code = run_argv(
        [
            str(runtime),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--upgrade",
            "-r",
            str(requirements),
        ],
        runner=request.runner,
    )
    if code != 0:
        raise InstallError("Could not install backend requirements. Setup was rolled back.")
    code = run_argv(
        [
            str(runtime),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            webview_requirement(request.platform_name),
        ],
        runner=request.runner,
    )
    if code != 0:
        raise InstallError("Could not install pywebview for Heretic Studio. Setup was rolled back.")
    code = run_argv(
        [str(runtime), "-c", runtime_probe(request.platform_name)],
        runner=request.runner,
    )
    if code != 0:
        if request.platform_name == "linux":
            raise InstallError("The Linux GUI backend failed to import. Setup was rolled back.")
        raise InstallError("The Heretic Studio runtime is missing required packages. Setup was rolled back.")
    return runtime


def perform_install(request: InstallRequest) -> InstallResult:
    """Copy a confined payload, verify it, then publish shortcuts.

    Any failure deletes the staging directory and, if the folder was already
    published, removes that folder and the shortcuts this run created.
    """
    if not request.accept_license:
        raise InstallError("AGPL-3.0-or-later must be accepted before install.")
    if request.python_version < (3, 10):
        raise InstallError("Python 3.10 or newer is required.")
    dest = normalize_destination(str(request.dest), allowed_root=request.allowed_root)
    if request.platform_name == "darwin" and not dest.name.endswith(".app"):
        raise InstallError("macOS installation path must end with .app.")
    if dest.exists():
        raise InstallError(_DEST_EXISTS)
    free = request.free_bytes if request.free_bytes is not None else free_bytes_at(dest)
    if free < request.required_bytes:
        raise InstallError(
            f"Not enough disk space. Need {request.required_bytes} bytes, {free} bytes free."
        )
    _progress(request, "dependencies", 8, "Python 3.10+ and free disk space are sufficient.")
    staging: Path | None = None
    owner_token: str | None = None
    committed = False
    shortcuts: list[Path] = []
    restores: list[_ShortcutRestore] = []
    try:
        _checkpoint(request.cancel)
        staging, owner_token = _create_private_staging(dest)
        relatives = _iter_payload(request.source_root, request.files)
        _progress(request, "copy", 35, "Copying Heretic Studio files.")
        _copy_payload(request.source_root, staging, relatives, request.cancel)
        _checkpoint(request.cancel)
        _progress(request, "verify", 68, "Checking SHA-256 digests.")
        if request.sums_text is not None:
            _verify_tree(staging, relatives, request.sums_text)
        _checkpoint(request.cancel)
        staging.rename(dest)
        committed = True
        payload_dir = dest
        if request.platform_name == "darwin" and dest.name.endswith(".app"):
            payload_dir = _arrange_macos_bundle(dest)
        if request.platform_name == "win32":
            _write_windows_uninstall(dest)
        _progress(request, "dependencies", 76, "Installing backend requirements.")
        runtime = _provision_backend(request, payload_dir)
        _checkpoint(request.cancel)
        _progress(request, "shortcuts", 84, "Creating shortcuts.")
        _roots_out: list[Path] = []
        _, _roots_out = apply_shortcuts(request, payload_dir, dest, runtime, shortcuts, restores)
        roots = _roots_out
        if request.install_heretic_llm:
            _checkpoint(request.cancel)
            code = run_argv(heretic_llm_argv(str(runtime)), runner=request.runner)
            if code != 0:
                raise InstallError("Optional heretic-llm install failed. Setup was rolled back.")
            _checkpoint(request.cancel)
        manifest_path = payload_dir / "install-manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "version": VERSION,
                    "install_dir": str(dest.resolve()),
                    "payload_dir": str(payload_dir.resolve()),
                    "shortcuts": [str(path) for path in shortcuts],
                    "shortcut_ownership": {
                        str(path): shortcut_fingerprint(path) for path in shortcuts
                    },
                    "shortcut_roots": [str(root) for root in roots],
                    "license": "AGPL-3.0-or-later",
                    "upstream": UPSTREAM_HERETIC,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return InstallResult(
            dest=dest,
            payload_dir=payload_dir,
            shortcuts=list(shortcuts),
            manifest=manifest_path,
            platform_name=request.platform_name,
        )
    except Exception:
        _rollback(staging, dest, restores, committed, owner_token)
        raise


def _trusted_shortcut_roots(
    recorded: list[Path],
    platform_name: str,
    home: Path,
    environ: Mapping[str, str],
) -> list[Path]:
    """Keep recorded launcher directories that this OS still allows.

    A manifest root is trusted only when it is one of the current shortcut
    directories or a directory inside one of them. A root that merely contains
    an allowed directory is not trusted.
    """
    allowed = list(_shortcut_roots(platform_name, home, environ).values())
    trusted: list[Path] = []
    seen: set[str] = set()
    for root in recorded:
        for allowed_root in allowed:
            try:
                checked = resolve_inside(allowed_root, root, follow_symlinks=False)
            except PathEscapeError:
                continue
            marker = os.path.normcase(str(checked))
            if marker not in seen:
                seen.add(marker)
                trusted.append(checked)
            break
    return trusted


def _ownership_entry(ownership: object, shortcut: Path) -> dict[str, str] | None:
    """Return the recorded fingerprint for ``shortcut``, if it is a fingerprint."""
    if not isinstance(ownership, dict):
        return None
    expected = ownership.get(str(shortcut))
    if expected is None:
        needle = os.path.normcase(str(shortcut))
        for key, value in ownership.items():
            if os.path.normcase(str(key)) == needle:
                expected = value
                break
    if not isinstance(expected, dict):
        return None
    if not all(isinstance(key, str) and isinstance(value, str) for key, value in expected.items()):
        return None
    return {str(key): str(value) for key, value in expected.items()}


def uninstall(
    dest: Path,
    executable: str | None = None,
    *,
    platform_name: str | None = None,
    home: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> list[str]:
    """Remove an install recorded by ``perform_install``. Other paths are kept.

    A shortcut is deleted only when its fingerprint still matches the manifest
    and the path is inside a current OS shortcut directory. Manifests written
    before ``shortcut_ownership`` existed do not delete their shortcuts.
    """
    manifest_path = None
    for candidate in (dest / "install-manifest.json", dest / "Contents" / "Resources" / "install-manifest.json"):
        if candidate.is_file():
            manifest_path = candidate
            break
    if manifest_path is None:
        raise InstallError("Nothing to uninstall. The install manifest was not found.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError("The install manifest is unreadable.") from exc
    recorded = Path(str(manifest.get("install_dir", "")))
    if _passes_through_symlink(recorded) or _passes_through_symlink(dest):
        raise InstallError("Refusing to delete through a symlink.")
    if dest.resolve() != recorded.resolve():
        raise InstallError("Uninstall path does not match the manifest.")
    install_dir = recorded
    if _interpreter_inside(install_dir, executable):
        raise InstallError(
            "Uninstall must use a Python interpreter outside the installation. "
            "On Windows, run uninstall.cmd."
        )
    recorded_roots = [Path(str(item)) for item in manifest.get("shortcut_roots", [])]
    host = sys.platform if platform_name is None else platform_name
    base_home = Path.home() if home is None else home
    env = os.environ if environ is None else environ
    roots = _trusted_shortcut_roots(recorded_roots, host, base_home, env)
    checked: list[Path] = []
    for item in manifest.get("shortcuts", []):
        shortcut = Path(str(item))
        allowed = False
        for root in roots:
            try:
                checked_path = resolve_inside(root, shortcut, follow_symlinks=False)
            except PathEscapeError:
                continue
            allowed = True
            checked.append(checked_path)
            break
        if not allowed:
            raise PathEscapeError("Refusing to delete a shortcut outside its recorded directory.")
    ownership = manifest.get("shortcut_ownership")
    removed: list[str] = []
    for shortcut in checked:
        if shortcut.exists() and shortcut.is_dir() and not shortcut.is_symlink():
            raise InstallError("Refusing to delete a directory listed as a shortcut.")
        expected = _ownership_entry(ownership, shortcut)
        if expected is None:
            continue
        try:
            actual = shortcut_fingerprint(shortcut)
        except (OSError, InstallError):
            continue
        if actual != expected:
            continue
        shortcut.unlink()
        removed.append(str(shortcut))
    _safe_rmtree(install_dir)
    removed.append(str(install_dir))
    return removed


def collect_diagnostics(
    *,
    platform_name: str,
    machine: str,
    system: str,
    python_version: tuple[int, int],
    free_bytes: int,
    gpu: Mapping[str, object],
) -> dict[str, object]:
    version_text = f"{python_version[0]}.{python_version[1]}"
    return {
        "os": system,
        "platform": platform_name,
        "arch": machine,
        "python": version_text,
        "python_ok": python_version >= (3, 10),
        "disk_free_bytes": int(free_bytes),
        "gpu_name": str(gpu.get("name") or "Unavailable"),
        "vram_mb": gpu.get("vram_mb"),
        "cuda": bool(gpu.get("cuda")),
        "mps": bool(gpu.get("mps")),
    }


def probe_gpu(runner: Callable[[list[str]], str] | None = None) -> dict[str, object]:
    """Best-effort local GPU probe. Failures stay inside the returned dict."""
    info: dict[str, object] = {
        "name": "Unavailable",
        "vram_mb": None,
        "cuda": False,
        "mps": sys.platform == "darwin" and (os.uname().machine.lower() if hasattr(os, "uname") else "") in {"arm64", "aarch64"},
        "source": "none",
    }
    if info["mps"]:
        info["name"] = "Apple Silicon"
        info["source"] = "platform"
    argv = ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"]
    try:
        if runner is not None:
            output = runner(argv)
        else:
            completed = subprocess.run(
                argv,
                shell=False,
                check=False,
                capture_output=True,
                text=True,
                timeout=4,
            )
            output = completed.stdout if completed.returncode == 0 else ""
        line = (output or "").strip().splitlines()
        if line and line[0].strip():
            parts = [part.strip() for part in line[0].split(",")]
            info["name"] = parts[0]
            info["cuda"] = True
            info["source"] = "nvidia-smi"
            if len(parts) > 1:
                digits = "".join(char for char in parts[1] if char.isdigit())
                if digits:
                    info["vram_mb"] = int(digits)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return info
    return info


def bundle_root() -> Path:
    frozen = getattr(sys, "frozen", False)
    meipass = getattr(sys, "_MEIPASS", None)
    if frozen and meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent.parent


def payload_bytes(source_root: Path, entries: list[str]) -> int:
    total = 0
    for relative in _iter_payload(source_root, entries):
        total += resolve_inside(source_root, relative).stat().st_size
    return total + (32 * 1024 * 1024)


class SetupAPI:
    """pywebview bridge. Methods are the only surface the page can call."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status: dict[str, object] = {
            "running": False,
            "progress": 0,
            "phase": "idle",
            "log": [],
            "error": "",
            "error_code": "",
            "done": False,
            "cancelled": False,
            "dest": "",
        }
        self._runner: Runner | None = None
        self._cancel = CancelToken()
        self._thread: threading.Thread | None = None
        self._window = None
        self._maximized = False
        self._result: InstallResult | None = None

    def attach(self, window: object) -> None:
        self._window = window

    def _log(self, line: str) -> None:
        safe = redact(line)
        with self._lock:
            logs = list(self._status["log"])
            logs.append(safe)
            self._status["log"] = logs[-200:]

    def _set(self, **values: object) -> None:
        with self._lock:
            self._status.update(values)

    def diagnostics(self) -> dict[str, object]:
        import platform

        machine = platform.machine()
        gpu = probe_gpu()
        if sys.platform == "darwin" and machine.lower() in {"arm64", "aarch64"}:
            gpu["mps"] = True
        return collect_diagnostics(
            platform_name=sys.platform,
            machine=machine,
            system=platform.system(),
            python_version=(sys.version_info[0], sys.version_info[1]),
            free_bytes=free_bytes_at(Path.home()),
            gpu=gpu,
        )

    def defaults(self) -> dict[str, object]:
        home = Path.home()
        writable = sys.platform == "darwin" and os.access(Path("/Applications"), os.W_OK)
        dest = default_install_dir(
            sys.platform,
            home=home,
            environ=os.environ,
            applications_writable=writable,
        )
        return {
            "dest": str(dest),
            "platform": sys.platform,
            "version": VERSION,
            "license": "AGPL-3.0-or-later",
            "upstream": UPSTREAM_HERETIC,
        }

    def locale_json(self, code: str) -> dict:
        try:
            return load_locale(bundle_root() / "locales", str(code))
        except InstallError as exc:
            return {"error": str(exc)}

    def poll(self) -> dict[str, object]:
        with self._lock:
            status = dict(self._status)
            status["log"] = list(self._status["log"])
            return status

    def cancel(self) -> dict[str, bool]:
        self._cancel.cancel()
        self._log("Cancel requested.")
        return {"ok": True}

    def begin_install(self, options: object) -> dict[str, object]:
        if self._thread is not None and self._thread.is_alive():
            return {"ok": False, "error": "Install already running."}
        raw = options if isinstance(options, dict) else {}
        if not _as_bool(raw.get("accept_license")):
            return {"ok": False, "error": "AGPL-3.0-or-later must be accepted before install."}
        try:
            dest = normalize_destination(str(raw.get("dest") or ""))
        except InstallError as exc:
            return {"ok": False, "error": str(exc)}
        if dest.exists():
            self._set(
                running=False,
                progress=0,
                phase="exists",
                log=[],
                error=_DEST_EXISTS,
                error_code="dest_exists",
                done=False,
                cancelled=False,
                dest=str(dest),
            )
            return {"ok": False, "error": _DEST_EXISTS, "error_code": "dest_exists"}
        try:
            read_sha256sums_file(bundle_root() / "SHA256SUMS.txt")
        except InstallError as exc:
            self._set(
                running=False,
                progress=0,
                phase="error",
                log=[],
                error=str(exc),
                error_code="",
                done=False,
                cancelled=False,
                dest=str(dest),
            )
            return {"ok": False, "error": str(exc)}
        self._cancel = CancelToken()
        self._result = None
        self._set(
            running=True,
            progress=2,
            phase="dependencies",
            log=["Checking Python and disk space."],
            error="",
            error_code="",
            done=False,
            cancelled=False,
            dest=str(dest),
        )
        self._thread = threading.Thread(target=self._run_install, args=(raw, dest), daemon=False)
        self._thread.start()
        return {"ok": True}

    def uninstall_existing(self, options: object) -> dict[str, object]:
        """Remove an existing install with ``uninstall`` only, then the caller may retry.

        This does not delete a folder that has no install manifest, and it does
        not follow a symlink to remove another directory.
        """
        raw = options if isinstance(options, dict) else {}
        try:
            dest = normalize_destination(str(raw.get("dest") or ""))
            uninstall(dest)
        except InstallError as exc:
            return {"ok": False, "error": redact(str(exc))}
        return {"ok": True}

    def _on_progress(self, phase: str, pct: int, line: str) -> None:
        self._set(progress=pct, phase=phase)
        self._log(line)

    def _run_install(self, raw: dict, dest: Path) -> None:
        try:
            root = bundle_root()
            present = [entry for entry in PAYLOAD_ENTRIES if (root / entry).exists()]
            if "desktop.py" not in present or "heretic_studio.html" not in present:
                raise InstallError("The setup bundle is missing Heretic Studio files.")
            if dest.exists():
                raise InstallError(_DEST_EXISTS)
            sums_text = read_sha256sums_file(root / "SHA256SUMS.txt")
            home = Path.home()
            writable = sys.platform == "darwin" and os.access(Path("/Applications"), os.W_OK)
            request = InstallRequest(
                source_root=root,
                dest=dest,
                files=present,
                required_bytes=payload_bytes(root, present),
                platform_name=sys.platform,
                home=home,
                environ=os.environ,
                desktop=_as_bool(raw.get("desktop")),
                start_menu=_as_bool(raw.get("start_menu")),
                app_launcher=_as_bool(raw.get("app_launcher")),
                install_heretic_llm=_as_bool(raw.get("heretic_llm")),
                accept_license=True,
                cancel=self._cancel,
                runner=self._runner,
                applications_writable=writable,
                python_exe=resolve_python_exe(),
                sums_text=sums_text,
                on_progress=self._on_progress,
            )
            result = perform_install(request)
            self._result = result
            self._set(progress=100, phase="done", running=False, done=True, dest=str(result.dest))
            self._log(f"Installed to {result.dest}")
        except InstallCancelled as exc:
            self._set(running=False, cancelled=True, error=str(exc), error_code="", phase="cancelled", progress=0)
        except InstallError as exc:
            code = "dest_exists" if str(exc) == _DEST_EXISTS else ""
            self._set(
                running=False,
                error=redact(str(exc)),
                error_code=code,
                phase="exists" if code == "dest_exists" else "error",
                progress=0,
            )
        except Exception:
            self._set(
                running=False,
                error="Setup failed. Temporary files were removed.",
                error_code="",
                phase="error",
                progress=0,
            )

    def launch(self) -> dict[str, object]:
        if self._result is None:
            return {"ok": False, "error": "Heretic Studio is not installed yet."}
        code = run_argv(
            launch_argv(self._result.payload_dir, self._result.platform_name),
            env=launch_env(self._result.payload_dir, self._result.platform_name),
        )
        if code != 0:
            return {"ok": False, "error": "Could not launch Heretic Studio."}
        return {"ok": True}

    def cancel_and_join(self) -> None:
        """Cancel an in-progress install and wait until rollback has finished."""
        worker = self._thread
        if worker is None or not worker.is_alive():
            return
        self._cancel.cancel()
        if threading.current_thread() is not worker:
            worker.join()

    def reveal(self) -> dict[str, object]:
        if self._result is None:
            return {"ok": False, "error": "Heretic Studio is not installed yet."}
        code = run_argv(reveal_argv(self._result.dest, sys.platform))
        if code != 0:
            return {"ok": False, "error": "Could not open the install folder."}
        return {"ok": True}

    def minimize(self) -> bool:
        if self._window is None:
            return False
        self._window.minimize()
        return True

    def toggle_maximize(self) -> bool:
        if self._window is None:
            return False
        if self._maximized:
            self._window.restore()
            self._maximized = False
        else:
            self._window.maximize()
            self._maximized = True
        return self._maximized

    def close(self) -> bool:
        self.cancel_and_join()
        if self._window is None:
            return False
        self._window.destroy()
        return True


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def install_linux_fallback(
    args: list[str],
    *,
    platform_name: str | None = None,
    home: Path | None = None,
    environ: Mapping[str, str] | None = None,
    runner: Runner | None = None,
    python_exe: str | None = None,
) -> int:
    """Install an extracted Linux archive through :func:`perform_install`.

    This mode is Linux-only. It records ``install-manifest.json`` and
    shortcut ownership, and a failure rolls back only the files this run
    created. An existing destination is left untouched.
    """
    host = sys.platform if platform_name is None else platform_name
    if host != "linux":
        print("The Linux fallback installer only runs on Linux.", file=sys.stderr)
        return 1
    if len(args) != 1 or not isinstance(args[0], str) or not args[0].strip() or "\x00" in args[0]:
        print("Usage: setup_app.py --install-linux-fallback <source-dir>", file=sys.stderr)
        return 2
    raw = Path(args[0].strip())
    if not raw.is_absolute():
        print("Source path must be absolute.", file=sys.stderr)
        return 2
    if _passes_through_symlink(raw):
        print("Source path cannot pass through a symlink.", file=sys.stderr)
        return 1
    try:
        source = raw.resolve()
    except OSError as exc:
        print(redact(str(exc)), file=sys.stderr)
        return 1
    if not source.is_dir():
        print("Source path is not a directory.", file=sys.stderr)
        return 1
    required = (
        "desktop.py",
        "heretic_studio.html",
        "backend/requirements.txt",
        "SHA256SUMS.txt",
    )
    for name in required:
        candidate = source / name
        if candidate.is_symlink() or _passes_through_symlink(candidate) or not candidate.is_file():
            print(f"Source archive is missing {name}.", file=sys.stderr)
            return 1
    base_home = Path.home() if home is None else home
    env = os.environ if environ is None else environ
    dest = default_install_dir("linux", home=base_home, environ=env)
    if dest.exists() or dest.is_symlink():
        print(_DEST_EXISTS, file=sys.stderr)
        return 1
    present = [
        entry
        for entry in PAYLOAD_ENTRIES
        if (source / entry).exists() and not (source / entry).is_symlink()
    ]
    if "desktop.py" not in present or "heretic_studio.html" not in present:
        print("The setup bundle is missing Heretic Studio files.", file=sys.stderr)
        return 1
    try:
        sums_text = read_sha256sums_file(source / "SHA256SUMS.txt")
        request = InstallRequest(
            source_root=source,
            dest=dest,
            files=present,
            required_bytes=payload_bytes(source, present),
            platform_name="linux",
            home=base_home,
            environ=env,
            desktop=False,
            start_menu=False,
            app_launcher=True,
            install_heretic_llm=False,
            accept_license=True,
            runner=runner,
            python_exe=python_exe or resolve_python_exe(),
            python_version=(sys.version_info[0], sys.version_info[1]),
            sums_text=sums_text,
        )
        result = perform_install(request)
    except InstallError as exc:
        print(redact(str(exc)), file=sys.stderr)
        return 1
    if result.manifest is None or not result.manifest.is_file():
        print("The install manifest was not written.", file=sys.stderr)
        return 1
    print(f"Installed to {result.dest}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--install-linux-fallback":
        return install_linux_fallback(args[1:])
    if args and args[0] == "--provision-macos-cocoa":
        return _provision_macos_cocoa_cli()
    if args and args[0] == "--uninstall":
        if len(args) < 2:
            print("Usage: setup_app.py --uninstall <install-dir>", file=sys.stderr)
            return 2
        try:
            removed = uninstall(normalize_destination(args[1]))
        except InstallError as exc:
            print(redact(str(exc)), file=sys.stderr)
            return 1
        print("\n".join(removed))
        return 0
    ui = bundle_root() / "installer" / "setup_ui.html"
    if not ui.is_file():
        print("setup_ui.html is missing from the setup bundle.", file=sys.stderr)
        return 1
    try:
        reexec = ensure_gui_runtime(
            python_exe=resolve_python_exe(),
            runner=None,
            venv_parent=gui_runtime_dir().parent,
        )
    except InstallError as exc:
        print(redact(str(exc)), file=sys.stderr)
        return 1
    if reexec is not None:
        if os.environ.get("HERETIC_SETUP_GUI_REEXEC") == "1":
            print("pywebview is still missing after preparing the GUI runtime.", file=sys.stderr)
            return 1
        script = str(Path(__file__).resolve())
        env = dict(os.environ)
        env["HERETIC_SETUP_GUI_REEXEC"] = "1"
        os.execve(str(reexec), [str(reexec), script, *args], env)
    import webview
    api = SetupAPI()
    window = webview.create_window(
        title="Heretic Studio Setup",
        url=ui.as_uri(),
        js_api=api,
        width=1100,
        height=720,
        min_size=(390, 640),
        frameless=True,
        easy_drag=False,
        resizable=True,
    )
    api.attach(window)

    def _on_closing() -> bool:
        api.cancel_and_join()
        return True

    events = getattr(window, "events", None)
    closing = getattr(events, "closing", None)
    if closing is not None:
        closing += _on_closing
    webview.start(debug=False)
    api.cancel_and_join()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
