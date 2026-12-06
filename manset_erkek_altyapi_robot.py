import os
import re
import requests
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
U = os.environ.get("WP_URL", "").rstrip("/")
WU = os.environ.get("WP_USER", "")
WP = os.environ.get("WP_APP_PASSWORD", "")
CV = os.environ.get("WP_COVER_ID_ERKEK", "")
TD = os.environ.get("TARGET_DATE", "")
IL = "https://istanbul.voleyboliltemsilciligi.com/"
SL = "altyapi-maclari"
KUMELIST = ["GESL", "YESL", "KESL", "MDESL", "GE1L", "YE1L", "KE1L", "MDE1L", "GE2L", "YE2L", "KE2L", "MDE2L", "GE", "YE", "KE", "ME", "MD", "MN", "GENC ERKEK", "GENÇ ERKEK", "YILDIZ ERKEK", "KUCUK ERKEK", "KÜÇÜK ERKEK", "MIDI ERKEK", "MİDİ ERKEK"]
def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()
def is_kume(v):
    v = clean(v).upper()
    v = v.replace(".", "")
    v = v.replace("1LIG", "1L")
    v = v.replace("2LIG", "2L")
    v = v.replace("1 L", "1L")
    v = v.replace("2 L", "2L")
    v = v.replace("SUPER LIG", "SL")
    v = v.replace("SÜPER LİG", "SL")
    if v in KUMELIST:
        return True
    if re.match(r"^(GESL|YESL|KESL|MDESL|GE1L|YE1L|KE1L|MDE1L|GE2L|YE2L|KE2L|MDE2L)$", v):
        return True
    return False
def today():
    if TD:
        return TD.strip()
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz)
    return d.strftime("%d.%m.%Y")
def getcat():
    u = U + "/?rest_route=/wp/v2/categories"
    u = u + "&slug=" + SL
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
    a = (WU, WP)
    r = requests.post(u, json=data, auth=a, timeout=30)
    print("WP POST:", r.status_code)
    return r
def parse_fix(cells, cur):
    kume = ""
    ki = -1
    for i, c in enumerate(cells):
        v = clean(c).upper()
        if is_kume(v):
            kume = v
            ki = i
            break
    if not kume:
        kume = cur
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
    ev = ""
    mis = ""
    salon = ""
    try:
        cand = clean(cells[si + 1])
        bad = cand.upper() in ["K", "E", "B", ""]
        isk = is_kume(cand)
        if cand and not bad and not isk:
            ev = clean(cells[si + 1])
            mis = clean(cells[si + 2])
            salon = clean(cells[si + 3])
        else:
            if ki < 0:
                return None
            j = ki + 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            ev = clean(cells[j])
            j += 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            mis = clean(cells[j])
            j += 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            salon = clean(cells[j])
    except:
        return None
    if not ev or not mis:
        return None
    if ev in ["Ev Sahibi", "Deplasman"]:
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
    cur = ""
    for cells in rows:
        if not cells:
            continue
        if "Ev Sahibi" in " ".join(cells):
            continue
        has_time = False
        for c in cells:
            if re.match(r"^\d{2}:\d{2}$", clean(c)):
                has_time = True
                break
        if not has_time:
            for c in cells:
                if is_kume(c):
                    cur = clean(c).upper()
                    break
            for c in cells:
                m = re.search(r"\d{2}\.\d{2}\.\d{4}", c)
                if m:
                    last = m.group(0)
                    break
            continue
        for c in cells:
            m = re.search(r"\d{2}\.\d{2}\.\d{4}", c)
            if m:
                last = m.group(0)
                break
        if last != target:
            continue
        r = parse_fix(cells, cur)
        if r:
            out.append(r)
    return out
def build(res, ts):
    t = "Altyapi Erkek - " + ts + " Mac Programi"
    h = "<h2>" + ts + "</h2>"
    h += "<p>Bugun oynanacak altyapi erkek maclari:</p>"
    g = {}
    for m in res:
        k = m["kume"]
        if k not in g:
            g[k] = []
        g[k].append(m)
    for k in sorted(g.keys()):
        h += "<h3>" + k + "</h3><ul>"
        for m in g[k]:
            h += "<li>" + m["saat"] + " - <b>"
            h += m["home"] + "</b> vs <b>" + m["away"]
            h += "</b>"
            if m["salon"]:
                h += " - " + m["salon"]
            h += "</li>"
        h += "</ul>"
    h += "<p><i>Kaynak: Il Temsilciligi</i></p>"
    return t, h
def publish(title, html):
    data = {"title": title, "content": html, "status": "publish"}
    cid = getcat()
    if cid:
        data["categories"] = [cid]
    if CV:
        try:
            data["featured_media"] = int(CV)
        except:
            pass
    r = dopost(data)
    if r is not None and r.status_code in [200, 201]:
        print("BASARILI")
def main():
    target = today()
    res = getres(target)
    print(target, len(res))
    for m in res:
        print(m["kume"], m["saat"], m["home"], m["away"])
    if res:
        t, h = build(res, target)
        publish(t, h)
        return
    print("Mac yok, atilmadi.")
if __name__ == "__main__":
    main()