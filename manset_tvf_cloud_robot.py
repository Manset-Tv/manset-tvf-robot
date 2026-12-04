import os, re, datetime, requests
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
FSW_URL = "https://fikstur.tvf.org.tr/FSW/MjAyNi0yMDI3/Sw%3d%3d/MkxL/VXptYW4gUG9zdGEgS2FkxLFubGFyIDIuIExpZw%3d%3d"
# Kapak resmi dosya adi - Media'ya yukledigin dosya
COVER_SEARCH = "images-1"

def clean(s):
    return re.sub(r'\s+', ' ', (s or '')).strip()

def wp_get(path, params=None):
    url = f"{WP_URL}/?rest_route={path}"
    r = requests.get(url, auth=(WP_USER, WP_PASS), params=params, timeout=30)
    return r

def main():
    today = datetime.date.today()
    print("Bugun:", today)
    all_groups = {}
    next_week = None
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(FSW_URL, timeout=60000)
        page.wait_for_timeout(3000)
        for grup in [1,2,3,4]:
            try:
                btn = page.get_by_text(f"Grup : {grup}", exact=False).first
                btn.click(timeout=10000)
                page.wait_for_timeout(3000)
            except Exception as e:
                print(f"Grup {grup} buton hata:", e)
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
                    weeks[cur_week].append((cells[0], cells[1] if len(cells)>1 else '', home, away, d))
            print(f"Grup {grup} haftalar:", {k: len(v) for k,v in weeks.items()})
            for wn in sorted(weeks.keys()):
                fut = [x for x in weeks[wn] if x[4] >= today - datetime.timedelta(days=2)]
                if fut:
                    if next_week is None:
                        next_week = wn
                    all_groups[grup] = (wn, fut)
                    print(f"Grup {grup} -> Hafta {wn} mac {len(fut)}")
                    break
        browser.close()

    if not all_groups:
        print("HATA: gelecek mac bulunamadi")
        return

    title = f"Kadinlar 2. Liginde {next_week}. Hafta Heyecani Basliyor"
    html = f"<p>Kadinlar 2. Ligi'nde {next_week}. hafta heyecani basliyor. Iste {next_week}. haftanin programi:</p>"
    for grup in [1,2,3,4]:
        if grup not in all_groups:
            continue
        wn, ms = all_groups[grup]
        html += f'<h2 style="background-color:#BF3F00;color:#ffffff;padding:10px;">{grup}. GRUP</h2><ol>'
        for date, time, home, away, d in ms:
            html += f"<li>{date} - {home} vs {away}</li>"
        html += "</ol>"
    excerpt = f"Kadinlar 2. Ligi'nde {next_week}. hafta heyecani basliyor. Iste haftanin programi."

    # Kapak resmini isme gore bul
    featured_id = 0
    try:
        r = wp_get("/wp/v2/media", {"search": COVER_SEARCH, "per_page": 5})
        data = r.json()
        if isinstance(data, list) and data:
            featured_id = data[0].get("id", 0)
            print("Kapak ID:", featured_id, data[0].get("slug"))
    except Exception as e:
        print("Kapak bulma hata:", e)

    # Kategori bul - Kadinlar 2. Ligi
    cat_ids = []
    try:
        r = wp_get("/wp/v2/categories", {"search": "Kadinlar", "per_page": 20})
        data = r.json()
        print("Kategoriler:", [(x.get("id"), x.get("name")) for x in data] if isinstance(data, list) else data)
        if isinstance(data, list):
            for c in data:
                if "2" in c.get("name","") and "Kadin" in c.get("name",""):
                    cat_ids = [c["id"]]
                    break
            if not cat_ids and data:
                cat_ids = [data[0]["id"]]
    except Exception as e:
        print("Kategori hata:", e)

    # 09:00'a zamanla - bugun 09:00 Istanbul
    publish_date = today.strftime("%Y-%m-%d") + "T09:00:00"
    print("Zamanlaniyor:", publish_date, "status=future")

    payload = {
        "title": title,
        "content": html,
        "excerpt": excerpt,
        "status": "future",
        "date": publish_date,
    }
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
