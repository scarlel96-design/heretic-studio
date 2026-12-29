"""Compare the sidecar and an independent local HTTP control."""

import argparse
import collections
from contextlib import contextmanager
import http.client
import http.server
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid


ROOT = Path(__file__).resolve().parent.parent
VALIDATE = "/api/config/validate"
CONFIG = b'{"config":{"model":"synthetic/model"}}'
LOOPBACK = "127.0.0.1"


def control(host):
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            self.send_response(200 if self.path == "/ready" else 401)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *_args):
            pass

    class Server(http.server.ThreadingHTTPServer):
        address_family = socket.AF_INET6 if host == "::1" else socket.AF_INET

    with Server((host, 0), Handler) as server:
        threading.Thread(target=lambda: (sys.stdin.buffer.read(), server.shutdown()),
                         daemon=True).start()
        print(server.server_port, flush=True)
        server.serve_forever(poll_interval=0.03)


@contextmanager
def fixture_directory():
    directory = Path(tempfile.gettempdir()) / f"hs-loopback-{uuid.uuid4().hex}"
    directory.mkdir()
    try:
        yield directory
    finally:
        directory.rmdir()


def request(conn, method, path, headers=None, body=None):
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        response.read()
        return response.status, response.getheader("Access-Control-Allow-Origin")
    except (OSError, http.client.HTTPException) as exc:
        conn.close()
        return f"{type(exc).__name__}:{getattr(exc, 'winerror', None) or getattr(exc, 'errno', None)}", None


def exercise(proc, mode, host, port, token, previous, reused):
    if mode == "control":
        port = int(proc.stdout.readline())
    else:
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline and proc.poll() is None:
            with socket.socket() as sock:
                sock.settimeout(0.2)
                if sock.connect_ex((host, port)) == 0:
                    break
            time.sleep(0.08)
        else:
            return port, [("bind", f"exit={proc.poll()}", "listening")]
    conn = http.client.HTTPConnection(host, port, timeout=2)
    results = []

    def step(label, expected, method, path, headers=None, body=None, cors=None):
        actual = request(conn, method, path, headers, body)
        results.append((label, actual, (expected, cors)))
        if not reused:
            conn.close()

    try:
        if mode == "control":
            step("ready", 200, "GET", "/ready")
            step("unauthenticated", 401, "GET", "/unauthenticated")
        else:
            auth = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            step("health", 200, "GET", "/api/health")
            step("none", 401, "POST", VALIDATE, {"Content-Type": "application/json"}, CONFIG)
            step("wrong", 401, "POST", VALIDATE, auth | {"Authorization": "Bearer incorrect"}, CONFIG)
            step("old", 401, "POST", VALIDATE, auth | {"Authorization": f"Bearer {previous}"}, CONFIG)
            step("valid", 200, "POST", VALIDATE, auth, CONFIG)
            step("host", 400, "GET", "/api/health", {"Host": "outside.invalid"})
            preflight = {"Access-Control-Request-Method": "POST",
                         "Access-Control-Request-Headers": "authorization,content-type"}
            step("origin-denied", 400, "OPTIONS", VALIDATE,
                 preflight | {"Origin": "https://outside.invalid"})
            step("origin-local", 200, "OPTIONS", VALIDATE,
                 preflight | {"Origin": "http://tauri.localhost"}, cors="http://tauri.localhost")
    finally:
        conn.close()
    return port, results


def run(mode, count, binary, host):
    old = secrets.token_urlsafe(24)
    groups = collections.Counter()
    resets = 0
    proxy_names = sorted(name for name in os.environ if name.lower() in {
        "http_proxy", "https_proxy", "all_proxy", "no_proxy"})
    print(f"mode={mode} host={host} proxy_variables_present={proxy_names} client=http.client", flush=True)
    for attempt in range(1, count + 1):
        token = secrets.token_urlsafe(24)
        port = 0
        if mode != "control":
            with socket.socket() as sock:
                sock.bind((host, 0))
                port = sock.getsockname()[1]
        if mode == "control":
            cmd = [sys.executable, str(Path(__file__).resolve()), "serve", "--host", host]
        elif mode == "python":
            cmd = [sys.executable, "-m", "backend.tauri_sidecar"]
        else:
            cmd = [str(binary.resolve())]
        reused = attempt % 2 == 0
        with fixture_directory() as data:
            env = os.environ | {"HERETIC_STUDIO_PORT": str(port), "HERETIC_STUDIO_TOKEN": token,
                                "HERETIC_STUDIO_DATA_DIR": str(data)}
            with subprocess.Popen(cmd, cwd=data if mode == "packaged" else ROOT, env=env,
                                  stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE if mode == "control" else subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, text=True) as proc:
                try:
                    port, results = exercise(proc, mode, host, port, token, old, reused)
                finally:
                    proc.stdin.close()
                    try:
                        code = proc.wait(timeout=7)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)
                        code = "forced"
            after = "unknown"
            if port:
                with socket.socket(socket.AF_INET6 if host == "::1" else socket.AF_INET) as sock:
                    sock.settimeout(0.3)
                    after = sock.connect_ex((host, port))
            resets += sum("10054" in str(actual) for _, actual, _ in results)
            ok = code == 0 and after != 0 and all(actual == expected for _, actual, expected in results)
            groups["PASS" if ok else "FAIL"] += 1
            print(f"{attempt:02} reuse={reused} responses={results} eof_exit={code} "
                  f"post_close_connect={after}", flush=True)
        old = token
    print(f"summary {dict(groups)} reset_responses={resets}", flush=True)
    return int(groups["FAIL"] != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("serve", "control", "python", "packaged"))
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--host", choices=(LOOPBACK, "::1"), default=LOOPBACK)
    args = parser.parse_args()
    if args.mode == "serve":
        control(args.host)
    else:
        if args.count < 1 or args.count > 100 or (args.mode == "packaged" and not args.binary):
            parser.error("Specify 1 to 100 runs and a binary for packaged mode.")
        if args.host != LOOPBACK and args.mode != "control":
            parser.error("The product binds to IPv4 loopback.")
        raise SystemExit(run(args.mode, args.count, args.binary, args.host))
