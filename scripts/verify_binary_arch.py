"""Verify the executable headers of release binaries without running them."""

from __future__ import annotations

import argparse
import os
import stat
import struct
import sys
from pathlib import Path


PLATFORMS = ("windows", "linux", "macos")
FAT = {b"\xca\xfe\xba\xbe": (">", False), b"\xbe\xba\xfe\xca": ("<", False),
       b"\xca\xfe\xba\xbf": (">", True), b"\xbf\xba\xfe\xca": ("<", True)}
ARM64 = 0x0100000C


class Header:
    def __init__(self, stream, size, base=0):
        self.stream, self.size, self.base = stream, size, base

    def bounds(self, offset, length):
        require(0 <= offset <= self.size and 0 <= length <= self.size - offset,
                "truncated or invalid header range")

    def read(self, offset, length):
        self.bounds(offset, length)
        self.stream.seek(self.base + offset)
        data = self.stream.read(length)
        require(len(data) == length, "short read")
        return data

    def unpack(self, fmt, offset):
        return struct.unpack(fmt, self.read(offset, struct.calcsize(fmt)))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pe(header):
    require(header.read(0, 2) == b"MZ", "expected DOS/PE signature")
    offset, = header.unpack("<I", 0x3C)
    require(offset >= 64 and header.read(offset, 4) == b"PE\0\0", "invalid PE signature")
    machine, count, _, _, _, optional, flags = header.unpack("<HHIIIHH", offset + 4)
    require(machine == 0x8664, f"expected PE x86_64, got machine 0x{machine:04x}")
    require(1 <= count <= 96 and flags & 2 and not flags & 0x2000, "invalid PE executable")
    start = offset + 24
    require(optional >= 112 and header.unpack("<H", start)[0] == 0x20B, "expected PE32+")
    entry, = header.unpack("<I", start + 16)
    size_of_headers, = header.unpack("<I", start + 60)
    table = start + optional
    require(table + count * 40 <= size_of_headers, "PE section table exceeds header size")
    header.bounds(0, size_of_headers)
    has_entry = False
    for i in range(count):
        section = table + i * 40
        virtual_size, address, size, pointer = header.unpack("<IIII", section + 8)
        characteristics, = header.unpack("<I", section + 36)
        if size:
            require(pointer >= size_of_headers, "PE section overlaps headers")
            header.bounds(pointer, size)
            has_entry |= bool(characteristics & 0x20000000 and
                              address <= entry < address + min(size, virtual_size or size))
    require(entry and has_entry, "PE entry point is outside file-backed executable sections")
    return "PE x86_64"


def elf(header):
    require(header.read(0, 7) == b"\x7fELF\x02\x01\x01", "expected ELF64 little-endian")
    kind, machine, version, entry, phoff, _, _, ehsize, entsize, count = header.unpack(
        "<HHIQQQIHHH", 16)
    require(machine == 62, f"expected ELF x86_64, got machine {machine}")
    require(kind in (2, 3) and version == 1 and ehsize == 64 and entsize == 56 and
            0 < count < 65535 and phoff >= ehsize, "invalid ELF executable header")
    header.bounds(phoff, count * entsize)
    has_entry = False
    for i in range(count):
        segment, flags, offset, addr, _, size, memory, _ = header.unpack(
            "<IIQQQQQQ", phoff + entsize * i)
        if segment == 1:
            require(size <= memory, "invalid ELF load segment")
            header.bounds(offset, size)
            has_entry |= bool(flags & 1 and addr <= entry < addr + size)
    require(entry and has_entry, "ELF entry point is outside file-backed executable segments")
    return "ELF x86_64"


def macho_slice(header, expected_subtype=None):
    require(header.read(0, 4) == b"\xcf\xfa\xed\xfe", "expected 64-bit little-endian Mach-O")
    cpu, subtype, kind, count, size = header.unpack("<IIIII", 4)
    require(cpu == ARM64, f"expected Mach-O arm64, got CPU 0x{cpu:08x}")
    require(expected_subtype is None or subtype == expected_subtype,
            "Mach-O slice subtype does not match its fat header")
    require(kind == 2 and 0 < count <= size // 8, "invalid Mach-O executable header")
    end = 32 + size
    header.bounds(32, size)
    current = 32
    executable_ranges = []
    entry = None
    for _ in range(count):
        require(current + 8 <= end, "truncated Mach-O load command")
        command, length = header.unpack("<II", current)
        require(length >= 8 and length % 8 == 0 and current + length <= end,
                "invalid Mach-O load command size")
        if command == 0x19:
            require(length >= 72, "truncated Mach-O segment command")
            _, vm_size, offset, file_size, _, protection, sections, _ = header.unpack(
                "<QQQQIIII", current + 24)
            require(length == 72 + sections * 80 and file_size <= vm_size,
                    "invalid Mach-O segment command")
            header.bounds(offset, file_size)
            if protection & 4 and file_size:
                executable_ranges.append((offset, offset + file_size))
        elif command == 0x80000028:
            require(length == 24 and entry is None, "invalid Mach-O LC_MAIN command")
            entry, _ = header.unpack("<QQ", current + 8)
        current += length
    require(current == end and entry is not None and
            any(start <= entry < limit for start, limit in executable_ranges),
            "Mach-O LC_MAIN entry is outside file-backed executable segments")


def macho(header):
    magic = header.read(0, 4)
    if magic not in FAT:
        macho_slice(header)
        return "Mach-O arm64"
    order, wide = FAT[magic]
    count, = header.unpack(order + "I", 4)
    require(0 < count <= 128, "invalid Mach-O fat slice count")
    width = 32 if wide else 20
    end = 8 + count * width
    header.bounds(0, end)
    ranges, selected, identities = [], [], set()
    for i in range(count):
        cpu, subtype, offset, size, align, *reserved = header.unpack(
            order + ("IIQQII" if wide else "IIIII"), 8 + i * width)
        require(not any(reserved) and 0 <= align <= 31 and offset % (1 << align) == 0 and
                offset >= end and size >= 28, "invalid Mach-O fat slice entry")
        require((cpu, subtype) not in identities, "duplicate Mach-O fat slice")
        identities.add((cpu, subtype))
        header.bounds(offset, size)
        ranges.append((offset, offset + size))
        if cpu == ARM64:
            selected.append((offset, size, subtype))
    ranges.sort()
    require(all(left[1] <= right[0] for left, right in zip(ranges, ranges[1:])),
            "overlapping Mach-O fat slices")
    require(selected, "Mach-O fat binary lacks an arm64 slice")
    for offset, size, subtype in selected:
        macho_slice(Header(header.stream, size, header.base + offset), subtype)
    return "Mach-O universal with arm64"


def verify_binary(path: Path, platform: str) -> str:
    try:
        require(path.is_file() and not path.is_symlink(), "missing or non-regular file")
        with path.open("rb") as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode), "not a regular file")
            return {"windows": pe, "linux": elf, "macos": macho}[platform](
                Header(stream, info.st_size))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def verify_pair(main: Path, sidecar: Path, platform: str) -> None:
    for role, path in (("main", main), ("sidecar", sidecar)):
        print(f"{role}={path} architecture={verify_binary(path, platform)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=PLATFORMS, required=True)
    parser.add_argument("--main", type=Path, required=True)
    parser.add_argument("--sidecar", type=Path, required=True)
    args = parser.parse_args()
    try:
        verify_pair(args.main, args.sidecar, args.platform)
    except ValueError as exc:
        print(f"Architecture verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
