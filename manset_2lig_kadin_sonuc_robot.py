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
        js = """
        () => {
          let rows = [];
          document.querySelectorAll('table tr').forEach(tr => {
            let d = {};
            tr.querySelectorAll('td,th').forEach(c => {
              d[c.cellIndex] = c.innerText.trim();
            });
            rows.push(d);
          });
          return rows;
        }
        """
        rows = pg.evaluate(js)
        print("Satir sayisi:", len(rows))
        b.close()
    last = ""
    for d in rows:
        # d anahtari = gercek sutun numarasi
        # 0 Tarih, 1 Salon, 2 Saat, 3 Ev, 4 A, 5 Tire, 6 B, 7 Misafir, 8 Setler, 10 C, 11 Kume
        # Bazi tablolarda tire sutunu yok, o zaman 5 B, 6 Misafir olur. Onu altta kontrol ediyoruz.
        txt = " ".join(d.values())
        if "Ev Sahibi" in txt:
            continue
        if 0 in d:
            m = re.search(r"\d{2}\.\d{2}\.\d{4}", d[0])
            if m:
                last = m.group(0)
        if last != target:
            continue
        # C ve Kume'yi degerden bul, sutun kaymasina takilma
        # Kume 2LK olan hucreyi bul
        kume_found = False
        cins_found = False
        for k, v in d.items():
            vv = clean(v).upper()
            if vv == "2LK":
                kume_found = True
            if vv == "K":
                cins_found = True
        if not cins_found or not kume_found:
            continue
        # Ev / Skor / Misafir: sutun numarasiyla al
        ev = clean(d.get(3, ""))
        a = clean(d.get(4, ""))
        # 5 tire ise B 6'da, 5 sayi ise B 5'te
        v5 = clean(d.get(5, ""))
        if re.match(r"^\d+$", v5):
            bb = v5
            mis = clean(d.get(6, ""))
            st = clean(d.get(7, ""))
        else:
            bb = clean(d.get(6, ""))
            mis = clean(d.get(7, ""))
            st = clean(d.get(8, ""))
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
        for m in res:
            print(m["home"], m["score"], m["away"])
        if res:
            t, h = build(res, target)
            publish(t, h)
            return
    print("Sonuc yok.")

if __name__ == "__main__":
    main()