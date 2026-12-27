# Heretic Studio (`v0.3.1`)

> Intuitive, security-hardened cross-platform desktop GUI for [p-e-w/heretic](https://github.com/p-e-w/heretic) v2.x — with a VRAM-aware Hugging Face model browser, Dark/Light/System themes, and Korean/English/Japanese i18n.
>
> **[p-e-w/heretic](https://github.com/p-e-w/heretic) v2.x를 위한 직관적이고 안전한 크로스플랫폼 데스크톱 GUI** — VRAM 기반 Hugging Face 모델 브라우저, 라이트/다크/시스템 테마, 한국어·영어·일본어 다국어 지원.

## 3-Step Quickstart / 빠른 시작

```bash
# 1. Clone this repository
git clone https://github.com/scarlel96-design/heretic-studio.git
cd heretic-studio

# 2. Launch (auto-creates .venv and prompts before installing backend/requirements.txt)
chmod +x run_desktop.sh && ./run_desktop.sh   # macOS / Linux
# OR on Windows: run_desktop.bat

# 3. Install Heretic v2.x CLI separately when ready for real GPU runs
pip install -U heretic-llm
```

> **Preview vs. Real GPU Execution / 프리뷰 vs. 실제 GPU 실행 안내**
> - Standalone/preview mode opens immediately without a GPU or `heretic-llm` installed.
> - Real model modification requires Python `3.10+`, PyTorch `2.6+`, a compatible GPU, and `pip install -U heretic-llm`.
> - Heretic v1.x TOML config keys (`good_prompts`, `bad_prompts`, `refusal_markers`, etc.) are **incompatible** with v2.x and are automatically flagged.

## VRAM Compatibility Badge Guide / VRAM 호환 배지 안내

Estimates are heuristic guidelines derived from model parameter count (`fp16 ≈ params_b × 2.4 GB`, `4-bit ≈ params_b × 0.75 + 1.0 GB`):

| Badge | Meaning | Recommended Setting |
| --- | --- | --- |
| `Comfortable (FP16)` / `여유 (FP16)` | Estimated FP16 fits within 85% of detected VRAM budget | Default (`quantization = "none"`) |
| `4-bit Recommended` / `4비트 권장` | Estimated 4-bit fits, FP16 may exceed VRAM | Enable `bnb_4bit` quantization |
| `Too Large` / `용량 초과` | Even 4-bit estimate exceeds detected VRAM budget | Choose a smaller tier model (`6–8 GB` / `12 GB`) |
| `Size Unknown` / `크기 미확인` | Parameter count could not be inferred from ID/tags | Check model card manually |

## Key Features / 주요 기능

- **VRAM-Aware Hugging Face Model Browser (`backend/hf_models.py`)**: 9 curated starter models across `6–8 GB`, `12 GB`, and `24 GB` tiers plus live HTTPS-only search (`follow_redirects=False`, 6s timeout, 1 MiB response cap, 300s TTL cache, graceful offline fallback).
- **Multi-language i18n (`locales/`)**: `ko-KR`, `en`, and `ja` with exact key/placeholder parity verified by unit tests (`word-break: keep-all`, live switching).
- **Theme & Window Controls**: Light / Dark / System theme support, `prefers-reduced-motion` CSS rules, and unified right-aligned Windows-style window controls (`—`, `□`, `×`) via `desktop.py` (`pywebview` with graceful browser fallback).
- **Automated Launcher**: `run_desktop.bat` / `run_desktop.sh` create `.venv` automatically and prompt before installing `backend/requirements.txt`.

## Security Posture / 보안 설계 요약

See [`SECURITY.md`](SECURITY.md) for full details:

- **Loopback-only API**: FastAPI binds strictly to `127.0.0.1` (never `0.0.0.0`).
- **Session Bearer Auth**: Mutating and sensitive endpoints require an ephemeral `secrets.token_urlsafe(32)` token verified with `secrets.compare_digest`.
- **Anti DNS Rebinding & Headers**: `HostValidationMiddleware`, narrow localhost CORS (`allow_credentials=False`), CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- **Encrypted Secret Storage (`backend/vault.py`)**: Primary OS `keyring` storage with audited `cryptography` (`Scrypt` KDF + `AES-256-GCM`, random salt/nonce, `0o600` POSIX permissions) fallback. Zero plaintext tokens in JSON, TOML, or `localStorage`.
- **Subprocess & Log Safety**: Strict `argv` execution with `shell=False` only, path-traversal guard (`resolve_safe_path`), and secret redaction (`hf_...`, `ghp_...`, `github_pat_...`, `Authorization: Bearer ...`) in SSE logs.

## Tests & Verification / 테스트 실행

```bash
python3 -m py_compile desktop.py backend/*.py
python3 -m unittest backend/test_backend.py -v
```

## Optional GitHub Actions Workflow (Manual Add)

Because automated tokens commonly omit the `workflow` scope, add the snippet below manually to `.github/workflows/upstream-heretic-check.yml` to check weekly upstream `p-e-w/heretic` releases and open a review issue without blind auto-merging:

```yaml
name: Check Upstream Heretic Releases

on:
  schedule:
    - cron: '0 1 * * 1'
  workflow_dispatch:

permissions:
  issues: write
  contents: read

jobs:
  check-upstream:
    runs-on: ubuntu-latest
    steps:
      - name: Query latest upstream p-e-w/heretic release
        id: upstream
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          set -euo pipefail
          API_URL="https://api.github.com/repos/p-e-w/heretic/releases/latest"
          HTTP_CODE=$(curl -sS -o /tmp/release.json -w "%{http_code}" -H "Accept: application/vnd.github+json" "$API_URL" || true)
          if [ "$HTTP_CODE" = "200" ]; then
            TAG=$(jq -r '.tag_name // empty' /tmp/release.json)
            URL=$(jq -r '.html_url // empty' /tmp/release.json)
            echo "tag=$TAG" >> "$GITHUB_OUTPUT"
            echo "url=$URL" >> "$GITHUB_OUTPUT"
          else
            echo "tag=" >> "$GITHUB_OUTPUT"
            echo "url=https://github.com/p-e-w/heretic/releases" >> "$GITHUB_OUTPUT"
          fi

      - name: Open review issue if new upstream release is detected
        if: steps.upstream.outputs.tag != ''
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          UPSTREAM_TAG: ${{ steps.upstream.outputs.tag }}
          UPSTREAM_URL: ${{ steps.upstream.outputs.url }}
        run: |
          set -euo pipefail
          TITLE="Upstream update available: p-e-w/heretic ${UPSTREAM_TAG}"
          EXISTING=$(gh issue list --state all --search "\"${TITLE}\" in:title" --json number --jq 'length')
          if [ "$EXISTING" -eq 0 ]; then
            gh issue create \
              --title "$TITLE" \
              --body "A new upstream release was detected: [${UPSTREAM_TAG}](${UPSTREAM_URL}).\n\nPlease review schema/breaking changes manually before updating backend/ and cutting a compatible Heretic Studio release."
          fi
```

## License & Attribution / 라이선스 및 출처

- Licensed under **AGPL-3.0-or-later** (`LICENSE`), matching upstream [p-e-w/heretic](https://github.com/p-e-w/heretic).
- Heretic Studio does **not** vendor upstream `heretic` core Python code; `heretic-llm` is used strictly as an external CLI dependency.
