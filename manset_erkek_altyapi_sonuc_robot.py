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
SL = "altyapi-maclari"

def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()

def is_erkek(v):
    v = clean(v).upper().replace(".", "")
    if re.match(r"^(GE|YE|KE|ME|MD)(SL|1L|2L)?$", v):
        return True
    return False

def today():
    if TD:
        return TD.strip()
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz)
    return d.strftime("%d.%m.%Y")

def getcat():
    u = U + "/?rest_route=/wp/v2/categories&slug=" + SL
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
        pg.wait_for_timeout(3000)
        txt = pg.inner_text("body")
        b.close()
    lines = [clean(x) for x in txt.split("\n")]
    cur_date = ""
    cur_cat = ""
    cur_lig = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        if re.match(r"^\d{2}\.\d{2}\.\d{4}$", line):
            cur_date = line
            i += 1
            continue
        if is_erkek(line):
            cur_lig = line
            i += 1
            continue
        if " - " in line and cur_date == target:
            parts = line.split(" - ")
            if len(parts) >= 2:
                left = parts[0].strip()
                right = " - ".join(parts[1:]).strip()
                m = re.search(r"(\d+)\s*-\s*(\d+)", right)
                if m:
                    team2 = right[:m.start()].strip()
                    s1 = m.group(1)
                    s2 = m.group(2)
                    out.append({"tarih": cur_date, "lig": cur_lig, "takim1": left, "takim2": team2, "skor": f"{s1}-{s2}"})
        i += 1
    return out

def main():
    target = today()
    print("Hedef tarih:", target)
    print("WP URL:", U)
    print("Cover ID:", CV)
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