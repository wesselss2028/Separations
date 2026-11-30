#!/usr/bin/env python3
"""Screenshot the exported WASM site in a real browser (desktop + mobile).

Serves export/ over HTTP, loads chlorine-drying-tower.html in Chromium,
waits for the app to boot (Pyodide + package install), checks the outlet
card text, switches to the Geometry tab, and screenshots both viewports.
Prints console errors, if any.

Usage: .venv/bin/python shot.py
Outputs: /tmp/shot-desktop.png, /tmp/shot-geometry.png, /tmp/shot-mobile.png
"""

import functools
import http.server
import os
import socketserver
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PORT = 8765


def serve():
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(HERE / "export"))
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


def main():
    httpd = serve()
    url = f"http://127.0.0.1:{PORT}/chlorine-drying-tower.html"
    errors = []
    with sync_playwright() as p:
        # See diag_wasm.py: authenticated egress proxy via Playwright.
        _proxy = None
        _pu = urlparse(os.environ.get("https_proxy")
                       or os.environ.get("HTTPS_PROXY") or "")
        if _pu.hostname:
            _proxy = {"server": f"http://{_pu.hostname}:{_pu.port}",
                      "username": _pu.username,
                      "password": _pu.password}
        browser = p.chromium.launch(
            executable_path="/home/hatch/.cache/chrome-for-testing/"
            "chrome-linux64/chrome",
            args=["--no-sandbox"],
            proxy=_proxy)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("console", lambda m: errors.append(m.text)
                if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        # Boot: Pyodide download + numpy/scipy/plotly install + first run.
        page.wait_for_selector("text=Dried gas", timeout=240_000)
        time.sleep(3)
        page.screenshot(path="/tmp/shot-desktop.png", full_page=False)
        print("desktop: outlet card visible")
        page.get_by_text("Geometry", exact=True).first.click()
        page.wait_for_selector("text=Geometry result", timeout=120_000)
        time.sleep(3)
        page.screenshot(path="/tmp/shot-geometry.png", full_page=False)
        print("geometry tab visible")
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(url)
        mobile.wait_for_selector("text=Dried gas", timeout=240_000)
        time.sleep(3)
        mobile.screenshot(path="/tmp/shot-mobile.png", full_page=False)
        print("mobile: outlet card visible")
        browser.close()
    httpd.shutdown()
    print("console errors/warnings:")
    for e in errors[:20]:
        print(" -", e[:300])
    if not errors:
        print(" (none)")


if __name__ == "__main__":
    main()
