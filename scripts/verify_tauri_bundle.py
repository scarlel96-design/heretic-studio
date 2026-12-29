"""Confirm platform Tauri bundles contain the Python sidecar and match expected architecture."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_external_bin import assert_expected_arch, detect_binary_arch

REPO_ROOT = Path(__file__).resolve().parent.parent
SIDECAR_NAME = "heretic-studio-backend"
MAIN_BIN_NAME = "heretic-studio"


def _release_root() -> Path:
    return REPO_ROOT / "src-tauri" / "target" / "release"


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def _regular_files(root: Path, pattern: str) -> list[Path]:
    if not root.exists():
        return []
    return sorted(path for path in root.glob(pattern) if path.is_file())


def _find_sidecar(root: Path) -> list[Path]:
    found: list[Path] = []
    if not root.exists():
        return found
    for path in root.rglob("*"):
        if path.is_file() and path.name.startswith(SIDECAR_NAME):
            found.append(path)
    return found


def verify_linux(release: Path, require_appimage: bool = False) -> int:
    triple = "x86_64-unknown-linux-gnu"
    main_bin = release / MAIN_BIN_NAME
    if main_bin.is_file():
        main_arch = assert_expected_arch(main_bin, triple)
        print(f"main_bin={main_bin}")
        print(f"main_arch={main_arch}")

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

    appimages = _regular_files(release / "bundle" / "appimage", "*.AppImage")
    if require_appimage and not appimages:
        return _fail(f"Linux .AppImage was not produced under {release / 'bundle' / 'appimage'}")
    for appimage in appimages:
        appimage.chmod(appimage.stat().st_mode | 0o755)
        app_arch = assert_expected_arch(appimage, triple)
        with tempfile.TemporaryDirectory(prefix="hs-appimage-verify-") as tmpdir:
            env = os.environ.copy()
            env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
            proc = subprocess.run(
                [str(appimage), "--appimage-extract"],
                cwd=tmpdir,
                env=env,
                check=False,
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                return _fail(proc.stderr.strip() or f"AppImage extract failed for {appimage}")
            extracted = Path(tmpdir) / "squashfs-root"
            sidecars = [p for p in _find_sidecar(extracted) if p.stat().st_mode & 0o111]
            if not sidecars:
                return _fail(f"{appimage} does not contain an executable {SIDECAR_NAME}")
            sidecar_arch = assert_expected_arch(sidecars[0], triple)
            print(f"appimage={appimage}")
            print(f"appimage_size={appimage.stat().st_size}")
            print(f"appimage_arch={app_arch}")
            print(f"appimage_sidecar={sidecars[0].relative_to(extracted)}")
            print(f"appimage_sidecar_arch={sidecar_arch}")
    return 0


def verify_macos(release: Path) -> int:
    triple = "aarch64-apple-darwin"
    apps = sorted(path for path in (release / "bundle" / "macos").glob("*.app") if path.is_dir())
    if not apps:
        return _fail(f"macOS .app was not produced under {release / 'bundle' / 'macos'}")
    for app in apps:
        macos_dir = app / "Contents" / "MacOS"
        sidecars = _find_sidecar(app)
        executable = [path for path in sidecars if path.stat().st_mode & 0o111]
        if not executable:
            return _fail(f"{app} does not contain an executable {SIDECAR_NAME}")
        sidecar_arch = assert_expected_arch(executable[0], triple)
        main_bins = [
            p
            for p in (macos_dir.iterdir() if macos_dir.is_dir() else [])
            if p.is_file() and not p.name.startswith(SIDECAR_NAME) and (p.stat().st_mode & 0o111)
        ]
        if not main_bins:
            return _fail(f"{app} does not contain a main executable under Contents/MacOS")
        main_arch = assert_expected_arch(main_bins[0], triple)
        print(f"app={app}")
        print(f"app_main={main_bins[0]}")
        print(f"app_main_arch={main_arch}")
        print(f"app_sidecar={executable[0]}")
        print(f"app_sidecar_arch={sidecar_arch}")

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
            dmg_sidecar_arch = assert_expected_arch(sidecars[0], triple)
            print(f"dmg={image}")
            print(f"dmg_size={image.stat().st_size}")
            print(f"dmg_sidecar={sidecars[0]}")
            print(f"dmg_sidecar_arch={dmg_sidecar_arch}")
        finally:
            if attached:
                subprocess.run(
                    ["hdiutil", "detach", str(mount)],
                    check=False,
                    capture_output=True,
                    text=True,
                )
            if mount.exists():
                shutil.rmtree(mount, ignore_errors=True)
    return 0


def verify_windows(release: Path) -> int:
    triple = "x86_64-pc-windows-msvc"
    main_bin = release / f"{MAIN_BIN_NAME}.exe"
    if main_bin.is_file():
        main_arch = assert_expected_arch(main_bin, triple)
        print(f"main_bin={main_bin}")
        print(f"main_arch={main_arch}")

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
        if blob[:2] != b"MZ":
            return _fail(f"{installer} is not a Windows PE installer executable")
        print(f"nsis={installer}")
        print(f"nsis_size={installer.stat().st_size}")
        print(f"nsis_script={nsi_hit or 'embedded-name'}")
        print(f"nsis_name_in_installer={str(byte_hit).lower()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a Tauri bundle contains the sidecar")
    parser.add_argument("--platform", choices=("linux", "macos", "windows"), required=True)
    parser.add_argument(
        "--require-appimage",
        action="store_true",
        help="Require Linux .AppImage in addition to .deb",
    )
    args = parser.parse_args()
    release = _release_root()
    try:
        if args.platform == "linux":
            return verify_linux(release, require_appimage=args.require_appimage)
        if args.platform == "macos":
            return verify_macos(release)
        return verify_windows(release)
    except RuntimeError as exc:
        return _fail(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
