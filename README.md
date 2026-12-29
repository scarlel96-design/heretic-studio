<div align="center">

# Heretic Studio

**Intuitive, security-hardened cross-platform desktop GUI for [p-e-w/heretic](https://github.com/p-e-w/heretic) v2.x**  
VRAM-aware Hugging Face model browser · Dark/Light/System themes · **8 locales** (`en`, `ko-KR`, `ja`, `zh-CN`, `de`, `es`, `fr`, `pt-BR`)

[![Version](https://img.shields.io/badge/version-v0.4.0--rc.1-2563eb?style=flat-square)](VERSION)
[![License](https://img.shields.io/badge/license-AGPL--3.0--or--later-16a34a?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10--3.12-3776ab?style=flat-square)](backend/requirements.txt)
[![Languages](https://img.shields.io/badge/i18n-8%20locales-6366f1?style=flat-square)](locales/)
[![Status](https://img.shields.io/badge/status-Release%20Candidate%20(v0.4.0--rc.1)-2563eb?style=flat-square)](#key-features--verification-status)

[English](#why-heretic-studio) · [한국어](#-한국어-안내) · [Quickstart](#3-step-quickstart) · [Security](#security--privacy-summary) · [Issues](https://github.com/scarlel96-design/heretic-studio/issues)

</div>

## Screenshots

Captured from the local `127.0.0.1` server (`scripts/capture_screenshots.py`).

<p align="center">
  <img src="docs/screenshots/01_desktop_light_en.png" alt="Desktop, light theme, English" width="780">
</p>
<p align="center">
  <img src="docs/screenshots/02_desktop_dark_en.png" alt="Desktop, dark theme, English" width="780">
</p>
<p align="center">
  <img src="docs/screenshots/03_desktop_models_picker_en.png" alt="Hugging Face model picker, English" width="780">
</p>
<p align="center">
  <img src="docs/screenshots/04_mobile_light_en.png" alt="Mobile, light theme, English" width="320">
</p>
<p align="center">
  <img src="docs/screenshots/05_desktop_dark_ko.png" alt="Desktop, dark theme, Korean" width="780">
</p>

## Why Heretic Studio?

Configuring `p-e-w/heretic` v2.x from the command line means memorizing TOML plugin keys, model repository IDs, and VRAM limits. Heretic Studio wraps that workflow in a clean, local-first desktop interface without sacrificing transparency or security:

- **VRAM-Aware Hugging Face Model Browser**: 9 curated starter models across `6–8 GB`, `12 GB`, and `24 GB` tiers, plus a live HTTPS-only search proxy (`backend/hf_models.py`) with estimated FP16 / 4-bit VRAM fit badges.
- **Native Tauri v2 Desktop Shell & Bundled Sidecar (`src-tauri/`)**: Frameless cross-platform shell with Windows-style right-aligned window controls (`—`, `□`, `×`), standalone PyInstaller Python sidecar (`heretic-studio-backend`), Windows Job Object (`KILL_ON_JOB_CLOSE`) + Unix process-group cleanup, and legacy `desktop.py` launcher preserved for source runs.
- **Accessible & Multilingual UI (8 Locales)**: Light / Dark / System themes, `prefers-reduced-motion` support, responsive desktop & mobile layouts, and complete locale packs under `locales/` for **`en`**, **`ko-KR`**, **`ja`**, **`zh-CN`**, **`de`**, **`es`**, **`fr`**, and **`pt-BR`** backed by automated key/placeholder parity tests.
- **Hardened Local Bridge**: Loopback-only FastAPI backend (`127.0.0.1`) with per-session Bearer auth, OS `keyring` + `Scrypt`/`AES-256-GCM` secret vault, `shell=False` execution, and SSE log redaction.

> **Standalone HTML Sync Note**: The 5 new locale packs (`zh-CN`, `de`, `es`, `fr`, `pt-BR`) are committed and tested under `locales/`. If you run the standalone `heretic_studio.html` preview file offline, sync the `<option>` entries inside `#lang-select` when uploading the latest HTML.

## Architecture

```mermaid
flowchart LR
  UI["UI (heretic_studio.html)<br/>i18n · Themes · Model Picker"]
  Bridge["pywebview WindowAPI<br/>or Localhost FastAPI<br/>(127.0.0.1 + Bearer Token)"]
  HF["HF Hub API Proxy<br/>(HTTPS · 1 MiB cap · TTL cache)"]
  Vault["SecretVault<br/>(OS Keyring / Scrypt + AES-256-GCM)"]
  CLI["heretic CLI (v2.x)<br/>(subprocess argv · shell=False)"]

  UI <-->|"IPC / Local HTTP + SSE"| Bridge
  Bridge <-->|"GET /api/models/*"| HF
  Bridge <-->|"Internal token read"| Vault
  Bridge <-->|"HERETIC_CONFIG_FILE (0o600)"| CLI
```

## 3-Step Quickstart

### Windows (PowerShell)

```powershell
# 1. Clone the repository
git clone https://github.com/scarlel96-design/heretic-studio.git
cd heretic-studio

# 2. Run the launcher (creates .venv and prompts before installing backend/requirements.txt)
.\run_desktop.bat

# 3. Install upstream Heretic v2.x CLI separately when ready for real GPU runs
pip install -U heretic-llm
```

### macOS / Linux

```bash
# 1. Clone the repository
git clone https://github.com/scarlel96-design/heretic-studio.git
cd heretic-studio

# 2. Run the launcher (creates .venv and prompts before installing backend/requirements.txt)
chmod +x run_desktop.sh && ./run_desktop.sh

# 3. Install upstream Heretic v2.x CLI separately when ready for real GPU runs
pip install -U heretic-llm
```

### Native Distribution Installers (`v0.4.0-rc.1` / Tauri v2)

See [`docs/release-v0.4.0/USER_INSTALL_AND_GPU_GUIDE.md`](docs/release-v0.4.0/USER_INSTALL_AND_GPU_GUIDE.md) for complete installation, GPU setup, and troubleshooting instructions.

- **Windows (`x86_64`)**:
  - **Primary Recommended Installer**: `Heretic Studio_<version>_x64-installer.exe` (Native 7-step Premium Installer Bootstrapper with Light/Dark/System themes, 8 languages, compile-time SHA-256 verification of the embedded NSIS engine, `/S /D=...` silent support, and automatic WebView2-missing fallback).
  - **Alternative Direct NSIS Installer**: `Heretic Studio_<version>_x64-setup.exe` (branded NSIS engine, single Add/Remove Programs entry and `uninstall.exe`).
- **Linux (`x86_64`)**: `Heretic Studio_<version>_amd64.deb` (Debian/Ubuntu) and `Heretic Studio_<version>_amd64.AppImage` (portable; use `APPIMAGE_EXTRACT_AND_RUN=1` if FUSE is unavailable).
- **macOS (`aarch64` / Apple Silicon only)**: `Heretic Studio_<version>_aarch64.dmg` (custom drag-to-Applications disk image) and `Heretic Studio.app.tar.gz`.

**Important Known Limitations & Security Notice**:
- **Unsigned / Un-notarized Binaries**: Windows binaries are **unsigned** (SmartScreen warning expected — verify SHA-256 first) and macOS binaries are **ad-hoc signed and not notarized by Apple** (Gatekeeper warning expected — open via Finder → Control-click → Open; do not globally disable Gatekeeper).
- **External Heretic CLI**: `p-e-w/heretic` (`heretic-llm` v2.x) is **NOT vendored** inside installers and must be installed separately (`pip install -U heretic-llm`) for live GPU execution.
- **Model Formats & VRAM**: Heretic v2.x operates on Hugging Face `transformers` (`safetensors`/PyTorch) models and does **not** accept standalone `.gguf` files as direct CLI input. Consumer 4 GB VRAM GPUs support small models (e.g. `135M`–`500M`) or 4-bit quantized small models with low `batch_size`.
- **Linux Runtime Verification Scope**: Automated Linux verification runs under Xvfb CI (`ubuntu-latest`), separate from physical desktop compositors.

> **Legacy Python Setup (`installer/setup_app.py`, `0.3.2`)**: Preserved in `installer/` for historical compatibility and regression tests; it is **not** the primary Tauri v2 desktop product installer.

### Standalone Preview Mode

Opening `heretic_studio.html` directly in a modern browser activates **Standalone Preview Mode** immediately—no GPU or `heretic-llm` installation is required to explore controls, curated starter models, themes, and TOML generation.

> **Repository Sync Note**: `heretic_studio.html` (v0.3.1) is in the repository root next to `desktop.py`. SHA-256 of the committed file is `0e8015c49ab5988f35ca7d59931d3e9939af6662cba36bacbbf4a41749165853`.

## Key Features & Verification Status

| Area | Details | Status |
| --- | --- | --- |
| **Backend API & Security Tests** | `py_compile` + `unittest` (`backend/test_backend.py`: 21/21 passing) | Verified (CI/Sandbox) |
| **i18n Parity (8 Locales)** | Dynamic key & `{placeholder}` parity across `en`, `ko-KR`, `ja`, `zh-CN`, `de`, `es`, `fr`, `pt-BR` | Verified (Automated) |
| **VRAM Fit Badges (Heuristic)** | `Comfortable (FP16)`, `4-bit Recommended`, `Too Large`, `Size Unknown` across `6–8 GB`, `12 GB`, `24 GB` tiers (`fp16 ≈ params_b × 2.4 GB`, `4-bit ≈ params_b × 0.75 + 1.0 GB`) | Verified (Unit Tested) |
| **Responsive Layout & Controls** | Zero horizontal overflow across `1280×800`, `1440×900`, `1920×1080`, `390×844` × Light/Dark × `ko-KR`/`en`/`ja`; `prefers-reduced-motion`; right-aligned window controls | Verified (Headless Chromium) |
| **Native `pywebview` & OS `keyring`** | Windows 11 / macOS Keychain / Linux SecretService & KWallet | Community Testing Needed ([Issue #1](https://github.com/scarlel96-design/heretic-studio/issues/1)) |
| **Live GPU `heretic` v2.x CLI Run** | Real VRAM peak comparison (`none` vs `bnb_4bit`), SSE streaming, cancellation, `reproduce.latest.json` | Community Testing Needed ([Issue #2](https://github.com/scarlel96-design/heretic-studio/issues/2)) |

> **v1.x Compatibility Guard**: Heretic `v1.x` config keys (`good_prompts`, `bad_prompts`, `refusal_markers`, etc.) are incompatible with `v2.x`. The validator flags them automatically and generates `v2.x` plugin schema TOML only.

## Security & Privacy Summary

Full details are documented in [`SECURITY.md`](SECURITY.md).

| Control | Implementation |
| --- | --- |
| **Network Exposure** | Binds strictly to `127.0.0.1` (never `0.0.0.0`) |
| **DNS Rebinding & CORS** | `HostValidationMiddleware` rejects non-loopback `Host` headers; narrow localhost CORS (`allow_credentials=False`) |
| **Authentication** | Ephemeral per-session Bearer token (`secrets.token_urlsafe(32)`) checked with `secrets.compare_digest` |
| **HTTP Security Headers** | `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` |
| **Secret Storage at Rest** | Primary OS `keyring`; fallback `EncryptedFileVault` using audited `cryptography` (`Scrypt` KDF + `AES-256-GCM`, random salt/nonce, atomic `0o600` POSIX write) |
| **Subprocess & Path Safety** | Strict `argv` execution with `shell=False` only; `resolve_safe_path()` blocks path traversal |
| **Log Redaction** | SSE streams and log buffers mask `hf_...`, `ghp_...`, `github_pat_...`, and `Authorization: Bearer ...` |
| **Remote API Safety** | HTTPS-only GitHub/HF calls with `follow_redirects=False`, timeouts, `1 MiB` response cap, TTL caching |

## Upstream Update Strategy & Roadmap

Heretic Studio tracks upstream [p-e-w/heretic](https://github.com/p-e-w/heretic) **v2.x** releases over HTTPS via `backend/updater.py` and displays **Studio GUI**, **local `heretic` CLI**, and **upstream latest release** versions side by side. Breaking upstream releases are **never blindly auto-merged**; review schema changes manually before updating.

- [ ] Complete OS `pywebview` / `keyring` matrix ([Issue #1](https://github.com/scarlel96-design/heretic-studio/issues/1))
- [ ] Complete real GPU `heretic` v2.x E2E run checklist ([Issue #2](https://github.com/scarlel96-design/heretic-studio/issues/2))
- [x] Add verified Light / Dark / Model Picker screenshots under `docs/screenshots/`
- [ ] Add `.github/workflows/upstream-heretic-check.yml` manually to open weekly upstream release review issues
- [ ] Publish tagged `v0.3.1` GitHub Release with SHA-256 checksums

### Running Tests Locally

```bash
python3 -m py_compile desktop.py backend/*.py installer/setup_app.py installer/test_installer.py
python3 -m unittest backend/test_backend.py installer/test_installer.py -v
```

---

## 🇰🇷 한국어 안내

**Heretic Studio**는 [p-e-w/heretic](https://github.com/p-e-w/heretic) v2.x CLI의 설정·모델 선택·실행 과정을 직관적이고 안전하게 다루기 위한 **로컬 전용 데스크톱 GUI**입니다.

<p align="center">
  <img src="docs/screenshots/01_desktop_light_en.png" alt="데스크톱, 라이트 테마, 영어" width="780">
</p>
<p align="center">
  <img src="docs/screenshots/02_desktop_dark_en.png" alt="데스크톱, 다크 테마, 영어" width="780">
</p>
<p align="center">
  <img src="docs/screenshots/03_desktop_models_picker_en.png" alt="Hugging Face 모델 피커, 영어" width="780">
</p>
<p align="center">
  <img src="docs/screenshots/04_mobile_light_en.png" alt="모바일, 라이트 테마, 영어" width="320">
</p>
<p align="center">
  <img src="docs/screenshots/05_desktop_dark_ko.png" alt="데스크톱, 다크 테마, 한국어" width="780">
</p>

### 핵심 가치
- **VRAM 기반 Hugging Face 모델 브라우저**: `6–8 GB`, `12 GB`, `24 GB` 구간별 추천 시작 모델 9종과 실시간 HTTPS 검색(FP16 / 4비트 추정 메모리 배지)으로 `owner/repo` ID를 외울 필요가 없습니다.
- **크로스플랫폼 통합 창 & 8개 언어 지원**: `pywebview` 기반 프레임리스 런처(우측 정렬 `—`, `□`, `×` 창 제어 버튼), 라이트/다크/시스템 테마, **`en`, `ko-KR`, `ja`, `zh-CN`, `de`, `es`, `fr`, `pt-BR`** 8개 로케일 팩(키·플레이스홀더 자동 검증)을 제공합니다.
- **엄격한 로컬 보안**: `127.0.0.1` 전용 FastAPI, 세션 Bearer 토큰(`secrets.compare_digest`), DNS 리바인딩 방어(`Host` 검증), OS `keyring` 및 `Scrypt`+`AES-256-GCM`(`0o600`) 암호화 볼트, `shell=False` 실행, SSE 로그 내 토큰 마스킹을 적용했습니다.

### 3단계 빠른 시작
1. **저장소 복제**: `git clone https://github.com/scarlel96-design/heretic-studio.git && cd heretic-studio`
2. **실행**: Windows는 `.\run_desktop.bat`, macOS/Linux는 `chmod +x run_desktop.sh && ./run_desktop.sh` 실행 (`.venv` 자동 생성 및 의존성 설치 확인)
3. **실제 GPU 실행 시 CLI 별도 설치**: `pip install -U heretic-llm` (GPU가 없어도 `heretic_studio.html`을 브라우저로 열어 스탠드얼론 프리뷰를 바로 확인할 수 있습니다.)
4. **설치 마법사**: `python installer/setup_app.py`. 릴리스 실행 파일은 서명되어 있지 않으므로 Windows SmartScreen과 macOS Gatekeeper가 확인을 요청할 수 있습니다.

### 안내 및 기여 참여
- `backend/test_backend.py` 단위/보안/i18n 테스트(21/21, 8개 로케일 동적 검증)와 Headless Chromium 반응형 레이아웃 검증(24조합, 가로 오버플로우 0건)은 통과했으나, **실제 GPU `heretic` 실행과 네이티브 OS `pywebview`·`keyring` 동작은 커뮤니티 검증이 필요합니다.**
- 기여 가이드: [`CONTRIBUTING.md`](CONTRIBUTING.md) · OS별 검증: [Issue #1](https://github.com/scarlel96-design/heretic-studio/issues/1) · GPU E2E 체크리스트: [Issue #2](https://github.com/scarlel96-design/heretic-studio/issues/2)

## License & Attribution

- Licensed under **AGPL-3.0-or-later** ([`LICENSE`](LICENSE)), matching upstream [p-e-w/heretic](https://github.com/p-e-w/heretic).
- Heretic Studio does **not** vendor upstream `heretic` core Python source code; `heretic-llm` is invoked strictly as an external CLI dependency.
