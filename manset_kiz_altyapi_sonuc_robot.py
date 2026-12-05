import os
import re
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_KIZ_SONUC", "")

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
        rows = pg.query_selector_all("table tr")
        print(f"Toplam satir: {len(rows)}")
        last_date = ""
        for r in rows:
            cells = [clean(c.inner_text()) for c in r.query_selector_all("td")]
            if len(cells) < 