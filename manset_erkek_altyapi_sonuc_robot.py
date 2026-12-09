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
            if len(cells) < 9:
                continue
            # Tarih var mı? Varsa 14 sütun, yoksa 13 sütun
            has_date = bool(re.search(r"(\d{2}\.\d{2}\.\d{4})", cells[0]))
            if has_date:
                dm = re.search(r"(\d{2}\.\d{2}\.\d{4})", cells[0])
                cur_date = dm.group(1)
                # 0=Tarih 1=Salon 2=Saat 3=Takim1 4=Skor1 5=Skor2 6=Takim2 7=Setler 8=Sure 9=Cinsiyet 10=Lig
                takim1 = cells[3]
                skor1 = cells[4]
                skor2 = cells[5]
                takim2 = cells[6]
                cinsiyet = cells[9] if len(cells) > 9 else ""
                lig = cells[10] if len(cells) > 10 else ""
            else:
                # Tarih yok, 1 sola kaymis: 0=Salon 1=Saat 2=Takim1 3=Skor1 4=Skor2 5=Takim2 6=Setler 7=Sure 8=Cinsiyet 9=Lig
                takim1 = cells[2]
                skor1 = cells[3]
                skor2 = cells[4]
                takim2 = cells[5]
                cinsiyet = cells[8] if len(cells) > 8 else ""
                lig = cells[9] if len(cells) > 9 else ""
            if cur_date != target:
                continue
            if not takim1 or not takim2:
                continue
            if not skor1.isdigit() or not skor2.isdigit():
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