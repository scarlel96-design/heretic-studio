# Heretic Studio v0.4.0 — Installation, GPU/CLI Requirements & Troubleshooting Guide

> **License**: AGPL-3.0-or-later | **Upstream Engine**: [p-e-w/heretic](https://github.com/p-e-w/heretic) (`heretic-llm` v2.x, installed separately)

---

## 1. System Requirements

### Desktop Application (GUI + Embedded Sidecar)
- **Windows**: Windows 10/11 (x86_64) with WebView2 Runtime (pre-installed on Windows 11 / updated Windows 10), 4 GB+ RAM, 300 MB disk space.
- **Linux**: Ubuntu 22.04/24.04 or compatible x86_64 distribution with `libwebkit2gtk-4.1-0` and `libgtk-3-0`, 4 GB+ RAM, 300 MB disk space.
- **macOS**: macOS 13+ on Apple Silicon (`arm64` / M1–M4), 4 GB+ RAM, 300 MB disk space.

### Real GPU Heretic CLI Execution (Optional External Dependency)
- **Python**: Python 3.10–3.12 (recommended 3.12) in a dedicated virtual environment.
- **PyTorch + Accelerator**:
  - NVIDIA CUDA GPU (recommended 8 GB+ VRAM for 3B–8B 4-bit models; 4 GB VRAM verified with small models such as `HuggingFaceTB/SmolLM2-135M-Instruct` or 4-bit `bnb_4bit` quantization with reduced batch size).
  - Apple Silicon MPS (experimental via PyTorch MPS).
- **Heretic CLI**: `pip install -U heretic-llm` (verified with `heretic-llm 2.1.0`).
- **Model Format Compatibility**:
  - **Supported**: Hugging Face Hub CausalLM / ImageTextToText repositories (e.g., `org/model`) and local Hugging Face `safetensors`/PyTorch directories (`config.json` + `tokenizer*` + `*.safetensors`).
  - **NOT Supported as CLI Input**: Standalone `.gguf` quantized files (Heretic v2.1.0 requires `transformers` + `peft` weight access and skips `gguf` repositories).

---

## 2. User Installation Instructions

Always verify downloaded files against `SHA256SUMS.txt` before installation.

### Windows (`x86_64`)
1. Verify SHA-256:
   ```powershell
   Get-FileHash ".\Heretic Studio_<version>_x64-installer.exe" -Algorithm SHA256
   ```
2. Run **`Heretic Studio_<version>_x64-installer.exe`** (Recommended Premium Installer Bootstrapper) for the guided 7-step Light/Dark/System, 8-language installation experience with real SHA-256 payload verification and rollback protection.
   - **Direct / Fallback NSIS Engine**: `Heretic Studio_<version>_x64-setup.exe` is also provided directly (and embedded inside `*-installer.exe`). If WebView2 Runtime is unavailable, `*-installer.exe` automatically falls back to the branded NSIS GUI (or force with `--force-nsis-gui`).
   - **Silent Install / Uninstall** (both EXEs support identical NSIS flags):
     ```powershell
     & ".\Heretic Studio_<version>_x64-installer.exe" /S /D=C:\Path\To\Heretic Studio
     # Uninstall silently without deleting %USERPROFILE%\.heretic_studio user data:
     & "C:\Path\To\Heretic Studio\uninstall.exe" /S
     ```
3. Because this release is **unsigned**, Windows SmartScreen may show *"Windows protected your PC"*. Click **More info** → **Run anyway** only after verifying the SHA-256 digest.
4. Launch **Heretic Studio** from the Start Menu or install directory. Uninstall cleanly via **Settings → Apps → Installed apps** (single Add/Remove Programs entry, single `uninstall.exe`).

### Linux (`x86_64`)
- **Debian / Ubuntu (`.deb`)**:
  ```bash
  sha256sum -c SHA256SUMS.txt --ignore-missing
  sudo apt install ./"Heretic Studio_<version>_amd64.deb"
  heretic-studio
  # Uninstall:
  sudo apt purge heretic-studio
  ```
- **Portable AppImage (`.AppImage`)**:
  ```bash
  chmod +x "./Heretic Studio_<version>_amd64.AppImage"
  "./Heretic Studio_<version>_amd64.AppImage"
  # If FUSE is unavailable (e.g., minimal container/headless env):
  APPIMAGE_EXTRACT_AND_RUN=1 "./Heretic Studio_<version>_amd64.AppImage"
  ```

### macOS (`aarch64` / Apple Silicon)
1. Verify SHA-256:
   ```bash
   shasum -a 256 "Heretic Studio_<version>_aarch64.dmg"
   ```
2. Open the `.dmg` and drag **Heretic Studio.app** to `/Applications`.
3. Because this release is **ad-hoc signed and not notarized by Apple**, macOS Gatekeeper will warn on first launch. Open via **Finder → Control-click → Open**, or allow once in **System Settings → Privacy & Security**. Do **not** disable Gatekeeper globally (`spctl --master-disable` is NOT recommended).

---

## 3. Setting Up `heretic-llm` for Live GPU Runs

```bash
# 1. Create an isolated Python 3.12 virtual environment
python -m venv heretic-venv
# Activate (Windows PowerShell): .\heretic-venv\Scripts\Activate.ps1
# Activate (macOS/Linux):        source heretic-venv/bin/activate

# 2. Install CUDA-enabled PyTorch (Windows/Linux NVIDIA example)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126

# 3. Install upstream Heretic v2.x CLI
pip install -U heretic-llm
```

Ensure the virtual environment's `Scripts/` (Windows) or `bin/` (macOS/Linux) directory is on `PATH` before launching Heretic Studio so `heretic` is detected automatically.

---

## 4. Known Limitations

1. **Unsigned / Un-notarized Binaries**: Windows Authenticode and Apple Developer ID signing/notarization are not configured in this release.
2. **Linux Runtime Verification Scope**: Linux CI verification runs under Xvfb (`ubuntu-latest`); physical Wayland/X11 desktop compositor testing is recommended before enterprise deployment.
3. **4 GB VRAM Constraint**: Consumer 4 GB GPUs (e.g., RTX 3050 Laptop) can run small models (e.g., 135M–500M) or 4-bit quantized small models with low `batch_size`; larger models (4B–8B) require `bnb_4bit` quantization and 6–8 GB+ VRAM or will trigger CUDA OOM.
4. **No Direct GGUF Input**: Heretic v2.x operates on Hugging Face `transformers` weights (`safetensors`) and exports merged weights or LoRA adapters; convert to GGUF separately after export if needed.
5. **macOS Intel (`x86_64`)**: Only Apple Silicon (`aarch64-apple-darwin`) is packaged and verified.

---

## 5. Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `The 'heretic' CLI executable was not found on PATH` | `heretic-llm` is not installed or its venv is not on `PATH` | Install `heretic-llm` in a Python 3.10–3.12 venv and add its `Scripts`/`bin` folder to `PATH`. |
| `401 Client Error` on public Hugging Face models | Expired/invalid token stored in `~/.cache/huggingface/token` or `HF_TOKEN` | Refresh or remove the stale HF token (`hf auth logout` or `hf auth login`). |
| `CUDA out of memory` during trial | Model or `batch_size` exceeds available VRAM | Enable `bnb_4bit` quantization, lower `batch_size` (e.g., `2`–`4`) and `max_response_length`, or select a smaller model. |
| Windows `WinError 10054` loopback resets in diagnostic scripts | Third-party Windows WFP network filters (e.g., AdGuard `AdguardSvc`) intercepting localhost | Do not weaken OS security; exclude local loopback or retry connections if a local WFP filter is active. |
| Sidecar startup slow on first launch | Windows Defender / PyInstaller onefile unpacking on cold start | Startup wait allows up to 30 seconds; subsequent warm launches typically complete in 5–7 seconds. |
