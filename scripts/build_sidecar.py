"""Build the standalone Heretic Studio Python sidecar with PyInstaller.

Outputs the binary using Tauri's externalBin target-triple naming convention:
    src-tauri/binaries/heretic-studio-backend-<target-triple>[.exe]

Packaging mode trade-offs (`onefile` vs `onedir`):
- `onefile` (default): Required directly by Tauri v2 `bundle.externalBin`
  because Tauri bundles a single executable per target triple. Trade-offs are
  slightly slower cold start (unpacks to a temp dir on launch) and higher
  likelihood of heuristic antivirus false positives on Windows unsigned builds.
- `onedir`: Faster startup and easier inspection, fewer AV false positives, but
  requires shipping the directory via `bundle.resources` instead of
  `externalBin` and adjusting sidecar resolution logic accordingly.

Inherits AGPL-3.0-or-later from upstream p-e-w/heretic.
"""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BINARIES_DIR = REPO_ROOT / "src-tauri" / "binaries"
ENTRY_SCRIPT = REPO_ROOT / "backend" / "tauri_sidecar.py"
BINARY_BASE_NAME = "heretic-studio-backend"


def detect_target_triple() -> str:
    rustc = shutil.which("rustc")
    if rustc:
        proc = subprocess.run(
            [rustc, "-vV"],
            check=False,
            capture_output=True,
            text=True,
            shell=False,
        )
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                if line.startswith("host:"):
                    return line.split(":", 1)[1].strip()

    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == "windows":
        arch = "aarch64" if machine in ("arm64", "aarch64") else "x86_64"
        return f"{arch}-pc-windows-msvc"
    if system == "darwin":
        arch = "aarch64" if machine in ("arm64", "aarch64") else "x86_64"
        return f"{arch}-apple-darwin"
    arch = "aarch64" if machine in ("arm64", "aarch64") else "x86_64"
    return f"{arch}-unknown-linux-gnu"


def build_sidecar(mode: str, target_triple: str, dist_root: Path, work_root: Path) -> Path:
    if not ENTRY_SCRIPT.is_file():
        raise FileNotFoundError(f"Sidecar entry script not found: {ENTRY_SCRIPT}")
    if shutil.which("pyinstaller") is None and subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--version"],
        capture_output=True,
        shell=False,
    ).returncode != 0:
        raise RuntimeError("PyInstaller is not installed. Run: python -m pip install pyinstaller")

    locales_src = REPO_ROOT / "locales"
    sep = ";" if sys.platform == "win32" else ":"
    argv = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        f"--{mode}",
        "--name",
        BINARY_BASE_NAME,
        "--distpath",
        str(dist_root),
        "--workpath",
        str(work_root),
        "--specpath",
        str(work_root),
        "--paths",
        str(REPO_ROOT),
        "--add-data",
        f"{locales_src}{sep}locales",
        "--hidden-import",
        "uvicorn.logging",
        "--hidden-import",
        "uvicorn.loops.auto",
        "--hidden-import",
        "uvicorn.protocols.http.auto",
        "--hidden-import",
        "uvicorn.protocols.websockets.auto",
        "--hidden-import",
        "uvicorn.lifespan.on",
        "--hidden-import",
        "backend.app",
        str(ENTRY_SCRIPT),
    ]
    proc = subprocess.run(argv, cwd=str(REPO_ROOT), check=False, shell=False)
    if proc.returncode != 0:
        raise RuntimeError(f"PyInstaller failed with exit code {proc.returncode}")

    ext = ".exe" if "windows" in target_triple else ""
    if mode == "onefile":
        built = dist_root / f"{BINARY_BASE_NAME}{ext}"
        if not built.is_file():
            raise FileNotFoundError(f"Expected PyInstaller binary not found: {built}")
        BINARIES_DIR.mkdir(parents=True, exist_ok=True)
        dest = BINARIES_DIR / f"{BINARY_BASE_NAME}-{target_triple}{ext}"
        shutil.copy2(built, dest)
        if not dest.name.endswith(".exe"):
            dest.chmod(dest.stat().st_mode | 0o111)
        return dest

    built_dir = dist_root / BINARY_BASE_NAME
    if not built_dir.is_dir():
        raise FileNotFoundError(f"Expected PyInstaller directory not found: {built_dir}")
    return built_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Heretic Studio Python sidecar")
    parser.add_argument("--mode", choices=("onefile", "onedir"), default="onefile")
    parser.add_argument("--target", default="", help="Override Rust target triple")
    args = parser.parse_args()

    target = args.target.strip() or detect_target_triple()
    build_root = REPO_ROOT / "build" / "sidecar"
    output = build_sidecar(
        mode=args.mode,
        target_triple=target,
        dist_root=build_root / "dist",
        work_root=build_root / "work",
    )
    print(f"Built sidecar ({args.mode}, {target}): {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
