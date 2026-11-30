#!/usr/bin/env python3
"""Friction probe on the CURRENT build (before any fix):
confirm the code listings live only in the Code tab, and measure
whether the tab bar scrolls off screen once a reader is deep in
the (now long) Code tab."""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

# Where is the tab bar? Walk light DOM + open shadow roots and
# report the tablist element, its tag, and its rect at two scroll
# positions.
TABLIST_PROBE = """() => {
  const out = {};
  function walk(root, path) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
      if (el.shadowRoot) walk(el.shadowRoot, path + '/' + el.tagName + '#shadow');
      const role = el.getAttribute && el.getAttribute('role');
      if (role === 'tablist') {
        const r = el.getBoundingClientRect();
        const cs = getComputedStyle(el);
        out.tablist = {tag: el.tagName, cls: el.className && el.className.toString().slice(0, 120),
                       id: el.id, rect: {top: r.top, bottom: r.bottom, height: r.height},
                       position: cs.position, top: cs.top, zIndex: cs.zIndex,
                       path: path + '/' + el.tagName};
        out.tablistParent = (() => {
          const p = el.parentElement;
          if (!p) return null;
          const pr = p.getBoundingClientRect();
          const pcs = getComputedStyle(p);
          return {tag: p.tagName, cls: p.className && p.className.toString().slice(0, 120),
                  rect: {top: pr.top, bottom: pr.bottom}, position: pcs.position,
                  overflow: pcs.overflow + '/' + pcs.overflowY};
        })();
      }
      if (role === 'tab') {
        (out.tabs = out.tabs || []).push(el.textContent.trim());
      }
    }
  }
  walk(document, '');
  out.scrollY = window.scrollY;
  out.docHeight = document.documentElement.scrollHeight;
  out.innerHeight = window.innerHeight;
  out.bodyScrollWidth = document.documentElement.scrollWidth;
  out.bodyInnerWidth = window.innerWidth;
  return out;
}"""

# Does any element in the page carry an id usable as a fragment
# target near the top (e.g. for a "back to top" anchor)?
ID_PROBE = """() => {
  const ids = [];
  function walk(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
      if (el.shadowRoot) walk(el.shadowRoot);
      if (el.id) ids.push(el.tagName + '#' + el.id);
    }
  }
  walk(document);
  return ids.slice(0, 40);
}"""


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(BASE)
        page.locator("text=Dried gas").first.wait_for(
            state="visible", timeout=300_000)
        time.sleep(2)
        print("outlet:", page.evaluate(
            "() => (document.body.innerText.match(/Dried gas:.*/ ) || [null])[0]"))
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(4)
        before = page.evaluate(TABLIST_PROBE)
        print("at top of Code tab:")
        print("  tablist:", before["tablist"])
        print("  tablist parent:", before["tablistParent"])
        print("  tabs:", before["tabs"])
        print("  docHeight:", before["docHeight"],
              "innerHeight:", before["innerHeight"])
        print("  ids near top:", page.evaluate(ID_PROBE))
        # Scroll to the very bottom of the Code tab.
        page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        time.sleep(2)
        after = page.evaluate(TABLIST_PROBE)
        print("at bottom of Code tab:")
        print("  scrollY:", after["scrollY"], "docHeight:", after["docHeight"])
        print("  tablist rect:", after["tablist"]["rect"],
              "position:", after["tablist"]["position"])
        print("  tab bar visible on screen?",
              after["tablist"]["rect"]["bottom"] > 0)
        # How far must a reader scroll to get the tab bar back?
        print("  scroll distance back to top (px):", after["scrollY"])
        page.screenshot(path="/tmp/friction-bottom.png")
        browser.close()


if __name__ == "__main__":
    main()
