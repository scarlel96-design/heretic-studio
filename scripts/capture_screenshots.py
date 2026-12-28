#!/usr/bin/env python3
"""Reusable screenshot & visual QA harness for Heretic Studio (English default).

Launches the real local FastAPI backend on 127.0.0.1 (random free port),
drives Headless Chromium across deterministic desktop/mobile/theme/locale views,
saves PNGs under docs/screenshots/, and writes docs/screenshots/report.json.
"""

from __future__ import annotations

import json
import socket
import sys
import threading
import time
from pathlib import Path

import uvicorn
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import app  # noqa: E402

SHOT_DIR = ROOT / "docs" / "screenshots"
HOST = "127.0.0.1"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, 0))
        return int(s.getsockname()[1])


def _start_server(port: int) -> uvicorn.Server:
    cfg = uvicorn.Config(app, host=HOST, port=port, log_level="warning")
    server = uvicorn.Server(cfg)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(40):
        try:
            with socket.create_connection((HOST, port), timeout=0.2):
                return server
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("Local FastAPI server failed to start in time.")


def _set_viewport(driver: webdriver.Chrome, width: int, height: int) -> None:
    """Pin the layout viewport. set_window_size alone is not 390px on scaled Windows."""
    driver.set_window_size(width, height)
    driver.execute_cdp_cmd(
        "Emulation.setDeviceMetricsOverride",
        {
            "width": width,
            "height": height,
            "deviceScaleFactor": 1,
            "mobile": width < 600,
        },
    )


def _set_prefs(driver: webdriver.Chrome, theme: str, lang: str) -> None:
    driver.execute_script(
        f"""
        const th = document.getElementById('theme-select');
        if (th) {{ th.value = '{theme}'; th.dispatchEvent(new Event('change')); }}
        const lg = document.getElementById('lang-select');
        if (lg) {{ lg.value = '{lang}'; lg.dispatchEvent(new Event('change')); }}
        """
    )
    time.sleep(0.35)


def _strip_capture_overlays(driver: webdriver.Chrome) -> None:
    """Drop AdGuard Assistant. Its corner button is not part of the app and covers Updates."""
    driver.execute_script(
        """
        document.querySelectorAll('[data-adguard-assistant-button]').forEach((el) => el.remove());
        """
    )


def _check_view(driver: webdriver.Chrome, name: str) -> dict:
    _strip_capture_overlays(driver)
    metrics = driver.execute_script(
        """
        const html = document.documentElement;
        const winClose = document.getElementById('win-close-btn');
        const closeRect = winClose ? winClose.getBoundingClientRect() : null;
        return {
          scrollWidth: html.scrollWidth,
          clientWidth: html.clientWidth,
          overflowX: html.scrollWidth > html.clientWidth + 1,
          langAttr: html.getAttribute('lang'),
          darkClass: html.classList.contains('dark'),
          winCloseRight: closeRect ? Math.round(closeRect.right) : null,
          innerWidth: window.innerWidth,
        };
        """
    )
    out_path = SHOT_DIR / name
    _strip_capture_overlays(driver)
    driver.save_screenshot(str(out_path))
    metrics["file"] = name
    metrics["bytes"] = out_path.stat().st_size
    return metrics


def main() -> int:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    port = _free_port()
    url = f"http://{HOST}:{port}/"
    server = _start_server(port)

    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.set_capability("goog:loggingPrefs", {"browser": "ALL"})

    driver = webdriver.Chrome(options=opts)
    report: dict = {"url": url, "views": [], "console_errors": [], "console_warnings": []}

    try:
        _set_viewport(driver, 1440, 900)
        driver.get(url)
        time.sleep(0.7)
        if not driver.execute_script("return Boolean(document.getElementById('win-close-btn'));"):
            file_url = (ROOT / "heretic_studio.html").resolve().as_uri()
            report["fallback_reason"] = "localhost_blocked_by_browser_policy"
            report["url"] = file_url
            driver.get(file_url)
            time.sleep(0.7)

        # 1. Desktop Light en (primary default)
        _set_prefs(driver, "light", "en")
        driver.execute_script("document.querySelector('.app-scroll')?.scrollTo(0, 0);")
        time.sleep(0.2)
        report["views"].append(_check_view(driver, "01_desktop_light_en.png"))

        # 2. Desktop Dark en
        _set_prefs(driver, "dark", "en")
        driver.execute_script("document.querySelector('.app-scroll')?.scrollTo(0, 0);")
        time.sleep(0.2)
        report["views"].append(_check_view(driver, "02_desktop_dark_en.png"))

        # 3. Desktop Light Model Picker en
        _set_prefs(driver, "light", "en")
        driver.execute_script(
            "document.getElementById('model-picker-grid')?.scrollIntoView({block:'center'});"
        )
        time.sleep(0.25)
        report["views"].append(_check_view(driver, "03_desktop_models_picker_en.png"))

        # 4. Desktop Dark ko-KR (secondary i18n verification)
        _set_prefs(driver, "dark", "ko-KR")
        driver.execute_script("document.querySelector('.app-scroll')?.scrollTo(0, 0);")
        time.sleep(0.25)
        report["views"].append(_check_view(driver, "05_desktop_dark_ko.png"))

        # 5. Mobile Light en
        _set_viewport(driver, 390, 844)
        _set_prefs(driver, "light", "en")
        driver.execute_script("window.scrollTo(0, 0); document.querySelector('.app-scroll')?.scrollTo(0, 0);")
        time.sleep(0.3)
        report["views"].append(_check_view(driver, "04_mobile_light_en.png"))

        logs = driver.get_log("browser")
        report["console_errors"] = [l["message"] for l in logs if l["level"] == "SEVERE"]
        report["console_warnings"] = [l["message"] for l in logs if l["level"] == "WARNING"]

        (SHOT_DIR / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if not report["console_errors"] and not any(v["overflowX"] for v in report["views"]) else 1
    finally:
        driver.quit()
        server.should_exit = True


if __name__ == "__main__":
    raise SystemExit(main())
