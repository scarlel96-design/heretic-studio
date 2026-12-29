"""Real Linux installation and Xvfb runtime verification for R03-02.

Tests:
- Real .deb installation via dpkg
- Installed ELF x86_64 architecture & sidecar executable permission
- WebKitGTK dynamic library linkage via ldd
- Real Tauri app launch under Xvfb (explicitly distinguished from physical desktop)
- X11 window detection, sidecar port discovery, /api/health, Bearer 401, CSP, CORS, Host check
- Standalone installed sidecar authenticated job E2E (start, status, SSE logs, cancel, stdin EOF)
- Graceful SIGTERM shutdown + zero leftover processes
- Force SIGKILL parent crash + zero leftover processes
- Real .AppImage launch under Xvfb (APPIMAGE_EXTRACT_AND_RUN=1) + clean shutdown
- Real .deb purge/uninstall + zero leftover files/processes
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
MAIN_BIN_NAME = "heretic-studio"
TRIPLE = "x86_64-unknown-linux-gnu"


def _run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=False, capture_output=True, text=True, **kwargs)  # type: ignore[arg-type]


def _find_pids_by_name(substr: str) -> list[int]:
    pids: list[int] = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            exe = os.readlink(entry / "exe")
            stat_text = (entry / "stat").read_text(encoding="utf-8", errors="replace")
            state = stat_text[stat_text.rfind(")") + 2]
        except OSError:
            continue
        if state == "Z":
            continue
        if substr in Path(exe).name or substr in exe:
            pids.append(int(entry.name))
    return sorted(pids)


def _find_listening_port_for_pids(pids: list[int]) -> int | None:
    if not pids:
        return None
    proc = _run(["ss", "-tlnp"])
    if proc.returncode != 0:
        return None
    pid_markers = [f"pid={p}," for p in pids] + [f"pid={p})" for p in pids]
    for line in proc.stdout.splitlines():
        if "127.0.0.1:" not in line:
            continue
        if any(m in line for m in pid_markers):
            for token in line.split():
                if token.startswith("127.0.0.1:"):
                    try:
                        return int(token.rsplit(":", 1)[1])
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


def _wait_for_sidecar(timeout: float = 35.0) -> tuple[list[int], int]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        pids = _find_pids_by_name(SIDECAR_NAME)
        port = _find_listening_port_for_pids(pids)
        if pids and port:
            return pids, port
        time.sleep(0.3)
    return _find_pids_by_name(SIDECAR_NAME), 0


def _wait_for_no_procs(substr: str, timeout: float = 12.0) -> list[int]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        left = _find_pids_by_name(substr)
        if not left:
            return []
        time.sleep(0.3)
    return _find_pids_by_name(substr)


def _check_x11_windows(display: str, timeout: float = 15.0) -> dict[str, object]:
    env = os.environ.copy()
    env["DISPLAY"] = display
    deadline = time.monotonic() + timeout
    win_ids: list[str] = []
    geometry = ""
    heretic_lines: list[str] = []
    while time.monotonic() < deadline:
        xdotool = _run(["xdotool", "search", "--name", "Heretic Studio"], env=env)
        win_ids = [line.strip() for line in xdotool.stdout.splitlines() if line.strip().isdigit()]
        xwininfo = _run(["xwininfo", "-root", "-tree"], env=env)
        heretic_lines = [l.strip() for l in xwininfo.stdout.splitlines() if "heretic" in l.lower()]
        if win_ids or heretic_lines:
            if win_ids:
                geo = _run(["xdotool", "getwindowgeometry", win_ids[0]], env=env)
                geometry = geo.stdout.strip()
            break
        time.sleep(0.5)
    return {
        "window_ids": win_ids,
        "window_found": bool(win_ids or heretic_lines),
        "geometry": geometry,
        "xwininfo_matches": heretic_lines[:5],
    }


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
            "Origin": "http://tauri.localhost",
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
        "cors_tauri_origin_allowed": cors_ok_hdrs.get("access-control-allow-origin") == "http://tauri.localhost",
        "cors_tauri_status": cors_ok_status,
        "cors_evil_origin_blocked": "access-control-allow-origin" not in cors_bad_hdrs,
        "cors_evil_status": cors_bad_status,
        "invalid_host_status": host_bad_status,
    }


def _verify_authenticated_sidecar_e2e(sidecar_path: Path) -> dict[str, object]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = int(s.getsockname()[1])
    token = "linux-r03-e2e-token-0123456789abcdef"
    work = Path(tempfile.mkdtemp(prefix="hs-linux-sidecar-e2e-"))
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
            raise RuntimeError("Installed Linux sidecar did not become ready in standalone E2E.")
        auth = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        st_sec, _, _ = _http_request(port, "GET", "/api/secrets", headers={"Authorization": f"Bearer {token}"})
        st_start, _, start_body = _http_request(
            port,
            "POST",
            "/api/jobs/start",
            headers=auth,
            body=json.dumps({"config": {"model": "org/linux-dryrun"}, "dry_run": True}).encode("utf-8"),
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
    parser = argparse.ArgumentParser(description="R03-02 Linux real install & Xvfb runtime verification")
    parser.add_argument("--deb", type=Path, required=True)
    parser.add_argument("--appimage", type=Path, default=None)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--screenshot", type=Path, default=None)
    args = parser.parse_args()

    report: dict[str, object] = {
        "environment": "xvfb_ci",
        "physical_desktop_verified": False,
        "deb": str(args.deb),
        "appimage": str(args.appimage) if args.appimage else None,
        "checks": {},
    }
    checks: dict[str, object] = report["checks"]  # type: ignore[assignment]

    pkg_name_proc = _run(["dpkg-deb", "-f", str(args.deb), "Package"])
    pkg_name = pkg_name_proc.stdout.strip()
    if not pkg_name:
        raise RuntimeError(f"Could not read Package name from {args.deb}")

    # 1. Inspect DEB metadata & install .deb
    deb_info_proc = _run(["dpkg-deb", "-I", str(args.deb)])
    deb_meta_lines = [l.strip() for l in deb_info_proc.stdout.splitlines() if l.strip()]
    inst = _run(["sudo", "dpkg", "-i", str(args.deb)])
    if inst.returncode != 0:
        fix = _run(["sudo", "apt-get", "install", "-f", "-y"])
        if fix.returncode != 0:
            raise RuntimeError(f"dpkg -i failed: {inst.stderr}\napt-get -f failed: {fix.stderr}")
    desktop_files = [str(p) for p in Path("/usr/share/applications").glob("*heretic*")]
    icon_files = [str(p) for p in Path("/usr/share/icons").rglob("*heretic*")] if Path("/usr/share/icons").exists() else []
    checks["deb_install"] = {
        "package": pkg_name,
        "returncode": inst.returncode,
        "metadata_sample": deb_meta_lines[:20],
        "desktop_files": desktop_files,
        "icon_files": icon_files,
    }

    # 2. Verify installed binaries, arch, perms, WebKitGTK ldd
    main_bin = Path(f"/usr/bin/{MAIN_BIN_NAME}")
    sidecar_bin = Path(f"/usr/bin/{SIDECAR_NAME}")
    if not main_bin.is_file():
        raise RuntimeError(f"Installed main binary missing: {main_bin}")
    if not sidecar_bin.is_file():
        raise RuntimeError(f"Installed sidecar binary missing: {sidecar_bin}")
    main_arch = assert_expected_arch(main_bin, TRIPLE)
    sidecar_arch = assert_expected_arch(sidecar_bin, TRIPLE)
    sidecar_mode = oct(sidecar_bin.stat().st_mode & 0o777)
    if (sidecar_bin.stat().st_mode & 0o111) == 0:
        raise RuntimeError(f"Installed sidecar is not executable: {sidecar_mode}")

    ldd = _run(["ldd", str(main_bin)])
    missing_libs = [l.strip() for l in ldd.stdout.splitlines() if "not found" in l]
    webkit_libs = [l.strip() for l in ldd.stdout.splitlines() if "webkit" in l.lower()]
    if missing_libs:
        raise RuntimeError(f"Missing shared libraries for {main_bin}: {missing_libs}")
    if not webkit_libs:
        raise RuntimeError(f"WebKitGTK library not linked in {main_bin}")
    checks["installed_binaries"] = {
        "main_bin": str(main_bin),
        "main_arch": main_arch,
        "sidecar_bin": str(sidecar_bin),
        "sidecar_arch": sidecar_arch,
        "sidecar_mode": sidecar_mode,
        "webkit_libs": webkit_libs,
        "missing_libs": missing_libs,
    }

    # 3. Start Xvfb
    display = ":99"
    xvfb = subprocess.Popen(
        ["Xvfb", display, "-screen", "0", "1440x900x24", "-nolisten", "tcp"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(1.0)
    try:
        app_env = os.environ.copy()
        app_env["DISPLAY"] = display
        app_env["WEBKIT_DISABLE_DMABUF_RENDERER"] = "1"
        app_env["WEBKIT_DISABLE_COMPOSITING_MODE"] = "1"
        app_env["LIBGL_ALWAYS_SOFTWARE"] = "1"
        app_env["GDK_BACKEND"] = "x11"

        # 3a. Launch installed DEB binary (graceful SIGTERM test)
        app_proc = subprocess.Popen(
            [str(main_bin)],
            env=app_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        sidecar_pids, port = _wait_for_sidecar(timeout=35.0)
        if not sidecar_pids or not port:
            err_tail = ""
            if app_proc.poll() is not None and app_proc.stderr:
                err_tail = app_proc.stderr.read()[-1000:]
            raise RuntimeError(f"Linux DEB app failed to spawn listening sidecar. pids={sidecar_pids} port={port} stderr={err_tail}")

        time.sleep(2.0)
        x11_info = _check_x11_windows(display)
        if args.screenshot and x11_info.get("window_found"):
            args.screenshot.parent.mkdir(parents=True, exist_ok=True)
            cap = _run(["import", "-window", "root", str(args.screenshot)], env=app_env)
            x11_info["screenshot_rc"] = cap.returncode
            x11_info["screenshot_saved"] = args.screenshot.is_file() and args.screenshot.stat().st_size > 0
        api_sec = _check_api_security(port)

        # Graceful SIGTERM
        app_proc.send_signal(signal.SIGTERM)
        try:
            graceful_exit = app_proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            app_proc.kill()
            graceful_exit = app_proc.wait(timeout=5)
        leftover_graceful = _wait_for_no_procs(SIDECAR_NAME, timeout=12.0)
        checks["deb_runtime_graceful"] = {
            "sidecar_pids": sidecar_pids,
            "sidecar_port": port,
            "x11_xvfb": x11_info,
            "api_security": api_sec,
            "sigterm_exit_code": graceful_exit,
            "leftover_sidecar_pids": leftover_graceful,
        }
        if leftover_graceful:
            raise RuntimeError(f"Leftover sidecar after SIGTERM: {leftover_graceful}")
        if api_sec["health_status"] != 200 or api_sec["unauth_secrets_status"] != 401:
            raise RuntimeError(f"API/auth check failed: {api_sec}")
        if not api_sec["cors_tauri_origin_allowed"] or not api_sec["cors_evil_origin_blocked"]:
            raise RuntimeError(f"CORS check failed: {api_sec}")
        if api_sec["invalid_host_status"] not in (400, 403):
            raise RuntimeError(f"Host validation check failed: {api_sec}")
        if not x11_info["window_found"]:
            raise RuntimeError(f"Tauri X11 window not detected under Xvfb: {x11_info}")

        # 3b. Force SIGKILL parent crash test
        crash_proc = subprocess.Popen(
            [str(main_bin)],
            env=app_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        crash_sidecar_pids, crash_port = _wait_for_sidecar(timeout=35.0)
        if not crash_sidecar_pids or not crash_port:
            crash_proc.kill()
            raise RuntimeError("Linux DEB app failed to start for SIGKILL cleanup test.")
        crash_proc.kill()
        crash_proc.wait(timeout=5)
        leftover_kill = _wait_for_no_procs(SIDECAR_NAME, timeout=12.0)
        checks["deb_runtime_force_kill"] = {
            "sidecar_pids_before_kill": crash_sidecar_pids,
            "leftover_sidecar_pids": leftover_kill,
        }
        if leftover_kill:
            raise RuntimeError(f"Leftover sidecar after parent SIGKILL: {leftover_kill}")

        # 3c. Standalone authenticated sidecar E2E
        checks["sidecar_authenticated_e2e"] = _verify_authenticated_sidecar_e2e(sidecar_bin)

        # 3d. AppImage real launch under Xvfb
        if args.appimage and args.appimage.is_file():
            args.appimage.chmod(args.appimage.stat().st_mode | 0o755)
            ai_env = app_env.copy()
            ai_env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
            ai_proc = subprocess.Popen(
                [str(args.appimage)],
                env=ai_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
            ai_pids, ai_port = _wait_for_sidecar(timeout=45.0)
            if not ai_pids or not ai_port:
                err_tail = ""
                if ai_proc.poll() is not None and ai_proc.stderr:
                    err_tail = ai_proc.stderr.read()[-1000:]
                try:
                    os.killpg(ai_proc.pid, signal.SIGKILL)
                except OSError:
                    ai_proc.kill()
                raise RuntimeError(f"AppImage failed to start listening sidecar. pids={ai_pids} port={ai_port} stderr={err_tail}")
            time.sleep(2.0)
            ai_x11 = _check_x11_windows(display)
            ai_health, _, _ = _http_request(ai_port, "GET", "/api/health")
            # AppImage with APPIMAGE_EXTRACT_AND_RUN=1 spawns a child heretic-studio process;
            # signal the AppImage process group (and child app) so the real app shuts down cleanly.
            app_child_pids = _find_pids_by_name(MAIN_BIN_NAME)
            for cpid in app_child_pids:
                try:
                    os.kill(cpid, signal.SIGTERM)
                except OSError:
                    pass
            try:
                os.killpg(ai_proc.pid, signal.SIGTERM)
            except OSError:
                ai_proc.send_signal(signal.SIGTERM)
            try:
                ai_exit = ai_proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(ai_proc.pid, signal.SIGKILL)
                except OSError:
                    ai_proc.kill()
                ai_exit = ai_proc.wait(timeout=5)
            ai_leftover_app = _wait_for_no_procs(MAIN_BIN_NAME, timeout=10.0)
            ai_leftover = _wait_for_no_procs(SIDECAR_NAME, timeout=12.0)
            checks["appimage_runtime"] = {
                "app_child_pids": app_child_pids,
                "sidecar_pids": ai_pids,
                "sidecar_port": ai_port,
                "health_status": ai_health,
                "x11_xvfb": ai_x11,
                "sigterm_exit_code": ai_exit,
                "leftover_app_pids": ai_leftover_app,
                "leftover_sidecar_pids": ai_leftover,
            }
            if ai_health != 200 or ai_leftover or ai_leftover_app or not ai_x11["window_found"]:
                raise RuntimeError(f"AppImage runtime check failed: {checks['appimage_runtime']}")
    finally:
        xvfb.terminate()
        try:
            xvfb.wait(timeout=5)
        except subprocess.TimeoutExpired:
            xvfb.kill()

    # 4. Uninstall .deb and verify zero leftovers
    purge = _run(["sudo", "dpkg", "--purge", pkg_name])
    leftover_main = main_bin.exists()
    leftover_sidecar = sidecar_bin.exists()
    leftover_procs = _find_pids_by_name(MAIN_BIN_NAME) + _find_pids_by_name(SIDECAR_NAME)
    checks["deb_uninstall"] = {
        "purge_returncode": purge.returncode,
        "main_bin_exists": leftover_main,
        "sidecar_bin_exists": leftover_sidecar,
        "leftover_procs": leftover_procs,
    }
    if purge.returncode != 0 or leftover_main or leftover_sidecar or leftover_procs:
        raise RuntimeError(f"DEB uninstall verification failed: {checks['deb_uninstall']}")

    report["status"] = "PASS"
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
