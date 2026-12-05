"""Manset TV - Erkekler Gunluk Robotu - KIZLARLA AYNI MANTIK"""
import os, re, io, pathlib, datetime, requests, base64
from zoneinfo import ZoneInfo
import openpyxl
TR = ZoneInfo("Europe/Istanbul")
WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "")
WP_COVER_ID = os.environ.get("WP_COVER_ID_ERKEK") or "58"
WP_CATEGORY_ID = os.environ.get("WP_CATEGORY_ERKEK", "")
EXCEL_PAGE_URL = os.environ.get("EXCEL_PAGE_URL", "https://istanbul.voleyboliltemsilciligi.com/DokumanSunum/TWHDpyBQcm9ncmFtxLE%3d")
TARGET_DATE_STR = os.environ.get("TARGET_DATE", "")
ERKEK = [("GESL","Genc Erkek Super Lig"),("YESL","Yildiz Erkek Super Lig"),("KESL","Kucuk Erkek Super Lig"),("MDESL","Midi Erkek Super Lig"),("GE1L","Genc Erkek 1. Lig"),("YE1L","Yildiz Erkek 1. Lig"),("KE1L","Kucuk Erkek 1. Lig"),("MDE1L","Midi Erkek 1. Lig"),("GE2L","Genc Erkek 2. Lig"),("YE2L","Yildiz Erkek 2. Lig"),("KE2L","Kucuk Erkek 2. Lig"),("MDE2L","Midi Erkek 2. Lig")]
CODE_TO_NAME = dict(ERKEK)
LONG = {"GENC ERKEK SUPER":"GESL","YILDIZ ERKEK SUPER":"YESL","KUCUK ERKEK SUPER":"KESL","MIDI ERKEK SUPER":"MDESL","GENC ERKEK 1":"GE1L","YILDIZ ERKEK 1":"YE1L","KUCUK ERKEK 1":"KE1L","MIDI ERKEK 1":"MDE1L","GENC ERKEK 2":"GE2L","YILDIZ ERKEK 2":"YE2L","KUCUK ERKEK 2":"KE2L","MIDI ERKEK 2":"MDE2L"}
ALIAS = {"MESL":"MDESL","ME1L":"MDE1L","ME2L":"MDE2L"}
def norm(s):
    if s is None: return ""
    return re.sub(r"\s+"," ",str(s).strip().upper().replace("İ","I").replace("ı","I").replace("Ğ","G").replace("Ü","U").replace("Ş","S").replace("Ö","O").replace("Ç","C"))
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
            if "GENC" in kod_raw: kod = "GE2L"
            elif "YILDIZ" in kod_raw: kod = "YE2L"
            elif "KUCUK" in kod_raw: kod = "KE2L"
            elif "MIDI" in kod_raw: kod = "MDE2L"
        if not kod:
            print(f"SATIR {r_idx} KOD BULUNAMADI: {d} | {b} vs {c}")
            continue
        grup = str(e).strip() if e else ""
        salon_final = salon_birlestir(cur_salon, kort_row)
        print(f"SATIR {r_idx} MAC: {kod} {saat_str} {b} vs {c} | {salon_final}")
        matches.append({"kod": kod, "kategori": CODE_TO_NAME[kod], "saat": saat_str, "ev": str(b).strip(), "dep": str(c).strip(), "salon": salon_final or "", "grup": grup})
    return matches
def parse_for_date(xlsx_list, target_date):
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
def build_html(target_date, matches):
    gun_adlari = ["Pazartesi","Salı","Çarşamba","Perşembe","Cuma","Cumartesi","Pazar"]
    tarih_tr = f"{target_date.day:02d}.{target_date.month:02d}.{target_date.year} {gun_adlari[target_date.weekday()]}"
    grouped = {}
    for m in matches: grouped.setdefault(m["kod"], []).append(m)
    html = [f"<p><strong>{tarih_tr} - Altyapi Erkekler Gunun Maclari</strong></p>"]
    for kod, _ in ERKEK:
        if kod not in grouped: continue
        html.append(f"<h2>{CODE_TO_NAME[kod]}</h2>")
        lst = sorted(grouped[kod], key=lambda x: (x["salon"], x["saat"])); cur = None
        for m in lst:
            if m["salon"] != cur:
                if cur is not None: html.append("</ul>")
                cur = m["salon"]; html.append(f"<h3>{cur}</h3>"); html.append("<ul>")
            gt = f" - {m['grup']} Grubu" if m["grup"] else ""
            html.append(f"<li><strong>{m['saat']}</strong> - {m['ev']} vs {m['dep']}{gt}</li>")
        html.append("</ul>")
    html.append("<p><em>Kaynak: Istanbul Voleybol Il Temsilciligi Haftalik Mac Programi</em></p>")
    return "\n".join(html), tarih_tr
def publish_to_wp(title, html, target_date):
    if not WP_USER or not WP_APP_PASSWORD:
        print("WP bilgileri yok, basilmadi:", title); print(html[:2000]); return None
    dt = datetime.datetime.combine(target_date, datetime.time(9,0), tzinfo=TR)
    payload = {"title": title, "content": html, "status": "future", "date": dt.strftime("%Y-%m-%dT%H:%M:%S"), "date_gmt": dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")}
    if WP_COVER_ID:
        try: payload["featured_media"] = int(WP_COVER_ID)
        except: pass
    if WP_CATEGORY_ID:
        try: payload["categories"] = [int(WP_CATEGORY_ID)]
        except: pass
    auth = base64.b64encode(f"{WP_USER}:{WP_APP_PASSWORD}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    base = WP_URL.split("/wp-json")[0].rstrip("/")
    endpoints = [f"{base}/?rest_route=/wp/v2/posts", f"{base}/index.php?rest_route=/wp/v2/posts", f"{base}/wp-json/wp/v2/posts"]
    r = None
    for ep in endpoints:
        print(f"WP deneniyor: {ep}")
        try:
            r = requests.post(ep, json=payload, headers=headers, timeout=30)
            print(f"WP cevap: {ep} -> {r.status_code}")
            if r.status_code in (200, 201):
                break
        except Exception as e:
            print(f"WP endpoint hatasi {ep}: {e}")
    print(f"WP cevap: {r.status_code}")
    if r.status_code not in (200,201):
        print(r.text[:2000]); raise RuntimeError(f"WP'ye basilamadi: {r.status_code}")
    data = r.json(); print(f"Yayinlandi: {data.get('link')} id={data.get('id')}"); return data
def main():
    if TARGET_DATE_STR:
        dd, mm, yy = TARGET_DATE_STR.split("."); target = datetime.date(int(yy), int(mm), int(dd))
    else: target = datetime.datetime.now(TR).date()
    print(f"Hedef gun: {target}")
    xlsx = download_excel()
    matches = parse_for_date(xlsx, target)
    print(f"Bulunan erkek maci: {len(matches)}")
    if not matches:
        print("Bugun erkek kategorilerinde mac yok, haber basilmedi."); return
    html, tarih_tr = build_html(target, matches)
    publish_to_wp(f"{tarih_tr} - Altyapi Erkekler Gunun Maclari", html, target)
if __name__ == "__main__":
    main()