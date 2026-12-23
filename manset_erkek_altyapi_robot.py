import os
import re
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

U = os.environ.get("WP_URL", "").rstrip("/")
WU = os.environ.get("WP_USER", "")
WP = os.environ.get("WP_APP_PASSWORD", "")
CV = os.environ.get("WP_COVER_ID_ERKEK_PROGRAM", "498")
TD = os.environ.get("TARGET_DATE", "")
IL = "https://istanbul.voleyboliltemsilciligi.com/"
SL = "altyapi-maclari"

def clean(t):
    t = t or ""
    t = t.replace("–", "-").replace("—", "-")
    t = re.sub(r"\s+", " ", t)
    return t.strip()

def is_erkek_kume(v):
    v = clean(v).upper()
    v = v.replace(".", "")
    if re.match(r"^(GE|YE|KE|MDE|MD)(SL|1L|2L)?$", v):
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

def find_post(title, slug):
    u = U + "/?rest_route=/wp/v2/posts&slug=" + slug + "&per_page=100"
    try:
        r = requests.get(u, auth=(WU, WP), timeout=30)
        d = r.json()
        if isinstance(d, list) and len(d) > 0:
            print("Slug ile bulundu:", d[0]["id"])
            return d[0]["id"]
    except Exception as e:
        print("Slug kontrol hata:", e)
    u = U + "/?rest_route=/wp/v2/posts&search=" + requests.utils.quote(title) + "&per_page=100"
    try:
        r = requests.get(u, auth=(WU, WP), timeout=30)
        d = r.json()
        if isinstance(d, list):
            for p in d:
                t = p.get("title", {}).get("rendered", "")
                if clean(t) == clean(title):
                    print("Baslik ile bulundu:", p["id"])
                    return p["id"]
    except Exception as e:
        print("Kontrol hata:", e)
    return None

def parse_fix(cells):
    kume = ""
    for c in cells:
        if is_erkek_kume(c):
            kume = clean(c).upper()
            break
    if not kume:
        return None
    si = -1
    saat = ""
    for i, c in enumerate(cells):
        if re.match(r"^\d{2}:\d{2}$", clean(c)):
            si = i
            saat = clean(c)
            break
    if si < 0:
        return None
    try:
        salon = clean(cells[si - 1]) if si - 1 >= 0 else ""
        ev = clean(cells[si + 1])
        mis = clean(cells[si + 4])
    except:
        return None
    if not ev or not mis:
        return None
    if ev in ["Ev Sahibi", "Deplasman"]:
        return None
    if mis in ["A", "B", "Set"]:
        return None
    return {"kume": kume, "saat": saat, "home": ev, "away": mis, "salon": salon}

def getres(target):
    out = []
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
        if "Ev Sahibi" in " ".join(cells):
            continue
        for c in cells:
            m = re.search(r"\d{2}\.\d{2}\.\d{4}", c)
            if m:
                last = m.group(0)
                break
        if last != target:
            continue
        r = parse_fix(cells)
        if r:
            out.append(r)
    return out
def tr(s):
    for a, b in {"Genc":"Genç","Yildiz":"Yıldız","Kucuk":"Küçük","Kiz":"Kız","Super":"Süper","Istanbul":"İstanbul","Gelisim":"Gelişim"}.items():
        s = s.replace(a, b)
    return s
def build(res, ts):
    t = "Altyapı Erkek - " + ts + " Maç Programı"
    slug = "altyapi-erkek-" + ts.replace(".", "-") + "-mac-programi"
    h = "<h2>" + ts + "</h2>"
    h += "<p>Bugün oynanacak altyapı erkek maçları:</p>"
    g = {}
    for m in res:
        k = m["kume"]
        if k not in g:
            g[k] = []
        g[k].append(m)
    for k in sorted(g.keys()):
        h += "<h3>" + tr(k) + "</h3><ul>"
        for m in g[k]:
            h += "<li>" + m["saat"] + " - <b>"
            h += m["home"] + "</b> vs <b>" + m["away"]
            h += "</b>"
            if m["salon"]:
                h += " - " + m["salon"]
            h += "</li>"
        h += "</ul>"
    h += "<p><i>Kaynak: İl Temsilciliği</i></p>"
    return t, slug, h

def publish(title, slug, html):
    print("Kapak ID:", CV)
    data = {"title": title, "slug": slug, "content": html, "status": "publish"}
    cid = getcat()
    if cid:
        data["categories"] = [cid]
    if CV:
        try:
            data["featured_media"] = int(CV)
        except:
            pass
    pid = find_post(title, slug)
    if pid:
        u = U + "/?rest_route=/wp/v2/posts/" + str(pid)
        r = requests.post(u, json=data, auth=(WU, WP), timeout=30)
        print("WP GUNCELLE:", r.status_code, "ID:", pid)
    else:
        u = U + "/?rest_route=/wp/v2/posts"
        r = requests.post(u, json=data, auth=(WU, WP), timeout=30)
        print("WP POST:", r.status_code)
    if r is not None and r.status_code in [200, 201]:
        print("BASARILI")
    else:
        print(r.text[:500])

def main():
    target = today()
    res = getres(target)
    print(target, len(res))
    for m in res:
        print(m["kume"], m["saat"], m["home"], m["away"])
    if res:
        t, slug, h = build(res, target)
        publish(t, slug, h)
        return
    print("Mac yok, atilmadi.")

if __name__ == "__main__":
    main()
