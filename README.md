# Heretic Studio

> Intuitive, security-hardened cross-platform desktop GUI for [p-e-w/heretic](https://github.com/p-e-w/heretic) v2.x — with VRAM-aware Hugging Face model browser, Dark/Light/System themes, and Korean/English/Japanese i18n.
>
> **[p-e-w/heretic](https://github.com/p-e-w/heretic) v2.x를 위한 직관적이고 안전한 크로스플랫폼 데스크톱 GUI** — VRAM 기반 Hugging Face 모델 브라우저, 라이트/다크/시스템 테마, 한국어·영어·일본어 다국어 지원.

## Key Features / 주요 기능
- **VRAM-Aware Hugging Face Model Browser (`v0.3.1`)**: Curated starter models by VRAM tier (`6–8 GB`, `12 GB`, `24 GB`) plus live HTTPS-only search proxy with `follow_redirects=False`, 1 MiB response cap, TTL caching, and estimated FP16/4-bit VRAM badges (with text + icon indicators).
- **Auto Venv & Dependency Launchers**: `run_desktop.bat` (Windows) and `run_desktop.sh` (macOS/Linux) automatically detect/create `.venv` and prompt cleanly before installing `backend/requirements.txt`.
- **Multi-language i18n (`locales/`)**: `ko-KR`, `en`, and `ja` with browser/OS locale detection, live switching without reload, `word-break: keep-all`, and automated key/placeholder parity tests.
- **Security Hardening (`SECURITY.md`)**: Strictly `127.0.0.1` binding, per-session Bearer token authentication (`secrets.compare_digest`), Host validation & strict CORS/CSP headers, OS `keyring` + Scrypt/AES-256-GCM encrypted vault (`0o600`), `shell=False` argv execution, and log secret redaction.
- **Cross-Platform Window Controls**: Unified right-aligned Windows-style controls (`—`, `□`, `×`) across Windows, macOS, and Linux via `desktop.py` (`pywebview` with graceful browser fallback).

## 3-Step Quickstart / 빠른 시작
```bash
# 1. Clone this standalone repository
git clone https://github.com/scarlel96-design/heretic-studio.git
cd heretic-studio

# 2. Launch (auto-creates .venv and prompts to install backend/requirements.txt)
chmod +x run_desktop.sh && ./run_desktop.sh   # macOS / Linux
# OR on Windows: run_desktop.bat

# 3. Install Heretic v2.x CLI separately when ready for real GPU runs
pip install -U heretic-llm
```

> **Note**: Standalone/preview mode works immediately without a GPU or `heretic-llm` installed. Live model modification requires Python `3.10+`, PyTorch `2.6+`, and a compatible GPU.

## Tests & Verification
```bash
python3 -m unittest backend/test_backend.py -v
```

## Optional GitHub Actions Workflow
To monitor upstream `p-e-w/heretic` releases weekly and open a review Issue (without blind auto-merging breaking changes), add the workflow YAML from the repository docs into `.github/workflows/upstream-heretic-check.yml`.

## License & Attribution
- Licensed under **AGPL-3.0-or-later** (`LICENSE`), complying with upstream [p-e-w/heretic](https://github.com/p-e-w/heretic).
- Heretic Studio does **not** vendor upstream `heretic` core Python code; `heretic-llm` is used strictly as an external dependency.
