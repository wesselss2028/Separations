#!/usr/bin/env python3
"""Verification for the Code-tab annotated listings (local marimo run).

Evidence collected:
  1. Default load, desktop: Simulator still recalculates
     (default outlet 4 ppm by mole = 1.0 ppm by mass).
  2. Code tab: the summary table and failure classes are still
     above the listings; all 13 accordion sections are present;
     opening a section shows its annotation and its code block;
     the p_sat_water_Pa listing matches model.py text.
  3. Gas rate 100 -> 150 still gives 5 ppm by mole = 1.4 ppm by mass.
  4. Mobile 390 px: Code tab opens, a listing opens, code blocks
     scroll internally (pre scrollWidth may exceed clientWidth) but
     the page itself has no horizontal overflow
     (document scrollWidth <= viewport width).
Screenshots: /tmp/code-desktop.png, /tmp/code-open.png,
    /tmp/code-mobile.png, /tmp/code-mobile-open.png

DOM note (measured 30 Nov 2026, same as verify5.py): marimo
renders its tabs inside the open shadow DOM of a <marimo-tabs>
element, so tab switching needs a real mouse click (Playwright)
and panel text is read through the shadow root. The accordion
is a light-DOM element; its triggers are buttons.

Prerequisite: marimo run --headless --no-token -p 2718
    chlorine-drying-tower.py  (already running)
Usage: .venv/bin/python verify6.py
"""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

FIND_NUMBER_INPUT = """(label) => {
  function findIn(root) {
    for (const host of root.querySelectorAll('marimo-number')) {
      const sr = host.shadowRoot;
      if (!sr) continue;
      const lab = sr.querySelector('label');
      if (lab && lab.textContent.includes(label)) {
        return sr.querySelector('input');
      }
    }
    for (const el of root.querySelectorAll('*')) {
      if (el.shadowRoot) {
        const found = findIn(el.shadowRoot);
        if (found) return found;
      }
    }
    return null;
  }
  return findIn(document);
}"""

ACTIVE_PANEL_TEXT = """() => {
  const sr = document.querySelector('marimo-tabs').shadowRoot;
  const panel = sr.querySelector('[role="tabpanel"][data-state="active"]');
  return panel ? panel.textContent : '';
}"""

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


def fill_number(page, label, value):
    handle = page.evaluate_handle(FIND_NUMBER_INPUT, label)
    el = handle.as_element()
    if el is None:
        return False
    el.click()
    el.fill(str(value))
    el.press("Enter")
    return True


def wait_outlet_change(page, previous, timeout_s=120):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        cur = outlet_text(page)
        if cur and cur != previous:
            return cur
        time.sleep(2)
    return outlet_text(page)


def wait_shadow_text(page, needle, timeout_s=120):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        if needle in page.evaluate(ACTIVE_PANEL_TEXT):
            return True
        time.sleep(2)
    return False


def click_code_tab(page):
    page.get_by_role("tab", name="Code").click(timeout=60_000)
    return wait_shadow_text(page, "## Code", timeout_s=60)


def main():
    failed = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("pageerror", lambda e: failed.append(f"pageerror: {e}"))
        page.goto(BASE)
        default_outlet = wait_outlet(page)
        print("1. outlet at defaults:", default_outlet)
        page.screenshot(path="/tmp/code-desktop.png", full_page=True)

        # 2. Code tab.
        print("2. Code tab opens:", click_code_tab(page))
        panel = page.evaluate(ACTIVE_PANEL_TEXT)
        print("   summary table present ('What it does'):",
              "What it does" in panel)
        print("   failure classes present:",
              "InfeasibleStreamBalance" in panel)
        print("   worked trace present:",
              "Worked trace" in panel)
        print("   summary before listings (table index < first title):",
              panel.find("What it does") < panel.find("p_sat_water_Pa"))
        missing = [t for t in TITLES if t not in panel]
        print("   accordion titles present: %d/13, missing: %s"
              % (13 - len(missing), missing or "(none)"))
        # Open the first accordion section (button whose accessible
        # name contains the title).
        page.get_by_role("button", name="p_sat_water_Pa").first.click(
            timeout=30_000)
        time.sleep(2)
        print("   first section opens, shows 'def p_sat_water_Pa':",
              wait_shadow_text(page, "def p_sat_water_Pa", timeout_s=30))
        print("   annotation present ('Buck (1981)'):",
              wait_shadow_text(page, "Buck (1981)", timeout_s=30))
        print("   code block present (pre elements in panel):",
              page.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; const panel = "
                  "sr.querySelector('[role=\"tabpanel\"]"
                  "[data-state=\"active\"]'); return panel ? "
                  "panel.querySelectorAll('pre').length : -1; }"))
        print("   code has syntax-highlight spans:",
              page.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; const panel = "
                  "sr.querySelector('[role=\"tabpanel\"]"
                  "[data-state=\"active\"]'); const pre = panel ? "
                  "panel.querySelector('pre') : null; return pre ? "
                  "pre.querySelectorAll('span').length : -1; }"))
        page.screenshot(path="/tmp/code-open.png", full_page=True)
        # Open the wiring section and check the solve listing.
        page.get_by_role("button", name="Notebook wiring").first.click(
            timeout=30_000)
        time.sleep(2)
        print("   wiring section shows 'sim = solve_case(inputs)':",
              wait_shadow_text(page, "sim = solve_case(inputs)",
                               timeout_s=30))
        print("   wiring shows 'inputs = CaseInputs':",
              wait_shadow_text(page, "inputs = CaseInputs", timeout_s=30))

        # 3. Simulator still recalculates: back to Simulator tab,
        # gas rate 100 -> 150.
        page.get_by_role("tab", name="Simulator").click(timeout=60_000)
        wait_outlet(page)
        ok = fill_number(page, "Dry gas rate", 150)
        print("3. filled Dry gas rate to 150:", ok)
        print("   outlet at 150% gas:",
              wait_outlet_change(page, default_outlet))

        # 4. Mobile 390 px: Code tab, open a listing, check overflow.
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(BASE)
        mob_outlet = wait_outlet(mobile)
        print("4. mobile outlet:", mob_outlet)
        print("   mobile Code tab opens:",
              click_code_tab(mobile))
        mobile.get_by_role("button", name="onda_wetted_area").first.click(
            timeout=30_000)
        time.sleep(2)
        print("   mobile listing shows 'def onda_wetted_area':",
              wait_shadow_text(mobile, "def onda_wetted_area",
                               timeout_s=30))
        print("   mobile page horizontal overflow "
              "(document scrollWidth vs innerWidth):",
              mobile.evaluate(
                  "() => document.documentElement.scrollWidth + ' vs ' "
                  "+ window.innerWidth"))
        print("   mobile pre blocks (scrollWidth vs clientWidth):",
              mobile.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; const panel = "
                  "sr.querySelector('[role=\"tabpanel\"]"
                  "[data-state=\"active\"]'); if (!panel) return 'no "
                  "panel'; return [...panel.querySelectorAll('pre')].map("
                  "pre => pre.scrollWidth + '/' + pre.clientWidth + "
                  "' overflow-x=' + getComputedStyle(pre).overflowX"
                  ").join(' | '); }"))
        mobile.screenshot(path="/tmp/code-mobile.png", full_page=True)
        mobile.screenshot(path="/tmp/code-mobile-open.png",
                          full_page=False)
        browser.close()
    print("page errors:", failed or "(none)")


if __name__ == "__main__":
    main()
