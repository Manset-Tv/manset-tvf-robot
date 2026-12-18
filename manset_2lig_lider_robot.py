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
KISA = {}
KISA["【entity-BEŞİKTAŞ¦canonical_name=BEŞİKTAŞ】"] = "Beşiktaş"
KISA["ÜNSPED"] = "Ünsped"
KISA["BAYRAMPAŞA"] = "Bayrampaşa Belediye"
KISA["DİNAMO"] = "Dinamo Spor"

BN = []
BN.append("{takim} durdurulamıyor! {grup}. Grup'ta namağlup lider")
BN.append("{grup}. Grup'u domine ediyor: {takim} namağlup zirvede")
BN.append("Kimse {takim}'i yenemiyor! {grup}. Grup'ta fırtına")
BN.append("{takim} zirveyi bırakmıyor, namağlup lider")
BN.append("{grup}. Grup'ta {takim} farkı sürüyor")

BH = []
BH.append("{hoca}'ın öğrencileri {grup}. Grup'u domine ediyor")
BH.append("{hoca} yönetimindeki {takim} zirvede")
BH.append("{grup}. Grup'ta {hoca} farkı: {takim} lider")

B0 = []
B0.append("Zirvenin sahibi değişmedi: {takim}")
B0.append("{grup}. Grup'ta lider {takim}")
B0.append("{takim} farkı açıyor, liderliği koruyor")
B0.append("{grup}. Grup'ta {takim} zirvede tek başına")
B0.append("Lider {takim} yoluna devam ediyor")

LEAGUES = []
LEAGUES.append({
    "name": "Kadınlar 2. Ligi",
    "slug": "kadinlar-2-ligi",
    "url": "https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu",
    "groups": [1, 2, 3, 4],
})
LEAGUES.append({
    "name": "Erkekler 2. Ligi",
    "slug": "erkekler-2-lig",
    "url": "https://tvf.org.tr/lig/erkekler-2-ligi?sekme=puan-durumu",
    "groups": [2],
})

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

def wp_get(path, params=None):
    urls = []
    urls.append(WP_URL + "/wp-json/" + path)
    urls.append(WP_URL + "/?rest_route=/" + path)
    for u in urls:
        try:
            r = requests.get(u, params=params,
                             auth=(WP_USER, WP_PASS), timeout=30)
            if r.status_code == 200:
                return r.json()
        except Exception as e:
            print("WP GET hata:", e)
    return None

def wp_post(path, data):
    urls = []
    urls.append(WP_URL + "/wp-json/" + path)
    urls.append(WP_URL + "/?rest_route=/" + path)
    for u in urls:
        try:
            r = requests.post(u, json=data,
                              auth=(WP_USER, WP_PASS), timeout=30)
            print("WP POST:", r.status_code)
            if r.status_code in [200, 201]:
                return r
            print(r.text[:300])
        except Exception as e:
            print("WP POST hata:", e)
    return None

def get_cat_id(slug):
    d = wp_get("wp/v2/categories", {"slug": slug})
    if isinstance(d, list) and d:
        return d[0]["id"]
    return None

def already_published(title):
    d = wp_get("wp/v2/posts", {"search": title, "per_page": 20})
    if isinstance(d, list):
        for p in d:
            raw = p.get("title", {}).get("rendered", "")
            t = clean(re.sub(r"<[^>]+>", "", raw))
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
        cells = tr.find_all(["td", "th"])
        tds = [clean(c.get_text()) for c in cells]
        if len(tds) < 6:
            continue
        row = {}
        row["takim"] = tds[1]
        row["o"] = tds[2]
        row["g"] = tds[3]
        row["m"] = tds[4]
        row["p"] = tds[5]
        out.append(row)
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
                    sel = pg.locator("select").first
                    sel.select_option(str(gi), timeout=5000)
                    pg.wait_for_timeout(2500)
                rows = tablo_oku(pg.content())
                if rows:
                    sonuc[gi] = rows
                    print(gi, "Grup lider:", rows[0]["takim"])
            except Exception as e:
                print(gi, "Grup hata:", e)
        b.close()
    return sonuc

def hoca_bul(takim):
    up = takim.upper()
    for k, v in HOCALAR.items():
        if k in up:
            return v
    return ""

def baslik_sec(grup, takim, hoca, namaglup):
    hafta = tr_now().isocalendar()[1]
    if namaglup:
        havuz = BN + (BH if hoca else [])
    else:
        havuz = B0 + (BH if hoca else [])
    s = havuz[(grup + hafta) % len(havuz)]
    return s.format(takim=takim, grup=grup, hoca=hoca)

def resim_ara(sorgu):
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        u = "https://duckduckgo.com/?q="
        u = u + quote(sorgu) + "&iax=images&ia=images"
        r = requests.get(u, headers=headers, timeout=20)
        m = re.search(r"vqd=([\d-]+)", r.text)
        if not m:
            print("Token yok")
            return []
        params = {}
        params["l"] = "tr-tr"
        params["o"] = "json"
        params["q"] = sorgu
        params["vqd"] = m.group(1)
        params["f"] = ",,,"
        params["p"] = "1"
        r2 = requests.get("https://duckduckgo.com/i.js",
                          params=params, headers=headers, timeout=20)
        sonuc = []
        for x in r2.json().get("results", []):
            sonuc.append(x.get("image", ""))
        return sonuc
    except Exception as e:
        print("Resim arama hata:", e)
        return []

def logo_bul(takim):
    sorgular = []
    sorgular.append(takim + " logo png")
    sorgular.append(takim + " voleybol logo")
    sorgular.append(takim + " spor kulübü logo")
    for sorgu in sorgular:
        for u in resim_ara(sorgu)[:8]:
            if not u:
                continue
            try:
                hdr = {"User-Agent": "Mozilla/5.0"}
                ir = requests.get(u, headers=hdr, timeout=15)
                img = Image.open(io.BytesIO(ir.content))
                img = img.convert("RGBA")
                if img.width >= 80 and img.height >= 80:
                    print("Logo bulundu:", sorgu)
                    return img
            except:
                continue
    print("Logo bulunamadı:", takim)
    return None

def font_yukle(boyut):
    yol = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    try:
        return ImageFont.truetype(yol, boyut)
    except:
        return ImageFont.load_default()

def kapak_uret(lig, grup, takim, logo):
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 90], fill=(232, 93, 4))
    d.rectangle([0, H - 70, W, H], fill=(30, 30, 30))
    d.text((40, 25), "MANŞET TV",
           font=font_yukle(42), fill=(255, 255, 255))
    d.text((40, H - 52), "ALTYAPI VOLEYBOLUNUN SESİ",
           font=font_yukle(30), fill=(255, 255, 255))
    if logo:
        logo = logo.copy()
        logo.thumbnail((400, 400))
        img.paste(logo, (70, 140), logo)
    x = 540
    bas = str(grup) + ". GRUP LİDERİ"
    d.text((x, 160), bas, font=font_yukle(54), fill=(232, 93, 4))
    boyut = 64
    while boyut > 28:
        f = font_yukle(boyut)
        if d.textlength(takim.upper(), font=f) <= W - x - 40:
            break
        boyut -= 4
    d.text((x, 240), takim.upper(),
           font=font_yukle
