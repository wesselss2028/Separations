#!/usr/bin/env python3
"""DOM probe: where do the accordion titles and code blocks actually
live (light DOM vs shadow DOM), and are the open code blocks visible?"""

import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:2718/"
CHROME = "/home/hatch/.cache/chrome-for-testing/chrome-linux64/chrome"

FIND_TEXT = """(needle) => {
  const hits = [];
  function walk(root, path) {
    const walker = document.createTreeWalker(
      root, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
      if (el.shadowRoot) {
        walk(el.shadowRoot, path + ' > ' + el.tagName + '#shadow');
      }
      const t = (el.textContent || '');
      if (el.children.length === 0 && t.includes(needle)) {
        const r = el.getBoundingClientRect();
        hits.push({tag: el.tagName, cls: (el.className || '').toString()
                       .slice(0, 80), path,
                   rect: [Math.round(r.x), Math.round(r.y),
                          Math.round(r.width), Math.round(r.height)],
                   display: getComputedStyle(el).display,
                   text: t.slice(0, 60)});
      }
    }
  }
  walk(document, 'document');
  return hits.slice(0, 8);
}"""

PRE_INFO = """() => {
  const out = [];
  function walk(root, path) {
    const walker = document.createTreeWalker(
      root, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
      if (el.shadowRoot) {
        walk(el.shadowRoot, path + ' > ' + el.tagName + '#shadow');
      }
      if (el.tagName === 'PRE') {
        const r = el.getBoundingClientRect();
        const cs = getComputedStyle(el);
        out.push({path,
                  rect: [Math.round(r.x), Math.round(r.y),
                         Math.round(r.width), Math.round(r.height)],
                  scrollW: el.scrollWidth, clientW: el.clientWidth,
                  display: cs.display, overflowX: cs.overflowX,
                  offsetParent: el.offsetParent
                    ? el.offsetParent.tagName : null,
                  text: (el.textContent || '').slice(0, 50)});
      }
    }
  }
  walk(document, 'document');
  return out;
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
        print("outlet:", wait_outlet(page))
        page.get_by_role("tab", name="Code").click(timeout=60_000)
        time.sleep(5)
        print("title hits for 'Notebook wiring':",
              page.evaluate(FIND_TEXT, "Notebook wiring"))
        print("title hits for 'Acid property functions':",
              page.evaluate(FIND_TEXT, "Acid property functions"))
        page.get_by_role("button", name="p_sat_water_Pa").first.click(
            timeout=30_000)
        time.sleep(3)
        pres = page.evaluate(PRE_INFO)
        print("pre count:", len(pres))
        for pre in pres[:6]:
            print("  ", pre)
        print("visible pres:",
              [x for x in pres if x["rect"][2] > 0 and x["rect"][3] > 0][:4])
        browser.close()


if __name__ == "__main__":
    main()
