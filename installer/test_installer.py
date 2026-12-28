"""Installer tests that do not use the network or a real machine install."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from installer.setup_app import (  # noqa: E402
    LOCALE_CODES,
    InstallCancelled,
    InstallError,
    InstallRequest,
    PathEscapeError,
    assert_https_url,
    default_install_dir,
    download_verified,
    load_locale,
    normalize_destination,
    parse_sha256sums,
    perform_install,
    resolve_inside,
    run_argv,
    uninstall,
    verify_sha256_digest,
    windows_shortcut_argv,
)


def _tree(root: Path) -> tuple[Path, Path, Path]:
    src = root / "src"
    src.mkdir(parents=True)
    (src / "desktop.py").write_text("print('heretic studio')\n", encoding="utf-8")
    (src / "heretic_studio.html").write_text("<!doctype html><title>Heretic Studio</title>\n", encoding="utf-8")
    dest = root / "out" / "HereticStudio"
    return src, dest, root / "home"


def _request(src: Path, dest: Path, home: Path, **overrides: object) -> InstallRequest:
    values: dict[str, object] = {
        "source_root": src,
        "dest": dest,
        "files": ["desktop.py", "heretic_studio.html"],
        "required_bytes": 64,
        "free_bytes": 8_000_000,
        "platform_name": "linux",
        "home": home,
        "environ": {
            "HERETIC_DESKTOP": str(home / "Desktop"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "APPDATA": str(home / "AppData" / "Roaming"),
            "LOCALAPPDATA": str(home / "AppData" / "Local"),
        },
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
            tree_sums = f"{file_digest}  desktop.py\n{html_digest}  heretic_studio.html\n"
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
            removed = uninstall(result.dest)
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
                uninstall(again.dest)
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
                self.assertIn("heretic-llm", argv)
                return 1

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
            home / ".local" / "share" / "heretic-studio",
        )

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
        self.assertIn("—", html)
        self.assertIn("□", html)
        self.assertIn("×", html)
        self.assertIn("function esc(", html)
        for code in LOCALE_CODES:
            self.assertIn(code, html)
        for banned in ("#a855f7", "#ec4899", "#d946ef", "#c026d3", "linear-gradient"):
            self.assertNotIn(banned, lowered)


if __name__ == "__main__":
    unittest.main()
