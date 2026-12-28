"""Installer tests that do not use the network or a real machine install."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from installer.setup_app import (  # noqa: E402
    LOCALE_CODES,
    PAYLOAD_ENTRIES,
    InstallCancelled,
    InstallError,
    InstallRequest,
    PathEscapeError,
    SetupAPI,
    _arrange_macos_bundle,
    _desktop_entry,
    _write_windows_launcher,
    _remove_owned_dir,
    _safe_rmtree,
    assert_https_url,
    default_install_dir,
    download_verified,
    ensure_gui_runtime,
    gui_runtime_dir,
    launch_argv,
    launch_env,
    load_locale,
    normalize_destination,
    parse_sha256sums,
    perform_install,
    resolve_inside,
    resolve_python_exe,
    run_argv,
    runtime_probe,
    shortcut_fingerprint,
    studio_exec,
    uninstall,
    verify_sha256_digest,
    webview_requirement,
    windows_shortcut_argv,
)


def _install_environ(home: Path) -> dict[str, str]:
    return {
        "HERETIC_DESKTOP": str(home / "Desktop"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
        "APPDATA": str(home / "AppData" / "Roaming"),
        "LOCALAPPDATA": str(home / "AppData" / "Local"),
    }


def _os_uninstall(
    dest: Path,
    home: Path,
    platform_name: str = "linux",
    executable: str | None = None,
) -> list[str]:
    return uninstall(
        dest,
        executable,
        platform_name=platform_name,
        home=home,
        environ=_install_environ(home),
    )


def _offline_runner(argv: list[str]) -> int:
    if not isinstance(argv, list) or not all(isinstance(item, str) for item in argv):
        raise AssertionError("commands must be an argv list")
    return 0


def _tree(root: Path) -> tuple[Path, Path, Path]:
    src = root / "src"
    src.mkdir(parents=True)
    (src / "desktop.py").write_text("print('heretic studio')\n", encoding="utf-8")
    (src / "heretic_studio.html").write_text("<!doctype html><title>Heretic Studio</title>\n", encoding="utf-8")
    backend = src / "backend"
    backend.mkdir()
    (backend / "requirements.txt").write_text("fastapi>=0.115.0,<1.0.0\n", encoding="utf-8")
    dest = root / "out" / "HereticStudio"
    return src, dest, root / "home"


def _request(src: Path, dest: Path, home: Path, **overrides: object) -> InstallRequest:
    values: dict[str, object] = {
        "source_root": src,
        "dest": dest,
        "files": ["desktop.py", "heretic_studio.html", "backend/requirements.txt"],
        "required_bytes": 64,
        "free_bytes": 8_000_000,
        "platform_name": "linux",
        "home": home,
        "runner": _offline_runner,
        "environ": _install_environ(home),
        "accept_license": True,
        "python_version": (3, 12),
    }
    values.update(overrides)
    return InstallRequest(**values)  # type: ignore[arg-type]


class InstallerSecurityTests(unittest.TestCase):
    def test_path_escape_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            jail = root / "jail"
            jail.mkdir()
            self.assertTrue(resolve_inside(jail, "payload/app.txt").is_relative_to(jail.resolve()))
            with self.assertRaises(PathEscapeError):
                resolve_inside(jail, "../../etc/passwd")
            with self.assertRaises(PathEscapeError):
                resolve_inside(jail, Path(tmp).parent / "outside.txt")
            outside = str(jail / "nested" / ".." / ".." / "outside")
            with self.assertRaises(PathEscapeError):
                normalize_destination(outside)
            with self.assertRaises(PathEscapeError):
                normalize_destination(str(root / "elsewhere"), allowed_root=jail)
            with self.assertRaises(PathEscapeError):
                perform_install(_request(src, dest, home, files=["../secret.txt"]))
            self.assertFalse(dest.exists())
            self.assertFalse((dest.parent / f"{dest.name}.partial").exists())

            try:
                link = jail / "escape"
                link.symlink_to(root)
            except OSError:
                return
            with self.assertRaises(PathEscapeError):
                normalize_destination(str(link / "outside"))

    def test_sha256_match(self) -> None:
        payload = b"heretic-studio-release"
        digest = hashlib.sha256(payload).hexdigest()
        self.assertTrue(verify_sha256_digest(payload, digest))
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "app.bin"
            sums = f"{digest}  app.bin\n"
            saved = download_verified(
                url="https://github.com/scarlel96-design/heretic-studio/releases/download/v0.3.2-setup/app.bin",
                dest=dest,
                member_name="app.bin",
                sums_text=sums,
                fetch=lambda _url: payload,
            )
            self.assertEqual(saved.read_bytes(), payload)
            self.assertFalse(dest.with_name(dest.name + ".partial").exists())

            src, install_dest, home = _tree(Path(tmp) / "install")
            file_digest = hashlib.sha256((src / "desktop.py").read_bytes()).hexdigest()
            html_digest = hashlib.sha256((src / "heretic_studio.html").read_bytes()).hexdigest()
            req_digest = hashlib.sha256((src / "backend" / "requirements.txt").read_bytes()).hexdigest()
            tree_sums = (
                f"{file_digest}  desktop.py\n"
                f"{html_digest}  heretic_studio.html\n"
                f"{req_digest}  backend/requirements.txt\n"
            )
            result = perform_install(_request(src, install_dest, home, sums_text=tree_sums))
            self.assertEqual((result.dest / "desktop.py").read_bytes(), (src / "desktop.py").read_bytes())

    def test_sha256_mismatch_rolls_back(self) -> None:
        payload = b"tampered"
        sums = f"{'ab' * 32}  app.bin\n"
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "app.bin"
            with self.assertRaises(InstallError) as caught:
                download_verified(
                    url="https://example.com/app.bin",
                    dest=dest,
                    member_name="app.bin",
                    sums_text=sums,
                    fetch=lambda _url: payload,
                )
            self.assertIn("SHA-256", str(caught.exception))
            self.assertFalse(dest.exists())
            self.assertFalse(dest.with_name(dest.name + ".partial").exists())

            src, install_dest, home = _tree(Path(tmp) / "install")
            bad_sums = f"{'cd' * 32}  desktop.py\n{'ef' * 32}  heretic_studio.html\n"
            with self.assertRaises(InstallError):
                perform_install(_request(src, install_dest, home, sums_text=bad_sums))
            self.assertFalse(install_dest.exists())
            self.assertFalse((install_dest.parent / f"{install_dest.name}.partial").exists())

    def test_http_download_rejected_without_calling_fetch(self) -> None:
        def _fetch(_url: str) -> bytes:
            raise AssertionError("network fetch was attempted")

        with self.assertRaises(InstallError):
            assert_https_url("http://example.com/app.bin")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(InstallError):
                download_verified(
                    url="http://example.com/app.bin",
                    dest=Path(tmp) / "app.bin",
                    member_name="app.bin",
                    sums_text=f"{'ab' * 32}  app.bin\n",
                    fetch=_fetch,
                )

    def test_insufficient_disk_space(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src, dest, home = _tree(Path(tmp))
            with self.assertRaises(InstallError) as caught:
                perform_install(_request(src, dest, home, required_bytes=50_000_000, free_bytes=128))
            self.assertIn("disk", str(caught.exception).lower())
            self.assertFalse(dest.exists())
            self.assertFalse((dest.parent / f"{dest.name}.partial").exists())

    def test_cancel_removes_staging(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src, dest, home = _tree(Path(tmp))
            from installer.setup_app import CancelToken

            token = CancelToken()
            token.cancel()
            with self.assertRaises(InstallCancelled):
                perform_install(_request(src, dest, home, cancel=token))
            self.assertFalse(dest.exists())
            self.assertFalse((dest.parent / f"{dest.name}.partial").exists())

    def test_uninstall_removes_only_managed_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            decoy = root / "keep.txt"
            decoy.write_text("keep", encoding="utf-8")
            result = perform_install(
                _request(src, dest, home, desktop=True, app_launcher=True),
            )
            self.assertTrue(result.manifest and result.manifest.is_file())
            self.assertTrue(result.shortcuts)
            recorded = json.loads(result.manifest.read_text(encoding="utf-8"))
            self.assertEqual(
                set(recorded["shortcut_ownership"]),
                set(recorded["shortcuts"]),
            )
            removed = _os_uninstall(result.dest, home)
            self.assertFalse(result.dest.exists())
            for shortcut in result.shortcuts:
                self.assertFalse(shortcut.exists())
            self.assertTrue(decoy.is_file())
            self.assertIn(str(result.dest), removed)

            src2, dest2, home2 = _tree(root / "second")
            again = perform_install(_request(src2, dest2, home2, desktop=True))
            assert again.manifest is not None
            manifest = json.loads(again.manifest.read_text(encoding="utf-8"))
            manifest["shortcuts"] = [str(decoy)]
            again.manifest.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(PathEscapeError):
                _os_uninstall(again.dest, home2)
            self.assertEqual(decoy.read_text(encoding="utf-8"), "keep")
            self.assertTrue(again.dest.exists())

    def test_commands_use_argv_without_shell(self) -> None:
        with self.assertRaises(InstallError):
            run_argv("python -m pip install heretic-llm")  # type: ignore[arg-type]
        argv = windows_shortcut_argv(Path("C:/shortcuts/Heretic Studio.lnk"), Path("C:/Apps/desktop.py"))
        self.assertIsInstance(argv, list)
        self.assertEqual(argv[0], "powershell.exe")
        with patch("installer.setup_app.subprocess.run") as mocked:
            mocked.return_value = subprocess.CompletedProcess(args=["python"], returncode=0)
            code = run_argv(["python", "-m", "pip", "install", "--upgrade", "heretic-llm"])
            self.assertEqual(code, 0)
            self.assertIsInstance(mocked.call_args.args[0], list)
            self.assertFalse(mocked.call_args.kwargs.get("shell", False))

    def test_optional_heretic_failure_rolls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src, dest, home = _tree(Path(tmp))

            def _runner(argv: list[str]) -> int:
                self.assertIsInstance(argv, list)
                if "heretic-llm" in argv:
                    self.assertIn(".venv", argv[0])
                    self.assertNotIn("Heretic-Studio-Setup", argv[0])
                    return 1
                return 0

            with self.assertRaises(InstallError):
                perform_install(_request(src, dest, home, install_heretic_llm=True, runner=_runner))
            self.assertFalse(dest.exists())

    def test_locale_files_and_path_escape(self) -> None:
        locales = ROOT / "locales"
        for code in LOCALE_CODES:
            pack = load_locale(locales, code)
            self.assertIn("app", pack)
            self.assertIn("theme", pack)
        with self.assertRaises(InstallError):
            load_locale(locales, "../en")
        with self.assertRaises(InstallError):
            load_locale(locales, "en.json")
        with self.assertRaises(PathEscapeError):
            resolve_inside(locales, "../en.json")

    def test_default_install_dirs(self) -> None:
        home = Path("/tmp/heretic-home")
        environ = {
            "LOCALAPPDATA": r"C:\Users\heretic\AppData\Local",
            "APPDATA": r"C:\Users\heretic\AppData\Roaming",
        }
        self.assertEqual(
            default_install_dir("win32", home=home, environ=environ),
            Path(r"C:\Users\heretic\AppData\Local") / "Programs" / "HereticStudio",
        )
        self.assertEqual(
            default_install_dir("darwin", home=home, environ=environ, applications_writable=True),
            Path("/Applications") / "Heretic Studio.app",
        )
        self.assertEqual(
            default_install_dir("darwin", home=home, environ=environ, applications_writable=False),
            home / "Applications" / "Heretic Studio.app",
        )
        self.assertEqual(
            default_install_dir("linux", home=home, environ=environ),
            home / ".local" / "share" / "heretic-studio" / "app",
        )
        runtime = gui_runtime_dir(home)
        self.assertEqual(runtime, home / ".local" / "share" / "heretic-studio" / "setup-gui")
        self.assertNotEqual(default_install_dir("linux", home=home, environ=environ), runtime)
        self.assertNotEqual(default_install_dir("linux", home=home, environ=environ), runtime.parent)

    def test_checksum_names_cannot_escape(self) -> None:
        with self.assertRaises(InstallError):
            parse_sha256sums(f"{'ab' * 32}  ../outside.bin\n")
        parsed = parse_sha256sums(f"{'ab' * 32}  Heretic-Studio-Setup-win-x64.exe\n")
        self.assertEqual(parsed["Heretic-Studio-Setup-win-x64.exe"], "ab" * 32)

    def test_ui_is_offline_and_names_license(self) -> None:
        html = (ROOT / "installer" / "setup_ui.html").read_text(encoding="utf-8")
        lowered = html.lower()
        self.assertNotIn("cdn.", lowered)
        self.assertNotIn("fonts.googleapis", lowered)
        self.assertNotIn("unpkg.com", lowered)
        self.assertIn("prefers-reduced-motion", html)
        self.assertIn("AGPL-3.0-or-later", html)
        self.assertIn("설치 폴더가 이미 있습니다.", html)
        self.assertIn("다른 경로 고르기", html)
        self.assertIn("기존 설치를 제거하고 계속", html)
        self.assertIn("function localizeMessage(", html)
        self.assertIn("—", html)
        self.assertIn("□", html)
        self.assertIn("×", html)
        self.assertIn('id="mac-close"', html)
        self.assertIn('id="mac-min"', html)
        self.assertIn('id="mac-zoom"', html)
        self.assertIn("dataset.chrome", html)
        self.assertNotIn("transitions.dev", lowered)
        self.assertNotIn("open-ui.org", lowered)
        self.assertNotIn("blood-lang.org", lowered)
        self.assertIn("function esc(", html)
        for code in LOCALE_CODES:
            self.assertIn(code, html)
        for banned in ("#a855f7", "#ec4899", "#d946ef", "#c026d3", "linear-gradient"):
            self.assertNotIn(banned, lowered)

    def test_backend_runtime_is_required_before_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            calls: list[list[str]] = []

            def _runner(argv: list[str]) -> int:
                calls.append(list(argv))
                return 0

            result = perform_install(_request(src, dest, home, desktop=True, runner=_runner))
            self.assertTrue(any(len(argv) >= 3 and argv[1:3] == ["-m", "venv"] for argv in calls))
            self.assertTrue(any("-r" in argv and any(part.endswith("requirements.txt") for part in argv) for argv in calls))
            desktop = home / "Desktop" / "heretic-studio.desktop"
            text = desktop.read_text(encoding="utf-8")
            self.assertIn(".venv", text)
            self.assertIn("desktop.py", text)
            self.assertIn("PATH", text)
            self.assertNotIn('Exec=python3 "', text)
            self.assertTrue(any("pywebview[pyside6]>=5.3,<7" in part for argv in calls for part in argv))
            self.assertTrue(any("-c" in argv and any("PySide6" in part for part in argv) for argv in calls))
            self.assertFalse(any("pywebview[qt]" in part for argv in calls for part in argv))
            self.assertTrue(result.manifest and result.manifest.is_file())

            src_missing, dest_missing, home_missing = _tree(root / "missing")
            with self.assertRaises(InstallError):
                perform_install(
                    _request(
                        src_missing,
                        dest_missing,
                        home_missing,
                        files=["desktop.py", "heretic_studio.html"],
                    )
                )
            self.assertFalse(dest_missing.exists())

            src_fail, dest_fail, home_fail = _tree(root / "pip-fail")

            def _fail_requirements(argv: list[str]) -> int:
                if "-r" in argv:
                    return 1
                return 0

            with self.assertRaises(InstallError):
                perform_install(_request(src_fail, dest_fail, home_fail, runner=_fail_requirements))
            self.assertFalse(dest_fail.exists())
            self.assertFalse(list(dest_fail.parent.glob(".*.partial")))

            src_gui, dest_gui, home_gui = _tree(root / "gui-missing")

            def _fail_gui(argv: list[str]) -> int:
                if "pywebview[pyside6]>=5.3,<7" in argv:
                    return 1
                return 0

            with self.assertRaises(InstallError):
                perform_install(_request(src_gui, dest_gui, home_gui, runner=_fail_gui))
            self.assertFalse(dest_gui.exists())

            src_import, dest_import, home_import = _tree(root / "import-missing")

            def _fail_import(argv: list[str]) -> int:
                if "-c" in argv:
                    return 1
                return 0

            with self.assertRaises(InstallError):
                perform_install(_request(src_import, dest_import, home_import, runner=_fail_import))
            self.assertFalse(dest_import.exists())

    def test_staging_symlink_is_not_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            precious = root / "precious"
            precious.mkdir()
            (precious / "note.txt").write_text("keep", encoding="utf-8")
            dest.parent.mkdir(parents=True)
            link = dest.parent / f"{dest.name}.partial"
            try:
                link.symlink_to(precious, target_is_directory=True)
            except OSError:
                self.skipTest("symlinks are not available")
            result = perform_install(_request(src, dest, home))
            self.assertTrue(result.dest.is_dir())
            self.assertEqual((precious / "note.txt").read_text(encoding="utf-8"), "keep")
            self.assertTrue(link.is_symlink())
            _remove_owned_dir(link, "not-the-owner")
            self.assertEqual((precious / "note.txt").read_text(encoding="utf-8"), "keep")
            with self.assertRaises(InstallError):
                _safe_rmtree(link)
            self.assertTrue((precious / "note.txt").is_file())

    def test_shortcut_failure_rolls_back_created_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)

            def _writer(path: Path, _target: Path) -> None:
                if "Start Menu" in str(path):
                    raise InstallError("start menu failed")
                path.write_text("shortcut", encoding="utf-8")

            with self.assertRaises(InstallError):
                perform_install(
                    _request(
                        src,
                        dest,
                        home,
                        platform_name="win32",
                        desktop=True,
                        start_menu=True,
                        shortcut_writer=_writer,
                    )
                )
            self.assertFalse(dest.exists())
            desktop = (home / "Desktop").resolve()
            self.assertFalse(list(desktop.glob("*.lnk")))

    def test_cancel_after_heretic_llm_rolls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src, dest, home = _tree(Path(tmp))
            from installer.setup_app import CancelToken

            token = CancelToken()

            def _runner(argv: list[str]) -> int:
                if "heretic-llm" in argv:
                    token.cancel()
                    return 0
                return 0

            with self.assertRaises(InstallCancelled):
                perform_install(
                    _request(src, dest, home, install_heretic_llm=True, runner=_runner, cancel=token)
                )
            self.assertFalse(dest.exists())
            self.assertFalse((dest / "install-manifest.json").exists())

    def test_desktop_symlink_is_not_followed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            apps = home / ".local" / "share" / "applications"
            apps.mkdir(parents=True)
            other = apps / "other-app.desktop"
            other.write_text("OTHER", encoding="utf-8")
            link = apps / "heretic-studio.desktop"
            try:
                link.symlink_to("other-app.desktop")
            except OSError:
                self.skipTest("symlinks are not available")
            result = perform_install(_request(src, dest, home, app_launcher=True))
            self.assertEqual(other.read_text(encoding="utf-8"), "OTHER")
            self.assertNotEqual(link.read_text(encoding="utf-8"), "OTHER")
            self.assertIn(".venv", link.read_text(encoding="utf-8"))
            _os_uninstall(result.dest, home)
            self.assertEqual(other.read_text(encoding="utf-8"), "OTHER")
            self.assertFalse(link.exists())

    def test_frozen_setup_uses_a_real_python(self) -> None:
        fake = r"C:\Program Files\HereticStudio\Heretic-Studio-Setup-win-x64.exe"
        real = r"C:\Python312\python.exe"
        found = resolve_python_exe(
            frozen=True,
            executable=fake,
            which=lambda name: real if name == "python" else None,
            platform_name="win32",
        )
        self.assertEqual(found, real)
        with self.assertRaises(InstallError):
            resolve_python_exe(
                frozen=True,
                executable=fake,
                which=lambda name: fake,
                platform_name="win32",
            )
        self.assertEqual(resolve_python_exe(frozen=False, executable=real), real)
        with tempfile.TemporaryDirectory() as tmp:
            payload = Path(tmp)
            windows_argv = launch_argv(payload, "win32")
            linux_argv = launch_argv(payload, "linux")
        self.assertEqual(windows_argv[0], str(payload / ".venv" / "Scripts" / "python.exe"))
        self.assertEqual(linux_argv[0], str(payload / ".venv" / "bin" / "python"))
        self.assertTrue(windows_argv[1].endswith("desktop.py"))
        self.assertNotIn("Heretic-Studio-Setup", windows_argv[0])

    def test_macos_launcher_is_executable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, _, home = _tree(root)
            dest = root / "out" / "Heretic Studio.app"
            modes: list[int] = []
            real_chmod = Path.chmod

            def _spy(self: Path, mode: int) -> None:
                modes.append(mode)
                real_chmod(self, mode)

            with patch.object(Path, "chmod", _spy):
                result = perform_install(_request(src, dest, home, platform_name="darwin"))
            launch = result.dest / "Contents" / "MacOS" / "launch"
            text = launch.read_text(encoding="utf-8")
            self.assertIn(".venv/bin/python", text)
            self.assertIn('export PATH="$ROOT/.venv/bin:$PATH"', text)
            self.assertNotIn("exec python3 ", text)
            self.assertIn(0o755, modes)
            self.assertTrue((result.payload_dir / "desktop.py").is_file())

    def test_gui_runtime_is_prepared_when_pywebview_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            calls: list[list[str]] = []

            def _runner(argv: list[str]) -> int:
                calls.append(list(argv))
                return 0

            def _missing() -> object:
                raise ImportError("pywebview is not installed")

            runtime = ensure_gui_runtime(
                python_exe=sys.executable,
                runner=_runner,
                venv_parent=Path(tmp),
                importer=_missing,
                platform_name="linux",
            )
            self.assertIsNotNone(runtime)
            self.assertTrue(any("pywebview[pyside6]>=5.3,<7" in part for argv in calls for part in argv))
            self.assertTrue(any("-c" in argv and any("PySide6" in part for part in argv) for argv in calls))
            self.assertIsNone(
                ensure_gui_runtime(
                    python_exe=sys.executable,
                    runner=_runner,
                    venv_parent=Path(tmp) / "ready",
                    importer=lambda: object(),
                )
            )
            fake = str(Path(tmp) / "Heretic-Studio-Setup-win-x64.exe")
            with self.assertRaises(InstallError):
                ensure_gui_runtime(
                    python_exe=fake,
                    runner=_runner,
                    venv_parent=Path(tmp) / "frozen",
                    importer=_missing,
                    frozen_executable=fake,
                )
        for name in ("build_macos_dmg.sh", "build_linux_installer.sh"):
            text = (ROOT / "installer" / name).read_text(encoding="utf-8")
            self.assertIn("--target", text)
            self.assertIn("vendor", text)
            self.assertNotIn("pywebview[qt]", _uncommented(text))
        mac_build = (ROOT / "installer" / "build_macos_dmg.sh").read_text(encoding="utf-8")
        linux_build = (ROOT / "installer" / "build_linux_installer.sh").read_text(encoding="utf-8")
        self.assertIn("pywebview>=5.3,<7", mac_build)
        self.assertIn("pywebview[pyside6]>=5.3,<7", linux_build)
        self.assertIn("SHA256SUMS.txt", linux_build)
        self.assertIn("SHA256SUMS.txt", mac_build)

    def test_close_waits_until_rollback_finishes(self) -> None:
        api = SetupAPI()
        finished = threading.Event()

        def _worker() -> None:
            try:
                while True:
                    api._cancel.checkpoint()
                    time.sleep(0.01)
            except InstallCancelled:
                finished.set()

        api._thread = threading.Thread(target=_worker)
        api._thread.start()

        class _Window:
            def __init__(self) -> None:
                self.after_worker = False

            def destroy(self) -> None:
                self.after_worker = finished.is_set() and not api._thread.is_alive()

        window = _Window()
        api.attach(window)
        self.assertTrue(api.close())
        self.assertTrue(finished.is_set())
        self.assertFalse(api._thread.is_alive())
        self.assertTrue(window.after_worker)

    def test_brand_mark_is_shared(self) -> None:
        brand = ROOT / "installer" / "brand"
        for name in ("heretic-studio.png", "heretic-studio.ico", "heretic-studio.icns"):
            payload = brand / name
            self.assertTrue(payload.is_file())
            self.assertGreater(payload.stat().st_size, 32)
        spec = (ROOT / "installer" / "setup_pyinstaller.spec").read_text(encoding="utf-8")
        self.assertIn('icon=str(root / "installer" / "brand" / "heretic-studio.ico")', spec)
        mac = (ROOT / "installer" / "build_macos_dmg.sh").read_text(encoding="utf-8")
        self.assertIn("HereticStudio.icns", mac)
        self.assertIn("CFBundleIconFile", mac)
        linux = (ROOT / "installer" / "build_linux_installer.sh").read_text(encoding="utf-8")
        self.assertIn("heretic-studio.png", linux)
        self.assertIn("hicolor/256x256/apps", linux)
        self.assertNotIn("\\x2f\\x6b\\xff", linux)
        install = (ROOT / "installer" / "linux-install.sh").read_text(encoding="utf-8")
        self.assertIn("Icon=$DEST/installer/brand/heretic-studio.png", install)
        self.assertIn('"$DEST/.venv/bin/python"', install)
        self.assertIn("-r \"$DEST/backend/requirements.txt\"", install)
        self.assertIn("pywebview[pyside6]>=5.3,<7", install)
        self.assertIn("PySide6", install)
        self.assertNotIn("pywebview[qt]", _uncommented(install))
        self.assertNotIn('Exec=python3 "$DEST/desktop.py"', install)
        png = brand / "heretic-studio.png"
        entry = _desktop_entry("Heretic Studio", '"/app/.venv/bin/python" "/app/desktop.py"', Path("/app"), png)
        self.assertIn(f"Icon={png}", entry)
        self.assertIn(".venv/bin/python", entry)
        argv = windows_shortcut_argv(
            Path("C:/shortcuts/Heretic Studio.lnk"),
            Path("C:/Apps/desktop.py"),
            Path("C:/Apps/.venv/Scripts/python.exe"),
            brand / "heretic-studio.ico",
        )
        self.assertIn("IconLocation", argv[-1])
        self.assertIn("heretic-studio.ico", argv[-1])
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "Heretic Studio.app"
            icon_dir = dest / "installer" / "brand"
            icon_dir.mkdir(parents=True)
            shutil_src = brand / "heretic-studio.icns"
            (icon_dir / "heretic-studio.icns").write_bytes(shutil_src.read_bytes())
            (dest / "desktop.py").write_text("print('studio')\n", encoding="utf-8")
            resources = _arrange_macos_bundle(dest)
            self.assertTrue((resources / "HereticStudio.icns").is_file())
            self.assertIn("CFBundleIconFile", (dest / "Contents" / "Info.plist").read_text(encoding="utf-8"))
            self.assertIn("HereticStudio", (dest / "Contents" / "Info.plist").read_text(encoding="utf-8"))

    def test_runtime_path_and_outside_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            runtime = gui_runtime_dir(home)
            runtime.mkdir(parents=True)
            dest_default = default_install_dir("linux", home=home, environ={})
            self.assertFalse(dest_default.exists())
            payload = Path(tmp) / "payload"
            payload.mkdir()
            env = launch_env(payload, "linux", base={"PATH": "/usr/bin"})
            self.assertTrue(env["PATH"].startswith(str(payload / ".venv" / "bin") + os.pathsep))
            src, dest, install_home = _tree(Path(tmp) / "install")
            def _writer(path: Path, _target: Path) -> None:
                path.write_bytes(b"LNK")

            result = perform_install(
                _request(
                    src,
                    dest,
                    install_home,
                    platform_name="win32",
                    desktop=True,
                    shortcut_writer=_writer,
                )
            )
            script = (result.dest / "uninstall.cmd").read_text(encoding="utf-8")
            self.assertNotIn(".venv\\Scripts\\python.exe", script)
            self.assertIn("OUTSIDE", script)
            self.assertIn("--uninstall", script)
            runtime = result.payload_dir / ".venv" / "Scripts" / "python.exe"
            _write_windows_launcher(result.payload_dir, runtime, result.payload_dir / "desktop.py")
            launcher = (result.payload_dir / "launch-studio.cmd").read_text(encoding="utf-8")
            normalized = launcher.replace("\\", "/")
            self.assertIn("PATH=", launcher)
            self.assertIn(".venv/Scripts", normalized)
            self.assertIn("desktop.py", normalized)
            inside = result.payload_dir / ".venv" / "Scripts" / "python.exe"
            lnk = install_home / "Desktop" / "Heretic Studio.lnk"
            self.assertEqual(lnk.read_bytes(), b"LNK")
            with self.assertRaises(InstallError):
                _os_uninstall(
                    result.dest,
                    install_home,
                    platform_name="win32",
                    executable=str(inside),
                )
            self.assertTrue(result.dest.is_dir())
            self.assertEqual(lnk.read_bytes(), b"LNK")

    def test_existing_install_folder_stops_before_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src, dest, home = _tree(Path(tmp))
            dest.mkdir(parents=True)
            (dest / "keep.txt").write_text("keep", encoding="utf-8")
            events: list[tuple[str, int, str]] = []
            with self.assertRaises(InstallError) as caught:
                perform_install(
                    _request(
                        src,
                        dest,
                        home,
                        on_progress=lambda phase, pct, line: events.append((phase, pct, line)),
                    )
                )
            self.assertIn("already exists", str(caught.exception))
            self.assertEqual(events, [])
            self.assertEqual((dest / "keep.txt").read_text(encoding="utf-8"), "keep")
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))

            api = SetupAPI()
            result = api.begin_install({"dest": str(dest), "accept_license": True})
            self.assertFalse(result["ok"])
            self.assertEqual(result.get("error_code"), "dest_exists")
            status = api.poll()
            self.assertEqual(status["progress"], 0)
            self.assertEqual(status["phase"], "exists")
            self.assertNotIn("Verifying copied files.", status["log"])
            self.assertNotIn("Copying files.", status["log"])
            refused = api.uninstall_existing({"dest": str(dest)})
            self.assertFalse(refused["ok"])
            self.assertEqual((dest / "keep.txt").read_text(encoding="utf-8"), "keep")

    def test_uninstall_existing_does_not_follow_a_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            precious = root / "precious"
            precious.mkdir()
            (precious / "keep.txt").write_text("keep", encoding="utf-8")
            link = root / "link-dest"
            try:
                link.symlink_to(precious, target_is_directory=True)
            except OSError:
                self.skipTest("symlinks are not available")
            api = SetupAPI()
            result = api.uninstall_existing({"dest": str(link)})
            self.assertFalse(result["ok"])
            self.assertEqual((precious / "keep.txt").read_text(encoding="utf-8"), "keep")
            self.assertTrue(link.is_symlink())

    def test_linux_pyside6_probe_failure_rolls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src, dest, home = _tree(Path(tmp))
            calls: list[list[str]] = []

            def _runner(argv: list[str]) -> int:
                calls.append(list(argv))
                if "-c" in argv and any("PySide6" in part for part in argv):
                    return 1
                return 0

            with self.assertRaises(InstallError) as caught:
                perform_install(_request(src, dest, home, runner=_runner))
            self.assertIn("Linux GUI backend", str(caught.exception))
            self.assertTrue(any("pywebview[pyside6]>=5.3,<7" in part for argv in calls for part in argv))
            self.assertFalse(any("pywebview[qt]" in part for argv in calls for part in argv))
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))

    def test_gui_install_requires_sha256sums(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest = _gui_bundle(root)
            api = SetupAPI()
            api._runner = _offline_runner
            with patch("installer.setup_app.bundle_root", return_value=src):
                api._run_install({}, dest)
            status = api.poll()
            self.assertIn("SHA256SUMS", str(status["error"]))
            self.assertFalse(status["done"])
            self.assertEqual(status["progress"], 0)
            self.assertFalse(dest.exists())

            (src / "SHA256SUMS.txt").write_bytes(b"\r\n")
            api = SetupAPI()
            api._runner = _offline_runner
            with patch("installer.setup_app.bundle_root", return_value=src):
                api._run_install({}, dest)
            status = api.poll()
            self.assertIn("empty", str(status["error"]).lower())
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))

    def test_gui_install_rejects_tampered_sums_and_accepts_lf_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest = _gui_bundle(root)
            bad = _sums_for(src).replace(_sums_for(src).split()[0], "ab" * 32, 1)
            (src / "SHA256SUMS.txt").write_bytes(bad.encode("ascii"))
            api = SetupAPI()
            api._runner = _offline_runner
            with patch("installer.setup_app.bundle_root", return_value=src):
                api._run_install({}, dest)
            status = api.poll()
            self.assertIn("SHA-256", str(status["error"]))
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))

            text = _sums_for(src)
            self.assertNotIn("\r", text)
            (src / "SHA256SUMS.txt").write_bytes(text.replace("\n", "\r\n").encode("ascii"))
            api = SetupAPI()
            api._runner = _offline_runner
            with patch("installer.setup_app.bundle_root", return_value=src):
                api._run_install({}, dest)
            status = api.poll()
            self.assertTrue(status["done"], status["error"])
            self.assertEqual((dest / "desktop.py").read_bytes(), (src / "desktop.py").read_bytes())
            self.assertFalse((dest.parent / f"{dest.name}.partial").exists())

    def test_existing_desktop_restored_when_heretic_llm_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            apps = home / ".local" / "share" / "applications"
            apps.mkdir(parents=True)
            desktop = apps / "heretic-studio.desktop"
            original = b"[Desktop Entry]\nName=Original\nExec=original\n"
            desktop.write_bytes(original)

            def _runner(argv: list[str]) -> int:
                if "heretic-llm" in argv:
                    return 1
                return 0

            with self.assertRaises(InstallError):
                perform_install(
                    _request(
                        src,
                        dest,
                        home,
                        app_launcher=True,
                        install_heretic_llm=True,
                        runner=_runner,
                    )
                )
            self.assertEqual(desktop.read_bytes(), original)
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))

    def test_shortcut_directory_is_not_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            apps = home / ".local" / "share" / "applications"
            folder = apps / "heretic-studio.desktop"
            folder.mkdir(parents=True)
            (folder / "keep.txt").write_text("keep", encoding="utf-8")
            with self.assertRaises(InstallError) as caught:
                perform_install(_request(src, dest, home, app_launcher=True))
            self.assertIn("directory", str(caught.exception).lower())
            self.assertEqual((folder / "keep.txt").read_text(encoding="utf-8"), "keep")
            self.assertFalse(dest.exists())

    def test_shortcut_restore_continues_after_oserror(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            desktop_dir = home / "Desktop"
            apps = home / ".local" / "share" / "applications"
            desktop_dir.mkdir(parents=True)
            apps.mkdir(parents=True)
            first = desktop_dir / "heretic-studio.desktop"
            second = apps / "heretic-studio.desktop"
            first.write_bytes(b"FIRST\n")
            second.write_bytes(b"SECOND\n")
            from installer import setup_app as setup_module

            calls = {"n": 0}
            real = setup_module._restore_shortcut

            def _flaky(item: object) -> None:
                calls["n"] += 1
                if calls["n"] == 1:
                    raise OSError("restore failed")
                real(item)  # type: ignore[arg-type]

            def _runner(argv: list[str]) -> int:
                if "heretic-llm" in argv:
                    return 1
                return 0

            with patch.object(setup_module, "_restore_shortcut", _flaky):
                with self.assertRaises(InstallError):
                    perform_install(
                        _request(
                            src,
                            dest,
                            home,
                            desktop=True,
                            app_launcher=True,
                            install_heretic_llm=True,
                            runner=_runner,
                        )
                    )
            self.assertGreaterEqual(calls["n"], 2)
            self.assertEqual(second.read_bytes(), b"SECOND\n")
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))

    def test_uninstall_preserves_other_install_shortcut(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest_a, home = _tree(root)
            dest_b = root / "out" / "HereticStudioB"
            first = perform_install(_request(src, dest_a, home, desktop=True))
            shortcut = first.shortcuts[0]
            original = shortcut.read_bytes()
            second = perform_install(_request(src, dest_b, home, desktop=True))
            replacement = shortcut.read_bytes()
            self.assertNotEqual(replacement, original)
            removed = _os_uninstall(first.dest, home)
            self.assertIn(str(first.dest), removed)
            self.assertFalse(first.dest.exists())
            self.assertTrue(second.dest.is_dir())
            self.assertEqual(shortcut.read_bytes(), replacement)

    def test_failed_second_install_restores_first_shortcut(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest_a, home = _tree(root)
            dest_b = root / "out" / "HereticStudioB"
            first = perform_install(_request(src, dest_a, home, desktop=True))
            shortcut = first.shortcuts[0]
            original = shortcut.read_bytes()
            recorded = shortcut_fingerprint(shortcut)

            def _runner(argv: list[str]) -> int:
                if "heretic-llm" in argv:
                    return 1
                return 0

            with self.assertRaises(InstallError):
                perform_install(
                    _request(
                        src,
                        dest_b,
                        home,
                        desktop=True,
                        install_heretic_llm=True,
                        runner=_runner,
                    )
                )
            self.assertFalse(dest_b.exists())
            self.assertTrue(first.dest.is_dir())
            self.assertEqual(shortcut.read_bytes(), original)
            self.assertEqual(shortcut_fingerprint(shortcut), recorded)
            _os_uninstall(first.dest, home)
            self.assertFalse(shortcut.exists())

    def test_existing_symlink_is_restored_on_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            apps = home / ".local" / "share" / "applications"
            apps.mkdir(parents=True)
            other = apps / "other-app.desktop"
            other.write_bytes(b"OTHER\n")
            link = apps / "heretic-studio.desktop"
            try:
                link.symlink_to("other-app.desktop")
            except OSError:
                self.skipTest("symlinks are not available")

            def _runner(argv: list[str]) -> int:
                if "heretic-llm" in argv:
                    return 1
                return 0

            with self.assertRaises(InstallError):
                perform_install(
                    _request(
                        src,
                        dest,
                        home,
                        app_launcher=True,
                        install_heretic_llm=True,
                        runner=_runner,
                    )
                )
            self.assertFalse(dest.exists())
            self.assertTrue(link.is_symlink())
            self.assertEqual(os.readlink(link), "other-app.desktop")
            self.assertEqual(other.read_bytes(), b"OTHER\n")

    def test_modified_shortcut_is_not_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            result = perform_install(_request(src, dest, home, desktop=True))
            shortcut = result.shortcuts[0]
            shortcut.write_bytes(b"changed-by-user\n")
            removed = _os_uninstall(result.dest, home)
            self.assertNotIn(str(shortcut), removed)
            self.assertEqual(shortcut.read_bytes(), b"changed-by-user\n")
            self.assertFalse(result.dest.exists())

    def test_tampered_manifest_cannot_delete_outside_shortcut_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            result = perform_install(_request(src, dest, home, desktop=True))
            assert result.manifest is not None
            decoy = root / "keep.txt"
            decoy.write_text("keep", encoding="utf-8")
            manifest = json.loads(result.manifest.read_text(encoding="utf-8"))
            manifest["shortcut_roots"] = [str(root)]
            manifest["shortcuts"] = [str(decoy)]
            manifest["shortcut_ownership"] = {
                str(decoy): {
                    "kind": "file",
                    "sha256": hashlib.sha256(decoy.read_bytes()).hexdigest(),
                }
            }
            result.manifest.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(PathEscapeError):
                _os_uninstall(result.dest, home)
            self.assertEqual(decoy.read_text(encoding="utf-8"), "keep")
            self.assertTrue(result.dest.is_dir())
            self.assertTrue(result.shortcuts[0].is_file())

    def test_changed_windows_lnk_and_linux_desktop_are_kept(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            linux = perform_install(_request(src, dest, home, desktop=True))
            desktop = linux.shortcuts[0]
            self.assertTrue(desktop.name.endswith(".desktop"))
            desktop.write_bytes(b"edited-desktop\n")
            _os_uninstall(linux.dest, home)
            self.assertEqual(desktop.read_bytes(), b"edited-desktop\n")
            self.assertFalse(linux.dest.exists())

            def _writer(path: Path, _target: Path) -> None:
                path.write_bytes(b"LNK")

            windows_dest = root / "out" / "HereticStudioWin"
            windows = perform_install(
                _request(
                    src,
                    windows_dest,
                    home,
                    platform_name="win32",
                    desktop=True,
                    shortcut_writer=_writer,
                )
            )
            lnk = windows.shortcuts[0]
            self.assertTrue(lnk.name.endswith(".lnk"))
            lnk.write_bytes(b"edited-lnk")
            _os_uninstall(windows.dest, home, platform_name="win32")
            self.assertEqual(lnk.read_bytes(), b"edited-lnk")
            self.assertFalse(windows.dest.exists())

    def test_manifest_without_ownership_keeps_shortcuts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            legacy = perform_install(_request(src, dest, home, desktop=True))
            assert legacy.manifest is not None
            shortcut = legacy.shortcuts[0]
            original = shortcut.read_bytes()
            manifest = json.loads(legacy.manifest.read_text(encoding="utf-8"))
            self.assertIn("shortcut_ownership", manifest)
            del manifest["shortcut_ownership"]
            legacy.manifest.write_text(json.dumps(manifest), encoding="utf-8")
            removed = _os_uninstall(legacy.dest, home)
            self.assertNotIn(str(shortcut), removed)
            self.assertEqual(shortcut.read_bytes(), original)
            self.assertFalse(legacy.dest.exists())

            src_new, dest_new, home_new = _tree(root / "fresh")
            current = perform_install(_request(src_new, dest_new, home_new, desktop=True))
            assert current.manifest is not None
            fresh = json.loads(current.manifest.read_text(encoding="utf-8"))
            self.assertEqual(set(fresh["shortcut_ownership"]), {str(path) for path in current.shortcuts})
            _os_uninstall(current.dest, home_new)
            for path in current.shortcuts:
                self.assertFalse(path.exists())

    def test_missing_checksum_entry_preserves_user_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            keep = root / "notes.txt"
            keep.write_text("keep", encoding="utf-8")
            desktop = home / "Desktop" / "heretic-studio.desktop"
            desktop.parent.mkdir(parents=True)
            desktop.write_bytes(b"OLD\n")
            lines = [
                line
                for line in _sums_for(src).splitlines()
                if not line.endswith("backend/requirements.txt")
            ]
            with self.assertRaises(InstallError) as caught:
                perform_install(_request(src, dest, home, sums_text="\n".join(lines) + "\n"))
            self.assertIn("missing", str(caught.exception).lower())
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))
            self.assertEqual(keep.read_text(encoding="utf-8"), "keep")
            self.assertEqual(desktop.read_bytes(), b"OLD\n")

            with self.assertRaises(InstallError) as empty:
                perform_install(_request(src, dest, home, sums_text="\n"))
            self.assertIn("empty", str(empty.exception).lower())
            self.assertEqual(keep.read_text(encoding="utf-8"), "keep")
            self.assertEqual(desktop.read_bytes(), b"OLD\n")

    def test_payload_manifest_matches_lf_bytes_and_release_job_hashes_artifacts(self) -> None:
        sums = parse_sha256sums((ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8"))
        for relative in _payload_relatives(ROOT):
            data = (ROOT / relative).read_bytes()
            if b"\0" not in data:
                data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            self.assertIn(relative, sums, relative)
            self.assertTrue(verify_sha256_digest(data, sums[relative]), relative)
        workflow = (ROOT / ".github" / "workflows" / "release-installers.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request:", workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("contents: write", workflow)
        self.assertIn("startsWith(github.ref, 'refs/tags/v')", workflow)
        self.assertIn("timeout-minutes:", workflow)
        self.assertIn("cache: pip", workflow)
        self.assertIn('cd "$stage"', workflow)
        self.assertIn("sha256sum -- *", workflow)
        self.assertNotIn('sha256sum "$stage"', workflow)
        spec = (ROOT / "installer" / "setup_pyinstaller.spec").read_text(encoding="utf-8")
        self.assertIn("Path(SPECPATH).resolve().parent", spec)
        self.assertNotIn("parent.parent", spec)

    def test_launch_and_shortcuts_expose_runtime_cli(self) -> None:
        from installer import setup_app as setup_module

        self.assertEqual(webview_requirement("linux"), "pywebview[pyside6]>=5.3,<7")
        self.assertNotIn("qt", webview_requirement("linux"))
        self.assertIn("PySide6", runtime_probe("linux"))
        self.assertNotIn("start(", runtime_probe("linux"))
        self.assertIn("python3-gi", setup_module._LINUX_GTK_GUIDANCE)
        self.assertIn("PyQt6", setup_module._LINUX_GTK_GUIDANCE)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            result = perform_install(_request(src, dest, home, desktop=True, app_launcher=True))
            bindir = result.payload_dir / ".venv" / "bin"
            bindir.mkdir(parents=True)
            cli = bindir / "heretic"
            cli.write_text("#!/bin/sh\necho heretic\n", encoding="utf-8")
            env = launch_env(result.payload_dir, "linux", base={"PATH": "/usr/bin"})
            first = Path(env["PATH"].split(os.pathsep)[0])
            self.assertEqual(first, bindir)
            self.assertTrue((first / "heretic").is_file())
            desktop = (home / "Desktop" / "heretic-studio.desktop").read_text(encoding="utf-8")
            launcher = (home / ".local" / "share" / "applications" / "heretic-studio.desktop").read_text(
                encoding="utf-8"
            )
            self.assertIn(str(bindir), desktop)
            self.assertIn("desktop.py", desktop)
            self.assertIn(str(bindir), launcher)
            command = studio_exec(bindir / "python", result.payload_dir / "desktop.py")
            self.assertIn(str(bindir), command)
            self.assertIn("desktop.py", command)
            captured: dict[str, object] = {}

            def _capture(argv: list[str], runner: object = None, env: dict[str, str] | None = None) -> int:
                captured["argv"] = list(argv)
                captured["env"] = dict(env or {})
                return 0

            api = SetupAPI()
            api._result = result
            with patch("installer.setup_app.run_argv", side_effect=_capture):
                launched = api.launch()
            self.assertTrue(launched["ok"])
            argv = captured["argv"]
            self.assertIsInstance(argv, list)
            assert isinstance(argv, list)
            self.assertTrue(str(argv[0]).endswith("python"))
            self.assertTrue(str(argv[1]).endswith("desktop.py"))
            launch_path = captured["env"]
            assert isinstance(launch_path, dict)
            self.assertTrue(str(launch_path["PATH"]).startswith(str(bindir) + os.pathsep))

            def _writer(path: Path, _target: Path) -> None:
                path.write_bytes(b"LNK")

            windows_dest = root / "out" / "HereticStudioWin"
            windows = perform_install(
                _request(
                    src,
                    windows_dest,
                    home,
                    platform_name="win32",
                    desktop=True,
                    shortcut_writer=_writer,
                )
            )
            scripts = windows.payload_dir / ".venv" / "Scripts"
            scripts.mkdir(parents=True)
            (scripts / "heretic.exe").write_bytes(b"MZ")
            windows_env = launch_env(windows.payload_dir, "win32", base={"PATH": r"C:\Windows"})
            windows_first = Path(windows_env["PATH"].split(os.pathsep)[0])
            self.assertEqual(windows_first, scripts)
            self.assertTrue((windows_first / "heretic.exe").is_file())
            runtime = scripts / "python.exe"
            launcher = _write_windows_launcher(
                windows.payload_dir,
                runtime,
                windows.payload_dir / "desktop.py",
            )
            cmd = launcher.read_text(encoding="utf-8")
            self.assertIn("PATH=", cmd)
            self.assertIn("desktop.py", cmd)
            self.assertIn(str(scripts), cmd)
            shortcut_argv = windows_shortcut_argv(windows.shortcuts[0], launcher)
            self.assertIn(str(launcher), shortcut_argv[-1])


def _uncommented(script: str) -> str:
    return "\n".join(line for line in script.splitlines() if not line.strip().startswith("#"))


def _gui_bundle(root: Path) -> tuple[Path, Path]:
    src = root / "bundle"
    src.mkdir()
    (src / "desktop.py").write_bytes(b"print('heretic studio')\n")
    (src / "heretic_studio.html").write_bytes(b"<!doctype html><title>Heretic Studio</title>\n")
    backend = src / "backend"
    backend.mkdir()
    (backend / "requirements.txt").write_bytes(b"fastapi>=0.115.0,<1.0.0\n")
    return src, root / "out" / "HereticStudio"


def _payload_relatives(root: Path) -> list[str]:
    names: list[str] = []
    for entry in PAYLOAD_ENTRIES:
        path = root / entry
        if path.is_file():
            names.append(path.relative_to(root).as_posix())
            continue
        if not path.is_dir():
            continue
        for file in path.rglob("*"):
            if not file.is_file() or "__pycache__" in file.parts or file.name.endswith(".pyc"):
                continue
            names.append(file.relative_to(root).as_posix())
    return names


def _sums_for(src: Path) -> str:
    names = ["desktop.py", "heretic_studio.html", "backend/requirements.txt"]
    lines = []
    for name in names:
        digest = hashlib.sha256((src / name).read_bytes()).hexdigest()
        lines.append(f"{digest}  {name}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    unittest.main()
