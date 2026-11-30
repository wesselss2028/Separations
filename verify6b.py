#!/usr/bin/env python3
"""Follow-up probe for verify6 gaps: settled title count and visible
code-block measurements (desktop + 390 px mobile)."""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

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
    "solve",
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


def wait_panel(page, needle, timeout_s=90):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        if needle in page.evaluate(ACTIVE_PANEL_TEXT):
            return True
        time.sleep(2)
    return False


def visible_pres(page):
    return page.evaluate(
        """() => {
          const sr = document.querySelector('marimo-tabs').shadowRoot;
          const panel = sr.querySelector(
            '[role="tabpanel"][data-state="active"]');
          if (!panel) return [];
          return [...panel.querySelectorAll('pre')].map(pre => {
            const r = pre.getBoundingClientRect();
            const vis = r.width > 0 && r.height > 0;
            return {visible: vis,
                    scrollWidth: pre.scrollWidth,
                    clientWidth: pre.clientWidth,
                    overflowX: getComputedStyle(pre).overflowX,
                    spans: pre.querySelectorAll('span').length,
                    text: (pre.textContent || '').slice(0, 40)};
          });
        }""")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(BASE)
        print("outlet:", wait_outlet(page))
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        print("panel settled (Notebook wiring present):",
              wait_panel(page, "Notebook wiring"))
        panel = page.evaluate(ACTIVE_PANEL_TEXT)
        missing = [t for t in TITLES if t not in panel]
        print("titles in settled panel text: %d/13, missing: %s"
              % (13 - len(missing), missing or "(none)"))
        # Accordion trigger buttons (light DOM).
        print("accordion trigger buttons:",
              page.evaluate(
                  "() => [...document.querySelectorAll('button')]"
                  ".filter(b => b.closest('[data-accordion]') || "
                  "b.getAttribute('aria-expanded') !== null)"
                  ".map(b => b.textContent.trim().slice(0, 60))"))
        page.get_by_role("button", name="p_sat_water_Pa").first.click(
            timeout=30_000)
        time.sleep(2)
        print("p_sat code visible:",
              wait_panel(page, "def p_sat_water_Pa"))
        pres = visible_pres(page)
        print("visible pre blocks:",
              [x for x in pres if x["visible"]])
        # Element screenshot of the first visible pre.
        handle = page.evaluate_handle(
            """() => {
              const sr = document.querySelector('marimo-tabs').shadowRoot;
              const panel = sr.querySelector(
                '[role="tabpanel"][data-state="active"]');
              const pres = [...panel.querySelectorAll('pre')];
              return pres.find(pre => {
                const r = pre.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
              }) || null;
            }""")
        el = handle.as_element()
        if el is not None:
            el.scroll_into_view_if_needed()
            time.sleep(1)
            el.screenshot(path="/tmp/code-pre-desktop.png")
            print("desktop pre screenshot saved")
        else:
            print("no visible pre found on desktop")

        # Mobile 390 px.
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(BASE)
        print("mobile outlet:", wait_outlet(mobile))
        mobile.get_by_role("tab", name="Code").click(timeout=60_000)
        print("mobile panel settled:",
              wait_panel(mobile, "Notebook wiring"))
        mobile.get_by_role("button", name="onda_wetted_area").first.click(
            timeout=30_000)
        time.sleep(2)
        print("mobile onda code visible:",
              wait_panel(mobile, "def onda_wetted_area"))
        pres = visible_pres(mobile)
        print("mobile visible pre blocks:",
              [x for x in pres if x["visible"]])
        print("mobile document scrollWidth vs innerWidth:",
              mobile.evaluate(
                  "() => document.documentElement.scrollWidth + ' vs ' "
                  "+ window.innerWidth"))
        handle = mobile.evaluate_handle(
            """() => {
              const sr = document.querySelector('marimo-tabs').shadowRoot;
              const panel = sr.querySelector(
                '[role="tabpanel"][data-state="active"]');
              const pres = [...panel.querySelectorAll('pre')];
              return pres.find(pre => {
                const r = pre.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
              }) || null;
            }""")
        el = handle.as_element()
        if el is not None:
            el.scroll_into_view_if_needed()
            time.sleep(1)
            el.screenshot(path="/tmp/code-pre-mobile.png")
            print("mobile pre screenshot saved")
        else:
            print("no visible pre found on mobile")
        browser.close()


if __name__ == "__main__":
    main()
