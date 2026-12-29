"""Exercise release header checks with synthetic, non-runnable files."""

import struct
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

from scripts.verify_binary_arch import ARM64, verify_binary
from scripts.verify_tauri_bundle import check_directory


def pe(machine=0x8664):
    image = bytearray(1024)
    image[:2] = b"MZ"
    struct.pack_into("<I", image, 0x3c, 0x80)
    image[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", image, 0x84, machine, 1, 0, 0, 0, 112, 2)
    struct.pack_into("<H", image, 0x98, 0x20b)
    struct.pack_into("<I", image, 0x98 + 16, 0x1000)
    struct.pack_into("<I", image, 0x98 + 60, 512)
    struct.pack_into("<IIII", image, 0x98 + 112 + 8, 512, 0x1000, 512, 512)
    struct.pack_into("<I", image, 0x98 + 112 + 36, 0x20000000)
    return image


def elf(machine=62):
    image = bytearray(256)
    image[:7] = b"\x7fELF\2\1\1"
    struct.pack_into("<HHIQQQIHHH", image, 16, 3, machine, 1, 128, 64, 0, 0, 64, 56, 1)
    struct.pack_into("<IIQQQQQQ", image, 64, 1, 5, 0, 0, 0, 256, 256, 4096)
    return image


def macho(cpu=ARM64):
    image = bytearray(256)
    struct.pack_into("<8I", image, 0, 0xfeedfacf, cpu, 0, 2, 2, 96, 0, 0)
    struct.pack_into("<II16sQQQQIIII", image, 32, 0x19, 72, b"__TEXT", 0, 4096,
                     0, 256, 7, 5, 0, 0)
    struct.pack_into("<IIQQ", image, 104, 0x80000028, 24, 128, 0)
    return image


def fat(payload, cpu=ARM64, wide=False):
    image = bytearray(256 + len(payload))
    struct.pack_into(">II", image, 0, 0xcafebabf if wide else 0xcafebabe, 1)
    if wide:
        struct.pack_into(">IIQQII", image, 8, cpu, 0, 256, len(payload), 8, 0)
    else:
        struct.pack_into(">IIIII", image, 8, cpu, 0, 256, len(payload), 8)
    image[256:] = payload
    return image


class ReleaseHeaders(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.gettempdir()) / f"hs-arch-{uuid.uuid4().hex}"
        self.root.mkdir()
        self.addCleanup(self.root.rmdir)

    def file(self, data, name="ordinary.txt"):
        path = self.root / name
        if not path.exists():
            self.addCleanup(path.unlink, missing_ok=True)
        path.write_bytes(data)
        return path

    def test_valid_headers_without_name_hint(self):
        fixtures = [("windows", pe(), "PE x86_64"), ("linux", elf(), "ELF x86_64"),
                    ("macos", macho(), "Mach-O arm64"),
                    ("macos", fat(macho()), "Mach-O universal with arm64"),
                    ("macos", fat(macho(), wide=True), "Mach-O universal with arm64")]
        for platform, data, result in fixtures:
            with self.subTest(result=result):
                self.assertEqual(verify_binary(self.file(data), platform), result)

    def test_wrong_architecture(self):
        for platform, data, error in (
            ("windows", pe(0xaa64), "x86_64"), ("linux", elf(183), "x86_64"),
            ("macos", macho(0x1000007), "arm64"),
            ("macos", fat(macho(0x1000007), 0x1000007), "lacks an arm64 slice"),
            ("macos", fat(macho(0x1000007)), "expected Mach-O arm64"),
        ):
            with self.subTest(platform=platform, error=error):
                with self.assertRaisesRegex(ValueError, error):
                    verify_binary(self.file(data), platform)

    def test_truncated_invalid_empty_and_disguised(self):
        corrupt = fat(macho())
        struct.pack_into(">I", corrupt, 16, 4)
        for platform, data in (("windows", b""), ("windows", b"MZ" + bytes(100)),
                               ("linux", elf()[:-1]), ("macos", corrupt),
                               ("macos", fat(macho()[:-1])), ("macos", macho()[:35]),
                               ("linux", b"ordinary text"), ("windows", b"PK\x03\x04")):
            with self.subTest(platform=platform, size=len(data)):
                with self.assertRaises(ValueError):
                    verify_binary(self.file(data, "binary.exe"), platform)

    def test_platform_mismatch_and_missing_sidecar(self):
        self.file(pe(), "heretic-studio.exe")
        with self.assertRaisesRegex(ValueError, "heretic-studio-backend.exe"):
            check_directory(self.root, "windows")
        sidecar = self.file(elf(), "heretic-studio-backend.exe")
        with self.assertRaisesRegex(ValueError, "expected DOS/PE"):
            check_directory(self.root, "windows")
        sidecar.write_bytes(pe())
        check_directory(self.root, "windows")

    def test_cli_exit_code_and_error(self):
        exe = self.file(pe())
        args = [sys.executable, "-m", "scripts.verify_binary_arch", "--platform", "windows",
                "--main", str(exe), "--sidecar"]
        accepted = subprocess.run(args + [str(self.file(pe(), "sidecar"))],
                                  capture_output=True, text=True, timeout=10)
        self.assertEqual(accepted.returncode, 0)
        refused = subprocess.run(args + [str(self.root / "missing")],
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual(refused.returncode, 1)
        self.assertIn("missing or non-regular file", refused.stderr)


if __name__ == "__main__":
    unittest.main()
