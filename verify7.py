#!/usr/bin/env python3
"""Verification for the Code-tab navigation fix (verify7, v2).

Mechanism under test: the contents dropdown shows the chosen
listing in the jump display directly below it (the accordion's
`expanded` parameter cannot do this — it is initial-only — and
fragment links cannot reach inside the tab shadow DOM). The
accordion below stays the full browsable list, all closed.

Checks, served by the local marimo run server:
  1. Simulator still recalculates (default and ?gas=150).
  2. Code tab: contents dropdown lists all 13 sections; choosing
     one shows that listing in the jump display (visible <pre>
     with the right function) while the accordion stays closed;
     the placeholder clears the display.
  3. "Back to top" (from the jump display and from the bottom)
     scrolls the app back to the tab bar, from which the Simulator
     tab is one click away.
  4. Desktop + mobile screenshots of the Code tab top, a section
     end, and the bottom, for visual inspection.
"""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

SOLVE = "solve — the loop solver (successive substitution plus shooting)"
PSAT = "p_sat_water_Pa — saturation pressure of pure water"
PLACEHOLDER = "Choose a listing…"

TABLIST_RECT = """() => {
  let found = null;
  function walk(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
      if (el.shadowRoot) walk(el.shadowRoot);
      if (el.getAttribute && el.getAttribute('role') === 'tablist') {
        const r = el.getBoundingClientRect();
        found = {top: Math.round(r.top), bottom: Math.round(r.bottom)};
      }
    }
  }
  walk(document);
  return found;
}"""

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
          out.push((el.textContent || '').slice(0, 45).replace(/\\n/g, ' '));
        }
      }
    }
  }
  walk(document);
  return out;
}"""

APP_SCROLL = """() => { const a = document.getElementById('App');
  return a ? Math.round(a.scrollTop) : null; }"""

APP_SCROLL_BOTTOM = """() => { const a = document.getElementById('App');
  a.scrollTop = a.scrollHeight; return Math.round(a.scrollTop); }"""


def outlet(page):
    els = page.locator("xpath=//*[contains(text(), 'Dried gas')]")
    if els.count() == 0:
        return None
    return els.first.inner_text().replace("\n", " ")


def wait_outlet(page, timeout_s=300):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        cur = outlet(page)
        if cur and "ppm by mole" in cur:
            return cur
        time.sleep(3)
    return outlet(page)


def accordion_expanded(page, panel, title):
    btn = panel.get_by_role("button", name=title)
    if btn.count() == 0:
        return None
    return btn.first.get_attribute("aria-expanded")


def main():
    failed = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("pageerror", lambda e: failed.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: failed.append(f"reqfail: {r.url}"))
        page.goto(BASE)
        print("1. default outlet:", wait_outlet(page))
        print("   page-top anchor in light DOM:",
              page.evaluate("() => { const e = document.getElementById('page-top');"
                            " return e ? e.tagName : null; }"))

        # 2. Code tab: contents dropdown + jump display.
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(4)
        panel = page.get_by_role("tabpanel", name="Code")
        sel = panel.locator("select")
        print("2. select elements in Code panel:", sel.count())
        options = sel.first.locator("option").all_inner_texts() if sel.count() else []
        print("   dropdown options (%d):" % len(options), options)
        print("   visible <pre> before any choice:", page.evaluate(VISIBLE_PRES))

        sel.first.select_option(label=SOLVE)
        time.sleep(4)
        print("   after choosing solve:")
        print("     jump display <pre>:", page.evaluate(VISIBLE_PRES))
        print("     accordion solve expanded (should stay false):",
              accordion_expanded(page, panel, SOLVE))
        print("     display shows solve annotation:",
              panel.locator("text=How the shooting works").count() > 0)
        page.screenshot(path="/tmp/nav7-code-top.png")

        sel.first.select_option(label=PSAT)
        time.sleep(4)
        print("   after choosing p_sat:")
        print("     jump display <pre>:", page.evaluate(VISIBLE_PRES))
        print("     accordion p_sat expanded (should stay false):",
              accordion_expanded(page, panel, PSAT))

        sel.first.select_option(label=PLACEHOLDER)
        time.sleep(4)
        print("   after placeholder: visible <pre>:",
              page.evaluate(VISIBLE_PRES))

        # Accordion titles still open sections by clicking.
        panel.get_by_role("button", name=SOLVE).first.click(timeout=30_000)
        time.sleep(2)
        print("   accordion title click: solve expanded =",
              accordion_expanded(page, panel, SOLVE),
              "| visible <pre>:", page.evaluate(VISIBLE_PRES))
        panel.get_by_role("button", name=SOLVE).first.click(timeout=30_000)
        time.sleep(1)

        # 3. Back to top from the jump display.
        sel.first.select_option(label=SOLVE)
        time.sleep(4)
        print("3. scrolled to bottom, App scrollTop:",
              page.evaluate(APP_SCROLL_BOTTOM))
        print("   tablist rect at bottom:", page.evaluate(TABLIST_RECT))
        page.locator("a[href='#page-top']:visible").first.click(
            timeout=30_000)
        time.sleep(2)
        print("   after jump-display Back to top: App scrollTop:",
              page.evaluate(APP_SCROLL),
              "| tablist rect:", page.evaluate(TABLIST_RECT),
              "| hash:", page.evaluate("() => location.hash"))
        page.get_by_role("tab", name="Simulator").click(timeout=30_000)
        time.sleep(3)
        print("   Simulator tab selected; outlet visible:",
              outlet(page))

        # Bottom link.
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(3)
        print("   scrolled to bottom again, App scrollTop:",
              page.evaluate(APP_SCROLL_BOTTOM))
        page.locator("a[href='#page-top']:visible").last.click(
            timeout=30_000)
        time.sleep(2)
        print("   after bottom Back to top: App scrollTop:",
              page.evaluate(APP_SCROLL),
              "| tablist rect:", page.evaluate(TABLIST_RECT))
        page.get_by_role("tab", name="Simulator").click(timeout=30_000)
        time.sleep(2)
        print("   Simulator tab selected again; outlet:",
              outlet(page))
        page.screenshot(path="/tmp/nav7-desktop.png")

        # ?gas=150 cross-check on a fresh page.
        page2 = browser.new_page(viewport={"width": 1280, "height": 900})
        page2.goto(BASE + "?gas=150")
        print("4. outlet at ?gas=150:", wait_outlet(page2))

        # Mobile 390 px.
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(BASE)
        print("5. mobile default outlet:", wait_outlet(mobile))
        mobile.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(4)
        mpanel = mobile.get_by_role("tabpanel", name="Code")
        msel = mpanel.locator("select")
        print("   mobile select count:", msel.count(),
              "| options:", msel.first.locator("option").count()
              if msel.count() else 0)
        print("   mobile doc scrollWidth vs innerWidth:",
              mobile.evaluate("() => document.documentElement.scrollWidth"
                              " + ' vs ' + window.innerWidth"))
        msel.first.select_option(label=SOLVE)
        time.sleep(4)
        print("   mobile jump display <pre>:",
              mobile.evaluate(VISIBLE_PRES))
        mobile.evaluate(APP_SCROLL_BOTTOM)
        time.sleep(1)
        mobile.locator("a[href='#page-top']:visible").last.click(
            timeout=30_000)
        time.sleep(2)
        print("   mobile after bottom Back to top: App scrollTop:",
              mobile.evaluate(APP_SCROLL),
              "| tablist rect:", mobile.evaluate(TABLIST_RECT))
        mobile.screenshot(path="/tmp/nav7-mobile-code-top.png")
        browser.close()
    print("page errors / failed requests:")
    for e in sorted(set(failed))[:10]:
        print(" -", str(e)[:200])
    if not failed:
        print(" (none)")


if __name__ == "__main__":
    main()
