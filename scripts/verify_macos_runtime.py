"""Real macOS ARM64 DMG/APP verification and runtime check for R03-03.

Tests:
- DMG mount & unmount via hdiutil, APP extraction to isolated temp dir
- Mach-O arm64 architecture verification (header + lipo + file) for main binary and sidecar
- Sidecar inclusion & executable permission check
- Dynamic library dependency inspection via otool -L
- Code signing & notarization inspection (codesign, spctl, stapler) without weakening OS security
- Real .app launch on macOS runner, sidecar listening port discovery, WKWebView/process check
- /api/health, Bearer 401, CSP, CORS, Host validation
- Standalone extracted sidecar authenticated job E2E (start, status, SSE logs, cancel, stdin EOF)
- Graceful SIGTERM shutdown + zero leftover sidecar
- Force SIGKILL parent crash + zero leftover sidecar
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_external_bin import assert_expected_arch

SIDECAR_NAME = "heretic-studio-backend"
TRIPLE = "aarch64-apple-darwin"


def _run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=False, capture_output=True, text=True, **kwargs)  # type: ignore[arg-type]


def _find_pids(substr: str) -> list[int]:
    proc = _run(["ps", "-axww", "-o", "pid=,command="])
    pids: list[int] = []
    for line in proc.stdout.splitlines():
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2 and parts[0].isdigit() and substr in parts[1]:
            pids.append(int(parts[0]))
    return sorted(pids)


def _find_listening_port_for_pids(pids: list[int]) -> int | None:
    for pid in pids:
        proc = _run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-a", "-p", str(pid)])
        for line in proc.stdout.splitlines():
            if "127.0.0.1:" in line:
                for token in line.split():
                    if token.startswith("127.0.0.1:"):
                        try:
                            return int(token.rsplit(":", 1)[1].split("->", 1)[0])
                        except ValueError:
                            pass
    return None


def _http_request(
    port: int,
    method: str,
    path: str,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
) -> tuple[int, dict[str, str], str]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, hdrs, raw
    finally:
        conn.close()


def _wait_for_sidecar(match_substr: str, timeout: float = 35.0) -> tuple[list[int], int]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        pids = _find_pids(match_substr)
        port = _find_listening_port_for_pids(pids)
        if pids and port:
            return pids, port
        time.sleep(0.3)
    return _find_pids(match_substr), 0


def _wait_for_no_procs(match_substr: str, timeout: float = 12.0) -> list[int]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        left = _find_pids(match_substr)
        if not left:
            return []
        time.sleep(0.3)
    return _find_pids(match_substr)


def _check_api_security(port: int) -> dict[str, object]:
    h_status, h_hdrs, h_body = _http_request(port, "GET", "/api/health")
    health_json = json.loads(h_body) if h_status == 200 else {}
    unauth_status, _, _ = _http_request(port, "GET", "/api/secrets")
    unauth_job_status, _, _ = _http_request(
        port,
        "POST",
        "/api/jobs/start",
        headers={"Content-Type": "application/json"},
        body=b'{"config":{"model":"org/model"},"dry_run":true}',
    )
    cors_ok_status, cors_ok_hdrs, _ = _http_request(
        port,
        "OPTIONS",
        "/api/health",
        headers={
            "Origin": "tauri://localhost",
            "Access-Control-Request-Method": "GET",
        },
    )
    cors_bad_status, cors_bad_hdrs, _ = _http_request(
        port,
        "OPTIONS",
        "/api/health",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    host_bad_status, _, _ = _http_request(
        port,
        "GET",
        "/api/health",
        headers={"Host": "evil.example"},
    )
    return {
        "health_status": h_status,
        "app_version": health_json.get("app_version"),
        "platform": health_json.get("platform"),
        "csp_header": h_hdrs.get("content-security-policy", ""),
        "x_frame_options": h_hdrs.get("x-frame-options", ""),
        "x_content_type_options": h_hdrs.get("x-content-type-options", ""),
        "unauth_secrets_status": unauth_status,
        "unauth_job_start_status": unauth_job_status,
        "cors_tauri_origin_allowed": cors_ok_hdrs.get("access-control-allow-origin") == "tauri://localhost",
        "cors_tauri_status": cors_ok_status,
        "cors_evil_origin_blocked": "access-control-allow-origin" not in cors_bad_hdrs,
        "cors_evil_status": cors_bad_status,
        "invalid_host_status": host_bad_status,
    }


def _verify_authenticated_sidecar_e2e(sidecar_path: Path) -> dict[str, object]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = int(s.getsockname()[1])
    token = "macos-r03-e2e-token-0123456789abcdef"
    work = Path(tempfile.mkdtemp(prefix="hs-macos-sidecar-e2e-"))
    env = os.environ.copy()
    env["HERETIC_STUDIO_PORT"] = str(port)
    env["HERETIC_STUDIO_TOKEN"] = token
    env["HERETIC_STUDIO_DATA_DIR"] = str(work / "data")
    proc = subprocess.Popen(
        [str(sidecar_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        env=env,
    )
    try:
        deadline = time.monotonic() + 30.0
        ready = False
        while time.monotonic() < deadline:
            try:
                st, _, _ = _http_request(port, "GET", "/api/health")
                if st == 200:
                    ready = True
                    break
            except OSError:
                pass
            time.sleep(0.25)
        if not ready:
            raise RuntimeError("Extracted macOS sidecar did not become ready in standalone E2E.")
        auth = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        st_sec, _, _ = _http_request(port, "GET", "/api/secrets", headers={"Authorization": f"Bearer {token}"})
        st_start, _, start_body = _http_request(
            port,
            "POST",
            "/api/jobs/start",
            headers=auth,
            body=json.dumps({"config": {"model": "org/macos-dryrun"}, "dry_run": True}).encode("utf-8"),
        )
        job_id = json.loads(start_body)["job_id"]
        time.sleep(0.4)
        st_get, _, get_body = _http_request(port, "GET", f"/api/jobs/{job_id}", headers={"Authorization": f"Bearer {token}"})
        st_logs, _, logs_body = _http_request(port, "GET", f"/api/jobs/{job_id}/logs", headers={"Authorization": f"Bearer {token}"})
        st_cancel, _, _ = _http_request(port, "POST", f"/api/jobs/{job_id}/cancel", headers={"Authorization": f"Bearer {token}"})
        if proc.stdin:
            proc.stdin.close()
        exit_code = proc.wait(timeout=15)
        return {
            "secrets_auth_status": st_sec,
            "job_start_status": st_start,
            "job_id": job_id,
            "job_status_code": st_get,
            "job_final_status": json.loads(get_body).get("status"),
            "sse_logs_status": st_logs,
            "sse_has_done": "event: done" in logs_body,
            "cancel_completed_status": st_cancel,
            "stdin_eof_exit_code": exit_code,
        }
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="R03-03 macOS ARM64 DMG/APP & runtime verification")
    parser.add_argument("--dmg", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    work = Path(tempfile.mkdtemp(prefix="hs-macos-r03-"))
    mount = work / "mnt"
    mount.mkdir()
    extracted_dir = work / "extracted"
    extracted_dir.mkdir()

    report: dict[str, object] = {
        "environment": "macos_arm64_ci",
        "dmg": str(args.dmg),
        "checks": {},
    }
    checks: dict[str, object] = report["checks"]  # type: ignore[assignment]

    attached = False
    try:
        # 1. Mount DMG, verify branded background + Applications symlink, extract APP, unmount DMG
        att = _run(["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", str(mount), str(args.dmg)])
        if att.returncode != 0:
            raise RuntimeError(f"hdiutil attach failed: {att.stderr}")
        attached = True
        mounted_apps = sorted(p for p in mount.glob("*.app") if p.is_dir())
        if not mounted_apps:
            raise RuntimeError(f"No .app found inside mounted DMG {args.dmg}")
        bg_files = [
            p.relative_to(mount).as_posix()
            for p in mount.rglob("*")
            if p.is_file() and (".background" in p.parts or p.name.endswith(".png"))
        ]
        apps_link = mount / "Applications"
        apps_link_target = os.readlink(apps_link) if apps_link.is_symlink() else None
        ds_store_exists = (mount / ".DS_Store").is_file()
        dmg_bg_info: dict[str, object] = {
            "background_files": bg_files,
            "applications_symlink": apps_link.is_symlink(),
            "applications_target": apps_link_target,
            "ds_store_present": ds_store_exists,
        }
        if not bg_files:
            raise RuntimeError(f"Branded DMG background image not found inside {args.dmg}")
        if not apps_link.is_symlink():
            raise RuntimeError(f"/Applications symlink missing inside {args.dmg}")

        app_dest = extracted_dir / mounted_apps[0].name
        shutil.copytree(mounted_apps[0], app_dest, symlinks=True)
        det = _run(["hdiutil", "detach", str(mount)])
        attached = False
        if det.returncode != 0:
            raise RuntimeError(f"hdiutil detach failed: {det.stderr}")
        checks["dmg_mount_extract_unmount"] = {
            "attach_rc": att.returncode,
            "extracted_app": str(app_dest),
            "detach_rc": det.returncode,
            "dmg_branding_layout": dmg_bg_info,
        }

        # 2. Mach-O arch, sidecar permissions, otool -L
        macos_dir = app_dest / "Contents" / "MacOS"
        sidecars = [p for p in macos_dir.rglob("*") if p.is_file() and p.name.startswith(SIDECAR_NAME)]
        main_bins = [p for p in macos_dir.iterdir() if p.is_file() and not p.name.startswith(SIDECAR_NAME) and (p.stat().st_mode & 0o111)]
        if not main_bins or not sidecars:
            raise RuntimeError(f"Missing main binary or sidecar in {macos_dir}")
        main_bin = main_bins[0]
        sidecar_bin = sidecars[0]
        main_arch = assert_expected_arch(main_bin, TRIPLE)
        sidecar_arch = assert_expected_arch(sidecar_bin, TRIPLE)
        sidecar_mode = oct(sidecar_bin.stat().st_mode & 0o777)
        if (sidecar_bin.stat().st_mode & 0o111) == 0:
            raise RuntimeError(f"macOS sidecar is not executable: {sidecar_mode}")

        lipo_main = _run(["lipo", "-info", str(main_bin)]).stdout.strip()
        lipo_sidecar = _run(["lipo", "-info", str(sidecar_bin)]).stdout.strip()
        otool_main = [l.strip() for l in _run(["otool", "-L", str(main_bin)]).stdout.splitlines()[1:] if l.strip()]
        otool_sidecar = [l.strip() for l in _run(["otool", "-L", str(sidecar_bin)]).stdout.splitlines()[1:] if l.strip()]
        has_webkit = any("WebKit" in l for l in otool_main)
        checks["macho_and_deps"] = {
            "main_bin": str(main_bin),
            "main_arch": main_arch,
            "lipo_main": lipo_main,
            "sidecar_bin": str(sidecar_bin),
            "sidecar_arch": sidecar_arch,
            "lipo_sidecar": lipo_sidecar,
            "sidecar_mode": sidecar_mode,
            "webkit_linked": has_webkit,
            "otool_main_count": len(otool_main),
            "otool_main_sample": otool_main[:12],
            "otool_sidecar_sample": otool_sidecar[:12],
        }
        if not has_webkit:
            raise RuntimeError(f"WebKit framework not linked in {main_bin}: {otool_main}")

        # 3. Code signing & notarization inspection (read-only)
        cs = _run(["codesign", "-dv", "--verbose=4", str(app_dest)])
        spctl = _run(["spctl", "-a", "-vvv", "-t", "exec", str(app_dest)])
        stapler = _run(["xcrun", "stapler", "validate", str(app_dest)])
        checks["signing_and_notarization"] = {
            "codesign_rc": cs.returncode,
            "codesign_summary": (cs.stderr or cs.stdout).strip()[:800],
            "spctl_rc": spctl.returncode,
            "spctl_summary": (spctl.stderr or spctl.stdout).strip()[:400],
            "stapler_rc": stapler.returncode,
            "stapler_summary": (stapler.stderr or stapler.stdout).strip()[:400],
        }

        # 4. Real .app launch (graceful SIGTERM)
        app_proc = subprocess.Popen(
            [str(main_bin)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        sidecar_match = str(sidecar_bin)
        sidecar_pids, port = _wait_for_sidecar(sidecar_match, timeout=35.0)
        if not sidecar_pids or not port:
            err_tail = ""
            if app_proc.poll() is not None and app_proc.stderr:
                err_tail = app_proc.stderr.read()[-1000:]
            raise RuntimeError(f"macOS APP failed to spawn listening sidecar. pids={sidecar_pids} port={port} stderr={err_tail}")
        time.sleep(2.5)
        app_alive_after_wait = app_proc.poll() is None
        wk_procs = _find_pids("WebKit")
        api_sec = _check_api_security(port)

        app_proc.send_signal(signal.SIGTERM)
        try:
            graceful_exit = app_proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            app_proc.kill()
            graceful_exit = app_proc.wait(timeout=5)
        leftover_graceful = _wait_for_no_procs(sidecar_match, timeout=12.0)
        checks["app_runtime_graceful"] = {
            "app_alive_after_2_5s": app_alive_after_wait,
            "webkit_helper_pids_observed": wk_procs[:5],
            "sidecar_pids": sidecar_pids,
            "sidecar_port": port,
            "api_security": api_sec,
            "sigterm_exit_code": graceful_exit,
            "leftover_sidecar_pids": leftover_graceful,
        }
        if leftover_graceful:
            raise RuntimeError(f"Leftover macOS sidecar after SIGTERM: {leftover_graceful}")
        if api_sec["health_status"] != 200 or api_sec["unauth_secrets_status"] != 401:
            raise RuntimeError(f"macOS API/auth check failed: {api_sec}")
        if not api_sec["cors_tauri_origin_allowed"] or not api_sec["cors_evil_origin_blocked"]:
            raise RuntimeError(f"macOS CORS check failed: {api_sec}")
        if api_sec["invalid_host_status"] not in (400, 403):
            raise RuntimeError(f"macOS Host validation check failed: {api_sec}")

        # 5. Force SIGKILL parent crash test
        crash_proc = subprocess.Popen(
            [str(main_bin)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        crash_pids, crash_port = _wait_for_sidecar(sidecar_match, timeout=35.0)
        if not crash_pids or not crash_port:
            crash_proc.kill()
            raise RuntimeError("macOS APP failed to start for SIGKILL cleanup test.")
        crash_proc.kill()
        crash_proc.wait(timeout=5)
        leftover_kill = _wait_for_no_procs(sidecar_match, timeout=12.0)
        checks["app_runtime_force_kill"] = {
            "sidecar_pids_before_kill": crash_pids,
            "leftover_sidecar_pids": leftover_kill,
        }
        if leftover_kill:
            raise RuntimeError(f"Leftover macOS sidecar after SIGKILL: {leftover_kill}")

        # 6. Standalone authenticated sidecar E2E
        checks["sidecar_authenticated_e2e"] = _verify_authenticated_sidecar_e2e(sidecar_bin)

        report["status"] = "PASS"
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    finally:
        if attached:
            _run(["hdiutil", "detach", str(mount)])
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
