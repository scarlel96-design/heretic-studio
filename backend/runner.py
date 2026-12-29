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
    lock: threading.RLock = field(default_factory=threading.RLock)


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
                active = self._jobs.get(self._active_job_id)
                if active and active.status == "running":
                    raise RuntimeError(
                        f"A job is already running ({active.job_id}). Cancel it before starting a new one."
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
        threading.Thread(target=target, args=args, daemon=True).start()
        return self._to_response(job)

    def _run_dry(self, job: _JobState, config: HereticConfigRequest) -> None:
        try:
            self._append_log(job, "[DRY-RUN] Config validated and staged securely.")
            self._append_log(job, f"[DRY-RUN] Model: {config.model} | Modifier: {config.modifier}")
            self._append_log(job, f"[DRY-RUN] Command argv: {job.argv}")
            if config.system_prompt:
                self._append_log(job, f"[DRY-RUN] System prompt check: {config.system_prompt}")
            self._append_log(job, "[DRY-RUN] Complete. No subprocess was spawned.")
            with job.lock:
                job.status = "completed"
                job.exit_code = 0
                job.finished_at = _now_iso()
        finally:
            self._cleanup_job_resources(job)

    def _run_subprocess(self, job: _JobState) -> None:
        with job.lock:
            if job.status == "cancelled":
                self._cleanup_job_resources(job)
                return
        env = os.environ.copy()
        if job.config_file:
            env["HERETIC_CONFIG_FILE"] = job.config_file
        try:
            proc = subprocess.Popen(
                job.argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                shell=False,
                env=env,
            )
            with job.lock:
                job.proc = proc
            self._append_log(job, f"[INFO] Started process PID {proc.pid}")
            if proc.stdout:
                for raw_line in proc.stdout:
                    self._append_log(job, raw_line)
            code = proc.wait()
            with job.lock:
                job.exit_code = code
                if job.status != "cancelled":
                    job.status = "completed" if code == 0 else "failed"
                job.finished_at = _now_iso()
            self._append_log(job, f"[INFO] Process exited with code {code}")
        except Exception:
            with job.lock:
                job.status = "failed"
                job.error = "Subprocess execution failed. Check local environment and CLI setup."
                job.finished_at = _now_iso()
            self._append_log(job, f"[ERROR] {job.error}")
        finally:
            self._cleanup_job_resources(job)

    def _cleanup_job_resources(self, job: _JobState) -> None:
        if job.config_file and os.path.exists(job.config_file):
            try:
                os.remove(job.config_file)
            except OSError:
                pass
        with self._lock:
            if self._active_job_id == job.job_id:
                self._active_job_id = None

    def cancel_job(self, job_id: str) -> JobStatusResponse:
        job = self._get_job(job_id)
        with job.lock:
            if job.status != "running":
                already_done = True
                proc = None
            else:
                already_done = False
                job.status = "cancelled"
                proc = job.proc
        if already_done:
            return self._to_response(job)
        self._append_log(job, "[INFO] Cancellation requested by user.")
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        with job.lock:
            job.finished_at = _now_iso()
        return self._to_response(job)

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
