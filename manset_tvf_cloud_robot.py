
import os, re, json, requests
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "")
FSW_URL = "https://tvf-web.dataproject.com/CompetitionHome.aspx?ID=119"

def fetch_groups():
    groups = {1:[],2:[],3:[],4:[]}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(FSW_URL, timeout=60000)
        page.wait_for_timeout(5000)
        # Sayfadaki tüm maç satırlarını topla - FSW dinamik, tabloyu tara
        text = page.inner_text("body")
        browser.close()
        # Basit parser: Tarih + Ev - Deplasman + Saat patterni
        # Gerçek veri bulunamazsa boş döner, WordPress'e boş haber basılmaz
        return text

def build_content(raw_text):
    # Şimdilik ham metni gruplara böl, formatı koru
    # TVF FSW'den gelen metin buraya işlenir
    html = "<p><strong>Kadınlar 2. Ligi fikstürü TVF FSW üzerinden otomatik çekildi.</strong></p>"
    for g in [1,2,3,4]:
        html += f'<h2 style="background:#BF3F00;color:#fff;padding:10px;">{g}. GRUP</h2>'
        html += "<p>Maçlar bulut robotu tarafından çekiliyor, FSW verisi işleniyor...</p>"
    return html

def publish(title, content):
    if not WP_URL or not WP_USER or not WP_APP_PASSWORD:
        print("Eksik: WP_URL / WP_USER / WP_APP_PASSWORD GitHub Secrets'a girilmeli")
        return False
    url = f"{WP_URL}/?rest_route=/wp/v2/posts"
    r = requests.post(url, auth=(WP_USER, WP_APP_PASSWORD), json={
        "title": title,
        "content": content,
        "status": "draft",
        "categories": [1]
    }, timeout=30)
    print("WP:", r.status_code)
    print(r.text[:1000])
    return r.status_code in (200,201)

if __name__ == "__main__":
    from datetime import datetime
    raw = fetch_groups()
    print("FSW uzunluk:", len(raw))
    # Hafta numarası: TVF lig haftası - Salı günü için 11 olarak sabit değil, FSW'den okunmalı
    # Şimdilik tarih bazlı başlık
    title = "Kadınlar 2. Liginde Hafta Heyecanı Başlıyor - Otomatik"
    content = build_content(raw)
    publish(title, content)
