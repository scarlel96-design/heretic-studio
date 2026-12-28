#!/bin/sh
# Install Heretic Studio from an extracted source archive.
# AGPL-3.0-or-later. Does not vendor p-e-w/heretic core source.
# The shared installer writes install-manifest.json and shortcut ownership.
set -eu

SRC=$(CDPATH= cd -- "$(dirname "$0")" && pwd)

if [ ! -f "$SRC/desktop.py" ] || [ ! -f "$SRC/heretic_studio.html" ]; then
  echo "Run this script from the extracted Heretic Studio archive." >&2
  exit 1
fi
if [ ! -f "$SRC/backend/requirements.txt" ]; then
  echo "backend/requirements.txt is missing." >&2
  exit 1
fi
if [ ! -f "$SRC/installer/setup_app.py" ]; then
  echo "installer/setup_app.py is missing." >&2
  exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.10 or newer is required." >&2
  exit 1
fi

exec python3 "$SRC/installer/setup_app.py" \
  --install-linux-fallback "$SRC"
