"""Safe Hugging Face model browser / picker proxy for Heretic Studio.

- HTTPS-only requests to https://huggingface.co/api/models
- `follow_redirects=False`, strict timeout, 1 MiB response size cap
- In-memory TTL caching and graceful offline fallback with curated VRAM tiers
- Never logs or returns user's optional Hugging Face token
- Inherits AGPL-3.0-or-later from upstream p-e-w/heretic.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import time
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from . import APP_VERSION

HF_API_MODELS_URL = "https://huggingface.co/api/models"
CACHE_TTL_SECONDS = 300
MAX_RESPONSE_BYTES = 1_048_576
DEFAULT_LIMIT = 18
MAX_LIMIT = 30

VramFit = Literal["comfortable", "4bit_recommended", "too_large", "unknown"]
SortOption = Literal["downloads", "likes"]
GatedFilter = Literal["all", "open_only", "gated_only"]


class HFModelCard(BaseModel):
    id: str
    author: str
    downloads: int = 0
    likes: int = 0
    gated: bool = False
    pipeline_tag: str | None = None
    license: str | None = None
    params_b_estimate: float | None = None
    est_vram_fp16_gb: float | None = None
    est_vram_4bit_gb: float | None = None
    estimate_note: str = "heuristic_from_id"
    vram_fit: VramFit = "unknown"
    vram_tier: str | None = None
    curated: bool = False
    summary: str | None = None


class HFModelSearchResponse(BaseModel):
    status: Literal["ok", "offline", "rate_limited", "error"]
    source: Literal["huggingface_api", "curated_fallback", "curated"]
    cached: bool = False
    checked_at: str
    detected_vram_gb: float | None = None
    detected_ram_gb: float | None = None
    memory_source: str = "unavailable"
    message: str = ""
    models: list[HFModelCard] = Field(default_factory=list)


# Curated starter models grouped by practical VRAM tiers (estimates only)
CURATED_STARTER_MODELS: list[dict[str, Any]] = [
    {
        "id": "Qwen/Qwen2.5-1.5B-Instruct",
        "author": "Qwen",
        "downloads": 0,
        "likes": 0,
        "gated": False,
        "pipeline_tag": "text-generation",
        "license": "apache-2.0",
        "params_b_estimate": 1.5,
        "vram_tier": "6-8GB",
        "summary": "Fast starter model for quick tests on 6–8 GB GPUs.",
    },
    {
        "id": "meta-llama/Llama-3.2-3B-Instruct",
        "author": "meta-llama",
        "downloads": 0,
        "likes": 0,
        "gated": True,
        "pipeline_tag": "text-generation",
        "license": "llama3.2",
        "params_b_estimate": 3.0,
        "vram_tier": "6-8GB",
        "summary": "Compact 3B instruct model (requires HF license access).",
    },
    {
        "id": "Qwen/Qwen3-4B-Instruct-2507",
        "author": "Qwen",
        "downloads": 0,
        "likes": 0,
        "gated": False,
        "pipeline_tag": "text-generation",
        "license": "apache-2.0",
        "params_b_estimate": 4.0,
        "vram_tier": "12GB",
        "summary": "Balanced default pick for 12 GB GPUs or 4-bit mode.",
    },
    {
        "id": "google/gemma-3-4b-it",
        "author": "google",
        "downloads": 0,
        "likes": 0,
        "gated": True,
        "pipeline_tag": "text-generation",
        "license": "gemma",
        "params_b_estimate": 4.0,
        "vram_tier": "12GB",
        "summary": "4B instruct model (requires HF license acceptance).",
    },
    {
        "id": "Qwen/Qwen2.5-7B-Instruct",
        "author": "Qwen",
        "downloads": 0,
        "likes": 0,
        "gated": False,
        "pipeline_tag": "text-generation",
        "license": "apache-2.0",
        "params_b_estimate": 7.0,
        "vram_tier": "12GB",
        "summary": "Strong 7B baseline; 4-bit recommended on 12 GB GPUs.",
    },
    {
        "id": "mistralai/Mistral-7B-Instruct-v0.3",
        "author": "mistralai",
        "downloads": 0,
        "likes": 0,
        "gated": False,
        "pipeline_tag": "text-generation",
        "license": "apache-2.0",
        "params_b_estimate": 7.0,
        "vram_tier": "12GB",
        "summary": "Popular 7B instruct model with open Apache-2.0 license.",
    },
    {
        "id": "meta-llama/Llama-3.1-8B-Instruct",
        "author": "meta-llama",
        "downloads": 0,
        "likes": 0,
        "gated": True,
        "pipeline_tag": "text-generation",
        "license": "llama3.1",
        "params_b_estimate": 8.0,
        "vram_tier": "24GB",
        "summary": "Widely supported 8B model (HF gated access required).",
    },
    {
        "id": "google/gemma-3-12b-it",
        "author": "google",
        "downloads": 0,
        "likes": 0,
        "gated": True,
        "pipeline_tag": "text-generation",
        "license": "gemma",
        "params_b_estimate": 12.0,
        "vram_tier": "24GB",
        "summary": "High-quality 12B model; comfortable on 24 GB with 4-bit.",
    },
    {
        "id": "Qwen/Qwen2.5-14B-Instruct",
        "author": "Qwen",
        "downloads": 0,
        "likes": 0,
        "gated": False,
        "pipeline_tag": "text-generation",
        "license": "apache-2.0",
        "params_b_estimate": 14.0,
        "vram_tier": "24GB",
        "summary": "14B instruct model suited for 24 GB VRAM (4-bit recommended).",
    },
]

_MOE_RE = re.compile(r"(?:^|[-_./])(\d+)x(\d+(?:\.\d+)?)[bB](?:$|[-_./])")
_PARAMS_RE = re.compile(r"(?:^|[-_./])(\d+(?:\.\d+)?)[bB](?:$|[-_./])")


def estimate_model_params_b(model_id: str, tags: list[str] | None = None) -> float | None:
    """Heuristically estimate parameter count (in billions) from model ID/tags."""
    candidates = [model_id]
    if tags:
        candidates.extend(t for t in tags[:20] if isinstance(t, str))

    for text in candidates:
        m_moe = _MOE_RE.search(text)
        if m_moe:
            experts = int(m_moe.group(1))
            size_b = float(m_moe.group(2))
            if 1 <= experts <= 128 and 0.1 <= size_b <= 200:
                # Approximate unique parameters for sparse MoE (shared attn + experts)
                return round(experts * size_b * 0.85, 1)

    for text in candidates:
        m = _PARAMS_RE.search(text)
        if m:
            val = float(m.group(1))
            if 0.05 <= val <= 1000:
                return round(val, 2)
    return None


def compute_vram_estimates(params_b: float | None) -> tuple[float | None, float | None]:
    """Return rough (fp16_gb, bnb_4bit_gb) VRAM estimates from parameter count."""
    if params_b is None or params_b <= 0:
        return None, None
    est_fp16 = round(params_b * 2.4, 1)
    est_4bit = round(params_b * 0.75 + 1.0, 1)
    return est_fp16, est_4bit


def compute_vram_fit(
    est_fp16_gb: float | None,
    est_4bit_gb: float | None,
    available_vram_gb: float | None,
    available_ram_gb: float | None = None,
) -> VramFit:
    """Classify memory compatibility against available VRAM (or RAM fallback)."""
    if est_fp16_gb is None or est_4bit_gb is None:
        return "unknown"
    if available_vram_gb is not None and available_vram_gb > 0:
        budget = available_vram_gb
    elif available_ram_gb is not None and available_ram_gb > 0:
        # Conservative headroom for CPU/unified memory
        budget = available_ram_gb * 0.6
    else:
        return "unknown"

    if est_fp16_gb <= budget * 0.85:
        return "comfortable"
    if est_4bit_gb <= budget * 0.85:
        return "4bit_recommended"
    return "too_large"


def detect_memory_budget() -> tuple[float | None, float | None, str]:
    """Safely detect GPU VRAM and system RAM without spawning subprocesses."""
    vram_gb: float | None = None
    ram_gb: float | None = None
    source = "unavailable"

    try:
        import torch  # type: ignore[import-not-found]

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            vram_gb = round(props.total_memory / (1024**3), 1)
            source = "cuda"
    except Exception:
        pass

    # POSIX system RAM fallback
    try:
        if hasattr(os, "sysconf") and "SC_PAGE_SIZE" in os.sysconf_names and "SC_PHYS_PAGES" in os.sysconf_names:
            page_size = int(os.sysconf("SC_PAGE_SIZE"))
            phys_pages = int(os.sysconf("SC_PHYS_PAGES"))
            if page_size > 0 and phys_pages > 0:
                ram_gb = round((page_size * phys_pages) / (1024**3), 1)
                if source == "unavailable":
                    source = "system_ram"
    except Exception:
        pass

    return vram_gb, ram_gb, source


def _extract_license(tags: list[Any] | None, card_data: dict[str, Any] | None = None) -> str | None:
    if isinstance(card_data, dict):
        lic = card_data.get("license")
        if isinstance(lic, str) and lic.strip():
            return lic.strip()[:64]
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, str) and tag.startswith("license:"):
                val = tag.split(":", 1)[1].strip()
                if val:
                    return val[:64]
    return None


def _normalize_hf_entry(
    raw: dict[str, Any],
    vram_gb: float | None,
    ram_gb: float | None,
    curated: bool = False,
) -> HFModelCard | None:
    model_id = str(raw.get("id") or raw.get("modelId") or "").strip()
    if not model_id or "/" not in model_id or len(model_id) > 200:
        return None
    author = str(raw.get("author") or model_id.split("/", 1)[0]).strip()[:80]
    tags = raw.get("tags") if isinstance(raw.get("tags"), list) else []
    gated_raw = raw.get("gated")
    gated = bool(gated_raw) and str(gated_raw).lower() != "false"
    params_b = raw.get("params_b_estimate")
    if not isinstance(params_b, (int, float)):
        params_b = estimate_model_params_b(model_id, [t for t in tags if isinstance(t, str)])
    est_fp16, est_4bit = compute_vram_estimates(float(params_b) if params_b is not None else None)
    fit = compute_vram_fit(est_fp16, est_4bit, vram_gb, ram_gb)

    lic = raw.get("license") or _extract_license(tags, raw.get("cardData"))
    downloads = int(raw.get("downloads") or 0) if isinstance(raw.get("downloads"), (int, float)) else 0
    likes = int(raw.get("likes") or 0) if isinstance(raw.get("likes"), (int, float)) else 0
    pipeline = raw.get("pipeline_tag")
    pipeline_tag = str(pipeline)[:64] if isinstance(pipeline, str) and pipeline else None
    summary = raw.get("summary")
    summary_str = str(summary)[:200] if isinstance(summary, str) and summary else None

    return HFModelCard(
        id=model_id,
        author=author,
        downloads=max(0, downloads),
        likes=max(0, likes),
        gated=gated,
        pipeline_tag=pipeline_tag,
        license=lic,
        params_b_estimate=float(params_b) if params_b is not None else None,
        est_vram_fp16_gb=est_fp16,
        est_vram_4bit_gb=est_4bit,
        estimate_note="heuristic_from_id",
        vram_fit=fit,
        vram_tier=str(raw.get("vram_tier")) if raw.get("vram_tier") else None,
        curated=curated,
        summary=summary_str,
    )


def _safe_json(resp: httpx.Response) -> Any:
    content = resp.content
    if len(content) > MAX_RESPONSE_BYTES:
        raise ValueError("Remote response exceeded allowed size limit.")
    return json.loads(content.decode("utf-8"))


class HFModelBrowser:
    """Safe, cached proxy for searching Hugging Face models."""

    def __init__(self, ttl_seconds: int = CACHE_TTL_SECONDS) -> None:
        self._ttl = ttl_seconds
        self._cache: dict[tuple[Any, ...], tuple[float, HFModelSearchResponse]] = {}

    def curated(self, vram_override_gb: float | None = None) -> HFModelSearchResponse:
        det_vram, det_ram, mem_src = detect_memory_budget()
        eff_vram = vram_override_gb if vram_override_gb is not None else det_vram
        if vram_override_gb is not None:
            mem_src = "manual_override"
        cards: list[HFModelCard] = []
        for entry in CURATED_STARTER_MODELS:
            card = _normalize_hf_entry(entry, eff_vram, det_ram, curated=True)
            if card:
                cards.append(card)
        return HFModelSearchResponse(
            status="ok",
            source="curated",
            cached=False,
            checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            detected_vram_gb=eff_vram,
            detected_ram_gb=det_ram,
            memory_source=mem_src,
            message="Curated starter models grouped by VRAM tier (estimates only).",
            models=cards,
        )

    def search(
        self,
        query: str = "",
        sort: SortOption = "downloads",
        gated_filter: GatedFilter = "all",
        limit: int = DEFAULT_LIMIT,
        force: bool = False,
        vram_override_gb: float | None = None,
        hf_token: str | None = None,
    ) -> HFModelSearchResponse:
        cleaned_query = query.strip()[:120]
        bounded_limit = max(1, min(limit, MAX_LIMIT))

        det_vram, det_ram, mem_src = detect_memory_budget()
        eff_vram = vram_override_gb if vram_override_gb is not None else det_vram
        if vram_override_gb is not None:
            mem_src = "manual_override"

        cache_key = (cleaned_query.lower(), sort, gated_filter, bounded_limit, eff_vram)
        now = time.monotonic()
        if not force and cache_key in self._cache:
            ts, cached_resp = self._cache[cache_key]
            if (now - ts) < self._ttl:
                return cached_resp.model_copy(update={"cached": True})

        if not HF_API_MODELS_URL.startswith("https://"):
            return self._fallback(cleaned_query, gated_filter, eff_vram, det_ram, mem_src, "error", "Only HTTPS endpoints are permitted.")

        params: dict[str, Any] = {
            "pipeline_tag": "text-generation",
            "sort": sort,
            "direction": "-1",
            "limit": bounded_limit,
        }
        if cleaned_query:
            params["search"] = cleaned_query

        headers = {
            "Accept": "application/json",
            "User-Agent": f"HereticStudio/{APP_VERSION}",
        }
        # Optional token from encrypted vault — never logged or returned
        if hf_token:
            headers["Authorization"] = f"Bearer {hf_token}"

        try:
            with httpx.Client(timeout=6.0, follow_redirects=False) as client:
                resp = client.get(HF_API_MODELS_URL, params=params, headers=headers)
            if resp.status_code == 429:
                return self._fallback(
                    cleaned_query,
                    gated_filter,
                    eff_vram,
                    det_ram,
                    mem_src,
                    "rate_limited",
                    "Hugging Face API rate limit reached. Showing curated starter models.",
                )
            if resp.status_code != 200:
                return self._fallback(
                    cleaned_query,
                    gated_filter,
                    eff_vram,
                    det_ram,
                    mem_src,
                    "error",
                    f"Hugging Face API returned HTTP {resp.status_code}. Showing curated starter models.",
                )

            payload = _safe_json(resp)
            if not isinstance(payload, list):
                raise ValueError("Unexpected Hugging Face API response format.")

            cards: list[HFModelCard] = []
            for item in payload:
                if not isinstance(item, dict):
                    continue
                card = _normalize_hf_entry(item, eff_vram, det_ram, curated=False)
                if not card:
                    continue
                if gated_filter == "open_only" and card.gated:
                    continue
                if gated_filter == "gated_only" and not card.gated:
                    continue
                cards.append(card)

            result = HFModelSearchResponse(
                status="ok",
                source="huggingface_api",
                cached=False,
                checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                detected_vram_gb=eff_vram,
                detected_ram_gb=det_ram,
                memory_source=mem_src,
                message=f"{len(cards)} models loaded from Hugging Face.",
                models=cards,
            )
            self._cache[cache_key] = (now, result)
            return result
        except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError):
            return self._fallback(
                cleaned_query,
                gated_filter,
                eff_vram,
                det_ram,
                mem_src,
                "offline",
                "Offline or unable to reach Hugging Face API. Showing curated starter models.",
            )
        except Exception:
            return self._fallback(
                cleaned_query,
                gated_filter,
                eff_vram,
                det_ram,
                mem_src,
                "error",
                "Model search failed safely. Showing curated starter models.",
            )

    def _fallback(
        self,
        query: str,
        gated_filter: GatedFilter,
        eff_vram: float | None,
        det_ram: float | None,
        mem_src: str,
        status: Literal["offline", "rate_limited", "error"],
        message: str,
    ) -> HFModelSearchResponse:
        q = query.lower()
        cards: list[HFModelCard] = []
        for entry in CURATED_STARTER_MODELS:
            if q and q not in entry["id"].lower() and q not in (entry.get("summary") or "").lower():
                continue
            card = _normalize_hf_entry(entry, eff_vram, det_ram, curated=True)
            if not card:
                continue
            if gated_filter == "open_only" and card.gated:
                continue
            if gated_filter == "gated_only" and not card.gated:
                continue
            cards.append(card)
        return HFModelSearchResponse(
            status=status,
            source="curated_fallback",
            cached=False,
            checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            detected_vram_gb=eff_vram,
            detected_ram_gb=det_ram,
            memory_source=mem_src,
            message=message,
            models=cards,
        )
