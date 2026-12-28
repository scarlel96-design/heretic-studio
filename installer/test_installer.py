"""Installer tests that do not use the network or a real machine install."""

from __future__ import annotations

import hashlib
import io
import json
import os
import stat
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
    provision_macos_cocoa,
    resolve_inside,
    resolve_python_exe,
    run_argv,
    runtime_probe,
    install_linux_fallback,
    main,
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


def _heretic_llm_fails(argv: list[str]) -> int:
    if "heretic-llm" in argv:
        return 1
    return 0


def _skip_unless_posix(test: unittest.TestCase) -> None:
    if os.name != "posix":
        test.skipTest("POSIX mode checks run on Linux and macOS")


def _posix_mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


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
            venv_calls = [argv for argv in calls if len(argv) >= 3 and argv[1:3] == ["-m", "venv"]]
            self.assertTrue(venv_calls)
            for argv in venv_calls:
                self.assertNotIn("--system-site-packages", argv)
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
        linux_build = (ROOT / "installer" / "build_linux_installer.sh").read_text(encoding="utf-8")
        self.assertIn("--target", linux_build)
        self.assertIn("vendor", linux_build)
        self.assertNotIn("pywebview[qt]", _uncommented(linux_build))
        self.assertIn("pywebview[pyside6]>=5.3,<7", linux_build)
        mac_build = (ROOT / "installer" / "build_macos_dmg.sh").read_text(encoding="utf-8")
        self.assertNotIn("pywebview[qt]", _uncommented(mac_build))
        self.assertNotIn("--target", _uncommented(mac_build))
        marker = "cat > \"$APP/Contents/MacOS/launch\" <<'EOF'\n"
        launch = mac_build.split(marker, 1)[1].split("\nEOF\n", 1)[0]
        self.assertNotIn("exec python3 ", launch)
        self.assertIn("--provision-macos-cocoa", launch)
        cocoa_at = launch.index("import webview.platforms.cocoa")
        exec_at = launch.index('exec "$RUNTIME"')
        self.assertLess(cocoa_at, exec_at)
        self.assertEqual(webview_requirement("darwin"), "pywebview>=5.3,<7")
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
        install = (ROOT / "installer" / "linux-install.sh").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn('exec python3 "$SRC/installer/setup_app.py" \\\n  --install-linux-fallback "$SRC"\n', install)
        self.assertNotIn("pip install", install)
        self.assertNotIn("cp -a", install)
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

    def test_linux_fallback_records_manifest_and_uninstalls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, home, dest = _fallback_source(root)
            env = _install_environ(home)
            code = install_linux_fallback(
                [str(src)],
                platform_name="linux",
                home=home,
                environ=env,
                runner=_offline_runner,
            )
            self.assertEqual(code, 0, dest)
            manifest_path = dest / "install-manifest.json"
            self.assertTrue(manifest_path.is_file())
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertIn("shortcut_ownership", manifest)
            self.assertTrue(manifest["shortcut_ownership"])
            shortcut = home / ".local" / "share" / "applications" / "heretic-studio.desktop"
            self.assertEqual(set(manifest["shortcut_ownership"]), {str(shortcut)})
            self.assertTrue(shortcut.is_file())

            api = SetupAPI()
            with patch("installer.setup_app.sys.platform", "linux"), patch.dict(os.environ, env):
                gui = api.uninstall_existing({"dest": str(dest)})
            self.assertTrue(gui["ok"], gui)
            self.assertFalse(dest.exists())
            self.assertFalse(shortcut.exists())

            code = install_linux_fallback(
                [str(src)],
                platform_name="linux",
                home=home,
                environ=env,
                runner=_offline_runner,
            )
            self.assertEqual(code, 0)
            self.assertTrue(shortcut.is_file())
            with patch("installer.setup_app.sys.platform", "linux"), patch.dict(os.environ, env):
                self.assertEqual(main(["--uninstall", str(dest)]), 0)
            self.assertFalse(dest.exists())
            self.assertFalse(shortcut.exists())

    def test_linux_fallback_checksum_and_foreign_shortcut_are_kept(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, home, dest = _fallback_source(root)
            env = _install_environ(home)
            home.mkdir(parents=True)
            keep = home / "notes.txt"
            keep.write_text("keep", encoding="utf-8")
            other_src, other_dest, _ = _tree(root / "other")
            first = perform_install(_request(other_src, other_dest, home, app_launcher=True))
            shortcut = first.shortcuts[0]
            original = shortcut.read_bytes()
            bad = _sums_for(src).replace(_sums_for(src).split()[0], "ab" * 32, 1)
            (src / "SHA256SUMS.txt").write_bytes(bad.encode("ascii"))
            code = install_linux_fallback(
                [str(src)],
                platform_name="linux",
                home=home,
                environ=env,
                runner=_offline_runner,
            )
            self.assertEqual(code, 1)
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))
            self.assertEqual(keep.read_text(encoding="utf-8"), "keep")
            self.assertEqual(shortcut.read_bytes(), original)
            self.assertTrue(first.dest.is_dir())

            (src / "SHA256SUMS.txt").write_bytes(_sums_for(src).encode("ascii"))
            code = install_linux_fallback(
                [str(src)],
                platform_name="linux",
                home=home,
                environ=env,
                runner=_offline_runner,
            )
            self.assertEqual(code, 0)
            self.assertNotEqual(shortcut.read_bytes(), original)
            removed = _os_uninstall(first.dest, home)
            self.assertNotIn(str(shortcut), removed)
            self.assertTrue(shortcut.is_file())
            self.assertTrue(dest.is_dir())
            self.assertEqual(keep.read_text(encoding="utf-8"), "keep")

    def test_linux_fallback_rejects_bad_invocation_and_existing_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, home, dest = _fallback_source(root)
            env = _install_environ(home)
            self.assertEqual(main(["--install-linux-fallback", str(src)]), 1)
            self.assertFalse(dest.exists())
            self.assertEqual(install_linux_fallback([], platform_name="linux"), 2)
            self.assertEqual(install_linux_fallback(["/tmp/a", "/tmp/b"], platform_name="linux"), 2)
            self.assertEqual(install_linux_fallback(["relative/archive"], platform_name="linux"), 2)
            missing = root / "missing-archive"
            self.assertEqual(
                install_linux_fallback([str(missing)], platform_name="linux", home=home, environ=env),
                1,
            )
            dest.mkdir(parents=True)
            (dest / "user.txt").write_text("mine", encoding="utf-8")
            code = install_linux_fallback(
                [str(src)],
                platform_name="linux",
                home=home,
                environ=env,
                runner=_offline_runner,
            )
            self.assertEqual(code, 1)
            self.assertEqual((dest / "user.txt").read_text(encoding="utf-8"), "mine")
            self.assertFalse((dest / "install-manifest.json").exists())

    def test_linux_release_composition_for_appimage_and_tarball(self) -> None:
        script = (ROOT / "installer" / "build_linux_installer.sh").read_text(encoding="utf-8").replace("\r\n", "\n")
        app_branch, tar_branch = script.split('echo "appimagetool failed', 1)
        self.assertIn('rm -f "$DIST/install-heretic-studio.sh"', app_branch)
        self.assertNotIn('cp "$ROOT/installer/linux-install.sh" "$DIST/install-heretic-studio.sh"', app_branch)
        self.assertIn('write_format "appimage"', app_branch)
        self.assertIn('cp "$ROOT/installer/linux-install.sh" "$STAGE/install-heretic-studio.sh"', tar_branch)
        self.assertIn('cp "$STAGE/install-heretic-studio.sh" "$DIST/install-heretic-studio.sh"', tar_branch)
        self.assertIn('write_format "tar.gz"', tar_branch)
        workflow = (ROOT / ".github" / "workflows" / "release-installers.yml").read_text(encoding="utf-8")
        self.assertIn('if [ "$linux_format" = "appimage" ]; then', workflow)
        self.assertIn("name install-heretic-studio.sh -delete", workflow)
        self.assertIn("xvfb-run -a python -m unittest installer.test_gui_smoke -v", workflow)
        smoke = (ROOT / "installer" / "test_gui_smoke.py").read_text(encoding="utf-8")
        self.assertIn("IMPORT_WEBVIEW_START", smoke)
        self.assertIn("IMPORT_PYSIDE_START", smoke)
        self.assertIn("create_window", smoke)
        self.assertIn('webview.start(gui="qt")', smoke)
        self.assertNotIn("webview.start", runtime_probe("linux"))
        desktop = (ROOT / "desktop.py").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn("HERETIC_STUDIO_GUI_SMOKE", desktop)
        main_source = desktop.split("def main(", 1)[1]
        self.assertIn("webview.start(debug=False)\n", main_source)
        self.assertNotIn("gui=", main_source)
        self.assertNotIn("sys.platform", main_source)
        smoke_source = desktop.split("def _run_gui_smoke", 1)[1].split("def main(", 1)[0]
        self.assertEqual(smoke_source.count('webview.start(gui="qt")'), 1)

    def test_desktop_launch_leaves_gui_selection_to_pywebview(self) -> None:
        import types

        import desktop

        starts: list[tuple[tuple[object, ...], dict[str, object]]] = []

        def create_window(**_kwargs: object) -> object:
            return types.SimpleNamespace()

        def start(*args: object, **kwargs: object) -> None:
            starts.append((args, dict(kwargs)))

        fake = types.ModuleType("webview")
        fake.create_window = create_window  # type: ignore[attr-defined]
        fake.start = start  # type: ignore[attr-defined]

        def launch(platform_name: str) -> None:
            starts.clear()
            with patch.dict(sys.modules, {"webview": fake}), patch.object(
                desktop.sys, "platform", platform_name
            ), patch.object(desktop.threading.Thread, "start", lambda _self: None), patch.object(
                desktop.time, "sleep", lambda _seconds: None
            ), patch.dict(os.environ, {}, clear=False):
                os.environ.pop("HERETIC_STUDIO_GUI_SMOKE", None)
                desktop.main()
            self.assertEqual(starts, [((), {"debug": False})], platform_name)

        for platform_name in ("linux", "win32", "darwin"):
            launch(platform_name)

    def test_macos_destination_must_be_an_app_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, _, home = _tree(root)
            default = home / "Applications" / "Heretic Studio.app"
            custom = root / "custom" / "Studio.app"
            bare = root / "missing-parent" / "HereticStudio"
            modes: list[int] = []
            real_chmod = Path.chmod

            def _spy(path: Path, mode: int) -> None:
                modes.append(mode)
                real_chmod(path, mode)

            with patch.object(Path, "chmod", _spy):
                installed = perform_install(_request(src, default, home, platform_name="darwin"))
                custom_result = perform_install(_request(src, custom, home, platform_name="darwin"))
            self.assertTrue(default.name.endswith(".app"))
            self.assertEqual(installed.dest, default)
            self.assertEqual(custom_result.dest.name, "Studio.app")
            for result in (installed, custom_result):
                launch = result.dest / "Contents" / "MacOS" / "launch"
                plist = (result.dest / "Contents" / "Info.plist").read_text(encoding="utf-8")
                self.assertTrue(launch.is_file())
                self.assertIn("CFBundleExecutable", plist)
                self.assertIn("<string>launch</string>", plist)
                self.assertIn(".venv/bin/python", launch.read_text(encoding="utf-8"))
            self.assertIn(0o755, modes)
            with self.assertRaises(InstallError) as caught:
                perform_install(_request(src, bare, home, platform_name="darwin"))
            self.assertEqual(str(caught.exception), "macOS installation path must end with .app.")
            self.assertFalse(bare.exists())
            self.assertFalse(bare.parent.exists())

    def test_setup_ui_retry_strings_keep_existing_keys(self) -> None:
        html = (ROOT / "installer" / "setup_ui.html").read_text(encoding="utf-8")
        self.assertIn("state.installRunning", html)
        self.assertIn("if (state.error && !state.destExists && !state.installRunning)", html)
        self.assertIn('t("retry")', html)
        self.assertIn("Install already running.", html)
        for label in (
            "Retry",
            "다시 시도",
            "再試行",
            "重试",
            "Erneut versuchen",
            "Reintentar",
            "Réessayer",
            "Tentar novamente",
        ):
            self.assertIn(label, html)
        for existing in (
            "설치 폴더가 이미 있습니다.",
            "다른 경로 고르기",
            "기존 설치를 제거하고 계속",
            "Choose another path",
            "errDestExists",
            "uninstallContinue",
        ):
            self.assertIn(existing, html)

    def test_setup_ui_failure_offers_back_and_retry(self) -> None:
        _assert_setup_recovery(self)

    def test_macos_cocoa_is_checked_before_setup_opens(self) -> None:
        probe = "import webview.platforms.cocoa"
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            ready_calls: list[list[str]] = []

            def _ready(argv: list[str]) -> int:
                ready_calls.append(list(argv))
                return 0

            runtime = provision_macos_cocoa(
                python_exe=sys.executable,
                runner=_ready,
                venv_parent=parent / "ready",
                platform_name="darwin",
            )
            self.assertEqual(runtime, Path(sys.executable))
            self.assertEqual(ready_calls, [[sys.executable, "-c", probe]])
            self.assertFalse(any("pip" in argv for argv in ready_calls))

            failed: list[list[str]] = []

            def _broken(argv: list[str]) -> int:
                failed.append(list(argv))
                if argv[-1] == probe:
                    return 1
                return 0

            with self.assertRaises(InstallError) as caught:
                provision_macos_cocoa(
                    python_exe=sys.executable,
                    runner=_broken,
                    venv_parent=parent / "broken",
                    platform_name="darwin",
                )
            self.assertIn("Cocoa", str(caught.exception))
            self.assertTrue(any(argv[-1] == probe for argv in failed))
            self.assertFalse(any("setup_app.py" in part for argv in failed for part in argv))

            repaired: list[list[str]] = []

            def _repair(argv: list[str]) -> int:
                repaired.append(list(argv))
                if argv[-1] == probe and Path(argv[0]) == Path(sys.executable):
                    return 1
                return 0

            replacement = ensure_gui_runtime(
                python_exe=sys.executable,
                runner=_repair,
                venv_parent=parent / "repair",
                importer=lambda: object(),
                platform_name="darwin",
            )
            self.assertIsNotNone(replacement)
            assert replacement is not None
            self.assertEqual(replacement.name, "python")
            self.assertEqual(replacement.parent.name, "bin")
            pip_args = [argv for argv in repaired if "pip" in argv and "install" in argv]
            self.assertEqual(len(pip_args), 1)
            self.assertIn("pywebview>=5.3,<7", pip_args[0])
            self.assertNotIn("pywebview[qt]", pip_args[0])
            self.assertNotIn("PyQt6", pip_args[0])
            self.assertEqual(pip_args[0][0], str(replacement))
            probes = [argv for argv in repaired if argv[-1] == probe]
            self.assertGreaterEqual(len(probes), 2)
            self.assertEqual(probes[-1][0], str(replacement))
            self.assertEqual(repaired[-1], probes[-1])

        if sys.platform != "darwin":
            buffer = io.StringIO()
            with patch("installer.setup_app.sys.stderr", buffer):
                self.assertEqual(main(["--provision-macos-cocoa"]), 1)
            self.assertIn("only provisioned on macOS", buffer.getvalue())

    def test_linux_desktop_shortcut_is_executable_before_fingerprint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            notes = home / "notes.txt"
            notes.parent.mkdir(parents=True)
            notes.write_text("keep", encoding="utf-8")
            events: list[tuple[str, str]] = []
            real_chmod = Path.chmod

            def _spy_chmod(path: Path, mode: int) -> None:
                events.append(("chmod", os.path.normcase(str(path))))
                if mode & 0o111 != 0o111:
                    raise AssertionError(f"executable bits were not requested for {path}")
                real_chmod(path, mode)

            real_fingerprint = shortcut_fingerprint

            def _spy_fingerprint(path: Path) -> dict[str, str]:
                events.append(("fingerprint", os.path.normcase(str(path))))
                return real_fingerprint(path)

            with (
                patch.object(Path, "chmod", _spy_chmod),
                patch("installer.setup_app.shortcut_fingerprint", _spy_fingerprint),
            ):
                result = perform_install(_request(src, dest, home, desktop=True, app_launcher=True))
            desktop = home / "Desktop" / "heretic-studio.desktop"
            menu = home / ".local" / "share" / "applications" / "heretic-studio.desktop"
            self.assertEqual(notes.read_text(encoding="utf-8"), "keep")
            desktop_key = os.path.normcase(str(desktop))
            menu_key = os.path.normcase(str(menu))
            desktop_events = [kind for kind, path in events if path == desktop_key]
            menu_events = [kind for kind, path in events if path == menu_key]
            self.assertEqual(desktop_events, ["chmod", "fingerprint"])
            self.assertEqual(menu_events, ["fingerprint"])
            self.assertNotIn("chmod", menu_events)
            assert result.manifest is not None
            recorded = json.loads(result.manifest.read_text(encoding="utf-8"))["shortcut_ownership"]
            self.assertEqual(recorded[str(desktop)], shortcut_fingerprint(desktop))
            self.assertEqual(recorded[str(menu)], shortcut_fingerprint(menu))
            if os.name == "posix":
                self.assertNotEqual(desktop.stat().st_mode & 0o111, 0)
                self.assertEqual(menu.stat().st_mode & 0o111, 0)

            bare = root / "out" / "rejected"
            user_desktop = home / "Desktop" / "heretic-studio.desktop"
            previous = user_desktop.read_bytes()
            with (
                patch("installer.setup_app._require_stored_executable_bit", return_value=True),
                patch("installer.setup_app._desktop_mode_executable", return_value=False),
            ):
                with self.assertRaises(InstallError) as caught:
                    perform_install(_request(src, bare, home, desktop=True, app_launcher=True))
            self.assertIn("not executable", str(caught.exception))
            self.assertFalse(bare.exists())
            self.assertFalse(list(bare.parent.glob(f".{bare.name}.*.partial")))
            self.assertEqual(notes.read_text(encoding="utf-8"), "keep")
            self.assertEqual(user_desktop.read_bytes(), previous)
            self.assertTrue(result.dest.exists())

    def _restore_desktop_mode(self, mode: int) -> None:
        """Fail after replacing a Desktop launcher and require ``mode`` back."""
        _skip_unless_posix(self)
        previous_umask = os.umask(0o077)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                src, dest, home = _tree(root)
                desktop = home / "Desktop" / "heretic-studio.desktop"
                desktop.parent.mkdir(parents=True)
                original = b"[Desktop Entry]\nName=Original\nExec=original\n"
                desktop.write_bytes(original)
                desktop.chmod(mode)
                kept = home / "notes.txt"
                kept.write_text("keep", encoding="utf-8")
                with self.assertRaises(InstallError):
                    perform_install(
                        _request(
                            src,
                            dest,
                            home,
                            desktop=True,
                            install_heretic_llm=True,
                            runner=_heretic_llm_fails,
                        )
                    )
                self.assertEqual(desktop.read_bytes(), original)
                self.assertFalse(desktop.is_symlink())
                self.assertEqual(_posix_mode(desktop), mode)
                self.assertEqual(kept.read_text(encoding="utf-8"), "keep")
                self.assertFalse(dest.exists())
                self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))
        finally:
            os.umask(previous_umask)

    def test_existing_0755_shortcut_mode_is_restored(self) -> None:
        self._restore_desktop_mode(0o755)

    def test_existing_0700_shortcut_mode_is_restored(self) -> None:
        self._restore_desktop_mode(0o700)

    def test_existing_0644_shortcut_mode_is_restored(self) -> None:
        self._restore_desktop_mode(0o644)

    def test_symlink_rollback_keeps_target_and_its_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            apps = home / ".local" / "share" / "applications"
            apps.mkdir(parents=True)
            other = apps / "other-app.desktop"
            other.write_bytes(b"OTHER\n")
            if os.name == "posix":
                other.chmod(0o640)
                before = _posix_mode(other)
            link = apps / "heretic-studio.desktop"
            try:
                link.symlink_to("other-app.desktop")
            except OSError:
                self.skipTest("symlinks are not available")
            from installer import setup_app as setup_module

            captured = setup_module._capture_shortcut(link)
            self.assertEqual(captured.kind, "symlink")
            self.assertIsNone(captured.mode)
            self.assertEqual(captured.target, "other-app.desktop")
            with self.assertRaises(InstallError):
                perform_install(
                    _request(
                        src,
                        dest,
                        home,
                        app_launcher=True,
                        install_heretic_llm=True,
                        runner=_heretic_llm_fails,
                    )
                )
            self.assertFalse(dest.exists())
            self.assertTrue(link.is_symlink())
            self.assertFalse(link.is_file() and not link.is_symlink())
            self.assertEqual(os.readlink(link), "other-app.desktop")
            self.assertEqual(other.read_bytes(), b"OTHER\n")
            if os.name == "posix":
                self.assertEqual(_posix_mode(other), before)
                self.assertIsNone(setup_module._capture_shortcut(link).mode)

    def test_absent_shortcut_is_removed_on_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            desktop = home / "Desktop" / "heretic-studio.desktop"
            menu = home / ".local" / "share" / "applications" / "heretic-studio.desktop"
            kept = home / "notes.txt"
            kept.parent.mkdir(parents=True)
            kept.write_text("keep", encoding="utf-8")
            self.assertFalse(desktop.exists())
            with self.assertRaises(InstallError):
                perform_install(
                    _request(
                        src,
                        dest,
                        home,
                        desktop=True,
                        app_launcher=True,
                        install_heretic_llm=True,
                        runner=_heretic_llm_fails,
                    )
                )
            self.assertFalse(desktop.exists())
            self.assertFalse(desktop.is_symlink())
            self.assertFalse(menu.exists())
            self.assertEqual(kept.read_text(encoding="utf-8"), "keep")
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))

    def test_heretic_llm_failure_restores_shortcut_bytes_and_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            desktop = home / "Desktop" / "heretic-studio.desktop"
            desktop.parent.mkdir(parents=True)
            original = b"[Desktop Entry]\nName=Kept\nExec=kept\n"
            desktop.write_bytes(original)
            if os.name == "posix":
                desktop.chmod(0o750)
            previous_umask = os.umask(0o077)
            try:
                with self.assertRaises(InstallError) as caught:
                    perform_install(
                        _request(
                            src,
                            dest,
                            home,
                            desktop=True,
                            install_heretic_llm=True,
                            runner=_heretic_llm_fails,
                        )
                    )
            finally:
                os.umask(previous_umask)
            self.assertIn("heretic-llm", str(caught.exception))
            self.assertEqual(desktop.read_bytes(), original)
            if os.name == "posix":
                self.assertEqual(_posix_mode(desktop), 0o750)
            self.assertFalse(dest.exists())

    def test_shortcut_write_failure_restores_existing_shortcut(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            desktop = home / "Desktop" / "heretic-studio.desktop"
            desktop.parent.mkdir(parents=True)
            original = b"[Desktop Entry]\nName=Write\nExec=write\n"
            desktop.write_bytes(original)
            if os.name == "posix":
                desktop.chmod(0o754)
            real_write = Path.write_text

            def _boom(path: Path, data: str, *args: object, **kwargs: object) -> int:
                if path.name == "heretic-studio.desktop":
                    raise OSError("shortcut write failed")
                return real_write(path, data, *args, **kwargs)

            with patch.object(Path, "write_text", _boom):
                with self.assertRaises(OSError) as caught:
                    perform_install(_request(src, dest, home, desktop=True))
            self.assertIn("shortcut write failed", str(caught.exception))
            self.assertEqual(desktop.read_bytes(), original)
            if os.name == "posix":
                self.assertEqual(_posix_mode(desktop), 0o754)
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob(f".{dest.name}.*.partial")))

    def test_application_menu_entry_is_not_executable(self) -> None:
        _skip_unless_posix(self)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dest, home = _tree(root)
            result = perform_install(_request(src, dest, home, desktop=True, app_launcher=True))
            desktop = home / "Desktop" / "heretic-studio.desktop"
            menu = home / ".local" / "share" / "applications" / "heretic-studio.desktop"
            self.assertIn(desktop, result.shortcuts)
            self.assertIn(menu, result.shortcuts)
            self.assertNotEqual(_posix_mode(desktop) & 0o111, 0)
            self.assertEqual(_posix_mode(menu) & 0o111, 0)
            self.assertFalse(menu.is_symlink())

    def test_shortcut_permission_restore_failure_is_not_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            desktop = root / "heretic-studio.desktop"
            desktop.write_bytes(b"OLD\n")
            if os.name == "posix":
                desktop.chmod(0o755)
            from installer import setup_app as setup_module

            captured = setup_module._capture_shortcut(desktop)
            self.assertEqual(captured.kind, "file")
            self.assertIsNotNone(captured.mode)
            if os.name == "posix":
                self.assertEqual(captured.mode, 0o755)
                self.assertEqual(captured.mode, stat.S_IMODE(desktop.stat().st_mode))
            desktop.write_bytes(b"NEW\n")
            with patch.object(Path, "chmod", side_effect=OSError("chmod failed")):
                with self.assertRaises(OSError) as caught:
                    setup_module._restore_shortcut(captured)
            self.assertIn("permissions", str(caught.exception).lower())
            self.assertNotEqual(desktop.read_bytes(), b"")

            if os.name != "posix":
                return
            desktop.write_bytes(b"OLD\n")
            desktop.chmod(0o755)
            captured = setup_module._capture_shortcut(desktop)
            desktop.write_bytes(b"NEW\n")

            class _WrongMode:
                st_mode = stat.S_IFREG | 0o644

            with patch.object(Path, "lstat", return_value=_WrongMode()):
                with self.assertRaises(OSError) as mismatched:
                    setup_module._restore_shortcut(captured)
            self.assertIn("permissions", str(mismatched.exception).lower())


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


def _fallback_source(root: Path) -> tuple[Path, Path, Path]:
    src, _, home = _tree(root)
    (src / "SHA256SUMS.txt").write_bytes(_sums_for(src).encode("ascii"))
    environ = _install_environ(home)
    return src, home, default_install_dir("linux", home=home, environ=environ)


_FAKE_SETUP_API = r"""
window.__hereticFake = {
  calls: [],
  polls: [],
  status: {
    running: false,
    progress: 0,
    phase: "idle",
    log: [],
    error: "",
    error_code: "",
    done: false,
    cancelled: false,
    dest: "/tmp/heretic-studio"
  }
};
window.pywebview = {
  api: {
    diagnostics: function () {
      return Promise.resolve({
        os: "Test", arch: "x64", python: "3.12", python_ok: true,
        disk_free_bytes: 8000000000, gpu_name: "none", vram_mb: null, cuda: false, mps: false
      });
    },
    defaults: function () {
      return Promise.resolve({ dest: window.__hereticFake.status.dest });
    },
    locale_json: function () { return Promise.resolve({ error: "embedded" }); },
    poll: function () {
      var status = window.__hereticFake.status;
      window.__hereticFake.polls.push(!!status.running);
      return Promise.resolve({
        running: !!status.running,
        progress: status.progress,
        phase: status.phase,
        log: (status.log || []).slice(),
        error: status.error,
        error_code: status.error_code,
        done: !!status.done,
        cancelled: !!status.cancelled,
        dest: status.dest
      });
    },
    cancel: function () {
      window.__hereticFake.calls.push("cancel");
      return Promise.resolve({ ok: true });
    },
    begin_install: function () {
      var status = window.__hereticFake.status;
      window.__hereticFake.calls.push({ type: "begin", running: !!status.running });
      if (status.running) {
        return Promise.resolve({ ok: false, error: "Install already running." });
      }
      status.running = true;
      status.progress = 8;
      status.phase = "dependencies";
      status.log = ["Checking Python and disk space."];
      status.error = "";
      status.error_code = "";
      status.done = false;
      status.cancelled = false;
      return Promise.resolve({ ok: true });
    }
  }
};
"""


def _button_script(text: str) -> str:
    return (
        "const button = [...document.querySelectorAll('button')]"
        f".find((node) => node.textContent === {json.dumps(text)} && !node.disabled);"
        "if (!button) return false; button.click(); return true;"
    )


def _begin_count_script() -> str:
    return "return window.__hereticFake.calls.filter((item) => item && item.type === 'begin').length;"


def _recovery_metrics_script() -> str:
    return """
const html = document.documentElement;
const nav = document.getElementById('step-nav');
const buttons = [...document.querySelectorAll('#actions button')].map((button) => {
  button.scrollIntoView({ block: 'center', inline: 'nearest' });
  const rect = button.getBoundingClientRect();
  const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
  return {
    text: button.textContent,
    top: rect.top,
    bottom: rect.bottom,
    left: rect.left,
    right: rect.right,
    width: rect.width,
    height: rect.height,
    inView: rect.top >= 0 && rect.bottom <= window.innerHeight && rect.left >= 0 && rect.right <= window.innerWidth,
    hit: hit === button || (hit && button.contains(hit)),
    disabled: button.disabled
  };
});
return {
  overflowX: html.scrollWidth > html.clientWidth + 1,
  scrollWidth: html.scrollWidth,
  clientWidth: html.clientWidth,
  lang: html.lang,
  errors: window.__pageErrors || [],
  navDisplay: nav ? getComputedStyle(nav).display : '',
  buttons: buttons
};
"""


def _set_viewport(driver: object, width: int, height: int) -> None:
    driver.set_window_size(width, height)  # type: ignore[attr-defined]
    driver.execute_cdp_cmd(  # type: ignore[attr-defined]
        "Emulation.setDeviceMetricsOverride",
        {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": width < 600},
    )


def _assert_recovery_view(case: unittest.TestCase, driver: object, width: int, back: str, retry: str) -> None:
    from selenium.webdriver.support.ui import WebDriverWait

    _set_viewport(driver, width, 844)
    WebDriverWait(driver, 8).until(
        lambda item: item.execute_script(_button_script(retry).replace("button.click(); return true;", "return !!button;"))
    )
    metrics = driver.execute_script(_recovery_metrics_script())  # type: ignore[attr-defined]
    case.assertFalse(metrics["overflowX"], metrics)
    case.assertEqual(metrics["errors"], [], metrics)
    case.assertEqual(metrics["navDisplay"], "none", metrics)
    labels = {button["text"]: button for button in metrics["buttons"]}
    for label in (back, retry):
        case.assertIn(label, labels, metrics)
        case.assertTrue(labels[label]["inView"], metrics)
        case.assertTrue(labels[label]["hit"], metrics)
        case.assertGreaterEqual(labels[label]["width"], 40, metrics)
        case.assertGreaterEqual(labels[label]["height"], 32, metrics)
    logs = driver.get_log("browser")  # type: ignore[attr-defined]
    severe = [
        str(entry.get("message", ""))
        for entry in logs
        if entry.get("level") == "SEVERE" and "favicon" not in str(entry.get("message", "")).lower()
    ]
    case.assertEqual(severe, [], severe)


def _drive_to_install(driver: object, labels: tuple[str, str, str]) -> None:
    from selenium.webdriver.support.ui import WebDriverWait

    next_label, _install_label, _retry_label = labels
    WebDriverWait(driver, 12).until(
        lambda item: item.execute_script("return document.documentElement.dataset.i18nReady === '1'") is True
    )
    driver.execute_script("document.getElementById('license').click();")  # type: ignore[attr-defined]
    driver.execute_script("document.getElementById('next-btn').click();")  # type: ignore[attr-defined]
    WebDriverWait(driver, 8).until(lambda item: item.execute_script(_button_script(next_label)))
    WebDriverWait(driver, 8).until(
        lambda item: item.execute_script(_button_script(labels[1]).replace("button.click(); return true;", "return !!button;"))
    )


def _fail_install(driver: object, message: str, *, cancelled: bool) -> None:
    driver.execute_script(  # type: ignore[attr-defined]
        """
        const status = window.__hereticFake.status;
        status.running = false;
        status.done = false;
        status.cancelled = arguments[1];
        status.error = arguments[0];
        status.error_code = '';
        status.phase = arguments[1] ? 'cancelled' : 'error';
        status.progress = 0;
        """,
        message,
        cancelled,
    )


def _assert_setup_recovery(case: unittest.TestCase) -> None:
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.support.ui import WebDriverWait
    except Exception as exc:
        raise unittest.SkipTest(f"selenium is unavailable: {exc}") from exc

    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    class _Quiet(SimpleHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: object) -> None:
            return

        def handle(self) -> None:
            try:
                super().handle()
            except (ConnectionResetError, BrokenPipeError, TimeoutError):
                return

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Quiet, directory=str(ROOT)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = int(server.server_address[1])
    options = Options()
    profile = tempfile.mkdtemp(prefix="heretic-setup-recovery-")
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--hide-scrollbars")
    options.add_argument(f"--user-data-dir={profile}")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    try:
        driver = webdriver.Chrome(options=options)
    except Exception as exc:
        server.shutdown()
        server.server_close()
        raise unittest.SkipTest(f"Chrome did not start: {exc}") from exc
    try:
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": _FAKE_SETUP_API})
        _set_viewport(driver, 1100, 800)
        driver.get(f"http://127.0.0.1:{port}/installer/setup_ui.html?theme=light&lang=en")
        _drive_to_install(driver, ("Continue", "Install", "Retry"))
        driver.execute_script(
            "const button = [...document.querySelectorAll('#actions button')].find((node) => node.textContent === 'Install');"
            "button.click(); button.click();"
        )
        WebDriverWait(driver, 8).until(lambda item: item.execute_script(_begin_count_script()) == 1)
        time.sleep(0.4)
        case.assertEqual(driver.execute_script(_begin_count_script()), 1)
        _fail_install(driver, "Could not download the release asset.", cancelled=False)
        _assert_recovery_view(case, driver, 390, "Back", "Retry")
        _assert_recovery_view(case, driver, 800, "Back", "Retry")
        case.assertTrue(driver.execute_script(_button_script("Retry")))
        WebDriverWait(driver, 8).until(lambda item: item.execute_script(_begin_count_script()) == 2)
        begins = driver.execute_script(
            "return window.__hereticFake.calls.filter((item) => item && item.type === 'begin');"
        )
        case.assertTrue(all(item["running"] is False for item in begins), begins)
        case.assertTrue(driver.execute_script(_button_script("Cancel")))
        case.assertIn("cancel", driver.execute_script("return window.__hereticFake.calls;"))
        retry_while_running = driver.execute_script(
            "return [...document.querySelectorAll('#actions button')].some((node) => node.textContent === 'Retry');"
        )
        case.assertFalse(retry_while_running)
        _fail_install(driver, "Installation cancelled. Temporary files were removed.", cancelled=True)
        WebDriverWait(driver, 8).until(
            lambda item: item.execute_script(
                "return [...document.querySelectorAll('#actions button')].some((node) => node.textContent === 'Retry');"
            )
            is True
        )
        case.assertFalse(driver.execute_script("return window.__hereticFake.status.running;"))
        case.assertTrue(driver.execute_script(_button_script("Retry")))
        WebDriverWait(driver, 8).until(lambda item: item.execute_script(_begin_count_script()) == 3)

        driver.get_log("browser")
        driver.get(f"http://127.0.0.1:{port}/installer/setup_ui.html?theme=light&lang=ko-KR")
        _drive_to_install(driver, ("계속", "설치", "다시 시도"))
        case.assertTrue(driver.execute_script(_button_script("설치")))
        WebDriverWait(driver, 8).until(lambda item: item.execute_script(_begin_count_script()) == 1)
        _fail_install(driver, "Could not download the release asset.", cancelled=False)
        _assert_recovery_view(case, driver, 390, "뒤로", "다시 시도")
        _assert_recovery_view(case, driver, 800, "뒤로", "다시 시도")
        case.assertEqual(driver.execute_script("return document.documentElement.lang;"), "ko-KR")
    finally:
        driver.quit()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    unittest.main()
