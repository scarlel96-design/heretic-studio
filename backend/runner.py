"""Safe subprocess runner with bounded log buffer, secret redaction, and cancellation."""

from __future__ import annotations

import collections
import datetime
import os
import shutil
import subprocess
import tempfile
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from .config_builder import build_argv, build_toml
from .schemas import HereticConfigRequest, JobStatusResponse
from .security import atomic_write_restricted, redact_secrets

MAX_LOG_LINES = 1000
_POPEN_CLASS = subprocess.Popen


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


@dataclass
class _JobState:
    job_id: str
    status: str = "running"
    started_at: str = field(default_factory=_now_iso)
    finished_at: str | None = None
    exit_code: int | None = None
    argv: list[str] = field(default_factory=list)
    error: str | None = None
    logs: collections.deque[str] = field(
        default_factory=lambda: collections.deque(maxlen=MAX_LOG_LINES)
    )
    proc: subprocess.Popen[str] | None = None
    config_file: str | None = None
    shim_dir: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)
    cleanup_done: threading.Event = field(default_factory=threading.Event)


class JobManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, _JobState] = {}
        self._active_job_id: str | None = None

    def _append_log(self, job: _JobState, line: str) -> None:
        sanitized = redact_secrets(line.rstrip("\r\n"))
        with job.lock:
            job.logs.append(sanitized)

    def start_job(self, config: HereticConfigRequest, dry_run: bool = False) -> JobStatusResponse:
        with self._lock:
            if self._active_job_id:
                raise RuntimeError(
                    f"A job is running or cleaning up ({self._active_job_id}). Cancel it before starting a new one."
                )

            job_id = uuid.uuid4().hex[:12]
            argv = build_argv(config)

            if not dry_run and shutil.which("heretic") is None:
                job = _JobState(
                    job_id=job_id,
                    status="failed",
                    finished_at=_now_iso(),
                    exit_code=127,
                    argv=argv,
                    error=(
                        "The 'heretic' CLI executable was not found on PATH. "
                        "Install it with: pip install -U heretic-llm"
                    ),
                )
                self._append_log(job, f"[ERROR] {job.error}")
                job.cleanup_done.set()
                self._jobs[job_id] = job
                return self._to_response(job)

            fd, tmp_path = tempfile.mkstemp(suffix=".toml", prefix="heretic_studio_")
            os.close(fd)
            atomic_write_restricted(
                Path(tmp_path),
                build_toml(config).encode("utf-8"),
                mode=0o600,
            )

            job = _JobState(
                job_id=job_id,
                status="running",
                argv=argv,
                config_file=tmp_path,
            )
            self._jobs[job_id] = job
            self._active_job_id = job_id

        target = self._run_dry if dry_run else self._run_subprocess
        args = (job, config) if dry_run else (job,)
        try:
            threading.Thread(target=target, args=args, daemon=True).start()
        except RuntimeError:
            self._finish_job(job, 1)
            self._cleanup_job_resources(job)
            raise
        return self._to_response(job)

    def _run_dry(self, job: _JobState, config: HereticConfigRequest) -> None:
        try:
            self._append_log(job, "[DRY-RUN] Config validated and staged securely.")
            self._append_log(job, f"[DRY-RUN] Model: {config.model} | Modifier: {config.modifier}")
            self._append_log(job, f"[DRY-RUN] Command argv: {job.argv}")
            if config.system_prompt:
                self._append_log(job, f"[DRY-RUN] System prompt check: {config.system_prompt}")
            self._append_log(job, "[DRY-RUN] Complete. No subprocess was spawned.")
            self._finish_job(job, 0)
        finally:
            self._cleanup_job_resources(job)

    def _run_subprocess(self, job: _JobState) -> None:
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["NO_COLOR"] = "1"
        env["TERM"] = "dumb"
        if job.config_file:
            env["HERETIC_CONFIG_FILE"] = job.config_file
        if os.name == "nt":
            try:
                shim_dir = tempfile.mkdtemp(prefix="heretic_studio_shim_")
                shim_file = Path(shim_dir) / "sitecustomize.py"
                shim_code = (
                    "try:\n"
                    "    import prompt_toolkit.output.defaults as _pt_defaults\n"
                    "    from prompt_toolkit.output import DummyOutput as _DummyOutput\n"
                    "    from prompt_toolkit.output.win32 import NoConsoleScreenBufferError as _NoConsoleErr\n"
                    "    _orig_create_output = _pt_defaults.create_output\n"
                    "    def _safe_create_output(*args, **kwargs):\n"
                    "        try:\n"
                    "            return _orig_create_output(*args, **kwargs)\n"
                    "        except _NoConsoleErr:\n"
                    "            return _DummyOutput()\n"
                    "    _pt_defaults.create_output = _safe_create_output\n"
                    "except Exception:\n"
                    "    pass\n"
                )
                atomic_write_restricted(shim_file, shim_code.encode("utf-8"), mode=0o600)
                with job.lock:
                    job.shim_dir = shim_dir
                existing_pp = env.get("PYTHONPATH", "")
                env["PYTHONPATH"] = shim_dir + (os.pathsep + existing_pp if existing_pp else "")
            except OSError:
                pass
        popen_kwargs: dict[str, object] = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
            "shell": False,
            "env": env,
        }
        if os.name == "nt":
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True
        proc: subprocess.Popen[str] | None = None
        try:
            with job.lock:
                if job.status == "cancelled":
                    return
            proc = subprocess.Popen(job.argv, **popen_kwargs)  # type: ignore[arg-type]
            with job.lock:
                job.proc = proc
                cancelled = job.status == "cancelled"
            if cancelled:
                self._stop_process(job, proc)
            self._append_log(job, f"[INFO] Started process PID {proc.pid}")
            if proc.stdout:
                for raw_line in proc.stdout:
                    self._append_log(job, raw_line)
            code = proc.wait()
            self._append_log(job, f"[INFO] Process exited with code {code}")
            self._finish_job(job, code)
        except Exception:
            with job.lock:
                if job.status == "running":
                    job.status = "failed"
                    job.error = "Subprocess execution failed. Check local environment and CLI setup."
                    job.finished_at = _now_iso()
                    job.logs.append(f"[ERROR] {job.error}")
                    failed = True
                else:
                    failed = False
            if failed and proc is not None:
                self._stop_process(job, proc)
        finally:
            try:
                if proc is not None and proc.stdout is not None:
                    proc.stdout.close()
            finally:
                self._cleanup_job_resources(job)

    @staticmethod
    def _finish_job(job: _JobState, code: int) -> None:
        with job.lock:
            job.exit_code = code
            if job.status == "running":
                job.status = "completed" if code == 0 else "failed"
                if code != 0 and not job.error:
                    job.error = f"Heretic CLI exited with non-zero code {code}."
                job.finished_at = _now_iso()

    def _stop_process(self, job: _JobState, proc: subprocess.Popen[str]) -> None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    if os.name == "nt" and isinstance(getattr(proc, "pid", None), int):
                        subprocess.run(
                            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                            check=False,
                            capture_output=True,
                        )
                    proc.kill()
                    proc.wait()
                else:
                    # On Windows, ensure any child worker processes spawned by the CLI are also cleaned up.
                    if os.name == "nt" and isinstance(getattr(proc, "pid", None), int) and isinstance(proc, _POPEN_CLASS):
                        subprocess.run(
                            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                            check=False,
                            capture_output=True,
                        )
        except OSError:
            self._append_log(job, "[ERROR] Could not stop the subprocess.")

    def _cleanup_job_resources(self, job: _JobState) -> None:
        if job.config_file and os.path.exists(job.config_file):
            try:
                os.remove(job.config_file)
            except OSError:
                pass
        if job.shim_dir and os.path.isdir(job.shim_dir):
            shutil.rmtree(job.shim_dir, ignore_errors=True)
        with self._lock:
            if self._active_job_id == job.job_id:
                self._active_job_id = None
        job.cleanup_done.set()

    def cancel_job(self, job_id: str) -> JobStatusResponse:
        job = self._get_job(job_id)
        with job.lock:
            proc = None
            if job.status == "running":
                job.status = "cancelled"
                job.finished_at = _now_iso()
                job.logs.append("[INFO] Cancellation requested by user.")
                proc = job.proc
        if proc is not None:
            threading.Thread(target=self._stop_process, args=(job, proc), daemon=True).start()
        return self._to_response(job)

    def _cancel_active_job(self) -> _JobState | None:
        with self._lock:
            job = self._jobs.get(self._active_job_id) if self._active_job_id else None
        if job is not None:
            self.cancel_job(job.job_id)
        return job

    def stop_active_job(self) -> bool:
        """Cancel the active job and wait for its worker to release resources."""
        job = self._cancel_active_job()
        return job is None or job.cleanup_done.wait(6)

    def get_status(self, job_id: str) -> JobStatusResponse:
        return self._to_response(self._get_job(job_id))

    def stream_logs(self, job_id: str) -> Iterator[str]:
        job = self._get_job(job_id)
        cursor = 0
        while True:
            with job.lock:
                snapshot = list(job.logs)
                status = job.status
            while cursor < len(snapshot):
                line = redact_secrets(snapshot[cursor].replace("\n", " "))
                cursor += 1
                yield f"data: {line}\n\n"
            if status in ("completed", "failed", "cancelled"):
                yield f"event: done\ndata: {status}\n\n"
                return
            threading.Event().wait(0.25)

    def _get_job(self, job_id: str) -> _JobState:
        with self._lock:
            job = self._jobs.get(job_id)
        if not job:
            raise KeyError(f"Unknown job ID: {job_id}")
        return job

    @staticmethod
    def _to_response(job: _JobState) -> JobStatusResponse:
        with job.lock:
            return JobStatusResponse(
                job_id=job.job_id,
                status=job.status,  # type: ignore[arg-type]
                started_at=job.started_at,
                finished_at=job.finished_at,
                exit_code=job.exit_code,
                argv=list(job.argv),
                log_count=len(job.logs),
                error=job.error,
            )
