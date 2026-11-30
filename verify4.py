#!/usr/bin/env python3
"""Final recalculation evidence (local marimo run).

1. Default load to steady state; record outlet.
2. Focus the Dry gas rate thumb, press End (max = 150%); the outlet
   must change.
3. Fresh load with ?gas=150; outlet must differ from the default.
4. Mobile viewport renders the outlet card.
Reads the outlet from its own element. Output to stdout.
"""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"


def outlet(page):
    els = page.locator("xpath=//*[contains(text(), 'Dried gas')]")
    if els.count() == 0:
        return None
    try:
        return els.first.evaluate("e => e.innerText || e.textContent")
    except Exception:
        return None


def wait_steady(page, timeout_s=300):
    page.locator("text=Dried gas").first.wait_for(
        state="visible", timeout=timeout_s * 1000)
    last = None
    for _ in range(timeout_s // 10):
        time.sleep(10)
        cur = outlet(page)
        n_graphs = page.locator(".js-plotly-plot").count()
        if cur and cur == last and n_graphs > 0:
            return cur
        last = cur
    return last


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(BASE)
        default_outlet = wait_steady(page)
        print("1. default outlet:", repr(default_outlet))
        page.screenshot(path="/tmp/run-desktop.png", full_page=True)
        thumb = page.locator('[data-testid="thumb"]').first
        print("thumb aria-valuenow before:", thumb.get_attribute(
            "aria-valuenow"))
        thumb.click()
        page.keyboard.press("End")
        print("thumb aria-valuenow after End:", thumb.get_attribute(
            "aria-valuenow"))
        changed = None
        for _ in range(18):
            time.sleep(5)
            changed = outlet(page)
            if changed and changed != default_outlet:
                break
        print("2. outlet after End (gas 150%):", repr(changed),
              "changed:", changed != default_outlet)
        page.screenshot(path="/tmp/run-gas150.png", full_page=True)
        page2 = browser.new_page(viewport={"width": 1280, "height": 900})
        page2.goto(BASE + "?gas=150")
        qp_outlet = wait_steady(page2)
        print("3. outlet at ?gas=150:", repr(qp_outlet),
              "differs from default:", qp_outlet != default_outlet)
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(BASE)
        wait_steady(mobile)
        time.sleep(2)
        mobile.screenshot(path="/tmp/run-mobile.png", full_page=True)
        print("4. mobile outlet rendered")
        browser.close()


if __name__ == "__main__":
    main()
