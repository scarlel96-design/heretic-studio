#!/bin/sh
# Build Heretic-Studio-mac-arm64.dmg with hdiutil.
# AGPL-3.0-or-later. The .app launches the setup UI; it does not vendor heretic core.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
DIST="$ROOT/dist"
APP="$DIST/Heretic Studio Setup.app"
OUT="$DIST/Heretic-Studio-mac-arm64.dmg"

mkdir -p "$DIST"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

cp -a "$ROOT/heretic_studio.html" "$ROOT/desktop.py" "$ROOT/LICENSE" "$ROOT/README.md" \
  "$ROOT/RELEASE_NOTES.md" "$ROOT/SECURITY.md" "$ROOT/CONTRIBUTING.md" \
  "$ROOT/run_desktop.bat" "$ROOT/run_desktop.sh" "$ROOT/build_pyinstaller.spec" \
  "$ROOT/SHA256SUMS.txt" \
  "$APP/Contents/Resources/"
cp -a "$ROOT/backend" "$ROOT/locales" "$ROOT/installer" "$APP/Contents/Resources/"
find "$APP" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

python3 -m pip --version >/dev/null 2>&1 || python3 -m ensurepip --upgrade
python3 -m pip install --disable-pip-version-check --target "$APP/Contents/Resources/vendor" "pywebview>=5.3,<7"
cp "$ROOT/installer/brand/heretic-studio.icns" "$APP/Contents/Resources/HereticStudio.icns"

cat > "$APP/Contents/MacOS/launch" <<'EOF'
#!/bin/bash
ROOT="$(cd "$(dirname "$0")/../Resources" && pwd)"
if ! command -v python3 >/dev/null 2>&1; then
  osascript -e 'display dialog "Python 3.10 or newer is required to run Heretic Studio Setup." buttons {"OK"}'
  exit 1
fi
exec python3 "$ROOT/installer/setup_app.py"
EOF
chmod +x "$APP/Contents/MacOS/launch"

cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Heretic Studio Setup</string>
<key>CFBundleDisplayName</key><string>Heretic Studio Setup</string>
<key>CFBundleIdentifier</key><string>design.scarlel96.heretic-studio.setup</string>
<key>CFBundleVersion</key><string>0.3.2</string>
<key>CFBundleShortVersionString</key><string>0.3.2</string>
<key>CFBundleExecutable</key><string>launch</string>
<key>CFBundleIconFile</key><string>HereticStudio</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>LSMinimumSystemVersion</key><string>11.0</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
EOF

rm -f "$OUT"
hdiutil create -volname "Heretic Studio" -srcfolder "$APP" -ov -format UDZO "$OUT"
echo "Built $OUT"
