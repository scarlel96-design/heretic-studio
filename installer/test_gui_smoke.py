"""Linux GUI smoke test for an installed Heretic Studio runtime.

This is not part of the default unit suite. Linux CI runs it with::

    xvfb-run -a python -m unittest installer.test_gui_smoke -v

The import of ``webview`` and ``PySide6`` is recorded separately from
``webview.create_window`` and ``webview.start(gui="qt")``. The test window
closes itself. A failure leaves the child logs on stderr.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from installer.setup_app import (  # noqa: E402
    PAYLOAD_ENTRIES,
    InstallError,
    InstallRequest,
    default_install_dir,
    perform_install,
    read_sha256sums_file,
    uninstall,
)

_PROBE = textwrap.dedent(
    """\
    import sys
    import threading
    import time
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    print("IMPORT_WEBVIEW_START", flush=True)
    import webview
    print("IMPORT_WEBVIEW_OK", flush=True)
    print("IMPORT_PYSIDE_START", flush=True)
    import PySide6
    from PySide6.QtCore import qVersion
    print("IMPORT_PYSIDE_OK", qVersion(), flush=True)

    served = {"hit": False}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            served["hit"] = True
            body = b"<!doctype html><title>Heretic GUI Smoke</title><p>ready</p>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = int(server.server_address[1])
    window = webview.create_window(
        "Heretic GUI Smoke",
        url="http://127.0.0.1:%d/" % port,
        width=390,
        height=640,
    )
    print("WINDOW_CREATED", flush=True)
    loaded = {"ok": False}

    def on_loaded():
        loaded["ok"] = served["hit"]
        print("PAGE_LOADED", int(loaded["ok"]), flush=True)
        try:
            window.destroy()
        except Exception:
            pass

    def watch():
        time.sleep(25)
        if not loaded["ok"]:
            print("PAGE_TIMEOUT", flush=True)
            try:
                window.destroy()
            except Exception:
                pass

    window.events.loaded += on_loaded
    threading.Thread(target=watch, daemon=True).start()
    webview.start(gui="qt")
    print("WINDOW_CLOSED", flush=True)
    server.shutdown()
    if not loaded["ok"]:
        raise SystemExit(2)
    """
)


def _qt_env() -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "xcb")
    env.setdefault("QT_OPENGL", "software")
    env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
    return env


def _run(argv: list[str], env: dict[str, str], timeout: int) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            argv,
            check=False,
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        raise AssertionError(
            f"timed out after {timeout}s: {argv[0]}\n{stdout}\n{stderr}"
        ) from exc


@unittest.skipUnless(sys.platform == "linux", "Linux GUI smoke runs under xvfb on Linux")
class LinuxGuiSmokeTests(unittest.TestCase):
    def test_installed_venv_opens_qt_window_and_backend(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            environ = {
                "HERETIC_DESKTOP": str(home / "Desktop"),
                "XDG_DATA_HOME": str(home / ".local" / "share"),
                "APPDATA": str(home / "AppData" / "Roaming"),
                "LOCALAPPDATA": str(home / "AppData" / "Local"),
            }
            dest = default_install_dir("linux", home=home, environ=environ)
            present = [entry for entry in PAYLOAD_ENTRIES if (ROOT / entry).exists()]
            request = InstallRequest(
                source_root=ROOT,
                dest=dest,
                files=present,
                required_bytes=64,
                platform_name="linux",
                home=home,
                environ=environ,
                app_launcher=True,
                accept_license=True,
                python_exe=sys.executable,
                python_version=(sys.version_info[0], sys.version_info[1]),
                sums_text=read_sha256sums_file(ROOT / "SHA256SUMS.txt"),
            )
            try:
                result = perform_install(request)
            except InstallError as exc:
                self.fail(f"isolated install failed: {exc}")
            self.assertIsNotNone(result.manifest)
            assert result.manifest is not None
            self.assertTrue(result.manifest.is_file())
            manifest = result.manifest.read_text(encoding="utf-8")
            self.assertIn("shortcut_ownership", manifest)
            runtime = result.payload_dir / ".venv" / "bin" / "python"
            self.assertTrue(runtime.is_file(), runtime)
            probe = root / "qt_probe.py"
            probe.write_bytes(_PROBE.encode("utf-8"))
            env = _qt_env()
            opened = _run([str(runtime), str(probe)], env, 120)
            combined = (opened.stdout or "") + "\n" + (opened.stderr or "")
            self.assertEqual(opened.returncode, 0, combined)
            self.assertIn("IMPORT_WEBVIEW_OK", opened.stdout)
            self.assertIn("IMPORT_PYSIDE_OK", opened.stdout)
            self.assertIn("WINDOW_CREATED", opened.stdout)
            self.assertIn("PAGE_LOADED 1", opened.stdout)
            self.assertIn("WINDOW_CLOSED", opened.stdout)
            desktop_env = dict(env)
            desktop_env["HERETIC_STUDIO_GUI_SMOKE"] = "1"
            launched = _run([str(runtime), str(result.payload_dir / "desktop.py")], desktop_env, 120)
            desktop_log = (launched.stdout or "") + "\n" + (launched.stderr or "")
            self.assertEqual(launched.returncode, 0, desktop_log)
            self.assertIn("smoke backend ok", launched.stdout)
            self.assertIn("smoke page loaded", launched.stdout)
            removed = uninstall(
                result.dest,
                platform_name="linux",
                home=home,
                environ=environ,
            )
            self.assertIn(str(result.dest), removed)
            self.assertFalse(result.dest.exists())


if __name__ == "__main__":
    unittest.main()
