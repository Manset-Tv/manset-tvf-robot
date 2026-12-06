import re
from playwright.sync_api import sync_playwright

IL_URL = "https://istanbul.voleyboliltemsilciligi.com/"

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
        js = "els => els.map(e => [...e.querySelectorAll('td,th')].map(c => c.innerText.trim()))"
        rows = pg.eval_on_selector_all("table tr", js)
        b.close()
    last = ""
    for cells in rows:
        if not cells:
            continue
        for c in cells:
            m = re.search(r"\d{2}\.\d{2}\.\d{4}", c)
            if m:
                last = m.group(0)
                break
        if last not in ["05.12.2026", "06.12.2026"]:
            continue
        joined = " ".join(cells).upper()
        if "GK" in joined or "YK" in joined or "KK" in joined or "MK" in joined:
            print(last, cells)
            print("---")
    print("Bitti.")

if __name__ == "__main__":
    main()