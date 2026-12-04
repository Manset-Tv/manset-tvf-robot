import os, re, datetime, requests
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
FSW_URL = "https://fikstur.tvf.org.tr/FSW/MjAyNi0yMDI3/Sw%3d%3d/MkxL/VXptYW4gUG9zdGEgS2FkxLFubGFyIDIuIExpZw%3d%3d"

def parse_weeks(text):
    # HAFTA : N bloklarini bul
    weeks = {}
    parts = re.split(r'HAFTA\s*:\s*(\d+)', text)
    # parts: [before, num1, content1, num2, content2...]
    for i in range(1, len(parts)-1, 2):
        try:
            num = int(parts[i])
        except:
            continue
        weeks[num] = parts[i+1]
    return weeks

def parse_matches(block):
    matches = []
    # satir ornegi: 05.12.2026 13:00 ... ARNAVUTKOY ... BASAKSEHIR
    # Sayfadaki tablo metninde tarih + saat + salon + ev + misafir var
    # Basit: DD.MM.YYYY ile baslayan satirlari al
    for m in re.finditer(r'(\d{2}\.\d{2}\.\d{4})\s+(\d{2}:\d{2})\s+(.*?)\s{2,}(.+?)\s{2,}(.+?)(?:\n|$)', block):
        date, time, salon, home, away = m.groups()
        home = re.sub(r'\s+', ' ', home).strip()
        away = re.sub(r'\s+', ' ', away).strip()
        # Skor varsa atla (sonucli mac), sadece oynanmamis maclar: satirda (25- gibi set skoru yoksa)
        # Bu regex zaten set skorunu ayirmiyor, o yuzden blokta set skoru kontrolu yapmiyoruz
        # Tarih gelecege aitse al
        try:
            d = datetime.datetime.strptime(date, "%d.%m.%Y").date()
        except:
            continue
        matches.append((date, time, home, away, d))
    return matches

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
                # Grup butonuna bas - metni "Grup : X" iceren buton/link
                btn = page.get_by_text(f"Grup : {grup}", exact=False).first
                btn.click(timeout=10000)
                page.wait_for_timeout(3000)
            except Exception as e:
                print(f"Grup {grup} buton hata:", e)
            text = page.inner_text("body")
            weeks = parse_weeks(text)
            print(f"Grup {grup} bulunan haftalar:", sorted(weeks.keys()))
            # Gelecek haftayi bul: icinde bugunden sonraki tarihli ve skorsuz mac olan ilk hafta
            for wn in sorted(weeks.keys()):
                ms = parse_matches(weeks[wn])
                # Filtre: tarihi bugunden kucuk olmayanlar
                future = [x for x in ms if x[4] >= today - datetime.timedelta(days=2)]
                if future:
                    if next_week is None:
                        next_week = wn
                    all_groups[grup] = (wn, future)
                    print(f"Grup {grup} -> Hafta {wn} mac sayisi {len(future)}")
                    break
        browser.close()

    if not all_groups:
        print("HATA: Hicbir grupta gelecek mac bulunamadi, taslak basilmiyor.")
        return

    # Baslik: bulunan hafta (genelde tum gruplarda ayni)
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
    print("WP URL:", url)
    resp = requests.post(url, auth=(WP_USER, WP_PASS), json={"title": title, "content": html, "status": "draft"}, timeout=30)
    print("WP:", resp.status_code)
    print(resp.text[:1000])

if __name__ == "__main__":
    main()
