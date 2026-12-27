@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "PY_CMD="
where python >nul 2>nul && set "PY_CMD=python"
if not defined PY_CMD (
  where py >nul 2>nul && set "PY_CMD=py -3"
)
if not defined PY_CMD (
  echo [ERROR] Python 3.10+ was not found on PATH.
  echo         Install Python from https://www.python.org/downloads/ and try again.
  pause
  exit /b 1
)

set "VENV_DIR=.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"

if not exist "%VENV_PY%" (
  echo [INFO] Creating local virtual environment in %VENV_DIR% ...
  %PY_CMD% -m venv "%VENV_DIR%"
  if errorlevel 1 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
  )
)

"%VENV_PY%" -c "import fastapi, uvicorn, pydantic, httpx, cryptography" >nul 2>nul
if errorlevel 1 (
  echo [INFO] Required backend packages are missing (e.g. fastapi, uvicorn, httpx, cryptography).
  set /p INSTALL_CHOICE="Install backend dependencies from backend\requirements.txt now? [Y/n]: "
  if /i "!INSTALL_CHOICE!"=="n" (
    echo [CANCELLED] Run manually: "%VENV_PY%" -m pip install -r backend\requirements.txt
    pause
    exit /b 1
  )
  "%VENV_PY%" -m pip install --upgrade pip
  "%VENV_PY%" -m pip install -r backend\requirements.txt
  if errorlevel 1 (
    echo [ERROR] Dependency installation failed. Check your network/proxy settings.
    pause
    exit /b 1
  )
)

"%VENV_PY%" desktop.py
