#!/usr/bin/env python3
"""Definitive interaction test against a locally served marimo run.

Evidence collected:
  1. Default load: outlet card visible, values recorded.
  2. Slider interaction: click the Dry gas rate track near its right
     end; the outlet must change (recalculation in the browser).
  3. Query-param cross-check: a fresh load with ?gas=150 must show a
     different outlet from the default load.
  4. Geometry tab renders its result.
  5. Mobile viewport renders the outlet card.
The browser needs no proxy for localhost.

Prerequisite: marimo run --headless --no-token -p 2718
    chlorine-drying-tower.py  (already running)
Usage: .venv/bin/python shot_run.py
Outputs: /tmp/run-desktop.png, /tmp/run-gas150.png,
    /tmp/run-geometry.png, /tmp/run-mobile.png
"""

import re
import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"


def outlet_text(page):
    body = page.evaluate("document.body.innerText")
    m = re.search(r"Dried gas:.*?(?=\n)", body)
    return m.group(0) if m else None


def wait_outlet(page, timeout=300_000):
    page.locator("text=Dried gas").first.wait_for(
        state="visible", timeout=timeout)
    time.sleep(2)
    return outlet_text(page)


def main():
    failed = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        # 1. Default load, desktop.
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("requestfailed", lambda r: failed.append(r.url))
        page.on("pageerror", lambda e: failed.append(f"pageerror: {e}"))
        page.goto(BASE)
        default_outlet = wait_outlet(page)
        print("1. outlet at defaults:", default_outlet)
        page.screenshot(path="/tmp/run-desktop.png", full_page=True)
        # 2. Slider interaction: click the Dry gas rate track near max.
        lab = page.locator("text=Dry gas rate").first
        box = lab.bounding_box()
        click_x = box["x"] + box["width"] + 240
        click_y = box["y"] + box["height"] / 2
        page.mouse.click(click_x, click_y)
        changed = None
        for _ in range(30):
            time.sleep(2)
            changed = outlet_text(page)
            if changed and changed != default_outlet:
                break
        print("2. outlet after slider click at x="
              f"{click_x:.0f}:", changed)
        page.screenshot(path="/tmp/run-gas150.png", full_page=True)
        # 3. Geometry tab (the tab button, not the hidden panel
        # heading). The tabs widget is recreated when the Simulator
        # re-runs, which can drop a click made mid-rerun, so retry
        # until the panel is actually visible.
        time.sleep(5)
        geo_visible = False
        for attempt in range(5):
            page.locator('button:has-text("Geometry")').first.click()
            time.sleep(3)
            try:
                page.locator("text=Geometry result").first.wait_for(
                    state="visible", timeout=15_000)
                geo_visible = True
                break
            except Exception:
                print(f"   geometry click attempt {attempt + 1}: "
                      "panel not visible yet")
        print("3. geometry tab visible:", geo_visible)
        page.screenshot(path="/tmp/run-geometry.png", full_page=True)
        # 4. Query-param cross-check: fresh load with ?gas=150.
        page2 = browser.new_page(viewport={"width": 1280, "height": 900})
        page2.goto(BASE + "?gas=150")
        qp_outlet = wait_outlet(page2)
        print("4. outlet at ?gas=150:", qp_outlet)
        print("   differs from default:", qp_outlet != default_outlet)
        # 5. Mobile viewport.
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(BASE)
        wait_outlet(mobile)
        time.sleep(2)
        mobile.screenshot(path="/tmp/run-mobile.png", full_page=True)
        print("5. mobile outlet visible")
        browser.close()
    print("failed requests / page errors:")
    for e in sorted(set(failed))[:10]:
        print(" -", str(e)[:200])
    if not failed:
        print(" (none)")


if __name__ == "__main__":
    main()
