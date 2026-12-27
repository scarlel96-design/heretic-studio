"""Safe GitHub release-based update checker (Studio GUI + Local CLI + Upstream).

HTTPS-only, 1 MiB response cap, disabled auto-redirects, TTL caching, and
graceful offline fallback. Never executes remote code.
"""

from __future__ import annotations

import datetime
import importlib.metadata
import json
import re
import time
from typing import Any

import httpx

from . import APP_VERSION
from .schemas import RepoUpdateInfo, UpdateCheckResponse

CACHE_TTL_SECONDS = 600
MAX_RESPONSE_BYTES = 1_048_576
FORK_REPO = "scarlel96-design/heretic"
UPSTREAM_REPO = "p-e-w/heretic"


def _parse_version(tag: str | None) -> tuple[int, ...] | None:
    if not tag:
        return None
    cleaned = tag.strip().lstrip("vV")
    nums = re.findall(r"\d+", cleaned.split("-")[0])
    if not nums:
        return None
    return tuple(int(n) for n in nums[:4])


def _is_newer(latest: str | None, current: str | None) -> bool:
    l_ver = _parse_version(latest)
    c_ver = _parse_version(current)
    if not l_ver or not c_ver:
        return False
    max_len = max(len(l_ver), len(c_ver))
    l_pad = l_ver + (0,) * (max_len - len(l_ver))
    c_pad = c_ver + (0,) * (max_len - len(c_ver))
    return l_pad > c_pad


def detect_local_cli_version() -> str | None:
    """Safely inspect locally installed heretic-llm package version without subprocess."""
    for dist_name in ("heretic-llm", "heretic"):
        try:
            return importlib.metadata.version(dist_name)
        except importlib.metadata.PackageNotFoundError:
            continue
    return None


def _safe_json(resp: httpx.Response) -> Any:
    content = resp.content
    if len(content) > MAX_RESPONSE_BYTES:
        raise ValueError("Remote response exceeded allowed size limit.")
    return json.loads(content.decode("utf-8"))


class UpdateChecker:
    def __init__(self, ttl_seconds: int = CACHE_TTL_SECONDS) -> None:
        self._ttl = ttl_seconds
        self._cached_response: UpdateCheckResponse | None = None
        self._cached_at: float = 0.0

    def _fetch_latest(self, client: httpx.Client, repo: str, current_version: str | None) -> RepoUpdateInfo:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"HereticStudio/{APP_VERSION}",
        }
        release_url = f"https://api.github.com/repos/{repo}/releases/latest"
        tags_url = f"https://api.github.com/repos/{repo}/tags?per_page=1"
        if not release_url.startswith("https://") or not tags_url.startswith("https://"):
            return RepoUpdateInfo(
                repository=repo,
                current_version=current_version,
                status="error",
                message="Only HTTPS update endpoints are permitted.",
            )
        try:
            resp = client.get(release_url, headers=headers)
            if resp.status_code == 403 and resp.headers.get("X-RateLimit-Remaining") == "0":
                reset_ts = resp.headers.get("X-RateLimit-Reset", "")
                return RepoUpdateInfo(
                    repository=repo,
                    current_version=current_version,
                    status="rate_limited",
                    message=f"GitHub API rate limit reached (reset epoch: {reset_ts or 'unknown'}).",
                )
            if resp.status_code == 200:
                data: dict[str, Any] = _safe_json(resp)
                tag = data.get("tag_name")
                body = (data.get("body") or "").strip().replace("\r\n", "\n")
                summary = body[:240] + ("…" if len(body) > 240 else "") if body else "Latest release fetched."
                return RepoUpdateInfo(
                    repository=repo,
                    current_version=current_version,
                    latest_version=tag,
                    release_url=data.get("html_url"),
                    update_available=_is_newer(tag, current_version),
                    status="ok",
                    message=summary,
                )
            if resp.status_code == 404:
                t_resp = client.get(tags_url, headers=headers)
                if t_resp.status_code == 200:
                    tags = _safe_json(t_resp)
                    if isinstance(tags, list) and tags:
                        tag = tags[0].get("name")
                        return RepoUpdateInfo(
                            repository=repo,
                            current_version=current_version,
                            latest_version=tag,
                            release_url=f"https://github.com/{repo}/tags",
                            update_available=_is_newer(tag, current_version),
                            status="ok",
                            message="Latest tag fetched (no published GitHub Release yet).",
                        )
                return RepoUpdateInfo(
                    repository=repo,
                    current_version=current_version,
                    status="ok",
                    message="No published releases or tags found yet.",
                )
            return RepoUpdateInfo(
                repository=repo,
                current_version=current_version,
                status="error",
                message=f"GitHub API returned HTTP {resp.status_code}.",
            )
        except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError):
            return RepoUpdateInfo(
                repository=repo,
                current_version=current_version,
                status="offline",
                message="Offline or unable to reach GitHub API. Showing local version only.",
            )
        except Exception:
            return RepoUpdateInfo(
                repository=repo,
                current_version=current_version,
                status="error",
                message="Update check failed safely. Use manual git/pip update commands.",
            )

    def check(self, force: bool = False, current_upstream_version: str | None = None) -> UpdateCheckResponse:
        now = time.monotonic()
        if not force and self._cached_response and (now - self._cached_at) < self._ttl:
            return self._cached_response.model_copy(update={"cached": True})

        local_cli_ver = current_upstream_version or detect_local_cli_version()
        with httpx.Client(timeout=5.0, follow_redirects=False) as client:
            app_info = self._fetch_latest(client, FORK_REPO, APP_VERSION)
            upstream_info = self._fetch_latest(client, UPSTREAM_REPO, local_cli_ver)

        response = UpdateCheckResponse(
            checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            cached=False,
            app=app_info,
            upstream=upstream_info,
            manual_steps=[
                "git checkout feat/heretic-studio-gui && git pull origin feat/heretic-studio-gui",
                "pip install --upgrade heretic-llm",
                "git fetch upstream && git merge upstream/master  # review breaking changes manually",
            ],
        )
        self._cached_response = response
        self._cached_at = now
        return response
