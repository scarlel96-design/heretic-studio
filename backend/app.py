"""FastAPI local backend bridge for Heretic Studio (security-hardened).

- Binds strictly to 127.0.0.1 (never 0.0.0.0).
- Per-session Bearer token authentication on mutating and sensitive endpoints.
- Strict Host validation (anti DNS rebinding) and narrow localhost CORS allowlist.
- Standard defensive security headers (CSP, nosniff, DENY, no-referrer).
- Audited `cryptography` AES-256-GCM encrypted vault fallback + OS keyring support.
- Inherits AGPL-3.0-or-later from upstream p-e-w/heretic.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import platform
import shutil
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from . import APP_VERSION
from .config_builder import validate_configuration
from .hf_models import GatedFilter, HFModelBrowser, HFModelSearchResponse, SortOption
from .runner import JobManager
from .schemas import (
    ConfigValidationRequest,
    ConfigValidationResponse,
    EnvironmentResponse,
    JobStartRequest,
    JobStatusResponse,
    ReproduceManifestRequest,
    UpdateCheckResponse,
)
from .security import (
    HostValidationMiddleware,
    SecurityHeadersMiddleware,
    atomic_write_restricted,
    require_auth,
    resolve_safe_path,
)
from .updater import UpdateChecker
from .vault import SecretVault

@asynccontextmanager
async def _lifespan(_app: FastAPI):
    yield
    if not await asyncio.to_thread(job_manager.stop_active_job):
        logging.getLogger(__name__).error("Active job did not clean up before backend shutdown.")


app = FastAPI(
    title="Heretic Studio Local Bridge",
    version=APP_VERSION,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=_lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(HostValidationMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://tauri.localhost", "tauri://localhost"],
    allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

job_manager = JobManager()
update_checker = UpdateChecker()
hf_model_browser = HFModelBrowser()

MANIFEST_DIR = Path(os.environ.get("HERETIC_STUDIO_DATA_DIR", Path.home() / ".heretic_studio"))
GUI_FILE = Path(__file__).resolve().parent.parent / "heretic_studio.html"
LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"


class SecretWriteRequest(BaseModel):
    key: str = Field(..., min_length=1, max_length=64)
    value: str = Field(..., min_length=1, max_length=512)


@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Prevent leaking raw stack traces or internal file paths."""
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error."},
    )


def _get_vault() -> SecretVault:
    return SecretVault(
        data_dir=MANIFEST_DIR,
        fallback_passphrase=os.environ.get("HERETIC_STUDIO_VAULT_PASSPHRASE"),
    )


def _detect_torch() -> tuple[bool, str | None, str, str | None]:
    try:
        import torch  # type: ignore[import-not-found]

        version = getattr(torch, "__version__", None)
        if torch.cuda.is_available():
            return True, version, "cuda", torch.cuda.get_device_name(0)
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return True, version, "mps", "Apple Metal (MPS)"
        return True, version, "cpu", None
    except Exception:
        return False, None, "unavailable", None


@app.get("/api/health", response_model=EnvironmentResponse)
def get_health() -> EnvironmentResponse:
    torch_ok, torch_ver, accel, cuda_name = _detect_torch()
    heretic_path = shutil.which("heretic")
    blood_tools = {
        tool: shutil.which(tool) is not None
        for tool in ("bgrep", "bfd", "bdu", "bjq", "bawk")
    }
    return EnvironmentResponse(
        app_version=APP_VERSION,
        python_version=platform.python_version(),
        platform=platform.system(),
        os_name=sys.platform,
        torch_available=torch_ok,
        torch_version=torch_ver,
        accelerator=accel,  # type: ignore[arg-type]
        cuda_device_name=cuda_name,
        heretic_cli_path=heretic_path,
        heretic_cli_available=heretic_path is not None,
        blood_tools=blood_tools,
    )


@app.post(
    "/api/config/validate",
    response_model=ConfigValidationResponse,
    dependencies=[Depends(require_auth)],
)
def validate_config(payload: ConfigValidationRequest) -> ConfigValidationResponse:
    return validate_configuration(payload.config, raw_toml=payload.raw_toml)


@app.post(
    "/api/jobs/start",
    response_model=JobStatusResponse,
    dependencies=[Depends(require_auth)],
)
def start_job(payload: JobStartRequest) -> JobStatusResponse:
    try:
        return job_manager.start_job(payload.config, dry_run=payload.dry_run)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get(
    "/api/jobs/{job_id}",
    response_model=JobStatusResponse,
    dependencies=[Depends(require_auth)],
)
def get_job_status(job_id: str) -> JobStatusResponse:
    try:
        return job_manager.get_status(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Job not found.") from exc


@app.post(
    "/api/jobs/{job_id}/cancel",
    response_model=JobStatusResponse,
    dependencies=[Depends(require_auth)],
)
def cancel_job(job_id: str) -> JobStatusResponse:
    try:
        return job_manager.cancel_job(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Job not found.") from exc


@app.get("/api/jobs/{job_id}/logs", dependencies=[Depends(require_auth)])
def stream_job_logs(job_id: str) -> StreamingResponse:
    try:
        job_manager.get_status(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Job not found.") from exc
    return StreamingResponse(
        job_manager.stream_logs(job_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/updates", response_model=UpdateCheckResponse)
def check_updates(
    force: bool = Query(default=False),
    current_upstream: str | None = Query(default=None, max_length=64),
) -> UpdateCheckResponse:
    return update_checker.check(force=force, current_upstream_version=current_upstream)


@app.post("/api/manifest", dependencies=[Depends(require_auth)])
def save_manifest(payload: ReproduceManifestRequest) -> JSONResponse:
    target = resolve_safe_path(MANIFEST_DIR, "reproduce.latest.json")
    data = payload.model_dump()
    atomic_write_restricted(
        target,
        json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"),
        mode=0o600,
    )
    return JSONResponse({"saved": True, "manifest": data})


@app.get("/api/manifest", dependencies=[Depends(require_auth)])
def load_manifest() -> JSONResponse:
    target = resolve_safe_path(MANIFEST_DIR, "reproduce.latest.json")
    if not target.exists():
        raise HTTPException(status_code=404, detail="No saved reproduce.json manifest found.")
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return JSONResponse({"found": True, "manifest": data})
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail="Manifest file is corrupted.") from exc


@app.get("/api/secrets", dependencies=[Depends(require_auth)])
def get_secrets_status() -> JSONResponse:
    return JSONResponse(_get_vault().status_summary())


@app.post("/api/secrets", dependencies=[Depends(require_auth)])
def store_secret(payload: SecretWriteRequest) -> JSONResponse:
    try:
        backend = _get_vault().set_secret(payload.key, payload.value)
        return JSONResponse({"stored": True, "key": payload.key, "backend": backend})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.delete("/api/secrets/{key_name}", dependencies=[Depends(require_auth)])
def remove_secret(key_name: str) -> JSONResponse:
    try:
        removed = _get_vault().delete_secret(key_name)
        return JSONResponse({"deleted": removed, "key": key_name})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get(
    "/api/models/curated",
    response_model=HFModelSearchResponse,
    dependencies=[Depends(require_auth)],
)
def get_curated_models(
    vram_gb: float | None = Query(default=None, gt=0, le=512),
) -> HFModelSearchResponse:
    return hf_model_browser.curated(vram_override_gb=vram_gb)


@app.get(
    "/api/models/search",
    response_model=HFModelSearchResponse,
    dependencies=[Depends(require_auth)],
)
def search_hf_models(
    q: str = Query(default="", max_length=120),
    sort: SortOption = Query(default="downloads"),
    gated: GatedFilter = Query(default="all"),
    limit: int = Query(default=18, ge=1, le=30),
    force: bool = Query(default=False),
    vram_gb: float | None = Query(default=None, gt=0, le=512),
) -> HFModelSearchResponse:
    hf_token = _get_vault().get_secret("hf_token")
    return hf_model_browser.search(
        query=q,
        sort=sort,
        gated_filter=gated,
        limit=limit,
        force=force,
        vram_override_gb=vram_gb,
        hf_token=hf_token,
    )


@app.get("/locales/{locale_file}")
def serve_locale(locale_file: str) -> FileResponse:
    import re as _re

    if not _re.fullmatch(r"[A-Za-z]{2}(-[A-Za-z]{2})?\.json", locale_file):
        raise HTTPException(status_code=400, detail="Invalid locale filename.")
    try:
        target = resolve_safe_path(LOCALES_DIR, locale_file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid locale path.") from exc
    if not target.exists():
        raise HTTPException(status_code=404, detail="Locale file not found.")
    return FileResponse(target, media_type="application/json; charset=utf-8")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    """Browsers request this on their own. 204 keeps the console free of a 404."""
    return Response(status_code=204)


@app.get("/")
def serve_gui() -> FileResponse:
    if not GUI_FILE.exists():
        raise HTTPException(status_code=404, detail="heretic_studio.html not found.")
    return FileResponse(GUI_FILE, media_type="text/html; charset=utf-8")
