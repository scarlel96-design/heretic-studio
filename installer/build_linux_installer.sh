#!/bin/sh
# Build Heretic-Studio-linux-x86_64.AppImage, or a tar.gz plus install script.
# AGPL-3.0-or-later. Does not vendor p-e-w/heretic core source.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"
DIST="$ROOT/dist"
APPDIR="$DIST/AppDir"
TOOL="$DIST/appimagetool-x86_64.AppImage"
OUT="$DIST/Heretic-Studio-linux-x86_64.AppImage"
ARCHIVE="$DIST/Heretic-Studio-linux-x86_64.tar.gz"

mkdir -p "$DIST"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/src" "$APPDIR/usr/share/icons"

copy_tree() {
  cp -a "$ROOT/heretic_studio.html" "$ROOT/desktop.py" "$ROOT/LICENSE" "$ROOT/README.md" \
    "$ROOT/RELEASE_NOTES.md" "$ROOT/SECURITY.md" "$ROOT/CONTRIBUTING.md" \
    "$ROOT/run_desktop.bat" "$ROOT/run_desktop.sh" "$ROOT/build_pyinstaller.spec" \
    "$1/"
  cp -a "$ROOT/backend" "$ROOT/locales" "$ROOT/installer" "$1/"
  find "$1" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
}

copy_tree "$APPDIR/usr/src"
python3 -m pip --version >/dev/null 2>&1 || python3 -m ensurepip --upgrade
python3 -m pip install --disable-pip-version-check --target "$APPDIR/usr/src/vendor" "pywebview>=5.3,<7"

cat > "$APPDIR/heretic-studio.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Heretic Studio Setup
Exec=heretic-studio-setup
Icon=heretic-studio
Categories=Development;
Terminal=false
EOF

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE=$(dirname "$(readlink -f "$0")")
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.10 or newer is required to run Heretic Studio Setup." >&2
  exit 1
fi
exec python3 "$HERE/usr/src/installer/setup_app.py"
EOF
chmod +x "$APPDIR/AppRun"

python3 - "$APPDIR/heretic-studio.png" <<'PY'
import pathlib
import struct
import sys
import zlib

def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

width = height = 48
raw = b"".join(b"\x00" + (b"\x2f\x6b\xff" * width) for _ in range(height))
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
pathlib.Path(sys.argv[1]).write_bytes(png)
PY

write_format() {
  printf '%s\n' "$1" > "$DIST/linux-format.txt"
}

if curl -fsSL -o "$TOOL" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"; then
  chmod +x "$TOOL"
  if ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "$OUT"; then
    cp "$ROOT/installer/linux-install.sh" "$DIST/install-heretic-studio.sh"
    write_format "appimage"
    echo "Built $OUT"
    exit 0
  fi
  echo "appimagetool failed; falling back to tar.gz" >&2
else
  echo "Could not download appimagetool; falling back to tar.gz" >&2
fi

STAGE="$DIST/linux-stage"
rm -rf "$STAGE"
mkdir -p "$STAGE"
copy_tree "$STAGE"
python3 -m pip install --disable-pip-version-check --target "$STAGE/vendor" "pywebview>=5.3,<7"
cp "$ROOT/installer/linux-install.sh" "$STAGE/install-heretic-studio.sh"
chmod +x "$STAGE/install-heretic-studio.sh"
tar -czf "$ARCHIVE" -C "$STAGE" .
cp "$STAGE/install-heretic-studio.sh" "$DIST/install-heretic-studio.sh"
write_format "tar.gz"
echo "Built $ARCHIVE"
