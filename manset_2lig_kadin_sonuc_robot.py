import os
import re
import requests
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "")
WP_URL = WP_URL.rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_2LIG_KADIN", "")
IL_URL = "https://istanbul.voleyboliltemsilciligi.com/"
SLUG = "kadinlar-2-ligi"

def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()

def main():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(IL_URL, timeout=60000)
        pg.wait_for_timeout(5000)
        js = """
        () => {
          let cur = '';
          let out = [];
          let w = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
          let n;
          while (n = w.nextNode()) {
            if (n.tagName === 'TR') {
              let cells = [...n.querySelectorAll('td,th')].map(c => c.innerText.trim());
              out.push([cur, cells]);
            } else {
              let t = (n.innerText || '').trim();
              if (t.length < 40) {
                let m = t.match(/\\d{2}\\.\\d{2}\\.\\d{4}/);
                if (m) cur = m[0];
              }
            }
          }
          return out;
        }
        """
        pairs = pg.evaluate(js)
        print("Satir sayisi:", len(pairs))
        b.close()
    dates = set()
    kumes = set()
    for last, cells in pairs:
        if last:
            dates.add(last)
        if cells and len(cells) >= 10:
            kumes.add(str(cells[8]) + "|" + str(cells[9]))
    print("TARIHLER:", sorted(dates)[:20])
    print("KUMELER:", sorted(kumes)[:30])
    c = 0
    for last, cells in pairs:
        if cells and len(cells) >= 10:
            if str(cells[8]).strip() == "K":
                print("ORNEK-K:", last, cells)
                c += 1
                if c >= 5:
                    break
    print("Bitti.")

if __name__ == "__main__":
    main()