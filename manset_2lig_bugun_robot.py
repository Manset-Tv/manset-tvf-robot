import os
import re
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
IL_URL = "https://istanbul.voleyboliltemsilciligi.com/"

LEAGUES = [
    {
        "name": "Kadınlar 2. Ligi",
        "slug": "kadinlar-2-ligi",
        "gender": "K",
        "code": "2LK",
        "cover": os.environ.get("WP_COVER_ID_2LIG_KADIN", "") or os.environ.get("WP_COVER_ID_KADIN_PROGRAM", ""),
    },
    {
        "name": "Erkekler 2. Ligi",
        "slug": "erkekler-2-lig",
        "gender": "E",
        "code": "2LE",
        "cover": os.environ.get("WP_COVER_ID_2LIG_ERKEK", "") or os.environ.get("WP_COVER_ID_ERKEK_PROGRAM", ""),
    },
]

def clean(t):
    return re.sub(r"\s+", " ", t or "").strip()

def tr_today():
    return datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y")

def wp_get(path, params=None):
    for u in [WP_URL + "/wp-json/" + path, WP_URL + "/?rest_route=/" + path]:
        try:
            r = requests.get(u, params=params, auth=(WP_USER, WP_PASS), timeout=30)
            if r.status_code == 200:
                return r.json()
            print("WP GET olmadı:", r.status_code, u)
        except Exception as e:
            print("WP GET hata:", e)
    return None

def wp_post(path, data):
    for u in [WP_URL + "/wp-json/" + path, WP_URL + "/?rest_route=/" + path]:
        try:
            r = requests.post(u, json=data, auth=(WP_USER, WP_PASS), timeout=30)
            print("WP POST:", r.status_code, u)
            if r.status_code in [200, 201]:
                return r
            print(r.text[:300])
        except Exception as e:
            print("WP POST hata:", e)
    return None

def get_cat_id(slug):
    d = wp_get("wp/v2/categories", {"slug": slug})
    if isinstance(d, list) and d:
        return d[0]["id"]
    print("Kategori bulunamadı:", slug)
    return None

def already_published(title):
    d = wp_get("wp/v2/posts", {"search": title, "per_page": 20})
    if isinstance(d, list):
        for p in d:
            t = clean(re.sub(r"<[^>]+>", "", p.get("title", {}).get("rendered", "")))
            if t == title:
                return True
    return False

def fetch_rows():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(IL_URL, timeout=60000)
        pg.wait_for_timeout(5000)
        js = "els => els.map(e => [...e.querySelectorAll('td,th')].map(c => c.innerText.trim()))"
        rows = pg.eval_on_selector_all("table tr", js)
        print("Satır sayısı:", len(rows))
        b.close()
    return rows

def parse_matches(rows, target, league):
    out = []
    seen = set()
    last = ""
    bad = [league["gender"], league["code"], "K", "E", "2LK", "2LE"]
    for cells in rows:
        if not cells or "Ev Sahibi" in " ".join(cells):
            continue
        for c in cells:
            m = re.search(r"\d{2}\.\d{2}\.\d{4}", c)
            if m:
                last = m.group(0)
                break
        if last != target:
            continue
        ups = [clean(c).upper() for c in cells]
        if league["gender"] not in ups or league["code"] not in ups:
            continue
        si = -1
        for i, c in enumerate(cells):
            if re.match(r"^\d{1,2}:\d{2}$", clean(c)):
                si = i
                break
        if si < 0 or si + 1 >= len(cells):
            continue
        time = clean(cells[si])
        home = clean(cells[si + 1])
        if not home or home.upper() in bad:
            continue
        away = ""
        away_i = -1
        for j in range(si + 2, len(cells)):
            v = clean(cells[j])
            if not v or v in ["-", "–", "vs", "VS"] or re.match(r"^\d+$", v):
                continue
            if v.upper() in bad:
                continue
            away = v
            away_i = j
            break
        if not away or away.upper() in bad:
            continue
        salon = ""
        for j in range(away_i + 1, len(cells)):
            v = clean(cells[j])
            if not v or v.upper() in bad or len(v) <= 3:
                continue
            if re.search(r"[A-Za-zÇĞİÖŞÜçğışöü]", v) and not re.match(r"^[\d\s\-–:()]+$", v):
                salon = v
                break
        key = (time, home.upper(), away.upper())
        if key in seen:
            continue
        seen.add(key)
        out.append({"time": time, "home": home, "away": away, "salon": salon})
    out.sort(key=lambda x: x["time"])
    return out

def build(league, matches, today_str):
    title = league["name"] + " - " + today_str + " Bugünün Maçları"
    h = "<h2>" + today_str + "</h2>"
    h += "<p>Bugün oynanacak maçlar:</p><h3>2. Lig</h3><ul>"
    for m in matches:
        h += "<li><b>" + m["time"] + "</b> - <b>" + m["home"] + "</b> - <b>" + m["away"] + "</b>"
        if m["salon"]:
            h += " (" + m["salon"] + ")"
        h += "</li>"
    h += "</ul><p><i>Kaynak: İl Temsilciliği</i></p>"
    return title, h

def publish(league, title, html):
    if already_published(title):
        print("Zaten yayınlanmış, atlıyorum:", title)
        return
    data = {"title": title, "content": html, "status": "publish"}
    cid = get_cat_id(league["slug"])
    if cid:
        data["categories"] = [cid]
    if league["cover"]:
        try:
            data["featured_media"] = int(league["cover"])
        except:
            pass
    r = wp_post("wp/v2/posts", data)
    if r is not None:
        print("BAŞARILI:", title)

def main():
    target = tr_today()
    print("Tarih:", target)
    rows = fetch_rows()
    for league in LEAGUES:
        matches = parse_matches(rows, target, league)
        print(league["name"], "Toplam:", len(matches))
        for m in matches:
            print(m["time"], m["home"], "-", m["away"], m["salon"])
        if not matches:
            print(league["name"], "bugün maç yok, haber basılmayacak.")
            continue
        title, html = build(league, matches, target)
        publish(league, title, html)

if __name__ == "__main__":
    main()
