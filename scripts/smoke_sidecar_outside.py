"""Run the real PyInstaller sidecar outside the repository.

The child PATH points at a trap directory before the system directories, and
PYTHONHOME/PYTHONPATH are unset. A passing run serves /api/health without
executing system Python, then exits when stdin closes and leaves no sidecar
process behind.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from verify_external_bin import REPO_ROOT, resolve_sidecar

TOKEN = "ci-session-token-0123456789abcdef"
HEALTH_TIMEOUT_SECONDS = 90
EXIT_TIMEOUT_SECONDS = 20


def _outside_work() -> Path:
    repo = REPO_ROOT.resolve()
    candidates: list[Path] = []
    runner_temp = os.environ.get("RUNNER_TEMP")
    if runner_temp:
        candidates.append(Path(runner_temp))
    candidates.append(Path(tempfile.gettempdir()))
    for candidate in candidates:
        root = candidate.resolve()
        if root == repo or repo in root.parents:
            continue
        return Path(tempfile.mkdtemp(prefix="heretic-sidecar-outside-", dir=root))
    raise RuntimeError("could not find a directory outside the repository")


def _system_path() -> str:
    if os.name == "nt":
        windir = os.environ.get("SystemRoot", r"C:\Windows")
        return os.pathsep.join((str(Path(windir) / "System32"), windir))
    return os.pathsep.join(("/usr/bin", "/bin"))


def _write_trap(trap_dir: Path) -> None:
    trap_dir.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        source = trap_dir / "trap.cs"
        source.write_text(
            "\n".join(
                (
                    "using System;",
                    "using System.IO;",
                    "public class Trap {",
                    "  public static int Main(string[] args) {",
                    '    var path = Environment.GetEnvironmentVariable("SIDECAR_PYTHON_TRAP");',
                    "    if (!string.IsNullOrEmpty(path))",
                    '      File.AppendAllText(path, string.Join(" ", args) + Environment.NewLine);',
                    "    return 1;",
                    "  }",
                    "}",
                    "",
                )
            ),
            encoding="utf-8",
        )
        windir = os.environ.get("SystemRoot", r"C:\Windows")
        csc_candidates = [
            Path(windir) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe",
            Path(windir) / "Microsoft.NET" / "Framework" / "v4.0.30319" / "csc.exe",
        ]
        csc = next((path for path in csc_candidates if path.is_file()), None)
        if csc is None:
            found = shutil.which("csc")
            csc = Path(found) if found else None
        if csc is None:
            raise RuntimeError("Windows Python trap compiler csc.exe was not found")
        built = trap_dir / "python.exe"
        proc = subprocess.run(
            [str(csc), "/nologo", f"/out:{built}", str(source)],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not built.is_file():
            detail = (proc.stdout + proc.stderr).strip() or "csc failed to build the Python trap"
            raise RuntimeError(detail)
        for name in ("python3.exe", "py.exe"):
            shutil.copy2(built, trap_dir / name)
        return

    script = "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$SIDECAR_PYTHON_TRAP\"\nexit 1\n"
    for name in ("python", "python3", "python3.12"):
        path = trap_dir / name
        path.write_text(script, encoding="utf-8")
        path.chmod(0o755)


def _child_env(trap_dir: Path, marker: Path, work: Path, port: int) -> dict[str, str]:
    env = {
        "PATH": str(trap_dir) + os.pathsep + _system_path(),
        "SIDECAR_PYTHON_TRAP": str(marker),
        "HERETIC_STUDIO_PORT": str(port),
        "HERETIC_STUDIO_TOKEN": TOKEN,
        "HERETIC_STUDIO_DATA_DIR": str(work / "data"),
        "HOME": str(work),
        "USERPROFILE": str(work),
        "TEMP": str(work),
        "TMP": str(work),
        "NO_PROXY": "127.0.0.1,localhost",
    }
    if os.name == "nt":
        env["SystemRoot"] = os.environ.get("SystemRoot", r"C:\Windows")
        env["WINDIR"] = env["SystemRoot"]
    return env


def _assert_python_is_trap(env: dict[str, str], trap_dir: Path) -> None:
    names = ("python.exe", "python3.exe", "py.exe") if os.name == "nt" else ("python", "python3", "python3.12")
    trap_root = trap_dir.resolve()
    for name in names:
        found = shutil.which(name, path=env["PATH"])
        if found is None:
            raise RuntimeError(f"{name} was not found on the scrubbed PATH")
        resolved = Path(found).resolve()
        if trap_root not in resolved.parents:
            raise RuntimeError(f"scrubbed PATH resolved {name} outside the trap: {resolved}")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _status(port: int, path: str, token: str | None) -> int:
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=2) as response:
            if path == "/api/health":
                payload = json.loads(response.read().decode("utf-8"))
                print(f"embedded_python_version={payload.get('python_version')}")
            return int(response.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)
    except (OSError, urllib.error.URLError, json.JSONDecodeError, UnicodeError):
        return 0


def _process_state(stat_text: str) -> str:
    end = stat_text.rfind(")")
    if end < 0 or end + 2 >= len(stat_text):
        return ""
    return stat_text[end + 2]


def _matching_pids(executable: Path) -> list[int]:
    """Find processes for this fixture's executable path."""
    found: list[int] = []
    expected = os.path.normcase(str(executable.resolve()))
    if os.name == "nt":
        proc = subprocess.run(
            [
                "powershell", "-NoProfile", "-Command",
                "Get-CimInstance Win32_Process | Select-Object ProcessId,ExecutablePath | ConvertTo-Csv -NoTypeInformation",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError("could not list Windows fixture processes")
        for row in csv.DictReader(proc.stdout.splitlines()):
            pid = row.get("ProcessId") or ""
            path = row.get("ExecutablePath") or ""
            if pid.isdigit() and os.path.normcase(path) == expected:
                found.append(int(pid))
        return found
    proc_root = Path("/proc")
    if proc_root.is_dir():
        for entry in proc_root.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                path = os.readlink(entry / "exe")
                state = _process_state((entry / "stat").read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if path == expected and state != "Z":
                found.append(int(entry.name))
        return found
    proc = subprocess.run(["ps", "-axww", "-o", "pid=,command="], check=False, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("could not list fixture processes")
    for line in proc.stdout.splitlines():
        row = line.strip().split(maxsplit=1)
        if len(row) == 2 and row[0].isdigit() and row[1] == expected:
            found.append(int(row[0]))
    return found


def _descendants(root_pid: int) -> list[int]:
    if sys.platform.startswith("linux") and Path("/proc").is_dir():
        children: dict[int, list[int]] = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                status = (entry / "status").read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            ppid = None
            for line in status.splitlines():
                if line.startswith("PPid:"):
                    ppid = int(line.split()[1])
                    break
            if ppid is not None:
                children.setdefault(ppid, []).append(int(entry.name))
        found: list[int] = []
        stack = [root_pid]
        seen: set[int] = set()
        while stack:
            pid = stack.pop()
            if pid in seen:
                continue
            seen.add(pid)
            found.append(pid)
            stack.extend(children.get(pid, []))
        return found

    if os.name == "nt":
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name | ConvertTo-Csv -NoTypeInformation",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            detail = proc.stderr.strip() or "could not list Windows processes"
            raise RuntimeError(detail)
        rows: list[tuple[int, int, str]] = []
        for line in proc.stdout.splitlines()[1:]:
            parts = [part.strip('"') for part in line.split('","')]
            if len(parts) < 3 or not parts[0].isdigit() or not parts[1].isdigit():
                continue
            rows.append((int(parts[0]), int(parts[1]), parts[2]))
        children: dict[int, list[int]] = {}
        names: dict[int, str] = {}
        for pid, ppid, name in rows:
            children.setdefault(ppid, []).append(pid)
            names[pid] = name
        found = []
        stack = [root_pid]
        seen = set()
        while stack:
            pid = stack.pop()
            if pid in seen:
                continue
            seen.add(pid)
            found.append(pid)
            stack.extend(children.get(pid, []))
        _descendants.windows_names = names  # type: ignore[attr-defined]
        return found

    found = [root_pid]
    seen = {root_pid}
    frontier = [root_pid]
    while frontier:
        parent = frontier.pop()
        proc = subprocess.run(
            ["pgrep", "-P", str(parent)],
            check=False,
            capture_output=True,
            text=True,
        )
        for line in proc.stdout.splitlines():
            if not line.strip().isdigit():
                continue
            pid = int(line.strip())
            if pid in seen:
                continue
            seen.add(pid)
            found.append(pid)
            frontier.append(pid)
    return found


def _system_python_hit(pid: int) -> str:
    if sys.platform.startswith("linux"):
        root = Path("/proc") / str(pid)
        try:
            exe = os.readlink(root / "exe")
        except OSError:
            exe = ""
        executable_name = Path(exe).name.lower()
        if executable_name.startswith("python") or executable_name in {"py", "py3"}:
            if "/_MEI" not in exe and "heretic-sidecar-outside" not in exe:
                return exe
        try:
            maps = (root / "maps").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        for line in maps.splitlines():
            if "libpython" not in line:
                continue
            location = line.split()[-1]
            if "/_MEI" in location or "heretic-sidecar-outside" in location:
                continue
            if location.startswith(("/usr/", "/lib/", "/opt/")):
                return location
        return ""

    if os.name == "nt":
        names: dict[int, str] = getattr(_descendants, "windows_names", {})
        name = names.get(pid, "").lower()
        if name.startswith("python") or name in {"py.exe"}:
            return name
        return ""

    proc = subprocess.run(
        ["ps", "-p", str(pid), "-o", "comm="],
        check=False,
        capture_output=True,
        text=True,
    )
    comm = proc.stdout.strip().lower()
    if comm.startswith("python") or comm == "py":
        return comm
    return ""


def _assert_no_system_python(root_pid: int) -> None:
    for pid in _descendants(root_pid):
        hit = _system_python_hit(pid)
        if hit:
            raise RuntimeError(f"sidecar process tree uses system Python: pid={pid} path={hit}")


def _kill_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            check=False,
            capture_output=True,
            text=True,
        )
        return
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    except PermissionError:
        pass
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.killpg(pid, 0)
        except ProcessLookupError:
            return
        except PermissionError:
            break
        time.sleep(0.2)
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    except PermissionError:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            return


def _tail(path: Path) -> str:
    if not path.is_file():
        return ""
    data = path.read_text(encoding="utf-8", errors="replace").replace(TOKEN, "[REDACTED]")
    return "\n".join(data.splitlines()[-40:])


def main() -> int:
    try:
        source, triple = resolve_sidecar()
    except (OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"sidecar smoke failed before launch: {exc}", file=sys.stderr)
        return 1

    try:
        work = _outside_work()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    trap_dir = work / "trap"
    log_out = work / "stdout.txt"
    log_err = work / "stderr.txt"
    marker = work / "python-trap.txt"
    data_dir = work / "data"
    data_dir.mkdir(parents=True)
    marker.write_text("", encoding="utf-8")
    dest = work / source.name
    shutil.copy2(source, dest)
    if os.name != "nt":
        dest.chmod(dest.stat().st_mode | 0o755)

    proc: subprocess.Popen[bytes] | None = None
    try:
        _write_trap(trap_dir)
        port = _free_port()
        env = _child_env(trap_dir, marker, work, port)
        _assert_python_is_trap(env, trap_dir)
        print(f"outside_path={dest}")
        print(f"repo_root={REPO_ROOT}")
        print(f"triple={triple}")

        popen_kwargs: dict[str, object] = {}
        if os.name == "nt":
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True

        with log_out.open("wb") as stdout, log_err.open("wb") as stderr:
            proc = subprocess.Popen(
                [str(dest)],
                stdin=subprocess.PIPE,
                stdout=stdout,
                stderr=stderr,
                cwd=str(work),
                env=env,
                **popen_kwargs,
            )
            deadline = time.monotonic() + HEALTH_TIMEOUT_SECONDS
            health = 0
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    break
                health = _status(port, "/api/health", None)
                if health == 200:
                    break
                time.sleep(0.5)
            if health != 200:
                print(f"health status={health}", file=sys.stderr)
                trap_text = marker.read_text(encoding="utf-8").strip()
                if trap_text:
                    print("sidecar invoked the system Python trap", file=sys.stderr)
                    print(trap_text.replace(TOKEN, "[REDACTED]"), file=sys.stderr)
                print(_tail(log_err), file=sys.stderr)
                return 1

            _assert_no_system_python(proc.pid)
            unauthenticated = _status(port, "/api/secrets", None)
            authenticated = _status(port, "/api/secrets", TOKEN)
            print(f"secrets_without_token={unauthenticated}")
            print(f"secrets_with_token={authenticated}")
            if unauthenticated != 401 or authenticated != 200:
                trap_text = marker.read_text(encoding="utf-8").strip()
                if trap_text:
                    print("sidecar invoked the system Python trap", file=sys.stderr)
                    print(trap_text.replace(TOKEN, "[REDACTED]"), file=sys.stderr)
                print(_tail(log_err), file=sys.stderr)
                return 1

            if proc.stdin is not None:
                proc.stdin.close()
            try:
                proc.wait(timeout=EXIT_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                print("sidecar did not exit after stdin closed", file=sys.stderr)
                return 1

        trap_text = marker.read_text(encoding="utf-8").strip()
        if trap_text:
            print("sidecar invoked the system Python trap", file=sys.stderr)
            print(trap_text.replace(TOKEN, "[REDACTED]"), file=sys.stderr)
            return 1

        deadline = time.monotonic() + 10
        leftovers = _matching_pids(dest)
        while leftovers and time.monotonic() < deadline:
            time.sleep(0.4)
            leftovers = _matching_pids(dest)
        if leftovers:
            print(f"leftover sidecar processes: {leftovers}", file=sys.stderr)
            return 1

        print("sidecar_smoke=ok")
        return 0
    except (OSError, RuntimeError) as exc:
        print(f"sidecar smoke failed: {exc}", file=sys.stderr)
        print(_tail(log_err), file=sys.stderr)
        return 1
    finally:
        if proc is not None and proc.poll() is None:
            _kill_tree(proc.pid)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        if work.resolve() == work and work.name.startswith("heretic-sidecar-outside-"):
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
