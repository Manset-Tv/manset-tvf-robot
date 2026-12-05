import os
import re
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_2LIG_KADIN", "")

# DUN VERDIGIN SITE - DEGISTIRME
TVF_URL = "https://fikstur.tvf.org.tr"

def clean(t):
    return re.sub(r"\s+", " ", (t or "")).strip()

def get_results_for_today():
    today_str = datetime.now().strftime("%d.%m.%Y")
    results_by_group = {}

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(TVF_URL, timeout=60000)
        pg.wait_for_timeout(4000)
        text = pg.inner_text("body")
        b.close()

    # 【entity-TVF¦canonical_name=TVF】 sayfasindaki satirlari tara - sadece skoru olanlari al
    # Ornek satir: 05.12.2026 | 1. Grup | Takim A 3-1 Takim B | 25-20, 25-22...
    lines = [clean(x) for x in text.split("\n")]
    current_group = ""
    for i, line in enumerate(lines):
        if "Grup" in line and len(line) < 30:
            current_group = line
            continue
        # Bugunun tarihi + skor iceren satirlar
        if today_str in line and re.search(r"\d+\s*-\s*\d+", line):
            if current_group not in results_by_group:
                results_by_group[current_group] = []
            # Ev - Skor - Dep
            m = re.search(r"(.+?)\s+(\d+\s*-\s*\d+)\s+(.+)", line)
            if m:
                results_by_group[current_group].append({
                    "home": clean(m.group(1).replace(today_str, "")),
                    "score": clean(m.group(2)),
                    "away": clean(m.group(3)),
                    "sets": ""
                })
            else:
                results_by_group[current_group].append({
                    "home": line, "score": "", "away": "", "sets": ""
                })

    return today_str, results_by_group

def build_content(results_by_group, today_str):
    title = f"Uzman Posta Kadınlar 2. Ligi - {today_str} Maç Sonuçları"
    html = f"<h2>{today_str} - Kadınlar 2. Lig Maç Sonuçları</h2>"
    html += "<p>Uzman Posta Kadınlar 2. Ligi'nde bugün oynanan maçların sonuçları:</p>"
    for group in sorted(results_by_group.keys()):
        html += f"<h3>{group}</h3><ul>"
        for m in results_by_group[group]:
            html += f"<li><b>{m['home']}</b> {m['score']} <b>{m['away']}</b>"
            if m['sets']:
                html += f" - {m['sets']}"
            html += "</li>"
        html += "</ul>"
    html += "<p><i>Kaynak: TVF Fikstür</i></p>"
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
    today_str, results_by_group = get_results_for_today()
    print(f"{today_str} - Gruplar: {list(results_by_group.keys())}")
    total = sum(len(v) for v in results_by_group.values())
    print(f"Toplam sonuc: {total}")
    if total == 0:
        print("Sonuc yok, haber basilmedi.")
        return
    title, html = build_content(results_by_group, today_str)
    publish_to_wp(title, html)

if __name__ == "__main__":
    main()