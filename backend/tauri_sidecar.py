"""Standalone sidecar entrypoint for the Tauri v2 desktop shell.

Validates port and session token environment variables, binds strictly to
127.0.0.1, handles SIGTERM/SIGINT and parent stdin EOF for clean shutdown, and
never prints or logs the session token.

Inherits AGPL-3.0-or-later from upstream p-e-w/heretic.
"""

from __future__ import annotations

import asyncio
import os
import signal
import sys
import threading

BIND_HOST = "127.0.0.1"
MIN_TOKEN_LENGTH = 16


def parse_port(raw: str | None) -> int:
    if not raw or not raw.strip():
        raise ValueError("HERETIC_STUDIO_PORT is required.")
    try:
        port = int(raw.strip())
    except ValueError as exc:
        raise ValueError("HERETIC_STUDIO_PORT must be an integer.") from exc
    if port < 1 or port > 65535:
        raise ValueError("HERETIC_STUDIO_PORT must be between 1 and 65535.")
    return port


def validate_token(raw: str | None) -> str:
    if not raw:
        raise ValueError("HERETIC_STUDIO_TOKEN is required.")
    if len(raw) < MIN_TOKEN_LENGTH:
        raise ValueError(f"HERETIC_STUDIO_TOKEN must be at least {MIN_TOKEN_LENGTH} characters.")
    if any(ch.isspace() for ch in raw):
        raise ValueError("HERETIC_STUDIO_TOKEN must not contain whitespace.")
    return raw


def _watch_stdin(server: object) -> None:
    try:
        while os.read(0, 1) != b"":
            pass
    except OSError:
        pass
    setattr(server, "should_exit", True)


def main() -> int:
    try:
        port = parse_port(os.environ.get("HERETIC_STUDIO_PORT"))
        validate_token(os.environ.get("HERETIC_STUDIO_TOKEN"))
    except ValueError as exc:
        print(f"Heretic Studio sidecar configuration error: {exc}", file=sys.stderr, flush=True)
        return 2

    if sys.platform == "win32":
        import msvcrt

        try:
            msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
        except OSError:
            pass

    try:
        import uvicorn

        from backend.app import app, job_manager
    except Exception as exc:
        print(f"Heretic Studio sidecar failed to import backend: {type(exc).__name__}", file=sys.stderr, flush=True)
        return 1

    config = uvicorn.Config(
        app,
        host=BIND_HOST,
        port=port,
        log_level="warning",
        access_log=False,
    )
    class SidecarServer(uvicorn.Server):
        async def shutdown(self, sockets=None):
            # Cancel active job before Uvicorn waits for open SSE log streams.
            await asyncio.to_thread(job_manager._cancel_active_job)
            await super().shutdown(sockets)

    server = SidecarServer(config)

    def _handle_signal(_signum: int, _frame: object) -> None:
        server.should_exit = True

    for sig_name in ("SIGTERM", "SIGINT"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _handle_signal)
            except (OSError, ValueError):
                pass

    watcher = threading.Thread(target=_watch_stdin, args=(server,), daemon=True)
    watcher.start()

    try:
        server.run()
    except Exception as exc:
        print(f"Heretic Studio sidecar runtime error: {type(exc).__name__}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
