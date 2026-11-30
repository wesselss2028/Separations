#!/usr/bin/env python3
"""Diagnose the WASM export boot: load the page, capture console output,
visible text and a screenshot after a fixed wait, then keep waiting for
the outlet card. Usage: .venv/bin/python diag_wasm.py [wait_seconds]
"""

import functools
import http.server
import os
import socketserver
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PORT = 8766


def serve():
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(HERE / "export"))
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    wait_s = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    httpd = serve()
    url = f"http://127.0.0.1:{PORT}/chlorine-drying-tower.html"
    logs = []
    with sync_playwright() as p:
        # Headless Chrome in this sandbox reaches the internet only
        # through the authenticated egress proxy, and Chrome's own
        # --proxy-server flag mishandles the credentials; give the
        # proxy to Playwright instead, which authenticates properly.
        # Real browsers on the public internet need no proxy.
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
        page.on("console", lambda m: logs.append(f"{m.type}: {m.text}"))
        page.on("pageerror", lambda e: logs.append(f"pageerror: {e}"))
        page.on("requestfailed",
                lambda r: logs.append(f"requestfailed: {r.url[:160]} "
                                      f"{r.failure}"))
        page.goto(url)
        for chunk in range(0, wait_s, 30):
            time.sleep(min(30, wait_s - chunk))
            txt = page.evaluate(
                "document.body.innerText.slice(0, 600)")
            print(f"--- t+{chunk + 30}s visible text ---")
            print(txt.replace("\n", " | ")[:600])
        page.screenshot(path="/tmp/diag-wasm.png")
        print("--- console/request log ---")
        for entry in logs[:40]:
            print(" *", entry[:300])
        print("--- waiting for outlet card (up to 600 s) ---")
        try:
            page.wait_for_selector("text=Dried gas", timeout=600_000)
            print("OUTLET CARD VISIBLE")
            time.sleep(3)
            page.screenshot(path="/tmp/diag-wasm-done.png")
        except Exception as exc:
            print("STILL NO OUTLET CARD:", str(exc)[:200])
            page.screenshot(path="/tmp/diag-wasm-timeout.png")
        browser.close()
    httpd.shutdown()


if __name__ == "__main__":
    main()
