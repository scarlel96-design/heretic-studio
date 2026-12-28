#!/bin/sh
# Install Heretic Studio under $HOME from an extracted source archive.
# AGPL-3.0-or-later. Does not vendor p-e-w/heretic core source.
set -eu

SRC=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
DEST="${HOME}/.local/share/heretic-studio"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

case "$DEST" in
  "$HOME"/.local/share/heretic-studio) ;;
  *)
    echo "Refusing install destination: $DEST" >&2
    exit 1
    ;;
esac

if [ ! -f "$SRC/desktop.py" ] || [ ! -f "$SRC/heretic_studio.html" ]; then
  echo "Run this script from the extracted Heretic Studio archive." >&2
  exit 1
fi

mkdir -p "$DEST" "$APPS"
cp -a "$SRC/desktop.py" "$SRC/heretic_studio.html" "$SRC/LICENSE" "$SRC/README.md" \
  "$SRC/run_desktop.sh" "$SRC/run_desktop.bat" "$DEST/"
if [ -d "$SRC/backend" ]; then cp -a "$SRC/backend" "$DEST/"; fi
if [ -d "$SRC/locales" ]; then cp -a "$SRC/locales" "$DEST/"; fi
if [ -d "$SRC/installer" ]; then cp -a "$SRC/installer" "$DEST/"; fi

ICON_LINE=""
if [ -f "$DEST/installer/brand/heretic-studio.png" ]; then
  ICON_LINE="Icon=$DEST/installer/brand/heretic-studio.png"
fi

cat > "$APPS/heretic-studio.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Heretic Studio
Exec=python3 "$DEST/desktop.py"
Path=$DEST
$ICON_LINE
Terminal=false
Categories=Development;
EOF

echo "Installed to $DEST"
echo "Launcher: $APPS/heretic-studio.desktop"
