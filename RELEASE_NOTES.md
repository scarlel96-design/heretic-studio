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
