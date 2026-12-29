"""Verify the Tauri externalBin sidecar path, triple suffix, and executable architecture.

Prints the real file size, architecture, and SHA-256. Exits non-zero when the
file Tauri's build script will open is missing, misnamed, or does not match
the expected target executable format and architecture.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
import subprocess
import sys
from pathlib import Path

if __package__:
    from .verify_binary_arch import verify_binary
else:
    from verify_binary_arch import verify_binary

REPO_ROOT = Path(__file__).resolve().parent.parent
CONF_PATH = REPO_ROOT / "src-tauri" / "tauri.conf.json"
EXPECTED_EXTERNAL = "binaries/heretic-studio-backend"
BASE_NAME = "heretic-studio-backend"
MIN_SIZE = 4 * 1024 * 1024

TARGETS = {
    "x86_64-pc-windows-msvc": "windows",
    "x86_64-unknown-linux-gnu": "linux",
    "aarch64-apple-darwin": "macos",
}


def detect_binary_arch(path: Path) -> str:
    """Return normalized architecture string using verify_binary_arch."""
    for platform, label in (("windows", "pe:x86_64"), ("linux", "elf:x86_64"), ("macos", "macho:aarch64")):
        try:
            verify_binary(path, platform)
            return label
        except ValueError:
            continue
    raise RuntimeError(f"Unrecognized or invalid release executable: {path}")


def assert_expected_arch(path: Path, triple: str) -> str:
    platform = TARGETS.get(triple)
    if platform is None:
        raise RuntimeError(f"unsupported release target: {triple}")
    try:
        return verify_binary(path, platform)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc


def host_triple() -> str:
    proc = subprocess.run(
        ["rustc", "-vV"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "rustc -vV failed")
    for line in proc.stdout.splitlines():
        if line.startswith("host:"):
            triple = line.split(":", 1)[1].strip()
            if triple:
                return triple
    raise RuntimeError("rustc -vV did not report a host triple")


def expected_sidecar(triple: str) -> Path:
    extension = ".exe" if "windows" in triple else ""
    return REPO_ROOT / "src-tauri" / "binaries" / f"{BASE_NAME}-{triple}{extension}"


def assert_executable(path: Path, triple: str) -> str:
    platform = TARGETS.get(triple)
    if platform is None:
        raise RuntimeError(f"unsupported release target: {triple}")
    mode = path.stat().st_mode
    if platform != "windows" and mode & stat.S_IXUSR == 0:
        raise RuntimeError(f"Sidecar is not executable: {path} mode={oct(mode)}")
    return assert_expected_arch(path, triple)


def resolve_sidecar(expect_triple: str = "") -> tuple[Path, str]:
    conf = json.loads(CONF_PATH.read_text(encoding="utf-8"))
    external = conf.get("bundle", {}).get("externalBin")
    if external != [EXPECTED_EXTERNAL]:
        raise RuntimeError(f"unexpected externalBin: {external}")

    triple = host_triple()
    if expect_triple and triple != expect_triple:
        raise RuntimeError(f"host triple {triple} != expected {expect_triple}")

    path = expected_sidecar(triple)
    extension = ".exe" if "windows" in triple else ""
    if path.name != f"{BASE_NAME}-{triple}{extension}":
        raise RuntimeError(f"target triple suffix mismatch: {path.name}")
    if not path.is_file():
        raise RuntimeError(f"missing sidecar for externalBin: {path}")

    size = path.stat().st_size
    if size < MIN_SIZE:
        raise RuntimeError(f"sidecar is too small to be a PyInstaller binary: {path} size={size}")
    assert_executable(path, triple)
    return path, triple


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify the Tauri externalBin sidecar")
    parser.add_argument("--expect-triple", default="", help="Require this rustc host triple")
    args = parser.parse_args()
    try:
        path, triple = resolve_sidecar(args.expect_triple.strip())
        arch = assert_expected_arch(path, triple)
    except (OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"externalBin verification failed: {exc}", file=sys.stderr)
        return 1

    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    print(f"path={path}")
    print(f"triple={triple}")
    print(f"arch={arch}")
    print(f"externalBin={EXPECTED_EXTERNAL}")
    print(f"suffix=-{triple}{'.exe' if 'windows' in triple else ''}")
    print(f"mode={oct(path.stat().st_mode)}")
    print(f"SIDECAR_SIZE={len(data)}")
    print(f"SIDECAR_SHA256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
