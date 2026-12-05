import os
import re
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_GENC_KIZ", "")

# ALTYAPI SITE - ANA SAYFA ALT TABLO
SITE_URL = "https://istanbul.voleyboliltemsilciligi.com/"

# KIZ KODLARI
KIZ_KODLARI = ["GKSL", "YKSL", "KKSL", "MDKSL", "GK1L", "YK1L", "KK1L", "MDK1L", "GK2L", "YK2L", "KK2L", "MDK2L"]

def clean(t):
    return re.sub(r"\s+", " ", (t or "")).strip()

def get_results():
    today_str = datetime.now().strftime("%d.%m.%Y")
    results_by_kume = {}

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(SITE_URL, timeout=60000)
        pg.wait_for_timeout(4000)
        # Tablo satirlari
        rows = pg.query_selector_all("table tr")
        print(f"Toplam satir: {len(rows)}")
        last_date = ""
        for r in rows:
            cells = [clean(c.inner_text()) for c in r.query_selector_all("td")]
            if len(cells) < 9:
                continue
            # Tarih | Salon | Saat | C | Kume | Ev Sahibi | A | B | Misafir | Set Sonuclari
            tarih = cells[0] if cells[0] else last_date
            if tarih:
                last_date = tarih
            if tarih != today_str:
                continue
            # cells: 0 Tarih, 1 Salon, 2 Saat, 3 C, 4 Kume, 5 Ev, 6 A, 7 B, 8 Misafir, 9+ Set
            try:
                kume = cells[4]
                ev = cells[5]
                a_skor = cells[6]
                b_skor = cells[7]
                misafir = cells[8]
                setler = " ".join(cells[9:]) if len(cells) > 9 else ""
            except:
                continue
            # Sadece kiz kodlari + skoru olanlar
            if kume not in KIZ_KODLARI:
                continue
            if not a_skor.strip() or not b_skor.strip():
                continue
            if a_skor.strip() == "-" or b_skor.strip() == "-":
                continue
            if kume not in results_by_kume:
                results_by_kume[kume] = []
            results_by_kume[kume].append({
                "ev": ev, "a": a_skor, "b": b_skor, "misafir": misafir, "setler": setler, "saat": cells[2], "salon": cells[1]
            })
        b.close()

    return today_str, results_by_kume

def build_content(results_by_kume, today_str):
    title = f"Altyapı Kızlar - {today_str} Maç Sonuçları"
    html = f"<h2>{today_str} - Altyapı Kızlar Maç Sonuçları</h2>"
    html += "<p>İstanbul Altyapı Kızlar liglerinde bugün oynanan maçların sonuçları:</p>"
    for kume in sorted(results_by_kume.keys()):
        html += f"<h3>{kume}</h3><ul>"
        for m in results_by_kume[kume]:
            html += f"<li><b>{m['ev']}</b> {m['a']}-{m['b']} <b>{m['misafir']}</b>"
            if m['setler']:
                html += f" - {m['setler']}"
            html += f" <i>({m['saat']} - {m['salon']})</i></li>"
        html += "</ul>"
    html += "<p><i>Kaynak: İstanbul Voleybol İl Temsilciliği</i></p>"
    return title, html

def publish_to_wp(title, html):
    url = f"{WP_URL}/wp-json/wp/v2/posts"
    data = {"title": title, "content": html, "status": "publish"}
    if COVER_ID:
        try:
            data["featured_media"] = int(COVER_ID)
        except:
            pass
    r = requests.post(url, json=data, auth=(WP_USER, WP_PASS), timeout=30)
    print("WP:", r.status_code)
    print(r.text[:800])

def main():
    today_str, results_by_kume = get_results()
    total = sum(len(v) for v in results_by_kume.values())
    print(f"{today_str} - Toplam sonuc: {total} - Kumeler: {list(results_by_kume.keys())}")
    if total == 0:
        print("Sonuc yok, haber basilmedi.")
        return
    title, html = build_content(results_by_kume, today_str)
    publish_to_wp(title, html)

if __name__ == "__main__":
    main()