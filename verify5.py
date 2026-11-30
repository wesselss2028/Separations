#!/usr/bin/env python3
"""Verification for the chetools-style restyle (local marimo run).

Evidence collected:
  1. Default load, desktop: outlet card, sidebar (Controls, Preset,
     numeric inputs), KPI row captions/values, heading font,
     active-tab style (recorded, see note below).
  2. Number-input interaction: set Dry gas rate to 150; outlet must
     become 5 ppm by mole = 1.4 ppm by mass.
  3. Fresh load with ?gas=150 gives the same outlet.
  4. Geometry tab: its numeric inputs are displayed; Z = 2.0 dries
     more than Z = 1.0.
  5. Mobile 390 px: outlet card visible, all five tabs reachable
     (no tab clipped off-screen), sidebar toggle opens the controls.
Screenshots: /tmp/restyle-desktop.png, /tmp/restyle-gas150.png,
    /tmp/restyle-geometry.png, /tmp/restyle-mobile.png,
    /tmp/restyle-mobile-sidebar.png

DOM note (measured 30 Nov 2026): marimo renders its tabs inside
the open shadow DOM of a <marimo-tabs> element and each number
widget inside a <marimo-number> shadow root, so light-DOM queries
cannot see them. This script therefore pierces open shadow roots
with JavaScript for tabs and number inputs. The tab buttons keep
marimo's grey-pill style: page CSS cannot restyle them, so the
active-tab check records the actual computed style instead of
asserting the reference site's underline. Tabs must be switched
with a real mouse click (Playwright); a programmatic JS .click()
is ignored by the tab component. On mobile the sidebar is rendered
twice (hidden desktop aside plus overlay drawer), so visibility
checks must look for a rendered copy, not the first match.

Prerequisite: marimo run --headless --no-token -p 2718
    chlorine-drying-tower.py  (already running)
Usage: .venv/bin/python verify5.py
"""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

# JavaScript that finds the <input> of the marimo number widget
# whose label (inside its own shadow root) contains `label`.
# Searches the light DOM and every open shadow root recursively,
# so it also reaches widgets inside the tabs' shadow DOM.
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

# JavaScript returning the active tab panel's text (tabs live in
# the <marimo-tabs> shadow DOM).
ACTIVE_PANEL_TEXT = """() => {
  const sr = document.querySelector('marimo-tabs').shadowRoot;
  const panel = sr.querySelector('[role="tabpanel"][data-state="active"]');
  return panel ? panel.textContent : '';
}"""


def outlet_text(page):
    els = page.locator("xpath=//*[contains(text(), 'Dried gas')]")
    if els.count() == 0:
        return None
    return els.first.evaluate("e => e.innerText || e.textContent")


def wait_outlet(page, timeout_s=300):
    # Wait until the outlet text is present and stable across two
    # samples: the tabs widget remounts while cells finish, so a
    # single sighting can be a transient element.
    t0 = time.time()
    previous = None
    while time.time() - t0 < timeout_s:
        cur = outlet_text(page)
        if cur and cur == previous:
            return cur
        previous = cur
        time.sleep(5)
    return outlet_text(page)


def number_input(page, label):
    """True if the number widget labelled `label` exists and its
    input currently has a non-zero rendered width."""
    handle = page.evaluate_handle(FIND_NUMBER_INPUT, label)
    el = handle.as_element()
    if el is None:
        return False
    box = el.bounding_box()
    return bool(box and box["width"] > 0)


def fill_number(page, label, value):
    """Click the number input for `label`, replace its value, commit
    with Enter, and return True if an input was found."""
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
    """Wait until the active tab panel's text contains `needle`."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        if needle in page.evaluate(ACTIVE_PANEL_TEXT):
            return True
        time.sleep(2)
    return False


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

        # Sidebar + KPI row + tab styling (desktop).
        print("   sidebar present:",
              page.evaluate("() => !!document.querySelector('aside')"))
        print("   sidebar text has Controls:",
              page.evaluate(
                  "() => (document.querySelector('aside') || "
                  "document.body).innerText.includes('Controls')"))
        print("   Preset dropdown visible:",
              page.locator("text=Preset").first.is_visible())
        for label in ("Dry gas rate", "Inlet gas temperature",
                      "Fresh-acid strength",
                      "Liquid-to-gas ratio"):
            print(f"   number input '{label}':",
                  number_input(page, label))
        for caption in ("Overall gas-phase transfer units N_OG",
                        "Maximum flooding fraction, at",
                        "Pressure drop across the bed"):
            print(f"   KPI caption '{caption}':",
                  page.evaluate(
                      "() => document.body.innerText.includes("
                      f"{caption!r})"))
        print("   H1 font-family:",
              page.evaluate(
                  "() => { const h = document.querySelector('h1'); "
                  "return h ? getComputedStyle(h).fontFamily : "
                  "'no h1'; }"))
        print("   KPI value white-space:",
              page.evaluate(
                  "() => { const els = [...document.querySelectorAll"
                  "('div')].filter(d => d.style.whiteSpace === "
                  "'nowrap'); return els.length; }"))
        # Tab style inside the <marimo-tabs> shadow DOM (recorded,
        # not asserted: page CSS cannot change it).
        print("   active tab style (shadow DOM):",
              page.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; const t = sr.querySelector("
                  "'[role=\"tab\"][data-state=\"active\"]'); if (!t) "
                  "return 'no tab found'; const s = "
                  "getComputedStyle(t); return s.borderBottomWidth + ' ' "
                  "+ s.borderBottomColor + ' weight=' + s.fontWeight "
                  "+ ' bg=' + s.backgroundColor; }"))
        print("   tablist flexWrap / overflow (shadow DOM):",
              page.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; const t = sr.querySelector("
                  "'[role=\"tablist\"]'); if (!t) return 'no tablist'; "
                  "const s = getComputedStyle(t); return s.flexWrap + "
                  "' / overflow-x=' + s.overflowX + ' scrollWidth=' + "
                  "t.scrollWidth + ' clientWidth=' + t.clientWidth; }"))
        page.screenshot(path="/tmp/restyle-desktop.png", full_page=True)

        # 2. Gas rate 100 -> 150 via the number input.
        ok = fill_number(page, "Dry gas rate", 150)
        print("2. filled Dry gas rate to 150:", ok)
        new_outlet = wait_outlet_change(page, default_outlet)
        print("   outlet at 150% gas:", new_outlet)

        # 3. Fresh load with ?gas=150.
        page2 = browser.new_page(viewport={"width": 1280, "height": 900})
        page2.goto(BASE + "?gas=150")
        qp_outlet = wait_outlet(page2)
        print("3. outlet with ?gas=150:", qp_outlet)
        page2.screenshot(path="/tmp/restyle-gas150.png", full_page=True)
        page2.close()

        # 4. Geometry tab: controls displayed, Z = 2.0 dries more.
        page.get_by_role("tab", name="Geometry").click()
        print("4. geometry tab aria-selected:",
              page.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; return [...sr.querySelectorAll"
                  "('[role=\"tab\"]')].map(t => t.textContent.trim() + '=' "
                  "+ t.getAttribute('aria-selected')).join(' | '); }"))
        print("   geometry panel shows 'Geometry result':",
              wait_shadow_text(page, "Geometry result"))
        print("   geometry Z input visible:",
              number_input(page, "Packed height Z"))
        print("   geometry D input visible:",
              number_input(page, "Column diameter D"))
        geo_before = page.evaluate(
            "() => { const sr = document.querySelector("
            "'marimo-tabs').shadowRoot; const panel = sr.querySelector("
            "'[role=\"tabpanel\"][data-state=\"active\"]'); const m = "
            "(panel.textContent.match(/Outlet moisture:[^\\n]*/) || "
            "['not found'])[0]; return m; }")
        print("   geometry outlet before:", geo_before)
        ok = fill_number(page, "Packed height Z", 2.0)
        print("   filled Z to 2.0:", ok)
        time.sleep(10)
        geo_after = page.evaluate(
            "() => { const sr = document.querySelector("
            "'marimo-tabs').shadowRoot; const panel = sr.querySelector("
            "'[role=\"tabpanel\"][data-state=\"active\"]'); const m = "
            "(panel.textContent.match(/Outlet moisture:[^\\n]*/) || "
            "['not found'])[0]; return m; }")
        print("   geometry outlet after Z=2.0:", geo_after)
        page.screenshot(path="/tmp/restyle-geometry.png", full_page=True)

        # 5. Mobile 390 px.
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile.goto(BASE)
        mob_outlet = wait_outlet(mobile)
        print("5. mobile outlet:", mob_outlet)
        print("   mobile tabs (shadow DOM):",
              mobile.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; return [...sr.querySelectorAll"
                  "('[role=\"tab\"]')].map(t => { const r = "
                  "t.getBoundingClientRect(); return "
                  "t.textContent.trim() + '@x=' + Math.round(r.left) + "
                  "'..' + Math.round(r.right); }).join(' | '); }"))
        print("   mobile tablist scrollWidth vs clientWidth:",
              mobile.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; const t = sr.querySelector("
                  "'[role=\"tablist\"]'); return t ? t.scrollWidth + "
                  "' vs ' + t.clientWidth + ' overflow-x=' + "
                  "getComputedStyle(t).overflowX : 'no tablist'; }"))
        mobile.screenshot(path="/tmp/restyle-mobile.png", full_page=True)
        # Sidebar on mobile: the hamburger is the visible top-left
        # button with no aria-label (the "Collapse sidebar" button
        # is the hidden desktop one and must not be clicked here).
        # It opens the controls as an overlay drawer.
        mobile.evaluate(
            """() => { const btns = [...document.querySelectorAll(
                'button')].filter(b => b.getBoundingClientRect().width > 0);
              const ham = btns.find(b => b.getBoundingClientRect().left < 40
                && b.getBoundingClientRect().top < 50);
              if (ham) ham.click(); return !!ham; }""")
        print("   mobile hamburger clicked")
        time.sleep(2)
        # The "Preset" label lives inside the dropdown widget's
        # shadow root and the sidebar is rendered twice on mobile,
        # so count rendered (non-zero-width) matches instead of
        # taking the first match, which is the hidden desktop copy.
        print("   mobile drawer open, Preset visible:",
              mobile.locator("text=Preset").evaluate_all(
                  "els => els.filter(e => e.getBoundingClientRect()"
                  ".width > 0).length") > 0)
        mobile.screenshot(path="/tmp/restyle-mobile-sidebar.png",
                          full_page=False)
        # Fresh mobile load (drawer closed) for the tab-bar check.
        mobile.goto(BASE)
        wait_outlet(mobile)
        # Tab bar at 390 px: the last tab starts partly clipped,
        # but the tab list scrolls horizontally (marimo's own
        # behaviour); after scrolling, every tab must sit fully
        # inside the viewport and References must open.
        print("   mobile tablist scrollWidth vs clientWidth:",
              mobile.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; const t = sr.querySelector("
                  "'[role=\"tablist\"]'); return t ? t.scrollWidth + "
                  "' vs ' + t.clientWidth + ' overflow-x=' + "
                  "getComputedStyle(t).overflowX : 'no tablist'; }"))
        mobile.evaluate(
            "() => { const sr = document.querySelector("
            "'marimo-tabs').shadowRoot; const t = sr.querySelector("
            "'[role=\"tablist\"]'); t.scrollLeft = t.scrollWidth; }")
        time.sleep(1)
        print("   mobile tabs after scrolling tab bar:",
              mobile.evaluate(
                  "() => { const sr = document.querySelector("
                  "'marimo-tabs').shadowRoot; const vw = window.innerWidth; "
                  "return [...sr.querySelectorAll('[role=\"tab\"]')].map(t => "
                  "{ const r = t.getBoundingClientRect(); return "
                  "t.textContent.trim() + '@' + Math.round(r.left) + '..' + "
                  "Math.round(r.right) + (r.right <= vw ? ' FULL' : "
                  "' CLIPPED'); }).join(' | '); }"))
        # A real mouse click (Playwright) switches tabs; a
        # programmatic JS .click() does not (Radix ignores it).
        mobile.get_by_role("tab", name="References").click(timeout=60_000)
        time.sleep(2)
        print("   references panel opens:",
              wait_shadow_text(mobile, "References", timeout_s=30))
        browser.close()
    print("page errors:", failed or "(none)")


if __name__ == "__main__":
    main()
