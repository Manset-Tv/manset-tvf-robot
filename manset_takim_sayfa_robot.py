import datetime, os, re, requests
from manset_genc_kiz_robot import download_excel, parse_girls_for_date, wp_headers, WP_URL, TR
from manset_kiz_altyapi_sonuc_robot import getres
from manset_altyapi_puan_robot import BASE, get_options, select_by_text, get_table_html
from playwright.sync_api import sync_playwright

PILOT_KOD = "GKSL"
PILOT_AD = "Genç Kız Süper Lig"

def norm(s):
    s = str(s).lower()
    for a, b in (("ç","c"),("ğ","g"),("ı","i"),("ö","o"),("ş","s"),("ü","u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

def slugify(s):
    return norm(s).replace(" ", "-")

def arma(takim):
    dosya = f"logolar/{slugify(takim)}.png"
    if os.path.exists(dosya):
        url = f"https://raw.githubusercontent.com/Manset-Tv/manset-tvf-robot/main/{dosya}"
        return f'<img src="{url}" alt="{takim}" style="width:84px;height:84px;object-fit:contain;background:#fff;border-radius:50%;padding:8px">'
    harfler = "".join(k[0] for k in takim.split()[:2]).upper()
    return (f'<div style="width:84px;height:84px;margin:0 auto;background:#ff7a00;color:#fff;'
            f'border-radius:50%;display:flex;align-items:center;justify-content:center;'
            f'font-size:32px;font-weight:800">{harfler}</div>')

def sonuc_satiri(m):
    sets = f' <span style="color:#666">({m["sets"]})</span>' if m.get("sets") else ""
    return f'{m["tarih"].strftime("%d.%m.%Y")} &bull; {m["home"]} <b>{m["a"]}-{m["b"]}</b> {m["away"]}{sets}'

def puan_tablosu():
    tablolar = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(BASE, timeout=60000)
            page.wait_for_timeout(3000)
            for cins in get_options(page, 1):
                if "kadin" not in norm(cins):
                    continue
                select_by_text(page, 1, cins); page.wait_for_timeout(2000)
                for kat in get_options(page, 2):
                    if "genc" not in norm(kat):
                        continue
                    select_by_text(page, 2, kat); page.wait_for_timeout(2000)
                    for kume in get_options(page, 3):
                        if "super" not in norm(kume):
                            continue
                        select_by_text(page, 3, kume); page.wait_for_timeout(2000)
                        for yar in get_options(page, 4):
                            select_by_text(page, 4, yar); page.wait_for_timeout(2500)
                            html = get_table_html(page)
                            print("Puan tablosu:", yar, len(html) if html else 0, flush=True)
                            if html:
                                tablolar.append(html)
            browser.close()
    except Exception as e:
        print("Puan hatasi:", repr(e), flush=True)
    return tablolar

def takim_html(takim, maclar, sonuclar, tablolar):
    bugun = datetime.datetime.now(TR).date()
    gelecek = [m for m in maclar if m["tarih"] >= bugun]
    h = ['<div style="font-family:Arial,sans-serif;max-width:760px;margin:0 auto">']
    h.append('<style>.manset-puan table{width:100%;border-collapse:collapse;font-size:13px}'
             '.manset-puan th{background:#111;color:#fff;padding:6px 4px}'
             '.manset-puan td{padding:6px 4px;border-bottom:1px solid #eee;text-align:center}'
             '.manset-puan td:nth-child(2){text-align:left;font-weight:700}'
             '.manset-puan th:first-child,.manset-puan td:first-child{display:none}</style>')
    h.append(f'<div style="background:#111;color:#fff;border-radius:14px;padding:22px;text-align:center">'
             f'{arma(takim)}'
             f'<div style="font-size:26px;font-weight:800;margin-top:10px">{takim}</div>'
             f'<div style="color:#ff7a00;font-weight:700;margin-top:6px">{PILOT_AD}</div></div>')

    h.append('<h3 style="color:#ff7a00">Son Maç</h3>')
    if sonuclar:
        m = sonuclar[-1]
        sets = f'<div style="color:#666;margin-top:6px">{m["sets"]}</div>' if m.get("sets") else ""
        h.append(f'<div style="border:2px solid #111;border-radius:14px;padding:18px;text-align:center">'
                 f'<div style="font-size:19px;font-weight:800">{m["home"]} {m["a"]}-{m["b"]} {m["away"]}</div>'
                 f'{sets}<div style="margin-top:8px;color:#555">{m["tarih"].strftime("%d.%m.%Y")} &bull; {m.get("salon","")}</div></div>')
    else:
        h.append('<p>Son maç sonucu bulunamadı.</p>')

    h.append('<h3 style="color:#ff7a00">Sıradaki Maç</h3>')
    if gelecek:
        m = gelecek[0]
        h.append(f'<div style="border:2px solid #ff7a00;border-radius:14px;padding:18px;text-align:center">'
                 f'<div style="font-size:19px;font-weight:800">{m["ev"]} - {m["dep"]}</div>'
                 f'<div style="margin-top:8px">{m["tarih"].strftime("%d.%m.%Y")} &bull; {m["saat"]}</div>'
                 f'<div style="color:#555;margin-top:4px">{m.get("salon","")}</div></div>')
    else:
        h.append('<p>Planlanmış maç bulunmuyor. Yeni hafta fikstürü açıklanınca burada görünecek.</p>')

    h.append('<h3 style="color:#ff7a00">Puan Durumu</h3>')
    uygun = [t for t in tablolar if norm(takim).split()[0] in norm(re.sub(r"<[^>]+>", " ", t))]
    if uygun:
        tablo = re.sub(r'<img[^>]*>', '', uygun[0])
        tablo = re.sub(r'</?a[^>]*>', '', tablo)
        ilk = takim.split()[0]
        tablo = re.sub(re.escape(ilk), f'<mark style="background:#ff7a00;color:#fff;padding:2px 6px">{ilk}</mark>',
                       tablo, count=1, flags=re.IGNORECASE)
        h.append(f'<div class="manset-puan" style="overflow-x:auto">{tablo}</div>')
    else:
        h.append('<p>Puan durumu yakında burada olacak.</p>')

    h.append('<h3 style="color:#ff7a00">Daha Önce Oynadığı Maçlar</h3>')
    if len(sonuclar) > 1:
        h.append('<ul>' + "".join(f'<li>{sonuc_satiri(m)}</li>' for m in reversed(sonuclar[:-1])) + '</ul>')
    else:
        h.append('<p>Önceki maç bulunamadı.</p>')

    h.append('<p style="text-align:center;color:#777">Manşet TV &bull; Altyapı Voleybolunun Sesi</p></div>')
    return "".join(h)

def publish_page(title, slug, html):
    base = WP_URL.split("/wp-json")[0].rstrip("/")
    headers = wp_headers()
    r = requests.get(f"{base}/?rest_route=/wp/v2/pages&slug={slug}", headers=headers, timeout=30)
    data = r.json() if r.headers.get("content-type","").startswith("application/json") else []
    payload = {"title":9
