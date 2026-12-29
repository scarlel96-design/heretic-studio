"""Verify the Tauri externalBin sidecar path, triple suffix, and executable bit.

Prints the real file size and SHA-256. Exits non-zero when the file Tauri's
build script will open is missing, misnamed, or not an executable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
import struct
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


def detect_binary_arch(path: Path) -> str:
    """Return normalized binary format and CPU architecture from header bytes."""
    with path.open("rb") as handle:
        head = handle.read(4096)
    if len(head) < 64:
        raise RuntimeError(f"Binary too small to inspect header: {path}")

    if head[:2] == b"MZ":
        pe_offset = struct.unpack_from("<I", head, 0x3C)[0]
        if pe_offset + 6 > len(head):
            with path.open("rb") as handle:
                handle.seek(pe_offset)
                pe_sig = handle.read(6)
        else:
            pe_sig = head[pe_offset : pe_offset + 6]
        if len(pe_sig) < 6 or pe_sig[:4] != b"PE\x00\x00":
            raise RuntimeError(f"Invalid PE header in {path}")
        machine = struct.unpack_from("<H", pe_sig, 4)[0]
        pe_map = {0x8664: "pe:x86_64", 0xAA64: "pe:aarch64", 0x014C: "pe:x86"}
        return pe_map.get(machine, f"pe:0x{machine:04x}")

    if head[:4] == ELF_MAGIC:
        endian = "<" if head[5] == 1 else ">"
        e_machine = struct.unpack_from(f"{endian}H", head, 18)[0]
        elf_map = {0x3E: "elf:x86_64", 0xB7: "elf:aarch64", 0x03: "elf:x86"}
        return elf_map.get(e_machine, f"elf:0x{e_machine:04x}")

    magic = head[:4]
    if magic in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe"):
        cputype = struct.unpack_from("<I", head, 4)[0]
        mach_map = {0x0100000C: "macho:aarch64", 0x01000007: "macho:x86_64"}
        return mach_map.get(cputype, f"macho:0x{cputype:08x}")
    if magic in (b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce"):
        cputype = struct.unpack_from(">I", head, 4)[0]
        mach_map = {0x0100000C: "macho:aarch64", 0x01000007: "macho:x86_64"}
        return mach_map.get(cputype, f"macho:0x{cputype:08x}")
    if magic in (b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca"):
        endian = ">" if magic == b"\xca\xfe\xba\xbe" else "<"
        nfat = struct.unpack_from(f"{endian}I", head, 4)[0]
        arches: list[str] = []
        for idx in range(min(nfat, 8)):
            offset = 8 + idx * 20
            if offset + 4 <= len(head):
                cputype = struct.unpack_from(f"{endian}I", head, offset)[0]
                if cputype == 0x0100000C:
                    arches.append("aarch64")
                elif cputype == 0x01000007:
                    arches.append("x86_64")
                else:
                    arches.append(f"0x{cputype:08x}")
        return f"macho-fat:{'+'.join(arches)}"

    raise RuntimeError(f"Unrecognized executable format for {path}")


def assert_expected_arch(path: Path, triple: str) -> str:
    detected = detect_binary_arch(path)
    expected_cpu = triple.split("-", 1)[0]
    if "windows" in triple:
        if detected != f"pe:{expected_cpu}":
            raise RuntimeError(f"Windows binary arch mismatch for {path}: got {detected}, expected pe:{expected_cpu}")
    elif "linux" in triple:
        if detected != f"elf:{expected_cpu}":
            raise RuntimeError(f"Linux binary arch mismatch for {path}: got {detected}, expected elf:{expected_cpu}")
    elif "apple" in triple:
        if detected != f"macho:{expected_cpu}" and not (
            detected.startswith("macho-fat:") and expected_cpu in detected.split(":", 1)[1].split("+")
        ):
            raise RuntimeError(f"macOS binary arch mismatch for {path}: got {detected}, expected macho:{expected_cpu}")
    return detected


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
    header = path.read_bytes()[:4]
    if "windows" in triple:
        if header[:2] != b"MZ":
            raise RuntimeError(f"Windows sidecar is not a PE executable: {path}")
        return assert_expected_arch(path, triple)
    mode = path.stat().st_mode
    if mode & stat.S_IXUSR == 0:
        raise RuntimeError(f"Sidecar is not executable: {path} mode={oct(mode)}")
    if "linux" in triple and not header.startswith(ELF_MAGIC):
        raise RuntimeError(f"Linux sidecar is not an ELF executable: {path}")
    if "apple" in triple and header not in MACHO_MAGICS:
        raise RuntimeError(f"macOS sidecar is not a Mach-O executable: {path}")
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
    except (OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"externalBin verification failed: {exc}", file=sys.stderr)
        return 1

    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    arch = detect_binary_arch(path)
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
