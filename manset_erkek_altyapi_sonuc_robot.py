import os
import re
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

U = os.environ.get("WP_URL", "").rstrip("/")
WU = os.environ.get("WP_USER", "")
WP = os.environ.get("WP_APP_PASSWORD", "")
CV = os.environ.get("WP_COVER_ID_ERKEK", "")
TD = os.environ.get("TARGET_DATE", "")
IL = "https://istanbul.voleyboliltemsilciligi.com/"

def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()

def today():
    if TD:
        return TD.strip()
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz)
    return d.strftime("%d.%m.%Y")

def getcat():
    u = U + "/?rest_route=/wp/v2/categories&slug=altyapi-maclari"
    try:
        r = requests.get(u, auth=(WU, WP), timeout=30)
        d = r.json()
        if isinstance(d, list) and len(d) > 0:
            return d[0]["id"]
    except Exception as e:
        print("Kat hata:", e)
    return None

def dopost(data):
    u = U + "/?rest_route=/wp/v2/posts"
    r = requests.post(u, json=data, auth=(WU, WP), timeout=30)
    print("WP POST:", r.status_code)
    return r

def getres(target):
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(IL, timeout=60000)
        pg.wait_for_timeout(6000)
        tables = pg.query_selector_all("table")
        mac_table = None
        for tb in tables:
            head = clean(tb.inner_text()[:500]).upper()
            if "SALON" in head and "SAAT" in head:
                mac_table = tb
                break
        if not mac_table:
            print("Mac tablosu bulunamadi!")
            b.close()
            return out
        rows = mac_table.query_selector_all("tr")
        print("Mac tablosu satir sayisi:", len(rows))
        cur_date = ""
        for row in rows:
            cells = [clean(c.inner_text()) for c in row.query_selector_all("td")]
            if len(cells) < 6:
                continue
            # Tarih bu satirda mi? Ilk hucrede veya herhangi bir hucrede tarih olabilir
            dm = None
            for c in cells[:3]:
                m = re.search(r"(\d{2}\.\d{2}\.\d{4})", c)
                if m:
                    dm = m.group(1)
                    break
            if dm:
                cur_date = dm
            if cur_date != target:
                continue
            # Skor ciftini bul: yan yana 2 rakam hucre
            skor_idx = -1
            for i in range(len(cells) - 1):
                if cells[i].isdigit() and cells[i+1].isdigit():
                    skor_idx = i
                    break
            if skor_idx == -1:
                continue
            skor1 = cells[skor_idx]
            skor2 = cells[skor_idx+1]
            takim1 = cells[skor_idx-1] if skor_idx >= 1 else ""
            takim2 = cells[skor_idx+2] if skor_idx+2 < len(cells) else ""
            # Cinsiyet ve lig: skorun sagindaki hucrelerde ara, sondan bak
            cinsiyet = ""
            lig = ""
            for j in range(skor_idx+2, len(cells)):
                if cells[j].upper() == "E":
                    cinsiyet = "E"
                    if j+1 < len(cells):
                        lig = cells[j+1]
                    break
            if not takim1 or not takim2:
                continue
            if cinsiyet.upper() != "E":
                continue
            out.append({"tarih": cur_date, "lig": lig, "takim1": takim1, "takim2": takim2, "skor": f"{skor1}-{skor2}"})
        b.close()
    return out

def main():
    target = today()
    print("Hedef tarih:", target)
    res = getres(target)
    print("Bulunan erkek sonuc:", len(res))
    for r in res:
        print(r)
    if not res:
        print("Sonuc yok, yazi yayinlanmadi.")
        return
    cat = getcat()
    html = f"<h2>{target} Erkek Altyapi Mac Sonuclari</h2>"
    cur_lig = ""
    for r in res:
        if r["lig"] != cur_lig:
            cur_lig = r["lig"]
            html += f"<h3>{cur_lig}</h3>"
        html += f"<p><b>{r['takim1']} - {r['takim2']}</b> : {r['skor']}</p>"
    data = {
        "title": f"{target} Erkek Altyapi Sonuclari",
        "content": html,
        "status": "publish",
    }
    if cat:
        data["categories"] = [cat]
    if CV:
        try:
            data["featured_media"] = int(CV)
        except:
            pass
    dopost(data)
    print("Bitti.")

if __name__ == "__main__":
    main()