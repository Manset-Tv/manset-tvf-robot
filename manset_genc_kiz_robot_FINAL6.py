"""
Manşet TV - Genç Kızlar Günlük Fikstür Robotu - TEMİZ VERSİYON
Sadece HAFTA sayfası. Her gün o günün maçlarını siteden çeker, 09:00'a zamanlar.
"""
import os, re, io, pathlib, datetime, requests, base64
from zoneinfo import ZoneInfo
import openpyxl

TR = ZoneInfo("Europe/Istanbul")
WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "")
WP_COVER_ID = os.environ.get("WP_COVER_ID_GENC_KIZ", os.environ.get("WP_COVER_ID", "146"))
WP_CATEGORY_ID = os.environ.get("WP_CATEGORY_GENC_KIZ", "")
EXCEL_PAGE_URL = os.environ.get("EXCEL_PAGE_URL", "https://istanbul.voleyboliltemsilciligi.com/DokumanSunum/TWHDpyBQcm9ncmFtxLE%3d")
TARGET_DATE_STR = os.environ.get("TARGET_DATE", "")

KIZ_KATEGORILERI = [
    ("GKSL", "Genç Kız Süper Lig"),
    ("YKSL", "Yıldız Kız Süper Lig"),
    ("KKSL", "Küçük Kız Süper Lig"),
    ("MKSL", "Midi Kız Süper Lig"),
    ("GK1L", "Genç Kız 1. Lig (İstanbul Ligi)"),
    ("YK1L", "Yıldız Kız 1. Lig"),
    ("KK1L", "Küçük Kız 1. Lig"),
    ("MK1L", "Midi Kız 1. Lig"),
    ("GK2L", "Genç Kız 2. Lig (Gelişim Ligi)"),
    ("YK2L", "Yıldız Kız 2. Lig"),
    ("KK2L", "Küçük Kız 2. Lig"),
    ("MK2L", "Midi Kız 2. Lig"),
]
CODE_TO_NAME = {c: n for c, n in KIZ_KATEGORILERI}
LONG_TO_CODE = {
    "GENÇ KIZ SÜPER": "GKSL", "GENC KIZ SUPER": "GKSL",
    "YILDIZ KIZ SÜPER": "YKSL", "YILDIZ KIZ SUPER": "YKSL",
    "KÜÇÜK KIZ SÜPER": "KKSL", "KUCUK KIZ SUPER": "KKSL",
    "MİDİ KIZ SÜPER": "MKSL", "MIDI KIZ SUPER": "MKSL",
    "GENÇ KIZ 1": "GK1L", "YILDIZ KIZ 1": "YK1L",
    "KÜÇÜK KIZ 1": "KK1L", "MİDİ KIZ 1": "MK1L",
    "GENÇ KIZ 2": "GK2L", "YILDIZ KIZ 2": "YK2L",
    "KÜÇÜK KIZ 2": "KK2L", "MİDİ KIZ 2": "MK2L",
}

def norm(s):
    if s is None: return ""
    return re.sub(r"\s+", " ", str(s).strip().upper().replace("İ","I").replace("ı","I").replace("Ğ","G").replace("Ü","U").replace("Ş","S").replace("Ö","O").replace("Ç","C"))

def parse_turkish_date(text):
    if not text: return None
    m = re.search(r"(\d{1,2})\s+([A-Za-zÇçĞğİıÖöŞşÜü]+)\s+(\d{4})", str(text))
    if not m: return None
    gun, ay_ad, yil = int(m.group(1)), m.group(2).upper(), int(m.group(3))
    ay_ad = ay_ad.replace("İ","I").replace("ı","I").replace("Ğ","G").replace("Ü","U").replace("Ş","S").replace("Ö","O").replace("Ç","C")
    ay_map = {"OCAK":1,"SUBAT":2,"MART":3,"NISAN":4,"MAYIS":5,"HAZIRAN":6,"TEMMUZ":7,"AGUSTOS":8,"EYLUL":9,"EKIM":10,"KASIM":11,"ARALIK":12}
    if ay_ad not in ay_map: return None
    return datetime.date(yil, ay_map[ay_ad], gun)

def download_excel():
    from playwright.sync_api import sync_playwright
    print("Playwright tarayıcı açılıyor...")
    captured = {"data": None, "url": None}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(accept_downloads=True, user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")
        page = ctx.new_page()
        # Ağdan gelen her cevabı dinle - Excel gelirse yakala
        def on_response(resp):
            try:
                ct = resp.headers.get("content-type","")
                url = resp.url
                if "spreadsheet" in ct or "excel" in ct or "octet-stream" in ct or ".xlsx" in url or "Dokuman" in url:
                    print(f"AĞ CEVABI: {url} | {ct} | {resp.status}")
                    try:
                        body = resp.body()
                        if len(body) > 100 and body[:2] == b"PK":
                            print(f"EXCEL AĞDAN YAKALANDI: {url} boyut {len(body)}")
                            captured["data"] = body
                            captured["url"] = url
                    except Exception as e:
                        print(f"Cevap okunamadi: {e}")
            except: pass
        page.on("response", on_response)
        # Download olayını da dinle
        def on_download(dl):
            try:
                print(f"DOWNLOAD OLAYI: {dl.suggested_filename}")
                data = pathlib.Path(dl.path()).read_bytes()
                if len(data) > 100 and data[:2] == b"PK":
                    captured["data"] = data
                    captured["url"] = dl.url
            except Exception as e:
                print(f"Download okunamadi: {e}")
        page.on("download", on_download)
        print(f"Site açılıyor: {EXCEL_PAGE_URL}")
        page.goto(EXCEL_PAGE_URL, timeout=60000)
        page.wait_for_timeout(3000)
        # Kartın İÇİNDEKİ gerçek butonu bul
        try:
            info = page.evaluate("""() => {
                const out = [];
                const lists = Array.from(document.querySelectorAll('.dokuman-list, .dokuman-box'));
                out.push('dokuman-list sayisi: ' + lists.length);
                lists.forEach((lst, i) => {
                    const t = (lst.textContent||'');
                    if (t.includes('14 HAFTA')) {
                        out.push('--- 14 HAFTA iceren liste #' + i + ' ---');
                        // içindeki tüm tıklanabilirler
                        const clickables = lst.querySelectorAll('a, button, input, [onclick], [data-target], [data-href], [href]');
                        clickables.forEach((c, j) => {
                            let attrs = {};
                            for (let a of c.attributes) attrs[a.name] = a.value;
                            out.push('TIKLANABILIR #' + j + ' tag=' + c.tagName + ' attrs=' + JSON.stringify(attrs) + ' text=' + (c.textContent||'').slice(0,80));
                        });
                        out.push('LISTENIN TAM HTML (ilk 3000): ' + lst.outerHTML.slice(0,3000));
                        // sayfada xlsx geçen yerler
                        const html = document.documentElement.outerHTML;
                        let idx = html.indexOf('.xlsx');
                        out.push('sayfada .xlsx var mi: ' + (idx !== -1 ? 'EVET pos=' + idx + ' cevre=' + html.slice(Math.max(0,idx-300), idx+300) : 'HAYIR'));
                        let idx2 = html.indexOf('__doPostBack');
                        out.push('__doPostBack ornek: ' + (idx2 !== -1 ? html.slice(idx2, idx2+500) : 'yok'));
                    }
                });
                return out.join('\\n').slice(0,9000);
            }""")
            print(f"DERIN KART BILGISI:\n{info}")
        except Exception as e:
            print(f"Derin bilgi alınamadı: {e}")
        # JS dosyalarını indirip içinde Dokuman ara
        try:
            js_urls = page.evaluate("() => Array.from(document.querySelectorAll('script[src]')).map(s => s.src)")
            print(f"JS dosya sayisi: {len(js_urls)}")
            for js in js_urls[:10]:
                print(f"JS: {js}")
        except Exception as e:
            print(f"JS listesi alınamadı: {e}")
        # Tıkla
        # DOĞRU YÖNTEM: gizli dosya adından direkt URL kur
        try:
            file_info = page.evaluate("""() => {
                const lists = Array.from(document.querySelectorAll('.dokuman-list, .dokuman-box'));
                const matches = lists.filter(l => (l.textContent||'').includes('14 HAFTA'));
                if (!matches.length) return null;
                const lst = matches[0];
                const getVal = (sel) => { const el = lst.querySelector(sel); return el ? el.value : ''; };
                return { dosyaadi: getVal('input[id*="hfDosyaadi"]'), dosyayolu: getVal('input[id*="hfDosyayolu"]'), text: (lst.textContent||'').slice(0,120) };
            }""")
            print(f"DOSYA BILGISI: {file_info}")
            if file_info and file_info.get('dosyaadi'):
                base = "https://istanbul.voleyboliltemsilciligi.com"
                yol = (file_info.get('dosyayolu') or '/Uploads/Documents/Excel/').strip()
                if not yol.endswith('/'): yol += '/'
                direct_url = base + yol + file_info['dosyaadi']
                print(f"DIREKT URL: {direct_url}")
                resp = page.request.get(direct_url, timeout=60000)
                print(f"Direkt status: {resp.status}")
                body = resp.body()
                print(f"Direkt boyut: {len(body)} ilk2: {body[:2]}")
                if len(body) > 100 and body[:2] == b"PK":
                    captured["data"] = body
                    captured["url"] = direct_url
                    print("EXCEL DIREKT URLDEN ALINDI")
        except Exception as e:
            print(f"Direkt indirme hatasi: {e}")
        if not captured["data"]:
            try:
                print("Yedek: ImageButton tiklaniyor...")
                btn = page.locator('.dokuman-list:has-text("14 HAFTA") input[type="image"]').first
                with page.expect_download(timeout=30000) as dl_info:
                    btn.click(timeout=10000)
                dl = dl_info.value
                print(f"DOWNLOAD: {dl.suggested_filename}")
                data = pathlib.Path(dl.path()).read_bytes()
                if len(data) > 100 and data[:2] == b"PK":
                    captured["data"] = data
                    captured["url"] = dl.url
            except Exception as e:
                print(f"ImageButton olmadi: {e}")
        browser.close()
        if captured["data"] is not None:
            print(f"BASARILI: {captured['url']}")
            return captured["data"]
        raise RuntimeError("Excel alinamadi")

def parse_girls_for_date(xlsx_bytes, target_date):
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=True)
    ws = None
    for name in wb.sheetnames:
        if "HAFTA" in norm(name):
            ws = wb[name]
            break
    if ws is None:
        raise RuntimeError(f"HAFTA sayfasi bulunamadi. Sayfalar: {wb.sheetnames}")
    print(f"Kullanilan sayfa: {ws.title}")
    matches = []
    cur_date = None
    cur_salon = None
    for row in ws.iter_rows(values_only=True):
        a = row[0] if len(row)>0 else None
        b = row[1] if len(row)>1 else None
        c = row[2] if len(row)>2 else None
        d = row[3] if len(row)>3 else None
        e = row[4] if len(row)>4 else None
        f = row[5] if len(row)>5 else None
        if b and isinstance(b, str) and re.search(r"\d{1,2}\s+\w+\s+\d{4}", b):
            parsed = parse_turkish_date(b)
            if parsed:
                cur_date = parsed
                if f and isinstance(f, str) and len(str(f).strip())>3:
                    cur_salon = str(f).strip()
                continue
        if b is None or str(b).strip()=="":
            if f and isinstance(f, str) and len(str(f).strip())>3 and cur_date is not None:
                cur_salon = str(f).strip()
                continue
        saat_str = ""
        if a is not None:
            if hasattr(a, "strftime"):
                saat_str = a.strftime("%H:%M")
            else:
                m = re.search(r"(\d{1,2}:\d{2})", str(a))
                if m: saat_str = m.group(1)
        if not saat_str: continue
        if not b or not c: continue
        if cur_date != target_date: continue
        kod_raw = norm(d) if d else ""
        kod_clean = re.sub(r"[^A-Z0-9]", "", kod_raw)
        kod = None
        if kod_clean in CODE_TO_NAME:
            kod = kod_clean
        else:
            for long_name, cc in LONG_TO_CODE.items():
                if long_name in kod_raw:
                    kod = cc
                    break
        if not kod: continue
        grup = str(e).strip() if e else ""
        matches.append({"kod": kod, "kategori": CODE_TO_NAME[kod], "saat": saat_str, "ev": str(b).strip(), "dep": str(c).strip(), "salon": cur_salon or "", "grup": grup})
    return matches

def build_html(target_date, matches):
    gun_adlari = ["Pazartesi","Salı","Çarşamba","Perşembe","Cuma","Cumartesi","Pazar"]
    gun = gun_adlari[target_date.weekday()]
    tarih_tr = f"{target_date.day:02d}.{target_date.month:02d}.{target_date.year} {gun}"
    order = [c for c,_ in KIZ_KATEGORILERI]
    grouped = {}
    for m in matches:
        grouped.setdefault(m["kod"], []).append(m)
    html = []
    html.append(f"<p><strong>{tarih_tr} - Altyapı Kızlar Günün Maçları</strong></p>")
    html.append(f"<p>İstanbul altyapı kız kategorilerinde bugün oynanacak maçların programı aşağıda yer almaktadır.</p>")
    for kod in order:
        if kod not in grouped: continue
        ad = CODE_TO_NAME[kod]
        html.append(f"<h2>{ad}</h2>")
        lst = sorted(grouped[kod], key=lambda x: (x["salon"], x["saat"]))
        cur_salon = None
        for m in lst:
            if m["salon"] != cur_salon:
                cur_salon = m["salon"]
                html.append(f"<h3>{cur_salon}</h3>")
                html.append("<ul>")
            grup_txt = f" - {m['grup']} Grubu" if m["grup"] else ""
            html.append(f"<li><strong>{m['saat']}</strong> - {m['ev']} vs {m['dep']}{grup_txt}</li>")
        html.append("</ul>")
    html.append("<p><em>Kaynak: İstanbul Voleybol İl Temsilciliği Haftalık Maç Programı</em></p>")
    return "\n".join(html), tarih_tr

def publish_to_wp(title, html, target_date):
    if not WP_USER or not WP_APP_PASSWORD:
        print("WP bilgileri yok, WP'ye basilmadi. Baslik:", title)
        print(html[:2000])
        return None
    publish_dt = datetime.datetime.combine(target_date, datetime.time(9,0), tzinfo=TR)
    payload = {"title": title, "content": html, "status": "future", "date": publish_dt.strftime("%Y-%m-%dT%H:%M:%S"), "date_gmt": publish_dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")}
    if WP_COVER_ID:
        try: payload["featured_media"] = int(WP_COVER_ID)
        except: pass
    if WP_CATEGORY_ID:
        try: payload["categories"] = [int(WP_CATEGORY_ID)]
        except: pass
    auth = base64.b64encode(f"{WP_USER}:{WP_APP_PASSWORD}".encode()).decode()
    r = requests.post(f"{WP_URL}/wp-json/wp/v2/posts", json=payload, headers={"Authorization": f"Basic {auth}", "Content-Type":"application/json"}, timeout=30)
    print(f"WP cevap: {r.status_code}")
    if r.status_code not in (200,201):
        print(r.text[:2000])
        raise RuntimeError(f"WP'ye basilamadi: {r.status_code}")
    data = r.json()
    print(f"Yayinlandi / Zamanlandi: {data.get('link')} id={data.get('id')}")
    return data

def main():
    if TARGET_DATE_STR:
        dd, mm, yy = TARGET_DATE_STR.split(".")
        target = datetime.date(int(yy), int(mm), int(dd))
    else:
        target = datetime.datetime.now(TR).date()
    print(f"Hedef gun: {target}")
    xlsx = download_excel()
    matches = parse_girls_for_date(xlsx, target)
    print(f"Bulunan kiz maci: {len(matches)}")
    if not matches:
        print("Bugun kiz kategorilerinde mac yok, haber basilmedi.")
        return
    html, tarih_tr = build_html(target, matches)
    title = f"{tarih_tr} - Altyapı Kızlar Günün Maçları"
    publish_to_wp(title, html, target)

if __name__ == "__main__":
    main()
