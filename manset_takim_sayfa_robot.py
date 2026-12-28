"""Manset TV - Takim Sayfalari Robotu"""
import os, html, datetime, requests, base64
from zoneinfo import ZoneInfo

TR = ZoneInfo("Europe/Istanbul")
WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
【entity-TVF¦canonical_name=TVF】 = "https://tvf.org.tr/"
SEZON = 124
GRUPLAR = [
    ("Uzman Posta Kadınlar 2. Ligi", "1. Grup", 105),
    ("Uzman Posta Kadınlar 2. Ligi", "2. Grup", 119),
    ("Uzman Posta Kadınlar 2. Ligi", "3. Grup", 120),
    ("Uzman Posta Kadınlar 2. Ligi", "4. Grup", 121),
    ("Erkekler 2. Ligi", "2. Grup", 111),
]
GUNLER = ["Pazartesi","Salı","Çarşamba","Perşembe","Cuma","Cumartesi","Pazar"]
AYLAR = ["Ocak","Şubat","Mart","Nisan","Mayıs","Haziran","Temmuz","Ağustos","Eylül","Ekim","Kasım","Aralık"]
BASLIK = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Referer": "https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu",
}

def wp_headers():
    return {"Authorization": "Basic " + base64.b64encode(f"{WP_USER}:{WP_PASS}".encode()).decode(),
            "Content-Type": "application/json"}

def tvf_get(yol, league):
    hepsi, sayfa = [], 1
    while True:
        r = requests.get(TVF, params={"rest_route": f"/sportspress/v2/{yol}",
                                      "season": SEZON, "league": league,
                                      "per_page": 50, "page": sayfa},
                         headers=BASLIK, timeout=60)
        print(" TVF", yol, league, "sayfa", sayfa, "durum", r.status_code)
        if r.status_code != 200:
            print("  cevap:", r.text[:300])
            break
        try:
            veri = r.json()
        except Exception:
            print("  JSON degil, gelen:", r.text[:300])
            break
        if not veri:
            break
        hepsi.extend(veri)
        if len(veri) < 50:
            break
        sayfa += 1
    return hepsi

def takim_adi(t):
    return html.unescape((t.get("title") or {}).get("rendered", "")).strip()

def takim_detay(tid):
    try:
        r = requests.get(TVF, params={"rest_route": f"/sportspress/v2/teams/{tid}", "_embed": "1"},
                         headers=BASLIK, timeout=30)
        if r.status_code != 200:
            return "", ""
        d = r.json()
        medya = ((d.get("_embedded") or {}).get("wp:featuredmedia") or [{}])[0]
        return takim_adi(d), medya.get("source_url", "") or ""
    except Exception as e:
        print("Takim detayi alinamadi:", tid, e)
        return "", ""

def mac_satiri(m):
    tarih = datetime.datetime.fromisoformat(m["date"])
    tarih_txt = f"{tarih.day} {AYLAR[tarih.month-1]} {GUNLER[tarih.weekday()]} {tarih:%H:%M}"
    ev_id, dep_id = (m.get("teams") or [None, None])[:2]
    sonuclar = m.get("results") or {}
    ev_main = (sonuclar.get(str(ev_id)) or {}).get("main", "") if ev_id else ""
    dep_main = (sonuclar.get(str(dep_id)) or {}).get("main", "") if dep_id else ""
    return tarih, tarih_txt, ev_id, dep_id, ev_main, dep_main

def sayfa_html(lig, grup, ad, logo, sira, veri, maclar, adlar, takim_id):
    logo_html = (f'<img src="{html.escape(logo)}" style="width:110px;height:110px;'
                 f'object-fit:contain;background:#fff;border-radius:50%;padding:8px">') if logo else ""
    def kutu(deger, etiket, turuncu=False):
        stil = "background:#f26522;color:#fff" if turuncu else "background:#f4f4f4"
        return (f'<div style="flex:1;{stil};padding:14px">'
                f'<div style="font-size:26px;font-weight:bold">{deger}</div><div>{etiket}</div></div>')
    bugun = datetime.datetime.now(TR).replace(tzinfo=None)
    oynanan, gelecek = [], []
    for m in maclar:
        if takim_id not in (m.get("teams") or []):
            continue
        tarih, tarih_txt, ev_id, dep_id, ev_main, dep_main = mac_satiri(m)
        ev_ad, dep_ad = adlar.get(ev_id, "?"), adlar.get(dep_id, "?")
        if ev_main != "" and dep_main != "":
            oynanan.append((tarih, f"<strong>{html.escape(ev_ad)} {ev_main} - {dep_main} "
                                   f"{html.escape(dep_ad)}</strong><br>{tarih_txt}"))
        elif tarih >= bugun:
            gelecek.append((tarih, f"<strong>{html.escape(ev_ad)} - {html.escape(dep_ad)}</strong><br>{tarih_txt}"))
    oynanan.sort(reverse=True)
    gelecek.sort()
    son = oynanan[0][1] if oynanan else "Henüz maç oynanmadı"
    siradaki = gelecek[0][1] if gelecek else "Fikstür belli değil"
    oncekiler = "<br><br>".join(x[1] for x in oynanan[1:6]) or "Önceki maç yok"
    return f"""<div style="max-width:800px;margin:0 auto;font-family:Arial,sans-serif">
  <div style="background:#111;color:#fff;padding:24px;text-align:center;border-bottom:6px solid #f26522">
    {logo_html}
    <div style="font-size:28px;font-weight:bold;margin-top:10px">{html.escape(ad.upper())}</div>
    <div style="color:#f26522;font-weight:bold;margin-top:6px">{html.escape(lig.upper())} • {html.escape(grup.upper())}</div>
  </div>
  <div style="display:flex;gap:12px;margin:16px 0;text-align:center">
    {kutu(str(sira)+".","SIRA")}{kutu(veri.get("p","-"),"MAÇ")}{kutu(veri.get("w","-"),"GALİBİYET")}{kutu(veri.get("l","-"),"MAĞLUBİYET")}{kutu(veri.get("pts","-"),"PUAN",True)}
  </div>
  <h3 style="border-left:6px solid #f26522;padding-left:10px">SON MAÇ</h3>
  <p style="background:#f4f4f4;padding:14px">{son}</p>
  <h3 style="border-left:6px solid #f26522;padding-left:10px">SIRADAKİ MAÇ</h3>
  <p style="background:#f4f4f4;padding:14px">{siradaki}</p>
  <h3 style="border-left:6px solid #f26522;padding-left:10px">ÖNCEKİ MAÇLAR</h3>
  <p style="background:#f4f4f4;padding:14px">{oncekiler}</p>
  <p><em>Kaynak: 【entity-Türkiye Voleybol Federasyonu¦canonical_name=Türkiye Voleybol Federasyonu】</em></p>
</div>"""

def sayfa_yaz(baslik, slug, icerik):
    r = requests.get(f"{WP_URL}/?rest_route=/wp/v2/pages",
                     params={"slug": slug, "status": "publish,draft"},
                     headers=wp_headers(), timeout=30)
    mevcut = r.json() if r.status_code == 200 else []
    payload = {"title": baslik, "slug": slug, "content": icerik, "status": "publish"}
    if mevcut:
        pid = mevcut[0]["id"]
        r = requests.post(f"{WP_URL}/?rest_route=/wp/v2/pages/{pid}",
                          json=payload, headers=wp_headers(), timeout=30)
        print("GUNCELLENDI:", baslik, r.status_code)
    else:
        r = requests.post(f"{WP_URL}/?rest_route=/wp/v2/pages",
                          json=payload, headers=wp_headers(), timeout=30)
        print("OLUSTURULDU:", baslik, r.status_code)

def main():
    takimlar_sayfasi = ['<div style="max-width:800px;margin:0 auto;font-family:Arial,sans-serif">']
    for lig, grup, league in GRUPLAR:
        puan = tvf_get("standings", league)
        maclar = tvf_get("events", league)
        print(lig, grup, "| puan kaydi:", len(puan), "| mac:", len(maclar))
        if not puan:
            continue
        tablo = puan[0]
        takimlar = tablo.get("teams") or []
        veriler = tablo.get("data") or {}
        adlar, logolar = {}, {}
        for tid in {t for m in maclar for t in (m.get("teams") or [])} | {t["id"] for t in takimlar}:
            ad, logo = takim_detay(tid)
            if ad:
                adlar[tid] = ad
            if logo:
                logolar[tid] = logo
        takimlar_sayfasi.append(
            f'<h3 style="background:#111;color:#fff;padding:12px;border-bottom:4px solid #f26522">'
            f'{html.escape(lig.upper())} • {html.escape(grup.upper())}</h3>')
        for sira, takim in enumerate(takimlar, 1):
            ad = adlar.get(takim["id"]) or takim_adi(takim)
            veri = veriler.get(str(takim["id"])) or {}
            icerik = sayfa_html(lig, grup, ad, logolar.get(takim["id"], ""),
                                sira, veri, maclar, adlar, takim["id"])
            sayfa_yaz(ad, f"takim-{takim['id']}", icerik)
            logo = logolar.get(takim["id"], "")
            logo_html = (f'<img src="{html.escape(logo)}" style="width:36px;height:36px;'
                         f'object-fit:contain;vertical-align:middle;margin-right:10px">') if logo else ""
            takimlar_sayfasi.append(
                f'<p style="background:#f4f4f4;padding:10px;margin:6px 0">'
                f'<a href="{WP_URL}/takim-{takim["id"]}/" style="text-decoration:none;color:#111">'
                f'{logo_html}<strong>{sira}. {html.escape(ad)}</strong> — {veri.get("pts","-")} puan</a></p>')
    takimlar_sayfasi.append("</div>")
    sayfa_yaz("Takımlar", "takimlar", "\n".join(takimlar_sayfasi))

if __name__ == "__main__":
    main()
