# Heretic Studio v0.4.0 — Release Notes (DRAFT — Pending Owner Approval)

> **Status**: Draft candidate prepared from `v0.4.0-rc.1` (`agent/antigravity/HS-AG-R04`).  
> **Release action**: Tagging, version promotion (`0.4.0-rc.1` → `0.4.0`), `main` merge, and GitHub Release publication are **NOT executed** until explicit owner approval.  
> **License**: **AGPL-3.0-or-later** (inherited from upstream [p-e-w/heretic](https://github.com/p-e-w/heretic)).

---

## 1. Final Product Feature List

- **Native Tauri v2 Desktop Shell (`src-tauri/`)**:
  - Cross-platform frameless desktop shell with Windows-style right-aligned window controls (`—`, `□`, `×`).
  - Standalone bundled PyInstaller Python sidecar (`heretic-studio-backend`) — runs without requiring system Python for the GUI bridge.
  - Strict local security boundary: `127.0.0.1` loopback binding, per-session 256-bit Bearer token passed via environment variable only (never CLI argv or URL query string), strict `Host` validation (including IPv6 bracket handling), narrow Tauri/localhost CORS allowlist, defensive CSP/security headers, and Windows Job Object (`KILL_ON_JOB_CLOSE`) + Unix process-group/stdin-EOF cleanup.
- **Real Heretic v2.x CLI Job Execution & Live SSE Logging**:
  - Connected `POST /api/jobs/start`, `GET /api/jobs/{job_id}`, `POST /api/jobs/{job_id}/cancel`, and `GET /api/jobs/{job_id}/logs` (Bearer-header Fetch streaming SSE, secret redaction).
  - Distinguishes **Dry-Run**, **Live Heretic CLI**, and **Demo Preview** modes cleanly, with explicit confirmation before live GPU runs.
  - Real `heretic-llm` v2.1+ TOML (`[[modifiers]]`, `[[scorers]]`, `[modifier.*]`) and `--model` CLI flag generation plus non-interactive export flags (`--checkpoint-action`, `--trial-index`, `--model-action`, `--save-directory`, `--export-strategy`).
  - Concurrency-hardened `JobManager`: spawn-vs-cancel race protection, non-blocking cancellation responses, `FastAPI` lifespan cleanup, and Windows process-tree cleanup on cancellation.
- **Multilingual Offline-Ready Studio UI**:
  - Default English (`en`) locale with full 8-language support (`en`, `ko-KR`, `ja`, `zh-CN`, `de`, `es`, `fr`, `pt-BR`), Light / Dark / System themes, and runtime status persistence across `applyI18n()`.
  - VRAM-aware Hugging Face model browser (curated starter list + live HTTPS search proxy with offline fallback) and OS keyring / AES-256-GCM encrypted fallback vault (`0o600`).

---

## 2. Supported Operating Systems & Architectures

| Platform | Target Triple | Distribution Format | Signing / Notarization |
| --- | --- | --- | --- |
| Windows 10/11 (64-bit) | `x86_64-pc-windows-msvc` | Premium Installer (`*_x64-installer.exe`) & Branded NSIS (`*_x64-setup.exe`) | Unsigned (SmartScreen warning expected) |
| Linux (64-bit) | `x86_64-unknown-linux-gnu` | Debian Package (`*_amd64.deb`) & AppImage (`*_amd64.AppImage`) | Unsigned (SHA-256 verified) |
| macOS (Apple Silicon) | `aarch64-apple-darwin` | Branded Disk Image (`*_aarch64.dmg`) & App Bundle (`Heretic Studio.app.tar.gz`) | Ad-hoc linker-signed, Not notarized (Gatekeeper warning expected) |

---

## 3. Changelog (from `v0.3.1` / `v0.3.2-setup` to `v0.4.0` Candidate)

### Security & Stability
- Fixed Windows Job Object & sidecar cold-start timeout (raised health check timeout to 30s with early child exit detection).
- Fixed `backend/runner.py` re-entrant lock deadlock when cancelling completed jobs, spawn-vs-cancel race, blocking cancel HTTP wait, and backend shutdown active-job cleanup (`FastAPI` lifespan).
- Hardened `HostValidationMiddleware` for bracketed IPv6 `Host` headers and hardened `write_bundle_checksums.py` against path traversal/symlinks.
- Added full PE32+ / ELF64 / Mach-O ARM64 binary header & section/segment architecture verification (`scripts/verify_binary_arch.py`).

### Real Heretic v2.x CLI & GPU Integration
- Fixed `backend/config_builder.py` & UI preview to emit real `heretic-llm 2.1.0` `--model` flags and `[[modifiers]]` / `[[scorers]]` TOML array-of-tables schema.
- Fixed Windows UTF-8 subprocess streaming (`PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, `stdin=DEVNULL`) to prevent cp949 crashes on Rich Unicode output.
- Allowed Windows local model paths (`\`) in `HereticConfigRequest` while retaining strict shell-metacharacter rejection.

### UI / i18n / Packaging & Premium Installer (R04)
- Added native Windows Premium Installer Bootstrapper (`installer-bootstrapper/` → `Heretic Studio_<version>_x64-installer.exe`) wrapping the verified Tauri v2 NSIS engine with compile-time SHA-256 verification, 7-step guided UX, Light/Dark/System live theme switching, 8-language support, Open UI accessible dialogs, `prefers-reduced-motion` support, automatic WebView2-missing fallback to branded NSIS GUI, and `/S /D=...` silent compatibility while preserving a single Add/Remove Programs entry and single `uninstall.exe`.
- Upgraded cross-platform distribution branding (`scripts/generate_installer_assets.py`): custom cobalt/obsidian Windows NSIS sidebar (`164×314`) and header (`150×57`) BMPs, custom macOS Apple Silicon DMG drag-to-Applications background (`660×400`), and enhanced Linux DEB metadata + `256×256` brand icon + unified first-run `#setup` screen.
- Fixed default locale fallback in `studio.ts` and `heretic_studio.html` so fresh sessions default to English (`en`) and `auto` maps all 8 locales with English fallback.
- Unified runtime status rendering (`renderRuntimeStatus()`) so language switching preserves active/completed/error job state.
- Removed unused `src-tauri/ci-skip-before-build.json` workaround after verifying default-config 3-OS Tauri builds.

---

## 4. Planned Download Files & Checksums

Final release filenames (for proposed `v0.4.0`, verified at RC `0.4.0-rc.1` SHA-256 in `SHA256SUMS-release-rc1.txt`):

- `Heretic Studio_<version>_x64-installer.exe` (Windows x86_64 Premium Installer Bootstrapper)
- `Heretic Studio_<version>_x64-setup.exe` (Windows x86_64 Branded NSIS Installer)
- `Heretic Studio_<version>_amd64.deb` (Linux x86_64 Debian/Ubuntu)
- `Heretic Studio_<version>_amd64.AppImage` (Linux x86_64 portable AppImage)
- `Heretic Studio_<version>_aarch64.dmg` (macOS Apple Silicon DMG)
- `Heretic Studio.app.tar.gz` (macOS Apple Silicon `.app` archive)
- `SHA256SUMS.txt` (combined LF-normalized SHA-256 manifest)

---

## 5. Attribution & Licensing

- **Heretic Studio** is licensed under **GNU Affero General Public License v3.0 or later (`AGPL-3.0-or-later`)**. See [LICENSE](../../LICENSE).
- Upstream LLM ablation engine **[p-e-w/heretic](https://github.com/p-e-w/heretic)** (`heretic-llm`) is NOT vendored inside Heretic Studio binaries and must be installed separately by the user (`pip install -U heretic-llm`).
- Open-source runtime dependencies include Tauri v2, React, Vite, FastAPI, Uvicorn, Pydantic, Cryptography, and PyInstaller.
