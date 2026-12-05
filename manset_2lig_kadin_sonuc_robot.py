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

def tr_today(ago):
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz)
    d = d - timedelta(days=ago)
    return d.strftime("%d.%m.%Y")

def get_cat_id():
    try:
        u = WP_URL + "/wp-json/wp/v2/categories"
        r = requests.get(u, params={"slug": SLUG}, auth=(WP_USER, WP_PASS), timeout=30)
        d = r.json()
        if d:
            return d[0]["id"]
    except Exception as e:
        print("Kat yok:", e)
    return None

def get_results(target):
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(IL_URL, timeout=60000)
        pg.wait_for_timeout(4000)
        text = pg.inner_text("body")
        print("DEBUG:", text[:2000])
        b.close()
    lines = text.split("\n")
    lines = [clean(x) for x in lines]
    lines = [x for x in lines if x != ""]
    last = ""
    for i, line in enumerate(lines):
        m = re.match(r"^\d{2}\.\d{2}\.\d{4}$", line)
        if m:
            last = line
            continue
        if line == "2LK":
            if last != target:
                continue
            if i == 0:
                continue
            if lines[i-1] != "K":
                continue
            try:
                ev = lines[i+1]
                a = lines[i+2]
                tire = lines[i+3]
                bb = lines[i+4]
                mis = lines[i+5]
                st = lines[i+6]
            except IndexError:
                continue
            if tire != "-":
                continue
            if not re.match(r"^\d+$", a):
                continue
            if not re.match(r"^\d+$", bb):
                continue
            if not ev or not mis:
                continue
            sets = ""
            if "(" in st:
                sets = st
            sc = a + "-" + bb
            out.append({"home": ev, "score": sc, "away": mis, "sets": sets})
    return out

def build(results, today_str):
    t = "Kadinlar 2. Ligi - "
    t = t + today_str
    t = t + " Mac Sonuclari"
    h = "<h2>" + today_str + "</h2>"
    h += "<p>Bugun oynanan maclar:</p>"
    h += "<h3>2. Lig</h3>"
    h += "<ul>"
    for m in results:
        li = "<li><b>"
        li += m["home"]
        li += "</b> "
        li += m["score"]
        li += " <b>"
        li += m["away"]
        li += "</b>"
        if m["sets"]:
            li += " - "
            li += m["sets"]
        li += "</li>"
        h += li
    h += "</ul>"
    h += "<p><i>Kaynak: Il Temsilciligi</i></p>"
    return t, h

def publish(title, html):
    url = WP_URL + "/wp-json/wp/v2/posts"
    data = {}
    data["title"] = title
    data["content"] = html
    data["status"] = "publish"
    cid = get_cat_id()
    if cid:
        data["categories"] = [cid]
    if COVER_ID:
        try:
            data["featured_media"] = int(COVER_ID)
        except:
            pass
    r = requests.post(url, json=data, auth=(WP_USER, WP_PASS), timeout=30)
    print("WP:", r.status_code)
    print(r.text[:500])

def main():
    for ago in [0, 1]:
        target = tr_today(ago)
        res = get_results(target)
        print(target, "Toplam:", len(res))
        if res:
            t, h = build(res, target)
            publish(t, h)
            return
    print("Sonuc yok.")

if __name__ == "__main__":
    main()