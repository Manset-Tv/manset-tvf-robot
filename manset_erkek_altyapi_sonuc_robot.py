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
CV = os.environ.get("WP_COVER_ID_ALTYAPI_ERKEK", "")
IL = "https://istanbul.voleyboliltemsilciligi.com/"
SL = "altyapi-maclari"
PAT = r"^(GE|YE|KE|ME|MD|MN)"
def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()
def today(ago):
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz) - timedelta(days=ago)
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
def parse(cells):
    kume = ""
    ki = -1
    for i, c in enumerate(cells):
        v = clean(c).upper()
        if re.match(PAT, v):
            kume = v
            ki = i
            break
    if not kume:
        return None
    si = -1
    for i, c in enumerate(cells):
        if re.match(r"^\d{2}:\d{2}$", clean(c)):
            si = i
            break
    if si < 0:
        return None
    ev = ""
    a = ""
    bb = ""
    mis = ""
    st = ""
    try:
        cand = clean(cells[si + 1])
        bad = cand.upper() in ["K", "E", "B", ""]
        isk = bool(re.match(PAT, cand.upper()))
        if cand and not bad and not isk:
            ev = clean(cells[si + 1])
            a = clean(cells[si + 2])
            v = clean(cells[si + 3])
            if re.match(r"^\d+$", v):
                bb = v
                mis = clean(cells[si + 4])
                st = clean(cells[si + 5])
            else:
                bb = clean(cells[si + 4])
                mis = clean(cells[si + 5])
                st = clean(cells[si + 6])
        else:
            j = ki + 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            ev = clean(cells[j])
            j += 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            a = clean(cells[j])
            j += 1
            while j < len(cells) and clean(cells[j]) in ["", "-"]:
                j += 1
            bb = clean(cells[j])
            j += 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            mis = clean(cells[j])
            j += 1
            while j < len(cells) and clean(cells[j]) == "":
                j += 1
            st = clean(cells[j])
    except:
        return None
    if not re.match(r"^\d+$", a):
        return None
    if not re.match(r"^\d+$", bb):
        return None
    if not ev or not mis:
        return None
    s = a + "-" + bb
    return {"kume": kume, "home": ev, "score": s, "away": mis, "sets": st}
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
        r = parse(cells)
        if r:
            out.append(r)
    return out
def build(res, ts):
    t = "Altyapi Erkek - " + ts + " Mac Sonuclari"
    h = "<h2>" + ts + "</h2>"
    h += "<p>Bugun oynanan altyapi erkek maclari:</p>"
    g = {}
    for m in res:
        k = m["kume"]
        if k not in g:
            g[k] = []
        g[k].append(m)
    for k in sorted(g.keys()):
        h += "<h3>" + k + "</h3><ul>"
        for m in g[k]:
            h += "<li><b>" + m["home"] + "</b> "
            h += m["score"]
            h += " <b>" + m["away"] + "</b>"
            if m["sets"]:
                h += " - " + m["sets"]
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
    for ago in [0, 1]:
        target = today(ago)
        res = getres(target)
        print(target, len(res))
        for m in res:
            print(m["kume"], m["home"], m["score"], m["away"])
        if res:
            t, h = build(res, target)
            publish(t, h)
            return
    print("Sonuc yok.")
if __name__ == "__main__":
    main()