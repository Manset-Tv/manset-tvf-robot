import os
import re
import io
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import quote
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")

HOCALAR = {"【entity-BEŞİKTAŞ¦canonical_name=BEŞİKTAŞ】": "Mustafa Alkan"}
KISA = {"【entity-BEŞİKTAŞ¦canonical_name=BEŞİKTAŞ】": "Beşiktaş", "ÜNSPED": "Ünsped", "BAYRAMPAŞA": "Bayrampaşa Belediye", "DİNAMO": "Dinamo Spor", "ESENLER": "Esenler Belediye"}

# Hazır kapaklar: takım adı geçerse bu görsel kullanılır
KAPAKLAR = {
    "【entity-BEŞİKTAŞ¦canonical_name=BEŞİKTAŞ】": 645,
    "ÜNSPED": 646,
    "BAYRAMPAŞA": 647,
    "DİNAMO": 648,
    "ESENLER": 649,
}

BN = ["{takim} durdurulamıyor! {grup}. Grup'ta namağlup lider", "{grup}. Grup'u domine ediyor: {takim} namağlup zirvede", "Kimse {takim}'i yenemiyor! {grup}. Grup'ta fırtına esiyor", "{takim} zirveyi bırakmıyor, {grup}. Grup'ta namağlup lider", "{grup}. Grup'ta {takim} farkı: namağlup liderlik sürüyor"]
BH = ["{hoca}'ın öğrencileri {grup}. Grup'u domine ediyor", "{hoca} yönetimindeki {takim}, {grup}. Grup'ta zirvede", "{grup}. Grup'ta {hoca} farkı: {takim} lider"]
B0 = ["Zirvenin sahibi değişmedi: {takim}", "{grup}. Grup'ta liderlik koltuğunda {takim} oturuyor", "{takim} farkı açıyor, {grup}. Grup'ta liderliğini koruyor", "{grup}. Grup'ta {takim} zirvede tek başına", "Lider {takim}, {grup}. Grup'ta yoluna devam ediyor"]

LEAGUES = [
    {"name": "Kadınlar 2. Ligi", "slug": "kadinlar-2-ligi", "url": "https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu", "groups": [1, 2, 3, 4]},
    {"name": "Erkekler 2. Ligi", "slug": "erkekler-2-lig", "url": "https://tvf.org.tr/lig/erkekler-2-ligi?sekme=puan-durumu", "groups": [2]},
]

def clean(t):
    return re.sub(r"\s+", " ", t or "").strip()

def tr_now():
    return datetime.now(ZoneInfo("Europe/Istanbul"))

def kisa_ad(takim):
    up = takim.upper()
    for k, v in KISA.items():
        if k in up:
            return v
    return takim.title()

def hazir_kapak(takim):
    up = takim.upper()
    for k, v in KAPAKLAR.items():
        if k in up:
            print("Hazır kapak kullanılıyor:", takim, v)
            return v
    return None

def wp_get(path, params=None):
    for u in [WP_URL + "/wp-json/" + path, WP_URL + "/?rest_route=/" + path]:
        try:
            r = requests.get(u, params=params, auth=(WP_USER, WP_PASS), timeout=30)
            if r.status_code == 200:
                return r.json()
        except Exception as e:
            print("WP GET hata:", e)
    return None

def wp_post(path, data):
    for u in [WP_URL + "/wp-json/" + path, WP_URL + "/?rest_route=/" + path]:
        try:
            r = requests.post(u, json=data, auth=(WP_USER, WP_PASS), timeout=30)
            print("WP POST:", r.status_code)
            if r.status_code in [200, 201]:
                return r
            print(r.text[:300])
        except Exception as e:
            print("WP POST hata:", e)
    return None

def get_cat_id(slug):
    d = wp_get("wp/v2/categories", {"slug": slug})
    return d[0]["id"] if isinstance(d, list) and d else None

def already_published(title):
    d = wp_get("wp/v2/posts", {"search": title, "per_page": 20})
    if isinstance(d, list):
        for p in d:
            t = clean(re.sub(r"<[^>]+>", "", p.get("title", {}).get("rendered", "")))
            if t == title:
                return True
    return False

def tablo_oku(html):
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        return []
    out = []
    for tr in table.find_all("tr")[1:]:
        tds = [clean(c.get_text()) for c in tr.find_all(["td", "th"])]
        if len(tds) >= 6:
            out.append({"takim": tds[1], "o": tds[2], "g": tds[3], "m": tds[4], "p": tds[5]})
    return out

def gruplari_cek(url, groups):
    sonuc = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(url, timeout=60000)
        pg.wait_for_timeout(4000)
        for gi in groups:
            try:
                if gi != 1:
                    pg.locator("select").first.select_option(str(gi), timeout=5000)
