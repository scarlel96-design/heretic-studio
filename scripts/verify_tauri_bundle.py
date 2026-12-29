"""Verify the main executable and sidecar in Tauri release packages (DEB, AppImage, DMG, APP, NSIS)."""

from __future__ import annotations

import argparse
import os
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

if __package__:
    from .verify_binary_arch import PLATFORMS, verify_binary, verify_pair
else:
    from verify_binary_arch import PLATFORMS, verify_binary, verify_pair

RELEASE = Path(__file__).resolve().parent.parent / "src-tauri" / "target" / "release"
MAIN = "heretic-studio"
SIDECAR = "heretic-studio-backend"


def collect(root: Path, pattern: str) -> list[Path]:
    matches = sorted(p for p in root.glob(pattern) if p.is_file() or p.is_dir()) if root.exists() else []
    if not matches:
        raise ValueError(f"No {pattern} under {root}")
    return matches


def check_directory(root: Path, platform: str, main: str = MAIN) -> None:
    extension = ".exe" if platform == "windows" else ""
    verify_pair(root / (main + extension), root / (SIDECAR + extension), platform)
    if platform != "windows":
        for name in (main, SIDECAR):
            if root.joinpath(name).stat().st_mode & 0o111 == 0:
                raise ValueError(f"{root / name}: file is not executable")


def verify_linux(release: Path, require_appimage: bool = False) -> None:
    for package in collect(release / "bundle" / "deb", "*.deb"):
        print(f"deb={package}")
        print(f"deb_size={package.stat().st_size}")
        with tempfile.TemporaryDirectory(prefix="hs-verify-") as tmp:
            root = Path(tmp)
            archive = root / "data.tar"
            with archive.open("wb") as stream:
                subprocess.run(
                    ["dpkg-deb", "--fsys-tarfile", str(package)],
                    stdout=stream,
                    check=True,
                    timeout=120,
                )
            with tarfile.open(archive) as members:
                for name in (MAIN, SIDECAR):
                    candidates = [
                        member
                        for member in members
                        if member.name.removeprefix("./") == "usr/bin/" + name
                    ]
                    if len(candidates) != 1 or not candidates[0].isfile():
                        raise ValueError(f"{package}: missing or ambiguous regular usr/bin/{name}")
                    member = candidates[0]
                    with members.extractfile(member) as src, root.joinpath(name).open("wb") as dest:
                        shutil.copyfileobj(src, dest)
                    root.joinpath(name).chmod(member.mode & 0o777)
            check_directory(root, "linux")

    appimage_dir = release / "bundle" / "appimage"
    appimages = sorted(p for p in appimage_dir.glob("*.AppImage") if p.is_file()) if appimage_dir.exists() else []
    if require_appimage and not appimages:
        raise ValueError(f"No *.AppImage under {appimage_dir}")
    for appimage in appimages:
        appimage.chmod(appimage.stat().st_mode | 0o755)
        appimage_arch = verify_binary(appimage, "linux")
        with tempfile.TemporaryDirectory(prefix="hs-appimage-verify-") as tmpdir:
            env = os.environ.copy()
            env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
            subprocess.run(
                [str(appimage), "--appimage-extract"],
                cwd=tmpdir,
                env=env,
                check=True,
                capture_output=True,
                text=True,
                timeout=120,
            )
            extracted = Path(tmpdir) / "squashfs-root"
            usr_bin = extracted / "usr" / "bin"
            check_directory(usr_bin, "linux")
            print(f"appimage={appimage}")
            print(f"appimage_size={appimage.stat().st_size}")
            print(f"appimage_arch={appimage_arch}")


def check_app(app: Path) -> None:
    print(f"app={app}")
    with app.joinpath("Contents", "Info.plist").open("rb") as stream:
        main = plistlib.load(stream).get("CFBundleExecutable")
    if not isinstance(main, str) or not main or Path(main).name != main or main in (".", ".."):
        raise ValueError(f"{app}: invalid CFBundleExecutable")
    check_directory(app / "Contents" / "MacOS", "macos", main)


def verify_macos(release: Path) -> None:
    for app in collect(release / "bundle" / "macos", "*.app"):
        check_app(app)
    for image in collect(release / "bundle" / "dmg", "*.dmg"):
        print(f"dmg={image}")
        print(f"dmg_size={image.stat().st_size}")
        with tempfile.TemporaryDirectory(prefix="hs-verify-") as mount:
            subprocess.run(
                ["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mount, str(image)],
                check=True,
                timeout=120,
            )
            try:
                for app in collect(Path(mount), "*.app"):
                    check_app(app)
            finally:
                subprocess.run(["hdiutil", "detach", mount], check=True, timeout=30)


def verify_windows(release: Path) -> None:
    installers = collect(release / "bundle" / "nsis", "*.exe")
    seven_zip = shutil.which("7z") or shutil.which("7z.exe")
    if not seven_zip:
        candidate = Path(r"C:\Program Files\7-Zip\7z.exe")
        if candidate.is_file():
            seven_zip = str(candidate)
    if not seven_zip:
        raise ValueError("NOT_RUN: 7-Zip is required to inspect NSIS payloads")
    for installer in installers:
        print(f"nsis={installer}")
        print(f"nsis_size={installer.stat().st_size}")
        # An NSIS bootstrapper can be 32-bit even when its payload is 64-bit.
        with tempfile.TemporaryDirectory(prefix="hs-verify-") as tmp:
            root = Path(tmp)
            subprocess.run(
                [
                    seven_zip,
                    "x",
                    "-y",
                    f"-o{root}",
                    str(installer),
                    f"-ir!{MAIN}.exe",
                    f"-ir!{SIDECAR}.exe",
                ],
                check=True,
                timeout=120,
            )
            mains = list(root.rglob(f"{MAIN}.exe"))
            sidecars = list(root.rglob(f"{SIDECAR}.exe"))
            if len(mains) != 1 or len(sidecars) != 1 or mains[0].parent != sidecars[0].parent:
                raise ValueError(f"{installer}: expected exactly one colocated main and sidecar")
            check_directory(mains[0].parent, "windows")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=PLATFORMS, required=True)
    parser.add_argument("--release-dir", type=Path, default=RELEASE)
    parser.add_argument(
        "--extracted-dir",
        type=Path,
        help="Verify an independently extracted or installed executable directory",
    )
    parser.add_argument(
        "--require-appimage",
        action="store_true",
        help="Require Linux .AppImage in addition to .deb",
    )
    args = parser.parse_args()
    release = args.release_dir.resolve()
    try:
        if args.extracted_dir:
            if args.extracted_dir.suffix == ".app" and args.platform == "macos":
                check_app(args.extracted_dir)
            else:
                check_directory(args.extracted_dir, args.platform)
        else:
            if (release / (MAIN + (".exe" if args.platform == "windows" else ""))).is_file() and (
                release / (SIDECAR + (".exe" if args.platform == "windows" else ""))
            ).is_file():
                check_directory(release, args.platform)
            if args.platform == "linux":
                verify_linux(release, require_appimage=args.require_appimage)
            elif args.platform == "macos":
                verify_macos(release)
            else:
                verify_windows(release)
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        print(f"Bundle verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
