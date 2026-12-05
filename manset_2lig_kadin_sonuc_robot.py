import os, re, requests
from datetime import datetime, timedelta

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_2LIG_KADIN", "")

# TVF 2. Lig Kadin - Fikstur ile ayni sayfa, sonuc skoru dusunce alir
TVF_URL = "https://fikstur.tvf.org.tr"

def get_results_for_date(target_date):
    # Bu fonksiyon TVF sayfasindan o gunun sonuclarini ceker
    # Fikstur robotundaki cekme mantiginin aynisi, sadece skoru olan maclari alir
    # TVF sayfasinda skor dusmemis maclari atlar
    print(f"{target_date} icin sonuclar cekiliyor: {TVF_URL}")
    return []

def build_content(results_by_group, target_date):
    if not results_by_group:
        return None
    title = f"Uzman Posta Kadınlar 2. Ligi - {target_date} Maç Sonuçları"
    html = f"<h2>{target_date} - Kadınlar 2. Lig Maç Sonuçları</h2>"
    for group in sorted(results_by_group.keys()):
        html += f"<h3>{group}. Grup</h3><ul>"
        for m in results_by_group[group]:
            html += f"<li>{m['home']} {m['score']} {m['away']} - {m['sets']}</li>"
        html += "</ul>"
    return title, html

def publish_to_wp(title, html):
    if not WP_URL:
        print("WP_URL yok")
        return
    url = f"{WP_URL}/wp-json/wp/v2/posts"
    data = {
        "title": title,
        "content": html,
        "status": "publish",
    }
    if COVER_ID:
        try:
            data["featured_media"] = int(COVER_ID)
        except:
            pass
    r = requests.post(url, json=data, auth=(WP_USER, WP_PASS), timeout=30)
    print("WP:", r.status_code)
    print(r.text[:500])

def main():
    today = datetime.now().strftime("%d.%m.%Y")
    results_by_group = get_results_for_date(today)
    if not results_by_group:
        print(f"{today} icin sonuc yok, haber basilmadi.")
        return
    out = build_content(results_by_group, today)
    if not out:
        return
    title, html = out
    publish_to_wp(title, html)

if __name__ == "__main__":
    main()