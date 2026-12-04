import os, re, datetime, requests
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
FSW_URL = "https://fikstur.tvf.org.tr/FSM/MjAyNi0yMDI3/RQ%3d%3d/MkxF/VXptYW4gUG9zdGEgRXJrZWtsZXIgMi4gTGln"
COVER_SEARCH = "erkek"
# Istanbul takimlari - 2. Grup
IST_TEAMS = ["IBB", "ISTANBUL", "FENERBAHCE", "ESENLER", "OGUZ CANPOLAT", "SUREYYAPASA", "DOGU AKADEMI"]

def clean(s):
    return re.sub(r'\s+', ' ', (s or '')).strip()

def norm(s):
    s = (s or '').upper()
    s = s.replace("İ","I").replace("İ","I").replace("Ş","S").replace("Ğ","G").replace("Ü","U").replace("Ö","O").replace("Ç","C")
    return s

def is_ist(s):
    n = norm(s)
    return any(k in n for k in IST_TEAMS)

def wp_get(path, params=None):
    url = f"{WP_URL}/?rest_route={path}"
    return requests.get(url, auth=(WP_USER, WP_PASS), params=params, timeout=30)

def main():
    today = datetime.date.today()
    print("Bugun:", today)
    all_matches = []
    next_week = None
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(FSW_URL, timeout=60000)
        page.wait_for_timeout(3000)
        # Sadece Grup 2
        try:
            btn = page.get_by_text("Grup : 2", exact=False).first
            btn.click(timeout=10000)
            page.wait_for_timeout(3000)
        except Exception as e:
            print("Grup 2 buton hata:", e)
        rows = page.locator("tr").all()
        cur_week = None
        weeks = {}
        for r in rows:
            cells = [clean(c) for c in r.locator("td").all_inner_texts()]
            if not cells:
                continue
            txt = " ".join(cells)
            m = re.search(r'HAFTA\s*:\s*(\d+)', txt, re.I)
            if m:
                cur_week = int(m.group(1))
                weeks.setdefault(cur_week, [])
                continue
            if cur_week is None:
                continue
            if re.match(r'^\d{2}\.\d{2}\.\d{4}$', cells[0] if len(cells)>0 else ''):
                try:
                    d = datetime.datetime.strptime(cells[0], "%d.%m.%Y").date()
                except:
                    continue
                home = cells[4] if len(cells)>4 else ''
                away = cells[7] if len(cells)>7 else ''
                skor_a = cells[5] if len(cells)>5 else ''
                sonuc = cells[8] if len(cells)>8 else ''
                played = False
                if skor_a and re.match(r'^\d+$', skor_a):
                    played = True
                if '(' in sonuc and ('25-' in sonuc or '-25' in sonuc):
                    played = True
                if played:
                    continue
                # Sadece Istanbul takimli maclar
                if not (is_ist(home) or is_ist(away)):
                    continue
                weeks[cur_week].append((cells[0], cells[1] if len(cells)>1 else '', home, away, d))
        print("Haftalar (Istanbul filtreli):", {k: len(v) for k,v in weeks.items()})
        for wn in sorted(weeks.keys()):
            fut = [x for x in weeks[wn] if x[4] >= today - datetime.timedelta(days=2)]
            if fut:
                next_week = wn
                all_matches = fut
                print(f"Grup 2 -> Hafta {wn} Istanbul maci {len(fut)}")
                break
        browser.close()

    if not all_matches:
        print("HATA: gelecek Istanbul maci bulunamadi")
        return

    title = f"Erkekler 2. Liginde {next_week}. Hafta Heyecani Basliyor"
    html = f"<p>Erkekler 2. Ligi 2. Grup'ta {next_week}. hafta heyecani basliyor. Iste Istanbul takimlarinin {next_week}. hafta programi:</p>"
    html += f'<h2 style="background-color:#BF3F00;color:#ffffff;padding:10px;">2. GRUP - ISTANBUL TAKIMLARI</h2><ol>'
    for date, time, home, away, d in all_matches:
        html += f"<li>{date} - {home} vs {away}</li>"
    html += "</ol>"
    excerpt = f"Erkekler 2. Ligi 2. Grup'ta {next_week}. hafta heyecani basliyor. Iste Istanbul takimlarinin programi."

    featured_id = 0
    try:
        r = wp_get("/wp/v2/media", {"search": COVER_SEARCH, "per_page": 5})
        data = r.json()
        if isinstance(data, list) and data:
            featured_id = data[0].get("id", 0)
            print("Kapak ID:", featured_id, data[0].get("slug"))
    except Exception as e:
        print("Kapak bulma hata:", e)

    cat_ids = []
    try:
        r = wp_get("/wp/v2/categories", {"search": "Erkekler", "per_page": 20})
        data = r.json()
        print("Kategoriler:", [(x.get("id"), x.get("name")) for x in data] if isinstance(data, list) else data)
        if isinstance(data, list):
            for c in data:
                if "2" in c.get("name","") and "Erkek" in c.get("name",""):
                    cat_ids = [c["id"]]
                    break
            if not cat_ids and data:
                cat_ids = [data[0]["id"]]
    except Exception as e:
        print("Kategori hata:", e)

    publish_date = today.strftime("%Y-%m-%d") + "T09:00:00"
    print("Zamanlaniyor:", publish_date, "status=future")
    payload = {"title": title, "content": html, "excerpt": excerpt, "status": "future", "date": publish_date}
    if featured_id:
        payload["featured_media"] = featured_id
    if cat_ids:
        payload["categories"] = cat_ids
    url = f"{WP_URL}/?rest_route=/wp/v2/posts"
    resp = requests.post(url, auth=(WP_USER, WP_PASS), json=payload, timeout=30)
    print("WP:", resp.status_code)
    print(resp.text[:1000])

if __name__ == "__main__":
    main()
