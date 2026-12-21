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
    havuz = (BN if namaglup else B0) + (BH if hoca else [])
    return havuz[(grup + hafta) % len(havuz)].format(takim=takim, grup=grup, hoca=hoca)

def resim_ara(sorgu):
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    sonuc = []
    try:
        u = "https://www.bing.com/images/search?q=" + quote(sorgu)
        r = requests.get(u, headers=headers, timeout=20)
        print("Bing durum:", r.status_code, sorgu)
        for m in re.finditer(r'murl&quot;:&quot;(.*?)&quot;', r.text):
            sonuc.append(m.group(1))
        if not sonuc:
            for m in re.finditer(r'"murl":"(.*?)"', r.text):
                sonuc.append(m.group(1))
        print("Bulunan resim:", len(sonuc))
    except Exception as e:
        print("Bing hata:", e)
    return sonuc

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
            except Exception:
                continue
    print("Logo bulunamadı:", takim)
    return None

def font_yukle(boyut):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", boyut)
    except Exception:
        return ImageFont.load_default()

def kapak_uret(lig, grup, takim, logo):
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 90], fill=(232, 93, 4))
    d.text((40, 25), "2. LİG PANORAMASI", font=font_yukle(42), fill=(255, 255, 255))
    d.text((W - 520, 32), "ALTYAPI VOLEYBOLUNUN SESİ", font=font_yukle(28), fill=(255, 255, 255))
    if logo:
        logo = logo.copy()
        logo.thumbnail((400, 400))
        img.paste(logo, (70, 140), logo)
    x = 540
    d.text((x, 160), str(grup) + ". GRUP LİDERİ", font=font_yukle(54), fill=(232, 93, 4))
    boyut = 64
    while boyut > 28 and d.textlength(takim.upper(), font=font_yukle(boyut)) > W - x - 40:
        boyut -= 4
    d.text((x, 240), takim.upper(), font=font_yukle(boyut), fill=(30, 30, 30))
    d.text((x, 335), lig, font=font_yukle(40), fill=(90, 90, 90))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def medya_yukle(png, dosya):
    hdr = {"Content-Disposition": 'attachment; filename="' + dosya + '"', "Content-Type": "image/png"}
    for u in [WP_URL + "/wp-json/wp/v2/media", WP_URL + "/?rest_route=/wp/v2/media"]:
        try:
            r = requests.post(u, data=png, headers=hdr, auth=(WP_USER, WP_PASS), timeout=60)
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
    fark = 0
    if ikinci:
        try:
            fark = int(lider["p"]) - int(ikinci["p"])
        except Exception:
            fark = 0
    baslik = baslik_sec(grup, takim, hoca, lider["m"] == "0")
    lig = league["name"]
    h = "<h2>" + lig + " " + str(grup) + ". Grup</h2>"
    h += "<p>" + lig + " " + str(grup) + ". Grup'ta "
    if hoca:
        h += hoca + " yönetimindeki "
    h += takim + ", oynadığı " + lider["o"] + " maçta " + lider["g"] + " galibiyet alarak " + lider["p"] + " puanla liderliğini sürdürüyor.</p>"
    if lider["m"] == "0":
        h += "<p>İstanbul temsilcisi, bu sezon henüz mağlubiyet yüzü görmedi.</p>"
    if ikinci:
        h += "<p>" + takim + ", en yakın takipçisi " + kisa_ad(ikinci["takim"]) + " takımının " + str(fark) + " puan önünde zirvede yer alıyor.</p>"
    h += "<p><i>Kaynak: 【entity-TVF¦canonical_name=TVF】</i></p>"
    return baslik, h, takim

def publish(league, grup, title, html, takim):
    if already_published(title):
        print("Zaten var:", title)
        return
    media_id = hazir_kapak(takim)
    if not media_id:
        logo = logo_bul(takim)
        kapak = kapak_uret(league["name"], grup, takim, logo)
        dosya = re.sub(r"[^a-z0-9]+", "-", takim.lower()) + "-lider.png"
        media_id = medya_yukle(kapak, dosya)
    data = {"title": title, "content": html, "status": "publish"}
    cid = get_cat_id(league["slug"])
    if cid:
        data["categories"] = [cid]
    if media_id:
        data["featured_media"] = media_id
    if wp_post("wp/v2/posts", data) is not None:
        print("BAŞARILI:", title)

def main():
    print("Tarih:", tr_now().strftime("%d.%m.%Y"))
    for league in LEAGUES:
        gruplar = gruplari_cek(league["url"], league["groups"])
        for grup, rows in gruplar.items():
            title, html, takim = haber_yap(league, grup, rows)
            print(title)
            publish(league, grup, title, html, takim)

if _name_ == "_main_":
    main()
