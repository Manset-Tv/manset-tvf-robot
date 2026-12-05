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
        text = pg.inner_text("body")
        print("DEBUG TEXT:", text[:3000])
        b.close()

    lines = [clean(x) for x in text.split("\n")]
    # Bos satirlari atma, tarih takibi icin sirali tut ama boslari sil
    lines = [x for x in lines if x != ""]
    last_date = ""
    for i, line in enumerate(lines):
        if re.match(r"^\d{2}\.\d{2}\.\d{4}$", line):
            last_date = line
            continue
        # Kume satiri: 2LK
        if line == "2LK":
            if last_date != target_date:
                continue
            # Bir onceki satir Cinsiyet olmali: K
            if i == 0 or lines[i-1] != "K":
                continue
            # Sonraki siralam: Ev, A, -, B, Misafir, Setler
            try:
                ev = lines[i+1]
                skor_a = lines[i+2]
                tire = lines[i+3]
                skor_b = lines[i+4]
                misafir = lines[i+5]
                setler = lines[i+6] if i+6 < len(lines) else ""
            except IndexError:
                continue
            if tire != "-":
                continue
            if not re.match(r"^\d+$", skor_a):
                continue
            if not re.match(r"^\d+$", skor_b):
                continue
            if not ev or not misafir:
                continue
            # Setler satiri tarih ya da salon gibi gorunuyorsa bos say
            if re.match(r"^\d{2}\.\d{2}\.\d{4}$", setler):
                setler = ""
            results.append({
                "home": ev,
                "score": f"{skor_a}-{skor_b}",
                "away": misafir,
                "sets": setler if "(" in setler else "",
            })
    return results

def build_content(results, today_str):
    title = f"Uzman Posta Kadinlar 2. Ligi - {today_str} Mac Sonuclari"
    html = f"<h2>{today_str} - Kadinlar 2. Lig Mac Sonuclari</h2>"
    html += "<p>Uzman Posta Kadinlar 2. Ligi'nde bugun oynanan maclarin sonuclari:</p>"
    html += "<h3>2. Lig</h3><ul>"
    for m in results:
        html += f"<li><b>{m['home']}</b> {m['score']} <b>{m['away']}</b>"
        if m["sets"]:
            html += f" - {m['sets']}"
        html += "</li>"
    html += "</ul>"
    html += "<p><i>Kaynak: Istanbul Voleybol Il Temsilciligi</i></p>"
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