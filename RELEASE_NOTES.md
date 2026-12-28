# Heretic Studio v0.3.2-setup

## Animated setup
- Offline five-step setup UI (`installer/setup_ui.html`) and pywebview bridge (`installer/setup_app.py`).
- Release artifacts: `Heretic-Studio-Setup-win-x64.exe` (PyInstaller, no Inno Setup), `Heretic-Studio-mac-arm64.dmg` (`.app` + `hdiutil`), and `Heretic-Studio-linux-x86_64.AppImage` when AppImage tooling succeeds. If the Linux builder cannot produce an AppImage, the release contains `Heretic-Studio-linux-x86_64.tar.gz` and `install-heretic-studio.sh` instead, and that archive is the format for the tag.
- `heretic-llm` remains an optional external CLI. p-e-w/heretic core source is not vendored. License: **AGPL-3.0-or-later**.

## Unsigned builds
These installers are not code-signed.

- **Windows SmartScreen** may warn that `Heretic-Studio-Setup-win-x64.exe` is unrecognized. Choose **More info**, then **Run anyway**.
- **macOS Gatekeeper** may block `Heretic-Studio-mac-arm64.dmg` and the setup app. Open the app from the context menu, or allow it in **System Settings → Privacy & Security**.
- On Linux, mark an AppImage executable (`chmod +x`) before launching it.

## Checksums
Verify every installer file against `SHA256SUMS.txt` attached to this release. A mismatch means the download must not be installed.

# Heretic Studio v0.3.1

## Highlights
- **100% Offline-Ready UI (`heretic_studio.html`)**: Removed external CDN dependencies (`tailwindcss`, `chart.js`, `lucide`) in favor of self-contained inline CSS utilities, lightweight SVG icons, and native high-DPI Canvas charts (`0` console errors in offline/sandboxed Chromium).
- **8-Language Localization (`locales/`)**: Added `zh-CN`, `de`, `es`, `fr`, and `pt-BR` alongside `en`, `ko-KR`, and `ja`. Added dynamic key & `{placeholder}` parity test (`backend/test_backend.py`: 21/21 passing) and safe allowlisted `GET /locales/{locale_file}` route in `backend/app.py`.
- **VRAM-Aware Hugging Face Model Browser**: 9 curated starter models (`6–8 GB`, `12 GB`, `24 GB`) plus live HTTPS-only proxy (`follow_redirects=False`, 1 MiB cap, 300s TTL cache).
- **Visual QA Harness (`scripts/capture_screenshots.py`)**: Deterministic screenshot and layout verification script across desktop (`1440×900` Light/Dark, `ko-KR`/`en`) and mobile (`390×844`).
- **Security Posture**: `127.0.0.1` loopback binding, per-session Bearer auth (`secrets.compare_digest`), DNS rebinding `Host` validation, OS `keyring` + `Scrypt`/`AES-256-GCM` fallback vault (`0o600`), `shell=False` execution, and SSE log redaction.

## Checksums
Verify integrity against `SHA256SUMS.txt` attached to this release.

## License
Licensed under **AGPL-3.0-or-later**. Upstream `p-e-w/heretic` CLI (`heretic-llm`) is invoked strictly as an external dependency.
