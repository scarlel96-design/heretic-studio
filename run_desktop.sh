#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] python3 (3.10+) was not found on PATH." >&2
  exit 1
fi

VENV_DIR=".venv"
VENV_PY="${VENV_DIR}/bin/python"

if [ ! -x "${VENV_PY}" ]; then
  echo "[INFO] Creating local virtual environment in ${VENV_DIR} ..."
  python3 -m venv "${VENV_DIR}"
fi

if ! "${VENV_PY}" -c "import fastapi, uvicorn, pydantic, httpx, cryptography" >/dev/null 2>&1; then
  echo "[INFO] Required backend packages are missing (e.g. fastapi, uvicorn, httpx, cryptography)."
  read -r -p "Install backend dependencies from backend/requirements.txt now? [Y/n]: " REPLY || REPLY="y"
  case "${REPLY}" in
    [nN]|[nN][oO])
      echo "[CANCELLED] Run manually: ${VENV_PY} -m pip install -r backend/requirements.txt"
      exit 1
      ;;
  esac
  "${VENV_PY}" -m pip install --upgrade pip
  "${VENV_PY}" -m pip install -r backend/requirements.txt
fi

exec "${VENV_PY}" desktop.py
