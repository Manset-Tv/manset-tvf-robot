import os
import re
import requests
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_ALTYAPI_KIZ", "")
IL_URL = "https://istanbul.voleyboliltemsilciligi.com/"
SLUG = "altyapi-maclari"

def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()

def tr_today(ago):
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz) - timedelta(days=ago)
    return d.strftime("%d.%m.%Y")

def wp_get_cat():
    u = WP_URL + "/?rest_route=/wp/v2/categories&slug=" + SLUG
    try:
        r = requests.get(u, auth=(WP_USER, WP_PASS), timeout=30)
        d = r.json()
        if isinstance(d, list) and len(d) > 0:
            return d[0]["id"]
    except Exception as e:
        print("Kat hata:", e)
    print("Kat bulunamadi, katsiz basacak.")
    return None

def wp_post_post(data):
    u = WP_URL + "/?rest_route=/wp/v2/posts"
    r = requests.post(u, json=data, auth=(WP_USER, WP_PASS), timeout=30)
    print("WP POST:", r.status_code)
    print(r.text[:300])
    return r

def parse_row(cells):
    # Kume'yi direkt bul: GK, YK, KK, MK ile baslayan hucre
    kume = ""
    ki = -1
    for i, c in enumerate(cells):
        v = clean(c).upper()
        if re.match(r"^(GK|YK|KK|MK)", v):
            kume = v
            ki = i
            break
    if not kume:
        return None
    # Saat'i bul
    si = -1
    for i, c in enumerate(cells):
        if re.match(r"^\d{2}:\d{2}$", clean(c)):
            si = i
            break
    if si < 0:
        return None
    # Tablo 1: Saat + 1 = Ev
    # Tablo 2: Saat + 1 = K/B, Ev Kume'den sonra
    ev = ""
    a = ""
    bb = ""
    mis = ""
    st = ""
    try:
        cand = clean(cells[si + 1]) if len(cells) > si + 1 else ""
        if cand and cand.upper() not in ["K", "E", "B", ""] and not re.match(r"^(GK|YK|KK|MK)", cand.upper()):
            # Tablo 1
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
        else:
            # Tablo 2: Ev Kume'den sonra
            j = ki + 1
            # Bos hucreleri atla
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            ev = clean(cells[j]) if j < len(cells) else ""
            j += 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            a = clean(cells[j]) if j < len(cells) else ""
            j += 1
            while j < len(cells) and clean(cells[j]) in ["", "-"]:
                j += 1
            bb = clean(cells[j]) if j < len(cells) else ""
            j += 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            mis = clean(cells[j]) if j < len(cells) else ""
            j += 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            st = clean(cells[j]) if j < len(cells) else ""
    except:
        return None
    if not re.match(r"^\d+$", a):
        return None
    if not re.match(r"^\d+$", bb):
        return None
    if not ev or not mis:
        return None
    return {"kume": kume, "home": ev, "score": a + "-" + bb, "away": mis, "sets": st}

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
        if "Ev Sahibi" in " ".join(cells):
            continue
        for c in cells:
            m = re.search(r"\d{2}\.\d{2}\.\d{4}", c)
            if m:
                last = m.group(0)
                break
        if last != target:
            continue
        r = parse_row(cells)
        if r:
            out.append(r)
    return out

def build(results, today_str):
    t = "Altyapi Kiz - " + today_str + " Mac Sonuclari"
    h = "<h2>" + today_str + "</h2>"
    h += "<p>Bugun oynanan altyapi kiz maclari:</p>"
    gruplar = {}
    for m in results:
        k = m["kume"]
        if k not in gruplar:
            gruplar[k] = []
        gruplar[k].append(m)
    for k in sorted(gruplar.keys()):
        h += "<h3>" + k + "</h3><ul>"
        for m in gruplar[k]:
            h += "<li><b>" + m["home"] + "</b> " + m["score"] + " <b>" + m["away"] + "</b>"
            if m["sets"]:
                h += " - " + m["sets"]
            h += "</li>"
        h += "</ul>"
    h += "<p><i>Kaynak: Il Temsilciligi</i></p>"
    return t, h

def publish(title, html):
    data = {"title": title, "content": html, "status": "publish"}
    cid = wp_get_cat()
    if cid:
        data["categories"] = [cid]
    if COVER_ID:
        try:
            data["featured_media"] = int(COVER_ID)
        except:
            pass
    r = wp_post_post(data)
    if r is not None and r.status_code in [200, 201]:
        print("BASARILI:", r.status_code)

def main():
    for ago in [0, 1]:
        target = tr_today(ago)
        res = get_results(target)
        print(target, "Toplam:", len(res))
        for m in res:
            print(m["kume"], m["home"], m["score"], m["away"])
        if res:
            t, h = build(res, target)
            publish(t, h)
            return
    print("Sonuc yok.")

if __name__ == "__main__":
    main()