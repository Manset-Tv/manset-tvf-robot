"""Manset TV - Kizlar Gunluk Robotu - BASLIK + KAPAK DUZELTME"""
import os, re, io, datetime, requests, base64
from zoneinfo import ZoneInfo
import openpyxl
TR = ZoneInfo("Europe/Istanbul")
WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "")
WP_COVER_ID = os.environ.get("WP_COVER_ID_KIZ_PROGRAM", "495")
WP_CATEGORY_ID = os.environ.get("WP_CATEGORY_GENC_KIZ", "7")
EXCEL_PAGE_URL = os.environ.get("EXCEL_PAGE_URL", "https://istanbul.voleyboliltemsilciligi.com/DokumanSunum/TWHDpyBQcm9ncmFtxLE%3d")
TARGET_DATE_STR = os.environ.get("TARGET_DATE", "")
KIZ = [("GKSL","Genc Kiz Super Lig"),("YKSL","Yildiz Kiz Super Lig"),("KKSL","Kucuk Kiz Super Lig"),("MDKSL","Midi Kiz Super Lig"),("GK1L","Genc Kiz 1. Lig"),("YK1L","Yildiz Kiz 1. Lig"),("KK1L","Kucuk Kiz 1. Lig"),("MDK1L","Midi Kiz 1. Lig"),("GK2L","Genc Kiz 2. Lig"),("YK2L","Yildiz Kiz 2. Lig"),("KK2L","Kucuk Kiz 2. Lig"),("MDK2L","Midi Kiz 2. Lig")]
CODE_TO_NAME = dict(KIZ)
LONG = {"GENC KIZ SUPER":"GKSL","YILDIZ KIZ SUPER":"YKSL","KUCUK KIZ SUPER":"KKSL","MIDI KIZ SUPER":"MDKSL","GENC KIZ 1":"GK1L","YILDIZ KIZ 1":"YK1L","KUCUK KIZ 1":"KK1L","MIDI KIZ 1":"MDK1L","GENC KIZ 2":"GK2L","YILDIZ KIZ 2":"YK2L","KUCUK KIZ 2":"KK2L","MIDI KIZ 2":"MDK2L"}
ALIAS = {"MKSL":"MDKSL","MK1L":"MDK1L","MK2L":"MDK2L"}
def norm(s):
    if s is None: return ""
    return re.sub(r"\s+"," ",str(s).strip().upper().replace("İ","I").replace("ı","I").replace("Ğ","G").replace("Ü","U").replace("Ş","S").replace("Ö","O").replace("Ç","C"))
def clean_title(t):
    t = (t or "").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", t).strip()
def parse_turkish_date(text):
    if not text: return None
    m = re.search(r"(\d{1,2})\s+([A-Za-zÇçĞğİıÖöŞşÜü]+)\s+(\d{4})", str(text))
    if not m: return None
    gun, ay, yil = int(m.group(1)), m.group(2).upper().replace("İ","I").replace("ı","I").replace("Ğ","G").replace("Ü","U").replace("Ş","S").replace("Ö","O").replace("Ç","C"), int(m.group(3))
    mp = {"OCAK":1,"SUBAT":2,"MART":3,"NISAN":4,"MAYIS":5,"HAZIRAN":6,"TEMMUZ":7,"AGUSTOS":8,"EYLUL":9,"EKIM":10,"KASIM":11,"ARALIK":12}
    if ay not in mp: return None
    return datetime.date(yil, mp[ay], gun)
def kort_bul(row):
    for c in row:
        if c is None: continue
        m = re.search(r"KORT\s*([1-5])", norm(c))
        if m: return f"Kort {m.group(1)}"
    return ""
def salon_mu(txt):
    n = norm(txt)
    return ("SALON" in n or "KOMPLEKS" in n or "TESIS" in n or "SPOR" in n and len(txt.strip())>12)
def salon_birlestir(base, kort):
    base = (base or "").strip()
    if not kort: return base
    if "KORT" in norm(base): return base
    if not base: return kort
    return f"{base} - {kort}"
def saat_cevir(a):
    if a is None: return ""
    if hasattr(a, "strftime"):
        try: return a.strftime("%H:%M")
        except: pass
    if isinstance(a, (int, float)):
        if 0 <= a < 1:
            total = round(a*24*60)
            return f"{total//60:02d}:{total%60:02d}"
        s = str(int(a))
        if len(s)==4: return f"{s[:2]}:{s[2:]}"
        if len(s)==3: return f"0{s[0]}:{s[1:]}"
        return ""
    m = re.search(r"(\d{1,2}:\d{2})", str(a))
    if m: return m.group(1)
    m2 = re.search(r"(\d{1,2})[.,](\d{2})", str(a))
    if m2: return f"{int(m2.group(1)):02d}:{m2.group(2)}"
    return ""
def download_excel():
    from playwright.sync_api import sync_playwright
    print("Playwright aciliyor...")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(accept_downloads=True, user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")
        page = ctx.new_page()
        print(f"Site aciliyor: {EXCEL_PAGE_URL}")
        page.goto(EXCEL_PAGE_URL, timeout=60000)
        page.wait_for_timeout(3000)
        infos = page.evaluate("""() => {
            const lists = Array.from(document.querySelectorAll('.dokuman-list, .dokuman-box'));
            const matches = lists.filter(l => /\\b\\d{1,2}\\s*HAFTA\\b/i.test(l.textContent||''));
            const getVal = (lst, needle) => {
                const inputs = Array.from(lst.querySelectorAll('input'));
                const f = inputs.find(el => (el.id||'').toLowerCase().includes(needle));
                if (f) return f.value;
                const all = Array.from(document.querySelectorAll('input'));
                const f2 = all.find(el => (el.id||'').toLowerCase().includes(needle));
                return f2 ? f2.value : '';
            };
            return matches.slice(0,2).map(lst => {
                const m = (lst.textContent||'').match(/\\b\\d{1,2}\\s*HAFTA\\b/i);
                return { hafta: m ? m[0] : '', dosyaadi: getVal(lst, 'hfdosyaadi'), dosyayolu: getVal(lst, 'hfdosyayolu') };
            });
        }""")
        print(f"DOSYA BILGISI: {infos}")
        datas = []
        for info in (infos or []):
            data = None
            if info and info.get('dosyaadi'):
                yol = (info.get('dosyayolu') or '/Uploads/Documents/Excel/').strip()
                if not yol.endswith('/'): yol += '/'
                url = "https://istanbul.voleyboliltemsilciligi.com" + yol + info['dosyaadi']
                print(f"DIREKT URL: {url} hafta={info.get('hafta')}")
                try:
                    resp = page.request.get(url, timeout=60000)
                    body = resp.body()
                    print(f"Playwright direkt: status={resp.status} boyut={len(body)}")
                    if len(body) > 100 and body[:2] == b"PK": data = body
                except Exception as e:
                    print(f"Playwright direkt olmadi: {e}")
                if data is None:
                    try:
                        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
                        print(f"Requests direkt: status={r.status_code} boyut={len(r.content)}")
                        if len(r.content) > 100 and r.content[:2] == b"PK": data = r.content
                    except Exception as e:
                        print(f"Requests direkt olmadi: {e}")
            if data is not None:
                datas.append(data)
                print(f"EXCEL ALINDI hafta={info.get('hafta')} boyut={len(data)}")
        browser.close()
        if not datas:
            raise RuntimeError(f"Excel alinamadi. DOSYA BILGISI={infos}")
        print(f"TOPLAM EXCEL: {len(datas)} adet")
        return datas
def parse_one_workbook(xlsx_bytes, target_date):
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=True)
    ws = None
    for name in wb.sheetnames:
        if "HAFTA" in norm(name):
            ws = wb[name]; break
    if ws is None:
        print(f"HAFTA sayfasi bulunamadi. Sayfalar: {wb.sheetnames}")
        return []
    print(f"Kullanilan sayfa: {ws.title}")
    matches, cur_date, cur_salon = [], None, None
    for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
        a = row[0] if len(row)>0 else None; b = row[1] if len(row)>1 else None; c = row[2] if len(row)>2 else None; d = row[3] if len(row)>3 else None; e = row[4] if len(row)>4 else None; f = row[5] if len(row)>5 else None
        kort_row = kort_bul(row)
        if b and isinstance(b, str) and re.search(r"\d{1,2}\s+\w+\s+\d{4}", b):
            parsed = parse_turkish_date(b)
            if parsed:
                cur_date = parsed
                salon_text = ""
                if f and isinstance(f, str) and salon_mu(str(f)): salon_text = str(f).strip()
                else:
                    for cell in row:
                        if cell and isinstance(cell, str) and salon_mu(cell): salon_text = cell.strip(); break
                if salon_text:
                    cur_salon = salon_birlestir(salon_text, kort_row)
                    print(f"SATIR {r_idx} TARIH+SALON: {cur_date} | {cur_salon}")
                else:
                    print(f"SATIR {r_idx} TARIH: {cur_date} salon yok")
                continue
        if b is None or str(b).strip()=="":
            if f and isinstance(f, str) and salon_mu(str(f)) and cur_date is not None:
                cur_salon = salon_birlestir(str(f).strip(), kort_row)
                print(f"SATIR {r_idx} SALON: {cur_salon}")
            continue
        saat_str = saat_cevir(a)
        if not saat_str:
            print(f"SATIR {r_idx} SAAT OKUNAMADI: A={repr(a)} B={b} C={c}")
            continue
        if not b or not c: continue
        if cur_date != target_date: continue
        kod_raw = norm(d) if d else ""; kod_clean = re.sub(r"[^A-Z0-9]", "", kod_raw); kod = None
        if kod_clean in CODE_TO_NAME: kod = kod_clean
        elif kod_clean in ALIAS: kod = ALIAS[kod_clean]
        else:
            for ln, cc in LONG.items():
                if ln in kod_raw: kod = cc; break
        if not kod and "GELISIM" in kod_raw:
            if "GENC" in kod_raw: kod = "GK2L"
            elif "YILDIZ" in kod_raw: kod = "YK2L"
            elif "KUCUK" in kod_raw: kod = "KK2L"
            elif "MIDI" in kod_raw: kod = "MDK2L"
        if not kod:
            print(f"SATIR {r_idx} KOD BULUNAMADI: {d} | {b} vs {c}")
            continue
        grup = str(e).strip() if e else ""
        salon_final = salon_birlestir(cur_salon, kort_row)
        print(f"SATIR {r_idx} MAC: {kod} {saat_str} {b} vs {c} | {salon_final}")
        matches.append({"kod": kod, "kategori": CODE_TO_NAME[kod], "saat": saat_str, "ev": str(b).strip(), "dep": str(c).strip(), "salon": salon_final or "", "grup": grup})
    return matches
def parse_girls_for_date(xlsx_list, target_date):
    if isinstance(xlsx_list, (bytes, bytearray)):
        xlsx_list = [xlsx_list]
    all_matches = []
    seen = set()
    for xlsx_bytes in xlsx_list:
        for m in parse_one_workbook(xlsx_bytes, target_date):
            key = (m["kod"], m["saat"], m["ev"], m["dep"], m["salon"])
            if key in seen: continue
            seen.add(key)
            all_matches.append(m)
    return all_matches
def tr(s):
    for a, b in {"Genc":"Genç","Yildiz":"Yıldız","Kucuk":"Küçük","Kiz":"Kız","Super":"Süper","Istanbul":"İstanbul","Gelisim":"Gelişim"}.items():
        s = s.replace(a, b)
    return s    
def build_html(target_date, matches):
    gun_adlari = ["Pazartesi","Salı","Çarşamba","Perşembe","Cuma","Cumartesi","Pazar"]
    tarih_tr = f"{target_date.day:02d}.{target_date.month:02d}.{target_date.year} {gun_adlari[target_date.weekday()]}"
    tarih_kisa = f"{target_date.day:02d}.{target_date.month:02d}.{target_date.year}"
    grouped = {}
    for m in matches: grouped.setdefault(m["kod"], []).append(m)
    html = [f"<p><strong>Altyapı Kızlar - {tarih_kisa} Maç Programı</strong></p>"]
    for kod, _ in KIZ:
        if kod not in grouped: continue
        html.append(f"<h2>{tr(CODE_TO_NAME[kod])}</h2>")
        lst = sorted(grouped[kod], key=lambda x: (x["salon"], x["saat"])); cur = None
        for m in lst:
            if m["salon"] != cur:
                if cur is not None: html.append("</ul>")
                cur = m["salon"]; html.append(f"<h3>{cur}</h3>"); html.append("<ul>")
            gt = f" - {m['grup']} Grubu" if m["grup"] else ""
            html.append(f"<li><strong>{m['saat']}</strong> - {m['ev']} vs {m['dep']}{gt}</li>")
        html.append("</ul>")
    html.append("<p><em>Kaynak: İstanbul Voleybol İl Temsilciliği Haftalık Maç Programı</em></p>")
    return "\n".join(html), tarih_tr, tarih_kisa
def wp_headers():
    auth = base64.b64encode(f"{WP_USER}:{WP_APP_PASSWORD}".encode()).decode()
    return {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
def find_post(slug, titles):
    base = WP_URL.split("/wp-json")[0].rstrip("/")
    headers = wp_headers()
    # Once slug
    try:
        r = requests.get(f"{base}/?rest_route=/wp/v2/posts&slug={slug}&per_page=100&status=publish,future,draft", headers=headers, timeout=30)
        d = r.json()
        if isinstance(d, list) and len(d) > 0:
            print("Slug ile bulundu:", d[0]["id"])
            return d[0]["id"]
    except Exception as e:
        print("Slug kontrol hata:", e)
    # Sonra yeni ve eski basliklar
    for title in titles:
        try:
            q = requests.utils.quote(title)
            r = requests.get(f"{base}/?rest_route=/wp/v2/posts&search={q}&per_page=100&status=publish,future,draft", headers=headers, timeout=30)
            d = r.json()
            if isinstance(d, list):
                for p in d:
                    t = p.get("title", {}).get("rendered", "")
                    if clean_title(t) == clean_title(title):
                        print("Baslik ile bulundu:", p["id"], t)
                        return p["id"]
        except Exception as e:
            print("Baslik kontrol hata:", e)
    return None
def publish_to_wp(title, slug, old_title, html, target_date):
    print("Kapak ID:", WP_COVER_ID)
    if not WP_USER or not WP_APP_PASSWORD:
        print("WP bilgileri yok, basilmadi:", title); print(html[:2000]); return None
    today = datetime.datetime.now(TR).date()
    dt = datetime.datetime.combine(target_date, datetime.time(9,0), tzinfo=TR)
    status = "future" if target_date > today else "publish"
    payload = {"title": title, "slug": slug, "content": html, "status": status}
    if status == "future":
        payload["date"] = dt.strftime("%Y-%m-%dT%H:%M:%S")
        payload["date_gmt"] = dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    if WP_COVER_ID:
        try: payload["featured_media"] = int(WP_COVER_ID)
        except: pass
    if WP_CATEGORY_ID:
        try: payload["categories"] = [int(WP_CATEGORY_ID)]
        except: pass
    headers = wp_headers()
    base = WP_URL.split("/wp-json")[0].rstrip("/")
    pid = find_post(slug, [title, old_title])
    if pid:
        ep = f"{base}/?rest_route=/wp/v2/posts/{pid}"
        r = requests.post(ep, json=payload, headers=headers, timeout=30)
        print(f"WP GUNCELLE: {r.status_code} ID: {pid}")
    else:
        ep = f"{base}/?rest_route=/wp/v2/posts"
        r = requests.post(ep, json=payload, headers=headers, timeout=30)
        print(f"WP POST: {r.status_code}")
    if r.status_code not in (200,201):
        print(r.text[:2000]); raise RuntimeError(f"WP'ye basilamadi: {r.status_code}")
    data = r.json(); print(f"Yayinlandi: {data.get('link')} id={data.get('id')}"); return data
def main():
    if TARGET_DATE_STR:
        dd, mm, yy = TARGET_DATE_STR.split("."); target = datetime.date(int(yy), int(mm), int(dd))
    else: target = datetime.datetime.now(TR).date()
    print(f"Hedef gun: {target}")
    xlsx = download_excel()
    matches = parse_girls_for_date(xlsx, target)
    print(f"Bulunan kiz maci: {len(matches)}")
    if not matches:
        print("Bugun kiz kategorilerinde mac yok, haber basilmedi."); return
    html, tarih_tr, tarih_kisa = build_html(target, matches)
    title = f"Altyapı Kızlar - {tarih_kisa} Maç Programı"
    slug = "altyapi-kizlar-" + tarih_kisa.replace(".", "-") + "-mac-programi"
    old_title = f"{tarih_tr} - Altyapi Kizlar Gunun Maclari"
    publish_to_wp(title, slug, old_title, html, target)
if __name__ == "__main__":
    main()
