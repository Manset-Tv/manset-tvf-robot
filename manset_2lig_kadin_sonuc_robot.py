import os
import re
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_2LIG_KADIN", "")

# KAYNAK: İl Temsilciliği - skorlar burada var
IL_URL = "https://istanbul.voleyboliltemsilciligi.com/"
KATEGORI_SLUG = "kadinlar-2-ligi"

def clean(t):
    return re.sub(r"\s+", " ", (t or "")).strip()

def tr_today(days_ago=0):
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz) - timedelta(days=days_ago)
    return d.strftime("%d.%m.%Y")

def get_category_id():
    try:
        r = requests.get(
            f"{WP_URL}/wp-json/wp/v2/categories",
            params={"slug": KATEGORI_SLUG},
            auth=(WP_USER, WP_PASS), timeout=30
        )
        data = r.json()
        if data:
            return data[0]["id"]
    except Exception as e:
        print("Kategori bulunamadi:", e)
    return None

def get_results_for_date(target_date):
    results = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(IL_URL, timeout=60000)
        pg.wait_for_timeout(4000)
        # Tablo satirlarini oku
        rows = pg.eval_on_selector_all(
            "table tr",
            "els => els.map(e => [...e.querySelectorAll('td,th')].map(c => c.innerText.trim()))"
        )
        b.close()

    last_date = ""
    for cells in rows:
        # Beklenen: Tarih | Salon | Saat | C | Kume | Ev | ... | A | - | B | ... | Misafir | Setler
        if not cells or len(cells) < 12:
            continue
        tarih = clean(cells[0])
        if re.match(r"\d{2}\.\d{2}\.\d{4}", tarih):
            last_date = tarih
        if last_date != target_date:
            continue
        cinsiyet = clean(cells[3]).upper()
        kume = clean(cells[4]).upper()
        # Sadece Kadinlar 2. Ligi: K + 2LK
        if cinsiyet != "K" or kume != "2LK":
            continue
        ev = clean(cells[5])
        # Skor sutunlari: A - B genelde 7-9. indexlerde, hucre sayisina gore tara
        misafir = ""
        skor_a = ""
        skor_b = ""
        setler = ""
        # Son 2 hucre: Misafir + Setler
        if len(cells) >= 2:
            setler = clean(cells[-1])
            misafir = clean(cells[-2])
        # Ortadaki skor: '-' olan hucreyi bul
        for i in range(6, len(cells) - 2):
            if clean(cells[i]) == "-":
                skor_a = clean(cells[i-1])
                skor_b = clean(cells[i+1])
                break
        if not skor_a or not skor_b:
            continue
        if not ev or not misafir:
            continue
        results.append({
            "home": ev,
            "score": f"{skor_a}-{skor_b}",
            "away": misafir,
            "sets": setler,
        })
    return results

def build_content(results, today_str):
    title = f"Uzman Posta Kadınlar 2. Ligi - {today_str} Maç Sonuçları"
    html = f"<h2>{today_str} - Kadınlar 2. Lig Maç Sonuçları</h2>"
    html += "<p>Uzman Posta Kadınlar 2. Ligi'nde bugün oynanan maçların sonuçları:</p>"
    html += "<h3>Kadınlar 2. Ligi</h3><ul>"
    for m in results:
        html += f"<li><b>{m['home']}</b> {m['score']} <b>{m['away']}</b>"
        if m["sets"]:
            html += f" - {m['sets']}"
        html += "</li>"
    html += "</ul>"
    html += "<p><i>Kaynak: İstanbul Voleybol İl Temsilciliği</i></p>"
    return title, html

def publish_to_wp(title, html):
    url = f"{WP_URL}/wp-json/wp/v2/posts"
    data = {"title": title, "content": html, "status": "publish"}
    cat_id = get_category_id()
    if cat_id:
        data["categories"] = [cat_id]
    if COVER_ID:
        try:
            data["featured_media"] = int(COVER_ID)
        except:
            pass
    r = requests.post(url, json=data, auth=(WP_USER, WP_PASS), timeout=30)
    print("WP:", r.status_code)
    print(r.text[:800])

def main():
    # Once bugun, bulamazsa dun - skorlar gece giriliyor
    for days_ago in [0, 1]:
        target = tr_today(days_ago)
        results = get_results_for_date(target)
        print(f"{target} - Toplam sonuc: {len(results)}")
        if results:
            title, html = build_content(results, target)
            publish_to_wp(title, html)
            return
    print("Sonuc yok, haber basilmedi.")

if __name__ == "__main__":
    main()