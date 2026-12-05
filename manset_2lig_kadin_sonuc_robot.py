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
        pg.wait_for_timeout(5000)
        tables = pg.eval_on_selector_all("table", "els => els.map(e => e.innerText)")
        print("Tablo sayisi:", len(tables))
        b.close()
    # Ev Sahibi yazan tabloyu bul
    table_text = ""
    for t in tables:
        if "Ev Sahibi" in t:
            table_text = t
            break
    if not table_text:
        print("Mac tablosu bulunamadi")
        return out
    print("DEBUG TABLO:", table_text[:2000])
    lines = table_text.split("\n")
    lines = [clean(x) for x in lines]
    lines = [x for x in lines if x != ""]
    last = ""
    for i, line in enumerate(lines):
        m = re.match(r"^\d{2}\.\d{2}\.\d{4}$", line)
        if m:
            last = line
            continue
        # Satir tek satirda da olabilir: ... K 2LK Ev 3 - 0 Misafir ...
        if "2LK" not in line:
            continue
        # Tarih: satirda varsa onu al, yoksa son tarih
        dm = re.search(r"\d{2}\.\d{2}\.\d{4}", line)
        d = dm.group(0) if dm else last
        if d != target:
            continue
        if " K " not in (" " + line + " "):
            continue
        # Skor: 3 - 0 seklinde
        sm = re.search(r"(\d+)\s*-\s*(\d+)", line)
        if not sm:
            continue
        # Ev ve Misafir: 2LK sonrasi ve skor oncesi / sonrasi
        try:
            after = line.split("2LK", 1)[1]
            parts = re.split(r"\d+\s*-\s*\d+", after, maxsplit=1)
            ev = clean(parts[0])
            mis = clean(parts[1]) if len(parts) > 1 else ""
            # Misafirden set parantezini at
            mis = re.split(r"\(", mis)[0]
            mis = clean(mis)
            # Evden saat / salon kalintisini temizle: son 2 kelimeyi al
            ev_words = ev.split()
            if len(ev_words) > 4:
                ev = " ".join(ev_words[-4:])
        except Exception:
            continue
        if not ev or not mis:
            continue
        sc = sm.group(1) + "-" + sm.group(2)
        out.append({"home": ev, "score": sc, "away": mis, "sets": ""})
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
        li += "</b></li>"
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