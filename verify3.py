#!/usr/bin/env python3
"""Steady-state interaction probe.

The notebook takes a while to reach steady state on first load (several
solves on a shared CPU), and the tabs widget remounts while cells finish,
so this probe waits until the outlet text is stable across two samples
before interacting. Reads the outlet from the element itself.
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


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(BASE)
        page.locator("text=Dried gas").first.wait_for(
            state="visible", timeout=300_000)
        # Steady state: outlet text unchanged across two samples 10 s
        # apart, and at least one plotly graph present.
        last = None
        stable = False
        for _ in range(24):
            time.sleep(10)
            cur = outlet(page)
            n_graphs = page.locator(".js-plotly-plot").count()
            print(f"sample: outlet={cur!r} plotly_graphs={n_graphs}")
            if cur and cur == last and n_graphs > 0:
                stable = True
                break
            last = cur
        print("steady:", stable)
        # Slider DOM structure.
        lab = page.locator("text=Dry gas rate").first
        struct = lab.evaluate(
            "el => { let n = el; for (let i=0;i<4;i++) n = n.parentElement; "
            "return n.outerHTML.slice(0, 2000); }")
        print("--- slider container HTML ---")
        print(struct)
        # Drag the thumb to the right end.
        thumb = page.locator(
            "xpath=//*[contains(text(), 'Dry gas rate')]/ancestor::*[4]"
            "//*[@data-orientation='horizontal']").first
        print("thumb candidates:", page.locator(
            "[data-orientation='horizontal']").count())
        before = outlet(page)
        print("outlet before drag:", repr(before))
        # Fallback: click the track near its right end.
        box = lab.bounding_box()
        page.mouse.click(box["x"] + box["width"] + 240,
                         box["y"] + box["height"] / 2)
        changed = None
        for _ in range(12):
            time.sleep(5)
            changed = outlet(page)
            if changed and changed != before:
                break
        print("outlet after track click:", repr(changed),
              "changed:", changed != before)
        page.screenshot(path="/tmp/run-gas150.png", full_page=True)
        # Geometry tab.
        page.locator('button:has-text("Geometry")').first.click()
        time.sleep(6)
        rects = page.evaluate(
            "() => [...document.querySelectorAll('h2')].map(e => { "
            "const r = e.getBoundingClientRect(); return e.innerText + "
            " ' rect=' + Math.round(r.width) + 'x' + Math.round(r.height) "
            "+ ' top=' + Math.round(r.top); }).join(' | ')")
        print("h2 rects after Geometry click:", rects)
        page.screenshot(path="/tmp/run-geometry.png", full_page=True)
        print("screenshots saved")
        browser.close()


if __name__ == "__main__":
    main()
