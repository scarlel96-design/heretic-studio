# Contributing to Heretic Studio

Thank you for helping improve Heretic Studio!

## Development Setup
1. Fork `scarlel96-design/heretic-studio` and create a feature branch.
2. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r backend/requirements.txt
   ```
3. Run the verification suite before opening a PR:
   ```bash
   python3 -m py_compile desktop.py backend/*.py installer/setup_app.py installer/test_installer.py
   python3 -m unittest backend/test_backend.py installer/test_installer.py -v
   ```

## Guidelines
- **Security**: Never commit tokens, credentials, or plaintext secret storage. All backend endpoints handling sensitive data or mutations must enforce `require_auth`, bind to `127.0.0.1` only, use `shell=False` argv execution, and sanitize untrusted output in the DOM (`esc()` / `textContent`).
- **Localization (`locales/`)**: Keep `en.json`, `ko-KR.json`, and `ja.json` at exact key and `{placeholder}` parity (verified automatically by `TestI18nParityAndQA`).
- **Upstream Compatibility**: Reference `heretic-llm` as an external dependency — do not vendor upstream core ML code. All changes must comply with **AGPL-3.0-or-later**.
