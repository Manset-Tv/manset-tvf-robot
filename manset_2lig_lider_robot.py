import os
import re
import io
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import quote, unquote
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")

HOCALAR = {
    "BEŞİKTAŞ": "Mustafa Alkan",
}

# İddialı başlıklar: robot grup numarasına ve haftaya göre sırayla seçer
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
    {
        "name": "Kadınlar 2. Ligi",
        "slug": "kadinlar-2-ligi",
        "url": "https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu",
        "groups": [1, 2, 3, 4],
    },
    {
        "name": "Erkekler 2. Ligi",
        "slug": "erkekler-2-lig",
        "url": "https://tvf.org.tr/lig/erkekler-2-ligi?sekme=puan-durumu",
        "groups": [2],
    },
]

def clean(t):
    return re.sub(r"\s+", " ", t or "").strip()

def tr_now():
    return datetime.now(ZoneInfo("Europe/Istanbul"))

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
        out.append({"sira": tds[0], "takim": tds[1], "o": tds[2],
                    "g": tds[3], "m": tds[4], "p": tds[5]})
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
    # Grup + hafta: aynı hafta her grup farklı, ertesi hafta değişir
    sablon = havuz[(grup + hafta) % len(havuz)]
    return sablon.format(takim=takim, grup=grup, hoca=hoca)

def logo_bul(takim):
    sorgu = quote(takim + " voleybol logo png")
    try:
        r = requests.get(
            "https://html.duckduckgo.com/html/?q=" + sorgu,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20,
        )
        urls = re.findall(r"uddg=([^&]+)", r.text)
        for u in urls[:10]:
            u = unquote(u)
            if not re.search(r"\.(png|jpg|jpeg|webp)(\?|$)", u, re.I):
                continue
            try:
                ir = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                img = Image.open(io.BytesIO(ir.content)).convert("RGBA")
                if img.width >= 80 and img.height >= 80:
                    print("Logo bulundu:", u)
                    return img
            except:
                continue
    except Exception as e:
        print("Logo arama hata:", e)
    print("Logo bulunamadı:", takim)
    return None

def font_yukle(boyut):
    for yol in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]:
        try:
            return ImageFont.truetype(yol, boyut)
        except:
            pass
    return ImageFont.load_default()

def kapak_uret(league_name, grup, takim, logo):
    W, H = 1200, 675
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 90], fill=(232, 93, 4))
    d.rectangle([0, H - 70, W, H], fill=(30, 30, 30))
    d.text((40, 25), "MANŞET TV", font=font_yukle(42), fill=(255, 255, 255))
    d.text((40, H - 52), "ALTYAPI VOLEYBOLUNUN SESİ", font=font_yukle(30), fill=(255, 255, 255))
    if logo:
        logo = logo.copy()
        logo.thumbnail((420, 420))
        img.paste(logo, (70, 150), logo)
    x = 540
    d.text((x, 170), f"{grup}. GRUP LİDERİ", font=font_yukle(54), fill=(232, 93, 4))
    boyut = 64
    while boyut > 28:
        f = font_yukle(boyut)
        if d.textlength(takim.upper(), font=f) <= W - x - 40:
            break
        boyut -= 4
    d.text((x, 250), takim.upper(), font=font_yukle(boyut), fill=(30, 30, 30))
    d.text((x, 350), league_name, font=font_yukle(40), fill=(90, 90, 90))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def medya_yukle(png_bytes, dosya_adi):
    for u in [WP_URL + "/wp-json/wp/v2/media", WP_URL + "/?rest_route=/wp/v2/media"]:
        try:
            r = requests.post(
                u,
                data=png_bytes,
                auth=(WP_USER, WP_PASS),
                headers={
                    "Content-Disposition": f'attachment; filename="{dosya_adi}"',
                    "Content-Type": "image/png",
                },
                timeout=60,
            )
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
    takim = lider["takim"].title()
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
        h += f"<p>{takim}, en yakın takipçisi {ikinci['takim'].title()}'in {fark} puan önünde zirvede yer alıyor.</p>"
    h += "<p><i>Kaynak: 【entity-TVF¦canonical_name=TVF】</i></p>"
    return baslik, h, takim

def publish(league, grup, title, html, takim):
    if already_published(title):
        print("Zaten yayınlanmış:", title)
        return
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

if __name__ == "__main__":
    main()
