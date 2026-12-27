"""Cross-platform desktop launcher for Heretic Studio.

Provides a frameless native window across Windows, macOS, and Linux via pywebview,
exposing Windows-style right-aligned window controls (minimize, maximize/restore, close)
plus a per-session bearer token bridge for the local 127.0.0.1 API.

Inherits AGPL-3.0-or-later from upstream p-e-w/heretic.
"""

from __future__ import annotations

import socket
import threading
import time
import webbrowser

import uvicorn

from backend.app import app
from backend.security import SESSION_TOKEN

HOST = "127.0.0.1"


def _find_free_port(preferred: int = 8765) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((HOST, preferred))
            return preferred
        except OSError:
            sock.bind((HOST, 0))
            return int(sock.getsockname()[1])


def _start_server(port: int) -> None:
    config = uvicorn.Config(app, host=HOST, port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.run()


class WindowAPI:
    """JS bridge exposed as window.pywebview.api for cross-platform window controls."""

    def __init__(self) -> None:
        self._window = None
        self._maximized = False

    def attach(self, window) -> None:
        self._window = window

    def get_session_token(self) -> str:
        """Return the ephemeral per-session bearer token (never stored in localStorage)."""
        return SESSION_TOKEN

    def minimize(self) -> bool:
        if self._window is not None:
            self._window.minimize()
            return True
        return False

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

    def is_maximized(self) -> bool:
        return self._maximized

    def close(self) -> bool:
        if self._window is not None:
            self._window.destroy()
            return True
        return False


def main() -> None:
    port = _find_free_port(8765)
    url = f"http://{HOST}:{port}/"

    server_thread = threading.Thread(target=_start_server, args=(port,), daemon=True)
    server_thread.start()
    time.sleep(0.4)

    try:
        import webview  # type: ignore[import-not-found]
    except ImportError:
        print(f"[Heretic Studio] pywebview not installed; opening browser at {url}")
        print("[Heretic Studio] Local API Bearer Token (ephemeral, this session only):")
        print(f"  {SESSION_TOKEN}")
        webbrowser.open(url)
        try:
            while server_thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        return

    api = WindowAPI()
    window = webview.create_window(
        title="Heretic Studio",
        url=url,
        js_api=api,
        width=1280,
        height=820,
        min_size=(860, 600),
        frameless=True,
        easy_drag=False,
        resizable=True,
    )
    api.attach(window)
    webview.start(debug=False)


if __name__ == "__main__":
    main()
