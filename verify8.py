#!/usr/bin/env python3
"""Verification for the Back-to-top anchor retarget (verify8).

The bug: "Back to top" links pointed at #page-top, a span at the
very top of the page. In the live WASM export (code shown) the tab
bar sits far below that point — below the KPI row and the long run
of visible code cells — so the click did not bring the tab bar
into view. The local run-server test did not catch it because the
run layout shows no code cells. The fix retargets every link to
#tabs-top, a span placed immediately before the tabs widget.

Checks:
  A. Export-file inspection (decisive for the export layout):
     in export/chlorine-drying-tower.html (interactive WASM) and
     export/chlorine-drying-tower-static.html (pre-run read-only):
     no "#page-top" anywhere; "#tabs-top" links present (27 in the
     interactive export: 13 listings x 2 copies + 1 bottom link);
     the tabs-top span exists and, in the interactive export, its
     cell sits between the tabs definition and the tabs display
     cell; in the static export the rendered span precedes the
     rendered tab bar.
  B. Local run-server browser test (mechanism, desktop + 390 px):
     the tabs-top anchor is in the light DOM and sits immediately
     above the tab bar; clicking Back to top from the jump display
     and from the bottom of the Code tab lands with the tab bar in
     view and the Simulator tab one click away; Simulator still
     recalculates (default and ?gas=150).
  C. Screenshots (desktop + mobile) for visual inspection.
"""

import json
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
INTERACTIVE = HERE / "export" / "chlorine-drying-tower.html"
STATIC = HERE / "export" / "chlorine-drying-tower-static.html"
BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

SOLVE = "solve — the loop solver (successive substitution plus shooting)"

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

ANCHOR_RECT = """() => {
  const e = document.getElementById('tabs-top');
  if (!e) return null;
  const r = e.getBoundingClientRect();
  return {top: Math.round(r.top), bottom: Math.round(r.bottom),
          height: Math.round(r.height)};
}"""

APP_SCROLL = """() => { const a = document.getElementById('App');
  return a ? Math.round(a.scrollTop) : null; }"""

APP_SCROLL_BOTTOM = """() => { const a = document.getElementById('App');
  a.scrollTop = a.scrollHeight; return Math.round(a.scrollTop); }"""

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


def check_exports():
    """Part A: inspect the generated export files themselves.

    The notebook source is embedded in both exports (JSON-escaped
    in places), and the rendered DOM is built client-side, so raw
    HTML checks for rendered elements (href=, role=tablist) do not
    apply: normalise the escapes and check the embedded notebook
    source instead. The static export embeds the notebook more
    than once, so its link count is higher than 27; the counts
    asserted are the ones that must hold in every embedding.
    """
    print("A. export-file inspection")
    ok = True
    for path, want_links in [(INTERACTIVE, 27), (STATIC, None)]:
        text = path.read_text(encoding="utf-8")
        # Normalise the JSON escaping of the embedded notebook.
        norm = (text.replace('\\"', '"').replace("\\n", "\n")
                .replace("\\u2191", "↑"))
        n_page = norm.count("#page-top")
        n_tabs = norm.count("#tabs-top")
        print(f"   {path.name}: '#page-top' x{n_page} (want 0),"
              f" '#tabs-top' x{n_tabs}"
              + (f" (want {want_links})" if want_links else " (want >=27)"))
        ok &= n_page == 0
        ok &= n_tabs == want_links if want_links else n_tabs >= 27
        print(f"   {path.name}: span id=\"tabs-top\" present:",
              'id="tabs-top"' in norm)
        ok &= 'id="tabs-top"' in norm
        # Cell order in the embedded notebook: tabs definition, then
        # the anchor cell immediately before the tabs display cell.
        cells = [m.start() for m in re.finditer(r"@app\.cell", norm)]
        i_anchor = norm.find("tabs_top = mo.Html")
        i_disp = norm.find("def _(tabs):")
        anchor_cell = max(c for c in cells if c < i_anchor)
        disp_cell = max(c for c in cells if c < i_disp)
        adjacent = cells.index(disp_cell) == cells.index(anchor_cell) + 1
        print(f"   {path.name}: anchor cell #{cells.index(anchor_cell)}"
              f" of {len(cells)}, display cell #{cells.index(disp_cell)}"
              f" -> adjacent: {adjacent}")
        ok &= adjacent
        i_def = norm.find("mo.ui.tabs({")
        print(f"   {path.name}: tabs-def before anchor:"
              f" {0 <= i_def < i_anchor}")
        ok &= 0 <= i_def < i_anchor
    print("   export inspection:", "PASS" if ok else "FAIL")
    return ok


def main():
    export_ok = check_exports()

    failed = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("pageerror", lambda e: failed.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: failed.append(f"reqfail: {r.url}"))
        page.goto(BASE)
        print("B1. default outlet:", wait_outlet(page))
        print("    tabs-top anchor in light DOM:",
              page.evaluate("() => { const e ="
                            " document.getElementById('tabs-top');"
                            " return e ? e.tagName : null; }"))
        print("    page-top anchor in light DOM (want null):",
              page.evaluate("() => { const e ="
                            " document.getElementById('page-top');"
                            " return e ? e.tagName : null; }"))
        print("    anchor rect vs tablist rect:",
              page.evaluate(ANCHOR_RECT), page.evaluate(TABLIST_RECT))

        # Code tab: jump display, then Back to top from it.
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(4)
        panel = page.get_by_role("tabpanel", name="Code")
        sel = panel.locator("select")
        sel.first.select_option(label=SOLVE)
        time.sleep(4)
        print("B2. jump display shows solve:",
              panel.locator("text=inner shooting solve").count() > 0,
              "| visible <pre>:", page.evaluate(VISIBLE_PRES))
        print("    scrolled to bottom, App scrollTop:",
              page.evaluate(APP_SCROLL_BOTTOM))
        print("    tablist rect at bottom:", page.evaluate(TABLIST_RECT))
        page.locator("a[href='#tabs-top']:visible").first.click(
            timeout=30_000)
        time.sleep(2)
        rect = page.evaluate(TABLIST_RECT)
        vh = page.evaluate("() => window.innerHeight")
        print("    after jump-display Back to top: App scrollTop:",
              page.evaluate(APP_SCROLL),
              "| tablist rect:", rect, "| viewport height:", vh,
              "| tab bar in view:", rect is not None
              and 0 <= rect["top"] < vh,
              "| hash:", page.evaluate("() => location.hash"))
        page.get_by_role("tab", name="Simulator").click(timeout=30_000)
        time.sleep(3)
        print("    Simulator tab selected; outlet visible:",
              outlet(page))

        # Bottom link.
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(3)
        print("    scrolled to bottom again, App scrollTop:",
              page.evaluate(APP_SCROLL_BOTTOM))
        page.locator("a[href='#tabs-top']:visible").last.click(
            timeout=30_000)
        time.sleep(2)
        rect = page.evaluate(TABLIST_RECT)
        vh = page.evaluate("() => window.innerHeight")
        print("    after bottom Back to top: App scrollTop:",
              page.evaluate(APP_SCROLL),
              "| tablist rect:", rect,
              "| tab bar in view:", rect is not None
              and 0 <= rect["top"] < vh)
        page.get_by_role("tab", name="Simulator").click(timeout=30_000)
        time.sleep(2)
        print("    Simulator tab selected again; outlet:",
              outlet(page))
        page.screenshot(path="/tmp/nav8-desktop.png")

        # ?gas=150 cross-check on a fresh page.
        page2 = browser.new_page(viewport={"width": 1280, "height": 900})
        page2.goto(BASE + "?gas=150")
        print("B3. outlet at ?gas=150:", wait_outlet(page2))

        # Mobile 390 px.
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(BASE)
        print("B4. mobile default outlet:", wait_outlet(mobile))
        mobile.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(4)
        mpanel = mobile.get_by_role("tabpanel", name="Code")
        msel = mpanel.locator("select")
        msel.first.select_option(label=SOLVE)
        time.sleep(4)
        mobile.evaluate(APP_SCROLL_BOTTOM)
        time.sleep(1)
        mobile.locator("a[href='#tabs-top']:visible").last.click(
            timeout=30_000)
        time.sleep(2)
        rect = mobile.evaluate(TABLIST_RECT)
        vh = mobile.evaluate("() => window.innerHeight")
        print("    mobile after bottom Back to top: App scrollTop:",
              mobile.evaluate(APP_SCROLL),
              "| tablist rect:", rect,
              "| tab bar in view:", rect is not None
              and 0 <= rect["top"] < vh)
        mobile.screenshot(path="/tmp/nav8-mobile.png")
        browser.close()
    print("page errors / failed requests:")
    for e in sorted(set(failed))[:10]:
        print(" -", str(e)[:200])
    if not failed:
        print(" (none)")
    print("export inspection:", "PASS" if export_ok else "FAIL")


if __name__ == "__main__":
    main()
