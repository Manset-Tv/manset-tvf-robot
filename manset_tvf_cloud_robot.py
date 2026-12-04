import os, re, datetime, requests
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
FSW_URL = "https://fikstur.tvf.org.tr/FSW/MjAyNi0yMDI3/Sw%3d%3d/MkxL/VXptYW4gUG9zdGEgS2FkxLFubGFyIDIuIExpZw%3d%3d"

def clean(s):
    s = re.sub(r'\s+', ' ', (s or '')).strip()
    return s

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
            # Tablo satirlarini oku
            rows = page.locator("tr").all()
            print(f"Grup {grup} toplam tr sayisi:", len(rows))
            cur_week = None
            weeks = {}
            for r in rows:
                cells = [clean(c) for c in r.locator("td").all_inner_texts()]
                if not cells:
                    # th olabilir
                    cells = [clean(c) for c in r.locator("th").all_inner_texts()]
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
                # Tarih hucre 0: DD.MM.YYYY
                if re.match(r'^\d{2}\.\d{2}\.\d{4}$', cells[0] if len(cells)>0 else ''):
                    try:
                        d = datetime.datetime.strptime(cells[0], "%d.%m.%Y").date()
                    except:
                        continue
                    # Hucre yapisi: 0 Tarih, 1 Saat, 2 Yayin, 3 Salon, 4 Ev, 5 SkorA, 6 SkorB, 7 Misafir, 8 Sonuc...
                    home = cells[4] if len(cells)>4 else ''
                    away = cells[7] if len(cells)>7 else ''
                    # Skor varsa oynanmis demektir - sonuc hucrelerinde (25- gibi) veya skor hucreleri doluysa atla
                    skor_a = cells[5] if len(cells)>5 else ''
                    skor_b = cells[6] if len(cells)>6 else ''
                    sonuc = cells[8] if len(cells)>8 else ''
                    played = False
                    if skor_a and skor_a not in ('', '-'):
                        # Skor sayi ise oynanmis
                        if re.match(r'^\d+$', skor_a):
                            played = True
                    if '(' in sonuc and '25-' in sonuc or '(' in sonuc and '-25' in sonuc:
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
    url = f"{WP_URL}/?rest_route=/wp/v2/posts"
    resp = requests.post(url, auth=(WP_USER, WP_PASS), json={"title": title, "content": html, "status": "draft"}, timeout=30)
    print("WP:", resp.status_code)
    print(resp.text[:800])

if __name__ == "__main__":
    main()
