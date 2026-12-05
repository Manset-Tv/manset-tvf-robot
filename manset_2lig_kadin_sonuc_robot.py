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

def wp_get(path, params=None):
    # 1. deneme: /wp-json/...
    # 2. deneme: /?rest_route=/...
    tries = []
    tries.append(WP_URL + "/wp-json/" + path)
    tries.append(WP_URL + "/?rest_route=/" + path)
    for u in tries:
        try:
            r = requests.get(u, params=params, auth=(WP_USER, WP_PASS), timeout=30)
            if r.status_code == 200 and r.text.strip().startswith("["):
                return r.json()
            if r.status_code == 200 and r.text.strip().startswith("{"):
                return r.json()
            print("WP GET olmadi:", r.status_code, u)
        except Exception as e:
            print("WP GET hata:", e)
    return None

def wp_post(path, data):
    tries = []
    tries.append(WP_URL + "/wp-json/" + path)
    tries.append(WP_URL + "/?rest_route=/" + path)
    for u in tries:
        try:
            r = requests.post(u, json=data, auth=(WP_USER, WP_PASS), timeout=30)
            print("WP POST:", r.status_code, u)
            if r.status_code in [200, 201]:
                return r
            print(r.text[:300])
        except Exception as e:
            print("WP POST hata:", e)
    return None

def get_cat_id():
    d = wp_get("wp/v2/categories", {"slug": SLUG})
    if d and isinstance(d, list) and len(d) > 0:
        return d[0]["id"]
    print("Kat bulunamadi, katsiz basacak.")
    return None

def get_results(target):
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(IL_URL, timeout=60000)
        pg.wait_for_timeout(5000)
        js = "els => els.map(e => [...e.querySelectorAll('td,th')].map(c => c.innerText.trim()))"
        all_rows = pg.eval_on_selector_all("table tr", js)
        print("Satir sayisi:", len(all_rows))
        b.close()
    last = ""
    for cells in all_rows:
        if not cells:
            continue
        joined = " ".join(cells)
        if "Ev Sahibi" in joined:
            continue
        for c in cells:
            m = re.search(r"\d{2}\.\d{2}\.\d{4}", c)
            if m:
                last = m.group(0)
                break
        if last != target:
            continue
        ups = [clean(c).upper() for c in cells]
        if "K" not in ups:
            continue
        if "2LK" not in ups:
            continue
        si = -1
        for i, c in enumerate(cells):
            if re.match(r"^\d{2}:\d{2}$", clean(c)):
                si = i
                break
        if si < 0:
            continue
        try:
            ev = clean(cells[si + 1])
            a = clean(cells[si + 2])
            v = clean(cells[si + 3])
            if re.match(r"^\d+$", v):
                bb = v
                mis = clean(cells[si + 4])
                st = clean(cells[si + 5]) if len(cells) > si + 5 else ""
            else:
                bb = clean(cells[si + 4])
                mis = clean(cells[si + 5])
                st = clean(cells[si + 6]) if len(cells) > si + 6 else ""
        except:
            continue
        if not re.match(r"^\d+$", a):
            continue
        if not re.match(r"^\d+$", bb):
            continue
        if not ev or not mis:
            continue
        sc = a + "-" + bb
        out.append({"home": ev, "score": sc, "away": mis, "sets": st})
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
    print("WP_URL:", WP_URL)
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
    r = wp_post("wp/v2/posts", data)
    if r is not None:
        print("BASARILI:", r.status_code)

def main():
    for ago in [0, 1]:
        target = tr_today(ago)
        res = get_results(target)
        print(target, "Toplam:", len(res))
        for m in res:
            print(m["home"], m["score"], m["away"])
        if res:
            t, h = build(res, target)
            publish(t, h)
            return
    print("Sonuc yok.")

if __name__ == "__main__":
    main()