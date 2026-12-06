import re
from playwright.sync_api import sync_playwright
IL = "https://istanbul.voleyboliltemsilciligi.com/"
TARGET = "06.12.2026"
WANT = ["GESL", "YESL", "KESL", "MDESL", "GE1L", "YE1L", "KE1L", "MDE1L", "GE2L", "YE2L", "KE2L", "MDE2L"]
def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page()
    pg.goto(IL, timeout=60000)
    pg.wait_for_timeout(5000)
    js = "els=>els.map(e=>"
    js += "[...e.querySelectorAll('td,th')]"
    js += ".map(c=>c.innerText.trim()))"
    rows = pg.eval_on_selector_all("table tr", js)
    print("Satir:", len(rows))
    b.close()
last = ""
for cells in rows:
    if not cells:
        continue
    if len(cells) > 0 and re.match(r"^\d{2}\.\d{2}\.\d{4}$", clean(cells[0])):
        last = clean(cells[0])
    if last != TARGET:
        continue
    txt = " | ".join(cells)
    for w in WANT:
        if w in txt:
            print("BULDU", txt)
            break