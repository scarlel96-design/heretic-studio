# Optional PyInstaller spec for packaging Heretic Studio as a standalone desktop executable.
# Build command (run inside gui/):
#   pyinstaller build_pyinstaller.spec

block_cipher = None

a = Analysis(
    ['desktop.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('heretic_studio.html', '.'),
        ('locales/*.json', 'locales'),
    ],
    hiddenimports=['uvicorn', 'fastapi', 'pydantic', 'httpx', 'cryptography'],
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
    name='HereticStudio',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
