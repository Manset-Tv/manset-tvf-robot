"""Manset TV - Altyapi Haftalik Fikstur Robotu
Her cuma 12.30 (TR) calisir. Kaynak sayfadaki EN USTTEKI (en yeni) HAFTA
Excel'ini alir, 5 ayri fikstur haberi basar. Maci olmayan ligde haber basmaz.
Ayni baslik zaten varsa tekrar basmaz.
"""
import os, re, io, html, pathlib, datetime, requests, base64
from zoneinfo import ZoneInfo
import openpyxl

TR = ZoneInfo("Europe/Istanbul")
WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
EXCEL_PAGE_URL = os.environ.get("EXCEL_PAGE_URL", "https://istanbul.voleyboliltemsilciligi.com/DokumanSunum/TWHDpyBQcm9ncmFtxLE%3d")
LOCAL_EXCEL = os.environ.get("LOCAL_EXCEL", "")
DRY_RUN = os.environ.get("DRY_RUN", "") == "1"
CATEGORY_SLUG = os.environ.get("WP_CATEGORY_SLUG", "altyapi-haberleri")

# (basliktaki lig adi, kapak id, [(kod, kategori adi), ...])
# Erkeklerde Gelisim Ligi kapagi yok: 1L + 2L tek haberde, Istanbul Ligi kapagi (704)
LIGLER = [
    ("Süper Lig Kızlar", 700, [("GKSL","Genç Kızlar Süper Lig"),("YKSL","Yıldız Kızlar Süper Lig"),("KKSL","Küçük Kızlar Süper Lig"),("MDKSL","Midi Kızlar Süper Lig")]),
    ("İstanbul Ligi Kızlar", 701, [("GK1L","Genç Kızlar İstanbul Ligi"),("YK1L","Yıldız Kızlar İstanbul Ligi"),("KK1L","Küçük Kızlar İstanbul Ligi"),("MDK1L","Midi Kızlar İstanbul Ligi")]),
    ("Gelişim Ligi Kızlar", 702, [("GK2L","Genç Kızlar Gelişim Ligi"),("YK2L","Yıldız Kızlar Gelişim Ligi"),("KK2L","Küçük Kızlar Gelişim Ligi"),("MDK2L","Midi Kızlar Gelişim Ligi")]),
    ("Süper Lig Erkekler", 703, [("GESL","Genç Erkekler Süper Lig"),("YESL","Yıldız Erkekler Süper Lig"),("KESL","Küçük Erkekler Süper Lig"),("MDESL","Midi Erkekler Süper Lig")]),
    ("İstanbul Ligi Erkekler", 704, [("GE1L","Genç Erkekler İstanbul Ligi"),("YE1L","Yıldız Erkekler İstanbul Ligi"),("KE1L","Küçük Erkekler İstanbul Ligi"),("MDE1L","Midi Erkekler İstanbul Ligi"),("GE2L","Genç Erkekler Gelişim Ligi"),("YE2L","Yıldız Erkekler Gelişim Ligi"),("KE2L","Küçük Erkekler Gelişim Ligi"),("MDE2L","Midi Erkekler Gelişim Ligi")]),
]
# Excel'de kisa yazim gelirse diye takma adlar
TAKMA = {"MKSL":"MDKSL","MK1L":"MDK1L","MK2L":"MDK2L","MESL":"MDESL","ME1L":"MDE1L","ME2L":"MDE2L"}
GUNLER = ["Pazartesi","Salı","Çarşamba","Perşembe","Cuma","Cumartesi","Pazar"]
AYLAR = ["Ocak","Şubat","Mart","Nisan","Mayıs","Haziran","Temmuz","Ağustos","Eylül","Ekim","Kasım","Aralık"]

def norm(s):
    if s is None: return ""
    return re.sub(r"\s+"," ",str(s).strip().upper().replace("İ","I").replace("ı","I").replace("Ğ","G").replace("Ü","U").replace("Ş","S").replace("Ö","O").replace("Ç","C"))

def parse_turkish_date(text):
    m = re.search(r"(\d{1,2})\s+([A-Za-zÇçĞğİıÖöŞşÜü]+)\s+(\d{4})", str(text or ""))
    if not m: return None
    ay = norm(m.group(2))
    mp = {"OCAK":1,"SUBAT":2,"MART":3,"NISAN":4,"MAYIS":5,"HAZIRAN":6,"TEMMUZ":7,"AGUSTOS":8,"EYLUL":9,"EKIM":10,"KASIM":11,"ARALIK":12}
    return datetime.date(int(m.group(3)), mp[ay], int(m.group(1))) if ay in mp else None

def parse_saat(a):
    """18:30, 18.30, 18,30, Excel saati ve Excel ondaligi (0.77) hepsini tanir."""
    if a is None: return ""
    if hasattr(a, "strftime"): return a.strftime("%H:%M")
    if isinstance(a, (int, float)) and 0 < a < 1:  # Excel saat ondaligi
        dk = round(a * 24 * 60)
        return f"{dk//60:02d}:{dk%60:02d}"
    m = re.search(r"(\d{1,2})[:.,](\d{2})", str(a))
    if not m: return ""
    saat, dakika = int(m.group(1)), int(m.group(2))
    if saat > 23 or dakika > 59: return ""
    return f"{saat:02d}:{dakika:02d}"

def kort_bul(*hucreler):
    """Hucrelerde Kort 1 / KORT2 / Kort-3 gibi yazim varsa 'Kort 1' dondurur."""
    for h in hucreler:
        m = re.search(r"KORT\s*[-.]?\s*(\d+)", norm(h))
        if m: return f"Kort {m.group(1)}"
    return ""

def salon_birlestir(salon, kort):
    salon = re.sub(r"\s*[-/]?\s*KORT\s*[-.]?\s*\d+\s*$", "", str(salon or "").strip(), flags=re.I).strip(" -/")
    if salon and kort: return f"{salon} - {kort}"
    return salon or kort

def download_excel():
    if LOCAL_EXCEL:
        with open(LOCAL_EXCEL,"rb") as f: return f.read()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(accept_downloads=True, user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")
        page = ctx.new_page()
        page.goto(EXCEL_PAGE_URL, timeout=60000)
        page.wait_for_timeout(3000)
        info = page.evaluate("""() => {
            const lists = Array.from(document.querySelectorAll('.dokuman-list, .dokuman-box'));
            const matches = lists.filter(l => /\\b\\d{1,2}\\s*HAFTA\\b/i.test(l.textContent||''));
            if (!matches.length) return null;
            const lst = matches[0];  // en ustteki = en yeni hafta
            const m = (lst.textContent||'').match(/\\b\\d{1,2}\\s*HAFTA\\b/i);
            const gv = (sel) => { const el = lst.querySelector(sel); return el ? el.value : ''; };
            const tum = Array.from(document.querySelectorAll('input[id*="hfDosyaadi"]')).map(e=>e.value).filter(v=>v);
            return { hafta: m ? m[0] : '', sira: lists.indexOf(lst), dosyaadi: gv('input[id*="hfDosyaadi"]') || tum[0] || '', dosyayolu: gv('input[id*="hfDosyayolu"]'), tumDosyalar: tum.slice(0,5) };
        }""")
        print("Secilen kart:", info)
        data = None
        if info and info.get("dosyaadi"):
            yol = (info.get("dosyayolu") or "/Uploads/Documents/Excel/").strip()
            if not yol.endswith("/"): yol += "/"
            url = "https://istanbul.voleyboliltemsilciligi.com" + yol + info["dosyaadi"]
            resp = page.request.get(url, timeout=60000)
            body = resp.body()
            print("Direkt indirme:", resp.status, len(body))
            if len(body) > 100 and body[:2] == b"PK": data = body
        if data is None:
            try:
                print("Yedek: kartin indirme butonuna tiklaniyor, sira:", (info or {}).get("sira"))
                btn = page.locator('.dokuman-list, .dokuman-box').nth((info or {}).get("sira",0)).locator('input[type="image"], a, button').first
                with page.expect_download(timeout=30000) as dl_info:
                    btn.click(timeout=10000)
                dl = dl_info.value
                b = pathlib.Path(dl.path()).read_bytes()
                print("DOWNLOAD:", dl.suggested_filename, len(b))
                if len(b)>100 and b[:2]==b"PK": data=b
            except Exception as e:
                print("Yedek tiklama olmadi:", e)
        browser.close()
        if data is None: raise RuntimeError(f"Excel alinamadi. Kart: {info}")
        return data

def parse_excel(xlsx):
    wb = openpyxl.load_workbook(io.BytesIO(xlsx), data_only=True)
    ws = None
    for name in wb.sheetnames:
        if "HAFTA" in norm(name): ws = wb[name]; break
    if ws is None: raise RuntimeError(f"HAFTA sayfasi yok: {wb.sheetnames}")
    m = re.search(r"(\d{1,2})", ws.title)
    hafta = int(m.group(1)) if m else None
    print("Sayfa:", ws.title, "| Hafta:", hafta)
    maclar = []
    cur_date, cur_salon, cur_kort = None, "", ""
    for row in ws.iter_rows(values_only=True):
        a,b,c,d,e,f = (list(row)+[None]*6)[:6]
        if b and isinstance(b,str) and parse_turkish_date(b):
            cur_date = parse_turkish_date(b)
            cur_kort = kort_bul(f, b)
            if f and len(str(f).strip())>3: cur_salon = str(f).strip()
            continue
        saat = parse_saat(a)
        if not saat or not b or not c or not cur_date:
            # Mac satiri degil ama Kort basligi olabilir (orn. tek basina "Kort 2")
            k = kort_bul(a, b, c, e, f)
            if k and not saat: cur_kort = k
            continue
        kod = re.sub(r"[^A-Z0-9]","",norm(d))
        kod = TAKMA.get(kod, kod)
        # Mac satirinda salon/kort bilgisi varsa guncelle
        satir_kort = kort_bul(f, e)
        if satir_kort: cur_kort = satir_kort
        if f and len(str(f).strip())>3 and "KORT" not in norm(f):
            cur_salon = str(f).strip()
        grup = str(e).strip() if e and "KORT" not in norm(e) else ""
        maclar.append({"kod":kod,"tarih":cur_date,"saat":saat,"ev":str(b).strip(),"dep":str(c).strip(),
                       "salon":salon_birlestir(cur_salon, cur_kort),"grup":grup})
    return hafta, maclar

def build_html(lig_adi, hafta, kategoriler, maclar):
    parcalar = [f"<p>İstanbul altyapı voleybolunda {hafta}. hafta programı belli oldu. {lig_adi} kategorilerinde haftanın maçları şöyle:</p>"]
    for kod, kat_adi in kategoriler:
        lst = sorted([x for x in maclar if x["kod"]==kod], key=lambda x:(x["tarih"],x["saat"],x["salon"]))
        if not lst: continue
        parcalar.append(f"<h2>{html.escape(kat_adi)} Maçları</h2>")
        for x in lst:
            tarih = f"{x['tarih'].day} {AYLAR[x['tarih'].month-1]} {GUNLER[x['tarih'].weekday()]}"
            grup = f" ({html.escape(x['grup'])} Grubu)" if x["grup"] else ""
            parcalar.append(f"<p><strong>{tarih} - {x['saat']}</strong><br>{html.escape(x['ev'])} - {html.escape(x['dep'])}{grup}<br>{html.escape(x['salon'])}</p>")
    parcalar.append("<p><em>Kaynak: İstanbul Voleybol İl Temsilciliği Haftalık Maç Programı</em></p>")
    return "\n".join(parcalar)

def wp_headers():
    return {"Authorization":"Basic "+base64.b64encode(f"{WP_USER}:{WP_PASS}".encode()).decode(),"Content-Type":"application/json"}

def kategori_id():
    try:
        r = requests.get(f"{WP_URL}/?rest_route=/wp/v2/categories", params={"slug":CATEGORY_SLUG}, headers=wp_headers(), timeout=30)
        d = r.json()
        if isinstance(d,list) and d: return d[0]["id"]
    except Exception as ex: print("Kategori bulunamadi:", ex)
    return None

def zaten_var(baslik):
    try:
        r = requests.get(f"{WP_URL}/?rest_route=/wp/v2/posts", params={"search":baslik,"per_page":20,"status":"publish,future,draft"}, headers=wp_headers(), timeout=30)
        for p in r.json():
            t = re.sub(r"<[^>]+>","",p.get("title",{}).get("rendered","")).strip()
            if t == baslik: return True
    except Exception as ex: print("Kontrol hatasi:", ex)
    return False

def main():
    hafta, maclar = parse_excel(download_excel())
    print("Toplam satir:", len(maclar))
    cat = None if DRY_RUN else kategori_id()
    print("Kategori:", CATEGORY_SLUG, cat)
    for lig_adi, kapak, kategoriler in LIGLER:
        kodlar = {k for k,_ in kategoriler}
        lst = [x for x in maclar if x["kod"] in kodlar]
        baslik = f"{lig_adi}: Altyapılarda {hafta}. Hafta Fikstürü belli oldu"
        if not lst:
            print("MAC YOK, basilmadi:", baslik); continue
        icerik = build_html(lig_adi, hafta, kategoriler, maclar)
        print(f"{baslik} | {len(lst)} mac | kapak {kapak}")
        if DRY_RUN:
            print(icerik[:600]); continue
        if zaten_var(baslik):
            print("ZATEN VAR, atlandi:", baslik); continue
        payload = {"title":baslik,"content":icerik,"status":"publish","featured_media":kapak}
        if cat: payload["categories"] = [cat]
        r = requests.post(f"{WP_URL}/?rest_route=/wp/v2/posts", json=payload, headers=wp_headers(), timeout=30)
        print("WP cevap:", r.status_code, r.text[:300] if r.status_code not in (200,201) else r.json().get("link"))

if __name__ == "__main__":
    main()
