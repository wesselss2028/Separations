#!/usr/bin/env python3
"""Friction probe v2: find the element that actually scrolls in the
marimo run-mode app, then measure the tab bar position at the top
and at the bottom of the Code tab."""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

SCROLL_PROBE = """() => {
  const out = {};
  function walk(root, path) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
      if (el.shadowRoot) walk(el.shadowRoot, path + '/' + el.tagName + '#shadow');
      if (el.getAttribute && el.getAttribute('role') === 'tablist') {
        out.tablistPath = path + '/' + el.tagName;
        out.tablist = el;
        let chain = [];
        let a = el;
        while (a && a !== document.documentElement) {
          const cs = getComputedStyle(a);
          chain.push({tag: a.tagName, id: a.id || null,
                      cls: (a.className && a.className.toString() || '').slice(0, 80),
                      scrollH: a.scrollHeight, clientH: a.clientHeight,
                      scrollTop: a.scrollTop,
                      overflowY: cs.overflowY, position: cs.position});
          a = a.parentElement;
        }
        out.ancestorChain = chain;
      }
      if (el.getAttribute && el.getAttribute('role') === 'tabpanel') {
        out.tabpanel = {tag: el.tagName,
                        cls: (el.className && el.className.toString() || '').slice(0, 80),
                        scrollH: el.scrollHeight, clientH: el.clientHeight};
      }
    }
  }
  walk(document, '');
  out.scrollingElement = document.scrollingElement
    ? {tag: document.scrollingElement.tagName,
       scrollH: document.scrollingElement.scrollHeight,
       clientH: document.scrollingElement.clientHeight,
       scrollTop: document.scrollingElement.scrollTop} : null;
  out.winScrollY = window.scrollY;
  return out;
}"""


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(BASE)
        page.locator("text=Dried gas").first.wait_for(
            state="visible", timeout=300_000)
        time.sleep(3)
        print("outlet:", page.locator(
            "xpath=//*[contains(text(), 'Dried gas')]").first.inner_text())
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(4)
        info = page.evaluate(SCROLL_PROBE)
        print("scrollingElement:", info["scrollingElement"])
        print("winScrollY:", info["winScrollY"])
        print("tabpanel:", info["tabpanel"])
        print("tablist path:", info["tablistPath"])
        print("ancestor chain (tablist upward):")
        for a in info["ancestorChain"]:
            print("  ", a)
        # Scroll the deepest scrollable ancestor to its bottom.
        page.evaluate("""() => {
          function walk(root) {
            const els = [];
            const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
            let el;
            while ((el = walker.nextNode())) {
              if (el.shadowRoot) els.push(...walk(el.shadowRoot));
              if (el.scrollHeight > el.clientHeight + 10) els.push(el);
            }
            return els;
          }
          const cands = walk(document);
          window.__scrollers = cands.map(e => ({tag: e.tagName, id: e.id || null,
            cls: (e.className && e.className.toString() || '').slice(0, 60),
            scrollH: e.scrollHeight, clientH: e.clientHeight}));
          // Scroll every scrollable element to its bottom.
          for (const e of cands) { e.scrollTop = e.scrollHeight; }
          return window.__scrollers;
        }""")
        time.sleep(2)
        scrollers = page.evaluate("() => window.__scrollers")
        print("scrollable elements (scrolled to bottom):")
        for s in scrollers:
            print("  ", s)
        info2 = page.evaluate(SCROLL_PROBE)
        # Re-measure the tablist rect after scrolling.
        rect = page.evaluate("""() => {
          let found = null;
          function walk(root) {
            const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
            let el;
            while ((el = walker.nextNode())) {
              if (el.shadowRoot) walk(el.shadowRoot);
              if (el.getAttribute && el.getAttribute('role') === 'tablist') {
                const r = el.getBoundingClientRect();
                found = {top: Math.round(r.top), bottom: Math.round(r.bottom),
                         height: Math.round(r.height)};
              }
            }
          }
          walk(document);
          return found;
        }""")
        print("tablist rect after scrolling to bottom:", rect)
        print("tab bar visible on screen?", rect["bottom"] > 0 and rect["top"] < 900)
        print("winScrollY now:", info2["winScrollY"])
        page.screenshot(path="/tmp/friction-bottom2.png")
        browser.close()


if __name__ == "__main__":
    main()
