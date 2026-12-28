#!/usr/bin/env python3
"""Headless Chromium screenshots for installer/setup_ui.html.

Writes PNGs under docs/installer/. Does not touch docs/screenshots/.
"""

from __future__ import annotations

import json
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "installer"
HOST = "127.0.0.1"
VIEWS = (
    ("01_light_en_1440x900.png", 1440, 900, "light", "en"),
    ("02_dark_en_1440x900.png", 1440, 900, "dark", "en"),
    ("03_light_ko_1440x900.png", 1440, 900, "light", "ko-KR"),
    ("04_dark_ko_1440x900.png", 1440, 900, "dark", "ko-KR"),
    ("05_light_en_390x844.png", 390, 844, "light", "en"),
)


class _QuietHandler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:
        return

    def handle(self) -> None:
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError, TimeoutError):
            return


def _serve() -> tuple[ThreadingHTTPServer, int]:
    handler = partial(_QuietHandler, directory=str(ROOT))
    server = ThreadingHTTPServer((HOST, 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, int(server.server_address[1])


def _viewport(driver: webdriver.Chrome, width: int, height: int) -> None:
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


def _metrics(driver: webdriver.Chrome) -> dict:
    return driver.execute_script(
        """
        const html = document.documentElement;
        const closeBtn = document.getElementById('win-close');
        const rect = closeBtn ? closeBtn.getBoundingClientRect() : null;
        return {
          scrollWidth: html.scrollWidth,
          clientWidth: html.clientWidth,
          overflowX: html.scrollWidth > html.clientWidth + 1,
          lang: html.lang,
          dark: html.classList.contains('dark'),
          localeSource: html.dataset.localeSource || '',
          ready: html.dataset.i18nReady || '',
          license: !!document.getElementById('license'),
          closeRight: rect ? Math.round(rect.right) : null,
          innerWidth: window.innerWidth,
          pageErrors: window.__pageErrors || []
        };
        """
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    server, port = _serve()
    options = Options()
    profile = tempfile.mkdtemp(prefix="heretic-setup-chrome-")
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--hide-scrollbars")
    options.add_argument("--force-device-scale-factor=1")
    options.add_argument(f"--user-data-dir={profile}")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    driver = webdriver.Chrome(options=options)
    report: dict = {"views": [], "console_errors": []}
    failed = False
    try:
        for name, width, height, theme, lang in VIEWS:
            _viewport(driver, width, height)
            url = f"http://{HOST}:{port}/installer/setup_ui.html?theme={theme}&lang={lang}"
            driver.get(url)

            def _ready(item: webdriver.Chrome) -> bool:
                try:
                    return item.execute_script(
                        "return !!(document.documentElement && document.documentElement.dataset.i18nReady === '1')"
                    ) is True
                except Exception:
                    return False

            try:
                WebDriverWait(driver, 12).until(_ready)
            except Exception:
                detail = driver.execute_script(
                    """
                    const html = document.documentElement;
                    return {
                      url: location.href,
                      ready: html && html.dataset ? html.dataset.i18nReady : null,
                      source: html && html.dataset ? html.dataset.localeSource : null,
                      errors: window.__pageErrors || [],
                      text: document.body ? document.body.innerText.slice(0, 400) : ''
                    };
                    """
                )
                print("SETUP_UI_NOT_READY", name, json.dumps(detail))
                raise
            driver.execute_script(
                "document.querySelectorAll('[data-adguard-assistant-button]').forEach((node) => node.remove());"
            )
            metrics = _metrics(driver)
            shot = OUT / name
            driver.save_screenshot(str(shot))
            metrics["file"] = name
            metrics["bytes"] = shot.stat().st_size
            metrics["theme"] = theme
            metrics["expectedLang"] = lang
            logs = driver.get_log("browser")
            severe = []
            for entry in logs:
                message = str(entry.get("message", ""))
                if entry.get("level") != "SEVERE":
                    continue
                if "favicon" in message.lower():
                    continue
                severe.append(message)
            metrics["severe"] = severe
            page_errors = list(metrics.get("pageErrors") or [])
            if metrics["overflowX"] or severe or page_errors or metrics.get("localeSource") != "json":
                failed = True
            if lang == "en" and not str(metrics.get("lang", "")).startswith("en"):
                failed = True
            if lang == "ko-KR" and metrics.get("lang") != "ko-KR":
                failed = True
            if theme == "dark" and not metrics.get("dark"):
                failed = True
            if theme == "light" and metrics.get("dark"):
                failed = True
            report["views"].append(metrics)
            report["console_errors"].extend(severe)
            report["console_errors"].extend(page_errors)
    finally:
        driver.quit()
        server.shutdown()
    (OUT / "visual-qa.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
