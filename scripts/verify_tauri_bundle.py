"""Confirm a platform Tauri bundle contains the Python sidecar."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SIDECAR_NAME = "heretic-studio-backend"


def _release_root() -> Path:
    return REPO_ROOT / "src-tauri" / "target" / "release"


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def _regular_files(root: Path, pattern: str) -> list[Path]:
    if not root.exists():
        return []
    return sorted(path for path in root.glob(pattern) if path.is_file())


def verify_linux(release: Path) -> int:
    packages = _regular_files(release / "bundle" / "deb", "*.deb")
    if not packages:
        return _fail(f"Linux .deb was not produced under {release / 'bundle' / 'deb'}")
    for package in packages:
        proc = subprocess.run(
            ["dpkg-deb", "-c", str(package)],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            return _fail(proc.stderr.strip() or f"dpkg-deb failed for {package}")
        matches = []
        for line in proc.stdout.splitlines():
            if SIDECAR_NAME not in line:
                continue
            mode = line.split(maxsplit=1)[0]
            if mode.startswith("-") and "x" in mode:
                matches.append(line)
        if not matches:
            return _fail(f"{package} does not contain an executable {SIDECAR_NAME}")
        print(f"deb={package}")
        print(f"deb_size={package.stat().st_size}")
        print(f"deb_sidecar={matches[0]}")
    return 0


def _find_sidecar(root: Path) -> list[Path]:
    found: list[Path] = []
    if not root.exists():
        return found
    for path in root.rglob("*"):
        if path.is_file() and path.name.startswith(SIDECAR_NAME):
            found.append(path)
    return found


def verify_macos(release: Path) -> int:
    apps = sorted(path for path in (release / "bundle" / "macos").glob("*.app") if path.is_dir())
    if not apps:
        return _fail(f"macOS .app was not produced under {release / 'bundle' / 'macos'}")
    for app in apps:
        sidecars = _find_sidecar(app)
        executable = [path for path in sidecars if path.stat().st_mode & 0o111]
        if not executable:
            return _fail(f"{app} does not contain an executable {SIDECAR_NAME}")
        print(f"app={app}")
        print(f"app_sidecar={executable[0]}")

    images = _regular_files(release / "bundle" / "dmg", "*.dmg")
    if not images:
        return _fail(f"macOS .dmg was not produced under {release / 'bundle' / 'dmg'}")
    for image in images:
        mount = release / "bundle" / "dmg" / f".mount-{image.stem}"
        mount.mkdir(parents=True, exist_ok=True)
        attached = False
        try:
            proc = subprocess.run(
                ["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", str(mount), str(image)],
                check=False,
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                return _fail(proc.stderr.strip() or f"hdiutil attach failed for {image}")
            attached = True
            sidecars = [path for path in _find_sidecar(mount) if path.stat().st_mode & 0o111]
            if not sidecars:
                return _fail(f"{image} does not contain an executable {SIDECAR_NAME}")
            print(f"dmg={image}")
            print(f"dmg_size={image.stat().st_size}")
            print(f"dmg_sidecar={sidecars[0]}")
        finally:
            if attached:
                subprocess.run(
                    ["hdiutil", "detach", str(mount)],
                    check=False,
                    capture_output=True,
                    text=True,
                )
            if mount.exists():
                try:
                    mount.rmdir()
                except OSError:
                    pass
    return 0


def verify_windows(release: Path) -> int:
    installers = _regular_files(release / "bundle" / "nsis", "*.exe")
    if not installers:
        return _fail(f"Windows NSIS installer was not produced under {release / 'bundle' / 'nsis'}")
    scripts = sorted((release / "nsis").rglob("installer.nsi")) if (release / "nsis").exists() else []
    for installer in installers:
        nsi_hit = ""
        for script in scripts:
            text = script.read_text(encoding="utf-8", errors="replace")
            if SIDECAR_NAME in text and "File" in text:
                nsi_hit = str(script)
                break
        blob = installer.read_bytes()
        utf16 = SIDECAR_NAME.encode("utf-16le")
        byte_hit = SIDECAR_NAME.encode("utf-8") in blob or utf16 in blob
        if not nsi_hit and not byte_hit:
            return _fail(f"{installer} has no {SIDECAR_NAME} NSIS script entry or filename")
        print(f"nsis={installer}")
        print(f"nsis_size={installer.stat().st_size}")
        print(f"nsis_script={nsi_hit or 'embedded-name'}")
        print(f"nsis_name_in_installer={str(byte_hit).lower()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a Tauri bundle contains the sidecar")
    parser.add_argument("--platform", choices=("linux", "macos", "windows"), required=True)
    args = parser.parse_args()
    release = _release_root()
    if args.platform == "linux":
        return verify_linux(release)
    if args.platform == "macos":
        return verify_macos(release)
    return verify_windows(release)


if __name__ == "__main__":
    raise SystemExit(main())
