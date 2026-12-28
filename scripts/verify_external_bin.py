"""Verify the Tauri externalBin sidecar path, triple suffix, and executable bit.

Prints the real file size and SHA-256. Exits non-zero when the file Tauri's
build script will open is missing, misnamed, or not an executable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONF_PATH = REPO_ROOT / "src-tauri" / "tauri.conf.json"
EXPECTED_EXTERNAL = "binaries/heretic-studio-backend"
BASE_NAME = "heretic-studio-backend"
MIN_SIZE = 4 * 1024 * 1024

ELF_MAGIC = b"\x7fELF"
MACHO_MAGICS = (
    b"\xfe\xed\xfa\xce",
    b"\xfe\xed\xfa\xcf",
    b"\xce\xfa\xed\xfe",
    b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe",
    b"\xbe\xba\xfe\xca",
)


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


def assert_executable(path: Path, triple: str) -> None:
    header = path.read_bytes()[:4]
    if "windows" in triple:
        if header[:2] != b"MZ":
            raise RuntimeError(f"Windows sidecar is not a PE executable: {path}")
        return
    mode = path.stat().st_mode
    if mode & stat.S_IXUSR == 0:
        raise RuntimeError(f"Sidecar is not executable: {path} mode={oct(mode)}")
    if "linux" in triple and not header.startswith(ELF_MAGIC):
        raise RuntimeError(f"Linux sidecar is not an ELF executable: {path}")
    if "apple" in triple and header not in MACHO_MAGICS:
        raise RuntimeError(f"macOS sidecar is not a Mach-O executable: {path}")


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
    except (OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"externalBin verification failed: {exc}", file=sys.stderr)
        return 1

    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    print(f"path={path}")
    print(f"triple={triple}")
    print(f"externalBin={EXPECTED_EXTERNAL}")
    print(f"suffix=-{triple}{'.exe' if 'windows' in triple else ''}")
    print(f"mode={oct(path.stat().st_mode)}")
    print(f"SIDECAR_SIZE={len(data)}")
    print(f"SIDECAR_SHA256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
