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

HOCALAR = {"BEŞİKTAŞ": "Mustafa Alkan"}
KISA_ADLAR = {"BEŞİKTAŞ": "Beşiktaş", "ÜNSPED": "Ünsped", "BAYRAMPAŞA": "Bayrampaşa Belediye", "DİNAMO": "Dinamo Spor"}

BASLIKLAR_NAMAGLUP = [
    "{takim} durdurulamıyor! {grup}. Grup'ta namağlup lider",
    "{grup}. Grup'u domine ediyor: {takim} namağlup zirvede",
    "Kimse {takim}'i yenemiyor! {grup}. Grup'ta fırtına esiyor",
    "{takim} zirveyi bırakmıyor, {grup}. Grup'ta namağlup lider",
    "{grup}. Grup'ta {takim} farkı: namağlup liderlik sürüyor",
]
BASLIKLAR_HOCALI = [
    "{hoca}'ın öğrencileri {grup}. Grup'u domine ediyor",
    "{hoca} yönetimindeki {takim}, {grup}. Grup'ta zirvede",
    "{grup}. Grup'ta {hoca} farkı: {takim} lider",
]
BASLIKLAR_NORMAL = [
    "Zirvenin sahibi değişmedi: {takim}",
    "{grup}. Grup'ta liderlik koltuğunda {takim} oturuyor",
    "{takim} farkı açıyor, {grup}. Grup'ta liderliğini koruyor",
    "{grup}. Grup'ta {takim} zirvede tek başına",
    "Lider {takim}, {grup}. Grup'ta yoluna devam ediyor",
]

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
    for k, v in KISA_ADLAR.items():
        if k in up:
            return v
    return takim.title()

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
    if isinstance(d, list) and d:
        return d[0]["id"]
    return None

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
        if len(tds) < 6:
            continue
        out.append({"sira": tds[0], "takim": tds[1], "o": tds[2], "g": tds[3], "m": tds[4], "p": tds[5]})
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
                    sel = pg.locator("select:has(option[value='2'])").first
                    if sel.count() == 0:
                        sel = pg.locator("select").first
                    sel.select_option(str(gi), timeout=5000)
                    pg.wait_for_timeout(2500)
                rows = tablo_oku(pg.content())
                if rows:
                    sonuc[gi] = rows
                    print(gi, ". Grup lider:", rows[0]["takim"])
            except Exception as e:
                print(gi, ". Grup hata:", e)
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
        havuz = BASLIKLAR_NAMAGLUP + (BASLIKLAR_HOCALI if hoca else [])
    else:
        havuz = BASLIKLAR_NORMAL + (BASLIKLAR_HOCALI if hoca else [])
    return havuz[(grup + hafta) % len(havuz)].format(takim=takim, grup=grup, hoca=hoca)

def resim_ara(sorgu):
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get("https://duckduckgo.com/?q=" + quote(sorgu) + "&iax=images&ia=images", headers=headers, timeout=20)
        m = re.search(r"vqd=([\d-]+)", r.text)
        if not m:
            print("Resim arama token yok")
            return []
        r2 = requests.get("https://duckduckgo.com/i.js", params={"l": "tr-tr", "o": "json", "q": sorgu, "vqd": m.group(1), "f": ",,,", "p": "1"}, headers=headers, timeout=20)
        return [x.get("image", "") for x in r2.json().get("results", [])]
    except Exception as e:
        print("Resim arama hata:", e)
        return []

def logo_bul(takim):
    for sorgu in [takim + " logo png", takim + " voleybol logo", takim + " spor kulübü logo"]:
        for u in resim_ara(sorgu)[:8]:
            if not u:
                continue
            try:
                ir = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                img = Image.open(io.BytesIO(ir.content)).convert("RGBA")
                if img.width >= 80 and img.height >= 80:
                    print("Logo bulundu:", sorgu, u)
                    return img
            except:
                continue
    print("Logo bulunamadı:", takim)
    return None

def font_yukle(boyut):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", boyut)
    except:
        return ImageFont.load_default()

def kapak_uret(league_name, grup, takim, logo):
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 90], fill=(232, 93, 4))
    d.rectangle([0, H - 70, W, H], fill=(30, 30, 30))
    d.text((40, 25), "MANŞET TV", font=font_yukle(42), fill=(255, 255, 255))
    d.text((40, H - 52), "ALTYAPI VOLEYBOLUNUN SESİ", font=font_yukle(30), fill=(255, 255, 255))
    if logo:
        logo = logo.copy()
        logo.thumbnail((400, 400))
        img.paste(logo, (70, 140), logo)
    x = 540
    d.text((x, 160), f"{grup}. GRUP LİDERİ", font=font_yukle(54), fill=(232, 93, 4))
    boyut = 64
    while boyut > 28:
        f = font_yukle(boyut)
        if d.textlength(takim.upper(), font=f) <= W - x - 40:
            break
        boyut -= 4
    d.text((x, 240), takim.upper(), font=font_yukle(boyut), fill=(30, 30, 30))
    d.text((x, 335), league_name, font=font_yukle(40), fill=(90, 90, 90))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def medya_yukle(png_bytes, dosya_adi):
    for u in [WP_URL + "/wp-json/wp/v2/media", WP_URL + "/?rest_route=/wp/v2/media"]:
        try:
            r = requests.post(u, data=png_bytes, auth=(WP_USER, WP_PASS), headers={"Content-Disposition": f'attachment; filename="{dosya_adi}"', "Content-Type": "image/png"}, timeout=60)
            print("Medya yükle:", r.status_code)
            if r.status_code in [200, 201]:
                return r.json().get("id")
            print(r.text[:300])
        except Exception as e:
            print("Medya hata:", e)
    return None

def haber_yap(league, grup, rows):
    lider = rows[0]
    ikinci = rows[1] if len(rows) > 1 else None
    takim = kisa_ad(lider["takim"])
    hoca = hoca_bul(lider["takim"])
    try:
        fark = int(lider["p"]) - int(ikinci["p"]) if ikinci else 0
    except:
        fark = 0
    baslik = baslik_sec(grup, takim, hoca, lider["m"] == "0")
    h = f"<h2>{league['name']} {grup}. Grup</h2>"
    if hoca:
        h += f"<p>{league['name']}'nde {grup}. Grup'ta {hoca} yönetimindeki {takim}, "
    else:
        h += f"<p>{league['name']}'nde {grup}. Grup'ta {takim}, "
    h += f"oynadığı {lider['o']} maçta {lider['g']} galibiyet alarak {lider['p']} puanla liderliğini sürdürüyor.</p>"
    if lider["m"] == "0":
        h += "<p>İstanbul temsilcisi, bu sezon henüz mağlubiyet yüzü görmedi.</p>"
    if ikinci:
        h += f"<p>{takim}, en yakın takipçisi {kisa_ad(ikinci
