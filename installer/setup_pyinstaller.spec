# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for the Windows setup executable. No Inno Setup.
# AGPL-3.0-or-later. Does not vendor p-e-w/heretic core source.

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

block_cipher = None
# SPECPATH is the directory that contains this spec (installer/), not the spec file.
root = Path(SPECPATH).resolve().parent
script = root / "installer" / "setup_app.py"
if not script.is_file():
    raise SystemExit(f"setup script not found: {script} (SPECPATH={SPECPATH})")

datas = []
binaries = []
hiddenimports = ["webview", "bottle", "proxy_tools"]


def _add(src: Path, dest: str) -> None:
    if src.exists():
        datas.append((str(src), dest))


_add(root / "installer" / "setup_ui.html", "installer")
_add(root / "installer" / "setup_app.py", "installer")
_add(root / "installer" / "linux-install.sh", "installer")
_add(root / "installer" / "brand" / "heretic-studio.png", "installer/brand")
_add(root / "installer" / "brand" / "heretic-studio.ico", "installer/brand")
_add(root / "installer" / "brand" / "heretic-studio.icns", "installer/brand")
_add(root / "locales", "locales")
_add(root / "backend", "backend")
_add(root / "heretic_studio.html", ".")
_add(root / "desktop.py", ".")
_add(root / "LICENSE", ".")
_add(root / "README.md", ".")
_add(root / "RELEASE_NOTES.md", ".")
_add(root / "SECURITY.md", ".")
_add(root / "CONTRIBUTING.md", ".")
_add(root / "run_desktop.bat", ".")
_add(root / "run_desktop.sh", ".")
_add(root / "build_pyinstaller.spec", ".")
_add(root / "SHA256SUMS.txt", ".")

try:
    extra_datas, extra_binaries, extra_hidden = collect_all("webview")
    datas.extend(extra_datas)
    binaries.extend(extra_binaries)
    hiddenimports.extend(extra_hidden)
except Exception as exc:  # pragma: no cover - visible in the CI build log
    raise SystemExit(f"pywebview is required to freeze the setup executable: {exc}") from exc

a = Analysis(
    [str(script)],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="Heretic-Studio-Setup-win-x64",
    icon=str(root / "installer" / "brand" / "heretic-studio.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
