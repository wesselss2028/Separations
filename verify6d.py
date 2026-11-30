#!/usr/bin/env python3
"""Final Code-tab check with shadow-DOM-piercing measurements
(the accordion lives in <marimo-accordion>'s shadow root, which
plain tabpanel textContent does not see — that was the verify6
measurement error, not a site defect)."""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

TITLES = [
    "p_sat_water_Pa",
    "p_star_water_Pa",
    "Acid property functions",
    "acid_enthalpy_J_kg",
    "onda_wetted_area",
    "onda_kG_m_s",
    "gpdc_flooding",
    "ergun_dp_per_m",
    "_column_once",
    "solve — the loop solver",
    "solve_case and fill_flooding",
    "CaseInputs and CaseResult",
    "Notebook wiring",
]

# Find visible <pre> elements anywhere, including shadow roots.
VISIBLE_PRES = """() => {
  const out = [];
  function walk(root) {
    const walker = document.createTreeWalker(
      root, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
      if (el.shadowRoot) walk(el.shadowRoot);
      if (el.tagName === 'PRE') {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) {
          out.push({scrollW: el.scrollWidth, clientW: el.clientWidth,
                    overflowX: getComputedStyle(el).overflowX,
                    spans: el.querySelectorAll('span').length,
                    text: (el.textContent || '').slice(0, 45)});
        }
      }
    }
  }
  walk(document);
  return out;
}"""

# First visible <pre> element handle, for a screenshot.
FIRST_VISIBLE_PRE = """() => {
  let found = null;
  function walk(root) {
    const walker = document.createTreeWalker(
      root, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
      if (el.shadowRoot) walk(el.shadowRoot);
      if (!found && el.tagName === 'PRE') {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) found = el;
      }
    }
  }
  walk(document);
  return found;
}"""


def outlet_text(page):
    els = page.locator("xpath=//*[contains(text(), 'Dried gas')]")
    if els.count() == 0:
        return None
    return els.first.evaluate("e => e.innerText || e.textContent")


def wait_outlet(page, timeout_s=300):
    t0 = time.time()
    previous = None
    while time.time() - t0 < timeout_s:
        cur = outlet_text(page)
        if cur and cur == previous:
            return cur
        previous = cur
        time.sleep(5)
    return outlet_text(page)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(BASE)
        print("desktop outlet:", wait_outlet(page))
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(4)
        # All 13 titles must be findable via Playwright (it pierces
        # open shadow roots for role/text queries).
        for title in TITLES:
            n = page.locator(f"text={title}").count()
            print(f"   title {title!r}: {n} match(es)")
        page.get_by_role("button", name="p_sat_water_Pa").first.click(
            timeout=30_000)
        time.sleep(2)
        pres = page.evaluate(VISIBLE_PRES)
        print("desktop visible pres:", pres)
        handle = page.evaluate_handle(FIRST_VISIBLE_PRE)
        el = handle.as_element()
        if el is not None:
            el.scroll_into_view_if_needed()
            time.sleep(1)
            el.screenshot(path="/tmp/code-pre-desktop.png")
            print("desktop pre screenshot saved")
        page.screenshot(path="/tmp/code-desktop2.png", full_page=True)

        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(BASE)
        print("mobile outlet:", wait_outlet(mobile))
        mobile.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(4)
        mobile.get_by_role("button", name="onda_wetted_area").first.click(
            timeout=30_000)
        time.sleep(2)
        pres = mobile.evaluate(VISIBLE_PRES)
        print("mobile visible pres:", pres)
        print("mobile document scrollWidth vs innerWidth:",
              mobile.evaluate(
                  "() => document.documentElement.scrollWidth + ' vs ' "
                  "+ window.innerWidth"))
        handle = mobile.evaluate_handle(FIRST_VISIBLE_PRE)
        el = handle.as_element()
        if el is not None:
            el.scroll_into_view_if_needed()
            time.sleep(1)
            el.screenshot(path="/tmp/code-pre-mobile.png")
            print("mobile pre screenshot saved")
        mobile.screenshot(path="/tmp/code-mobile2.png", full_page=True)
        browser.close()


if __name__ == "__main__":
    main()
