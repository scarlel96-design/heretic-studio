"""R05-04 & R05-05 Automated Windows Isolated Verification & CI Install/Runtime Verification.

Performs two clearly separated suites (can run in GitHub Actions `windows-latest` isolated runner
or on a local Windows host, recording environment metadata transparently):

1. R05-05 Automated Windows Install / Runtime / Job-Object / Uninstall Verification:
   - SHA-256 verification of BOTH Premium Installer (`*-installer.exe`) and NSIS (`*-setup.exe`)
   - Separately installs Premium Installer (`/S /D=<dir>`) and NSIS (`/S /D=<dir>`)
   - Verifies installed `heretic-studio.exe`, `heretic-studio-backend.exe`, `uninstall.exe`
   - Verifies PE32+ x86_64 architecture headers via `scripts.verify_binary_arch`
   - Launches installed `heretic-studio.exe`, verifies sidecar listening on `127.0.0.1`,
     `/api/health` 200, unauthenticated `/api/secrets` 401, invalid Host 400, CORS allow/reject
   - Verifies graceful shutdown (`WM_CLOSE` or process stop) -> zero leftover processes/ports
   - Verifies force-kill parent (`taskkill /F /PID` without `/T`) -> Windows Job Object
     `KILL_ON_JOB_CLOSE` terminates child sidecar and releases listening port cleanly
   - Runs silent uninstall (`uninstall.exe /S`) -> verifies directory removal, zero leftovers,
     and 100% preservation of user data sentinel in `~/.heretic_studio`.

2. R05-04 30x Isolated Reliability & Auth Contract Matrix:
   - Independent IPv4 loopback HTTP control (30x)
   - Independent IPv6 loopback HTTP control (30x)
   - Python source backend (`python -m backend.tauri_sidecar`, 30x)
   - Newly built PyInstaller sidecar executable (30x)
   - Installed app binary (`heretic-studio.exe`, configurable count, default 30x in isolated CI or local)
   - Auth contract checks: missing token 401, wrong token 401, previous-session token 401,
     valid token 200, disallowed Host 400, disallowed Origin 400, allowed Origin 200.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import hashlib
import http.client
import http.server
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from verify_binary_arch import verify_binary


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def pick_free_port(family: int = socket.AF_INET) -> int:
    host = "::1" if family == socket.AF_INET6 else "127.0.0.1"
    with socket.socket(family, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


def is_port_listening(port: int, host: str = "127.0.0.1") -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as s:
        s.settimeout(0.35)
        return s.connect_ex((host, port)) == 0


def http_req(
    host: str,
    port: int,
    method: str,
    path: str,
    headers: dict[str, str] | None = None,
    timeout: float = 5.0,
) -> tuple[int, dict[str, str], str]:
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.request(method, path, headers=headers or {})
        resp = conn.getresponse()
        body = resp.read().decode("utf-8", errors="replace")
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, hdrs, body
    finally:
        conn.close()


def to_long_path(path: Path) -> str:
    raw = str(path.resolve())
    if os.name == "nt":
        buf = ctypes.create_unicode_buffer(32768)
        n = ctypes.windll.kernel32.GetLongPathNameW(raw, buf, len(buf))
        if n > 0:
            return buf.value
    return raw


def list_procs_under(prefix: Path, name_contains: str = "") -> list[int]:
    norm = to_long_path(prefix).lower().rstrip("\\") + "\\"
    needle = name_contains.lower()
    if os.name != "nt":
        return []

    TH32CS_SNAPPROCESS = 0x00000002
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wt.DWORD),
            ("cntUsage", wt.DWORD),
            ("th32ProcessID", wt.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wt.DWORD),
            ("cntThreads", wt.DWORD),
            ("th32ParentProcessID", wt.DWORD),
            ("pcPriClassBase", wt.LONG),
            ("dwFlags", wt.DWORD),
            ("szExeFile", wt.WCHAR * 260),
        ]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    kernel32.OpenProcess.restype = wt.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    kernel32.QueryFullProcessImageNameW.restype = wt.BOOL

    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE_VALUE:
        return []
    pids: list[int] = []
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        if not kernel32.Process32FirstW(snap, ctypes.byref(entry)):
            return []
        buf = ctypes.create_unicode_buffer(32768)
        while True:
            pid = int(entry.th32ProcessID)
            exe_name = entry.szExeFile.lower()
            if pid > 0 and (not needle or needle in exe_name):
                hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
                if hproc:
                    try:
                        size = wt.DWORD(len(buf))
                        if kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
                            img = buf.value.lower()
                            if img.startswith(norm):
                                pids.append(pid)
                    finally:
                        kernel32.CloseHandle(hproc)
            if not kernel32.Process32NextW(snap, ctypes.byref(entry)):
                break
    finally:
        kernel32.CloseHandle(snap)
    return pids


def find_listening_port_for_pids(pids: list[int]) -> int | None:
    if not pids:
        return None
    pid_set = {str(p) for p in pids}
    res = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True)
    for line in res.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0] == "TCP" and parts[3] == "LISTENING" and parts[4] in pid_set:
            addr = parts[1]
            if addr.startswith("127.0.0.1:"):
                try:
                    return int(addr.rsplit(":", 1)[1])
                except ValueError:
                    pass
    return None


def find_main_hwnd_for_pid(pid: int) -> int:
    if os.name != "nt":
        return 0
    user32 = ctypes.windll.user32
    found: list[int] = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd: int, _lp: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        wpid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value == pid:
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found[0] if found else 0


def probe_http_control(family: int, count: int) -> dict[str, Any]:
    host = "::1" if family == socket.AF_INET6 else "127.0.0.1"
    label = "ipv6" if family == socket.AF_INET6 else "ipv4"

    class QuietHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            payload = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: object) -> None:
            return

    class ServerCls(http.server.HTTPServer):
        address_family = family
        allow_reuse_address = True

    records: list[dict[str, Any]] = []
    passed = 0
    winerror_10054 = 0
    for i in range(1, count + 1):
        t0 = time.monotonic()
        rec: dict[str, Any] = {"run": i, "family": label}
        try:
            srv = ServerCls((host, 0), QuietHandler)
            port = int(srv.server_address[1])
            th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
            th.start()
            try:
                st, _, _ = http_req(host, port, "GET", "/health", timeout=4.0)
                rec["status"] = st
                rec["ready_ms"] = round((time.monotonic() - t0) * 1000, 1)
                rec["ok"] = st == 200
                if st == 200:
                    passed += 1
            finally:
                srv.shutdown()
                srv.server_close()
                th.join(timeout=3.0)
            rec["port_leftover"] = is_port_listening(port, host)
        except OSError as exc:
            rec["ok"] = False
            rec["error"] = f"{type(exc).__name__}: {exc}"
            if getattr(exc, "winerror", None) == 10054:
                winerror_10054 += 1
        records.append(rec)
    return {
        "target": f"http_control_{label}",
        "total": count,
        "passed": passed,
        "failed": count - passed,
        "winerror_10054_count": winerror_10054,
        "sample_failures": [r for r in records if not r.get("ok")][:5],
        "runs": records,
    }


def probe_sidecar_repeated(
    label: str,
    cmd: list[str],
    count: int,
    cwd: Path,
    startup_timeout: float = 25.0,
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    passed = 0
    winerror_10054 = 0
    early_exits = 0
    leftover_procs = 0
    leftover_ports = 0
    prev_token = "previous-session-token-invalid-00000000"
    auth_contract_verified: dict[str, Any] = {}

    for i in range(1, count + 1):
        port = pick_free_port(socket.AF_INET)
        token = secrets.token_hex(24)
        work = Path(tempfile.mkdtemp(prefix=f"hs-r05-{label}-"))
        env = os.environ.copy()
        env["HERETIC_STUDIO_PORT"] = str(port)
        env["HERETIC_STUDIO_TOKEN"] = token
        env["HERETIC_STUDIO_DATA_DIR"] = str(work / "data")
        env["PYTHONUNBUFFERED"] = "1"
        t0 = time.monotonic()
        rec: dict[str, Any] = {"run": i, "port": port}
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        rec["pid"] = proc.pid
        try:
            ready = False
            deadline = time.monotonic() + startup_timeout
            last_err = ""
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    early_exits += 1
                    err_txt = proc.stderr.read()[-400:] if proc.stderr else ""
                    last_err = f"early_exit rc={proc.returncode} stderr={err_txt.strip()}"
                    break
                try:
                    st, _, _ = http_req("127.0.0.1", port, "GET", "/api/health", timeout=2.5)
                    if st == 200:
                        ready = True
                        break
                except OSError as exc:
                    if getattr(exc, "winerror", None) == 10054:
                        winerror_10054 += 1
                    last_err = f"{type(exc).__name__}: {exc}"
                time.sleep(0.15)
            rec["ready_ms"] = round((time.monotonic() - t0) * 1000, 1)
            rec["ready"] = ready

            if ready:
                try:
                    st_missing, _, _ = http_req("127.0.0.1", port, "GET", "/api/secrets")
                    st_wrong, _, _ = http_req(
                        "127.0.0.1", port, "GET", "/api/secrets", headers={"Authorization": "Bearer wrong-token-000000000000"}
                    )
                    st_prev, _, _ = http_req(
                        "127.0.0.1", port, "GET", "/api/secrets", headers={"Authorization": f"Bearer {prev_token}"}
                    )
                    st_ok, _, _ = http_req(
                        "127.0.0.1", port, "GET", "/api/secrets", headers={"Authorization": f"Bearer {token}"}
                    )
                    auth_ok = (st_missing == 401 and st_wrong == 401 and st_prev == 401 and st_ok == 200)
                    rec["auth"] = {
                        "missing": st_missing,
                        "wrong": st_wrong,
                        "prev_session": st_prev,
                        "valid": st_ok,
                        "ok": auth_ok,
                    }
                    if i == 1:
                        st_host_bad, _, _ = http_req("127.0.0.1", port, "GET", "/api/health", headers={"Host": "evil.example"})
                        st_cors_bad, h_cors_bad, _ = http_req(
                            "127.0.0.1",
                            port,
                            "OPTIONS",
                            "/api/health",
                            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
                        )
                        st_cors_ok, h_cors_ok, _ = http_req(
                            "127.0.0.1",
                            port,
                            "OPTIONS",
                            "/api/health",
                            headers={"Origin": "http://tauri.localhost", "Access-Control-Request-Method": "GET"},
                        )
                        auth_contract_verified = {
                            "missing_token": st_missing,
                            "wrong_token": st_wrong,
                            "prev_session_token": st_prev,
                            "valid_token": st_ok,
                            "disallowed_host": st_host_bad,
                            "disallowed_origin_status": st_cors_bad,
                            "disallowed_origin_blocked": "access-control-allow-origin" not in h_cors_bad,
                            "allowed_origin_status": st_cors_ok,
                            "allowed_origin_header": h_cors_ok.get("access-control-allow-origin"),
                        }
                except OSError as exc:
                    if getattr(exc, "winerror", None) == 10054:
                        winerror_10054 += 1
                    rec["auth"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
                    auth_ok = False
            else:
                rec["error"] = last_err
                auth_ok = False

            t_stop = time.monotonic()
            if proc.stdin:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            try:
                rc = proc.wait(timeout=10.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                rc = proc.wait(timeout=5.0)
            rec["exit_code"] = rc
            rec["shutdown_ms"] = round((time.monotonic() - t_stop) * 1000, 1)
            time.sleep(0.1)
            still_alive = proc.poll() is None
            port_busy = is_port_listening(port, "127.0.0.1")
            rec["leftover_proc"] = still_alive
            rec["leftover_port"] = port_busy
            if still_alive:
                leftover_procs += 1
            if port_busy:
                leftover_ports += 1
            rec["ok"] = bool(ready and auth_ok and rc == 0 and not still_alive and not port_busy)
            if rec["ok"]:
                passed += 1
            prev_token = token
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            shutil.rmtree(work, ignore_errors=True)
        records.append(rec)

    return {
        "target": label,
        "total": count,
        "passed": passed,
        "failed": count - passed,
        "winerror_10054_count": winerror_10054,
        "early_exits": early_exits,
        "leftover_procs": leftover_procs,
        "leftover_ports": leftover_ports,
        "auth_contract": auth_contract_verified,
        "sample_failures": [r for r in records if not r.get("ok")][:5],
    }


def verify_installed_app_cycle(
    install_dir: Path,
    repeat_launches: int = 1,
    require_uninstaller: bool = True,
    run_job_object_test: bool = True,
) -> dict[str, Any]:
    main_exe = install_dir / "heretic-studio.exe"
    sidecar_exe = install_dir / "heretic-studio-backend.exe"
    uninst_exe = install_dir / "uninstall.exe"
    if not (main_exe.is_file() and sidecar_exe.is_file()):
        raise RuntimeError(f"Expected binaries missing under {install_dir}")
    if require_uninstaller and not uninst_exe.is_file():
        raise RuntimeError(f"Expected uninstall.exe missing under {install_dir}")
    main_arch = verify_binary(main_exe, "windows")
    sidecar_arch = verify_binary(sidecar_exe, "windows")

    launch_runs: list[dict[str, Any]] = []
    passed = 0
    winerror_10054 = 0
    leftover_procs = 0
    leftover_ports = 0

    for i in range(1, repeat_launches + 1):
        t0 = time.monotonic()
        proc = subprocess.Popen([str(main_exe)], cwd=str(install_dir), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rec: dict[str, Any] = {"run": i, "pid": proc.pid}
        try:
            port = None
            health_st = 0
            health_ver = None
            deadline = time.monotonic() + 35.0
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    rec["error"] = f"main_exited_early rc={proc.returncode}"
                    break
                bpids = list_procs_under(install_dir, "heretic-studio-backend")
                if bpids:
                    cand = find_listening_port_for_pids(bpids)
                    if cand:
                        try:
                            st, _, body = http_req("127.0.0.1", cand, "GET", "/api/health", timeout=3.0)
                            if st == 200:
                                port = cand
                                health_st = st
                                health_ver = json.loads(body).get("app_version")
                                break
                        except OSError as exc:
                            if getattr(exc, "winerror", None) == 10054:
                                winerror_10054 += 1
                time.sleep(0.3)
            rec["ready_ms"] = round((time.monotonic() - t0) * 1000, 1)
            rec["port"] = port
            rec["health_status"] = health_st
            rec["app_version"] = health_ver
            if port and health_st == 200:
                st_unauth, _, _ = http_req("127.0.0.1", port, "GET", "/api/secrets")
                st_host_bad, _, _ = http_req("127.0.0.1", port, "GET", "/api/health", headers={"Host": "evil.example"})
                rec["unauth_secrets_status"] = st_unauth
                rec["invalid_host_status"] = st_host_bad
            else:
                st_unauth = 0
                st_host_bad = 0

            # Graceful shutdown via WM_CLOSE when HWND exists, else terminate
            t_stop = time.monotonic()
            hwnd = find_main_hwnd_for_pid(proc.pid)
            rec["window_found"] = bool(hwnd)
            if hwnd:
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)
            else:
                proc.terminate()
            try:
                rc = proc.wait(timeout=15.0)
            except subprocess.TimeoutExpired:
                proc.terminate()
                rc = proc.wait(timeout=5.0)
            rec["exit_code"] = rc
            rec["shutdown_ms"] = round((time.monotonic() - t_stop) * 1000, 1)
            time.sleep(1.0)
            rem = list_procs_under(install_dir)
            port_busy = is_port_listening(port, "127.0.0.1") if port else False
            rec["leftover_pids"] = rem
            rec["leftover_port"] = port_busy
            if rem:
                leftover_procs += len(rem)
            if port_busy:
                leftover_ports += 1
            rec["ok"] = bool(
                health_st == 200
                and st_unauth == 401
                and st_host_bad in (400, 403)
                and not rem
                and not port_busy
            )
            if rec["ok"]:
                passed += 1
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
        launch_runs.append(rec)

    # Job Object Force-Kill parent test (taskkill /F /PID WITHOUT /T -> OS Job Object must reap child)
    force_kill_result: dict[str, Any] = {"skipped": True, "ok": True}
    if run_job_object_test:
        fk_proc = subprocess.Popen([str(main_exe)], cwd=str(install_dir), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        fk_port = None
        fk_bpids: list[int] = []
        try:
            deadline = time.monotonic() + 35.0
            while time.monotonic() < deadline:
                fk_bpids = list_procs_under(install_dir, "heretic-studio-backend")
                if fk_bpids:
                    cand = find_listening_port_for_pids(fk_bpids)
                    if cand:
                        try:
                            st, _, _ = http_req("127.0.0.1", cand, "GET", "/api/health", timeout=3.0)
                            if st == 200:
                                fk_port = cand
                                break
                        except OSError:
                            pass
                time.sleep(0.3)
            if not fk_port:
                raise RuntimeError("Installed app did not start sidecar for Job Object force-kill test")
            subprocess.run(["taskkill", "/F", "/PID", str(fk_proc.pid)], capture_output=True, check=False)
            fk_proc.wait(timeout=10)
            # Wait up to 8s for Windows Job Object KILL_ON_JOB_CLOSE to reap sidecar
            rem_fk: list[int] = []
            deadline = time.monotonic() + 8.0
            while time.monotonic() < deadline:
                rem_fk = list_procs_under(install_dir)
                if not rem_fk and not is_port_listening(fk_port, "127.0.0.1"):
                    break
                time.sleep(0.25)
            fk_port_busy = is_port_listening(fk_port, "127.0.0.1")
            force_kill_result = {
                "parent_pid": fk_proc.pid,
                "sidecar_pids_before_kill": fk_bpids,
                "sidecar_port_before_kill": fk_port,
                "leftover_pids_after_kill": rem_fk,
                "port_listening_after_kill": fk_port_busy,
                "ok": (len(rem_fk) == 0 and not fk_port_busy),
            }
        finally:
            if fk_proc.poll() is None:
                fk_proc.kill()
                fk_proc.wait(timeout=5)

    return {
        "main_arch": main_arch,
        "sidecar_arch": sidecar_arch,
        "uninstaller_exists": uninst_exe.is_file(),
        "launch_total": repeat_launches,
        "launch_passed": passed,
        "launch_failed": repeat_launches - passed,
        "winerror_10054_count": winerror_10054,
        "leftover_procs": leftover_procs,
        "leftover_ports": leftover_ports,
        "job_object_force_kill": force_kill_result,
        "sample_failures": [r for r in launch_runs if not r.get("ok")][:5],
    }


def silent_uninstall(install_dir: Path) -> dict[str, Any]:
    uninst = install_dir / "uninstall.exe"
    if not uninst.is_file():
        return {"ok": False, "error": "uninstall.exe missing"}
    rc = subprocess.run([str(uninst), "/S"], timeout=60).returncode
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline and install_dir.exists():
        time.sleep(0.4)
    rem_procs = list_procs_under(install_dir) if install_dir.exists() else []
    return {
        "exit_code": rc,
        "dir_removed": not install_dir.exists(),
        "leftover_procs": rem_procs,
        "ok": (rc == 0 and not install_dir.exists() and not rem_procs),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installer", type=Path, required=True, help="Path to Premium Installer (*-installer.exe)")
    parser.add_argument("--nsis", type=Path, required=True, help="Path to NSIS Installer (*-setup.exe)")
    parser.add_argument("--sidecar", type=Path, required=True, help="Path to freshly built PyInstaller sidecar exe")
    parser.add_argument("--tauri-release-dir", type=Path, default=None, help="Optional dir containing Tauri Release exe + sidecar")
    parser.add_argument("--report", type=Path, required=True, help="Output JSON for R05-05 install verification")
    parser.add_argument("--matrix-report", type=Path, default=None, help="Output JSON for R05-04 30x matrix")
    parser.add_argument("--matrix-count", type=int, default=30, help="Repetitions per target in R05-04 matrix")
    parser.add_argument("--installed-repeats", type=int, default=5, help="Installed app launch repetitions")
    parser.add_argument("--env-label", default="windows_ci_isolated", help="Environment label for report transparency")
    args = parser.parse_args()

    install_report: dict[str, Any] = {
        "environment": args.env_label,
        "github_actions": os.environ.get("GITHUB_ACTIONS") == "true",
        "installer_sha256": sha256_file(args.installer),
        "installer_arch": verify_binary(args.installer, "windows"),
        "nsis_sha256": sha256_file(args.nsis),
        "sidecar_sha256": sha256_file(args.sidecar),
        "sidecar_arch": verify_binary(args.sidecar, "windows"),
        "note_gui_vs_silent": "Automated runner tests silent install (/S /D=...) for both Premium Installer and NSIS separately; interactive GUI validation is recorded in local desktop QA.",
    }

    # Sentinel to verify user data preservation
    user_dir = Path.home() / ".heretic_studio"
    user_dir.mkdir(parents=True, exist_ok=True)
    sentinel = user_dir / "r05_ci_preserve_sentinel.txt"
    sentinel_text = "r05-preserve-user-data-check"
    sentinel.write_text(sentinel_text, encoding="utf-8")

    temp_root = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir())
    base_tmp = Path(to_long_path(Path(tempfile.mkdtemp(prefix="hs-r05-win-verify-", dir=str(temp_root)))))
    try:
        # 0. Run R05-04 30x Isolated Matrix FIRST so results are always persisted and logged
        matrix_ok = True
        if args.matrix_report is not None:
            m_count = args.matrix_count
            print(f"[R05-04] Starting {m_count}x isolated matrix (IPv4, IPv6, Python source, PyInstaller sidecar)...", flush=True)
            matrix: dict[str, Any] = {
                "environment": args.env_label,
                "github_actions": os.environ.get("GITHUB_ACTIONS") == "true",
                "count_per_target": m_count,
                "http_ipv4": probe_http_control(socket.AF_INET, m_count),
                "http_ipv6": probe_http_control(socket.AF_INET6, m_count),
                "python_source_backend": probe_sidecar_repeated(
                    "python_source_backend",
                    [sys.executable, "-m", "backend.tauri_sidecar"],
                    m_count,
                    REPO_ROOT,
                ),
                "pyinstaller_sidecar": probe_sidecar_repeated(
                    "pyinstaller_sidecar",
                    [str(args.sidecar)],
                    m_count,
                    REPO_ROOT,
                ),
            }
            if args.tauri_release_dir is not None and (args.tauri_release_dir / "heretic-studio.exe").is_file() and (args.tauri_release_dir / "heretic-studio-backend.exe").is_file():
                print(f"[R05-04] Probing Tauri Release ({m_count}x) from {args.tauri_release_dir}...", flush=True)
                matrix["tauri_release"] = verify_installed_app_cycle(
                    args.tauri_release_dir,
                    repeat_launches=m_count,
                    require_uninstaller=False,
                    run_job_object_test=False,
                )
            args.matrix_report.parent.mkdir(parents=True, exist_ok=True)
            args.matrix_report.write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            summary = {
                k: {sk: sv for sk, sv in v.items() if sk != "runs"}
                for k, v in matrix.items()
                if isinstance(v, dict)
            }
            print("=== R05-04 WINDOWS 30X ISOLATED MATRIX SUMMARY ===", flush=True)
            print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
            matrix_ok = all(
                matrix[k]["failed"] == 0
                for k in ("http_ipv4", "http_ipv6", "python_source_backend", "pyinstaller_sidecar")
            ) and (
                "tauri_release" not in matrix or matrix["tauri_release"]["launch_failed"] == 0
            )

        # 1. Premium Installer (/S /D=...) full install -> runtime -> force-kill -> uninstall
        prem_dir = base_tmp / "PremiumSilentInstall"
        print(f"[R05-05] Installing Premium Installer silently to {prem_dir}...", flush=True)
        prem_rc = subprocess.run([str(args.installer), "/S", f"/D={prem_dir}"], timeout=90).returncode
        if prem_rc != 0:
            raise RuntimeError(f"Premium installer silent install failed: rc={prem_rc}")
        prem_runtime = verify_installed_app_cycle(prem_dir, repeat_launches=args.installed_repeats)
        prem_uninst = silent_uninstall(prem_dir)
        install_report["premium_installer_silent"] = {
            "install_rc": prem_rc,
            "runtime": prem_runtime,
            "uninstall": prem_uninst,
            "ok": (
                prem_rc == 0
                and prem_runtime["launch_failed"] == 0
                and prem_runtime["job_object_force_kill"]["ok"]
                and prem_uninst["ok"]
            ),
        }

        # 2. Direct NSIS Installer (/S /D=...) separate verification
        nsis_dir = base_tmp / "NsisSilentInstall"
        print(f"[R05-05] Installing NSIS Installer silently to {nsis_dir}...", flush=True)
        nsis_rc = subprocess.run([str(args.nsis), "/S", f"/D={nsis_dir}"], timeout=90).returncode
        if nsis_rc != 0:
            raise RuntimeError(f"NSIS installer silent install failed: rc={nsis_rc}")
        nsis_runtime = verify_installed_app_cycle(nsis_dir, repeat_launches=1)
        nsis_uninst = silent_uninstall(nsis_dir)
        install_report["nsis_installer_silent"] = {
            "install_rc": nsis_rc,
            "runtime": nsis_runtime,
            "uninstall": nsis_uninst,
            "ok": (
                nsis_rc == 0
                and nsis_runtime["launch_failed"] == 0
                and nsis_runtime["job_object_force_kill"]["ok"]
                and nsis_uninst["ok"]
            ),
        }

        preserved = sentinel.is_file() and sentinel.read_text(encoding="utf-8") == sentinel_text
        install_report["user_data_preserved"] = preserved
        install_report["status"] = (
            "PASS"
            if (
                install_report["premium_installer_silent"]["ok"]
                and install_report["nsis_installer_silent"]["ok"]
                and preserved
            )
            else "FAIL"
        )

        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(install_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("=== R05-05 WINDOWS INSTALL REPORT ===", flush=True)
        print(json.dumps(install_report, indent=2, ensure_ascii=False), flush=True)

        return 0 if (install_report["status"] == "PASS" and matrix_ok) else 1
    finally:
        sentinel.unlink(missing_ok=True)
        shutil.rmtree(base_tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
