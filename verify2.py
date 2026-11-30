#!/usr/bin/env python3
"""Targeted probe: where does the outlet text live, and does the
Geometry tab show its panel? Uses element-level reads (not body
innerText) because the outlet text is not found by body innerText."""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"


def outlet_via_xpath(page):
    els = page.locator("xpath=//*[contains(text(), 'Dried gas')]")
    out = []
    for i in range(els.count()):
        el = els.nth(i)
        try:
            vis = el.is_visible()
        except Exception:
            vis = "?"
        try:
            txt = el.evaluate("e => e.innerText || e.textContent")
        except Exception:
            txt = "?"
        out.append((el.evaluate("e => e.tagName + '.' + (e.className.baseVal !== undefined ? '' : String(e.className).slice(0, 60))"), vis, (txt or "")[:160]))
    return out


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(BASE)
        page.locator("text=Dried gas").first.wait_for(
            state="visible", timeout=300_000)
        time.sleep(3)
        print("--- 'Dried gas' elements ---")
        for tag, vis, txt in outlet_via_xpath(page):
            print(f"{tag} visible={vis} text={txt!r}")
        print("iframes:", page.locator("iframe").count())
        # Slider click on the Dry gas rate track.
        lab = page.locator("text=Dry gas rate").first
        box = lab.bounding_box()
        before = page.locator(
            "xpath=//*[contains(text(), 'Dried gas')]").first.evaluate(
                "e => e.innerText || e.textContent")
        page.mouse.click(box["x"] + box["width"] + 240,
                         box["y"] + box["height"] / 2)
        time.sleep(8)
        after = page.locator(
            "xpath=//*[contains(text(), 'Dried gas')]").first.evaluate(
                "e => e.innerText || e.textContent")
        print("--- outlet before slider click ---")
        print(repr(before))
        print("--- outlet after slider click ---")
        print(repr(after))
        print("changed:", before != after)
        page.screenshot(path="/tmp/run-gas150.png", full_page=True)
        # Geometry tab.
        page.locator('button:has-text("Geometry")').first.click()
        time.sleep(4)
        print("--- geometry button aria-selected:",
              page.locator('button:has-text("Geometry")').first.get_attribute(
                  "aria-selected"))
        txt2 = page.evaluate(
            "() => { const els=[...document.querySelectorAll('h2')]; "
            "return els.map(e => e.innerText + ' visible=' + "
            "(e.offsetParent !== null)).join(' | '); }")
        print("h2 states:", txt2)
        page.screenshot(path="/tmp/run-geometry.png", full_page=True)
        print("screenshots saved")
        browser.close()


if __name__ == "__main__":
    main()
