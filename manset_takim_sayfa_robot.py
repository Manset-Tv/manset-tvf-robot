import datetime, re, requests
from manset_genc_kiz_robot import download_excel, parse_girls_for_date, wp_headers, WP_URL, WP_USER, WP_APP_PASSWORD, TR

PILOT_KOD = "GKSL"
PILOT_AD = "Genç Kız Süper Lig"
GUN_SAYISI = 14

def slugify(s):
    s = s.lower()
    for a, b in (("ç","c"),("ğ","g"),("ı","i"),("ö","o"),("ş","s"),("ü","u")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s

def takim_html(takim, maclar):
    bugun = datetime.datetime.now(TR).date()
    gelecek = [m for m in maclar if m["tarih"] >= bugun]
    gecmis = [m for m in maclar if m["tarih"] < bugun]
    h = []
    h.append(f'<div style="font-family:Arial,sans-serif;max-width:760px;margin:0 auto">')
    h.append(f'<div style="background:#111;color:#fff;border-radius:14px;padding:22px;text-align:center">'
             f'<div style="font-size:26px;font-weight:800">{takim}</div>'
             f'<div style="color:#ff7a00;font-weight:700;margin-top:6px">{PILOT_AD}</div></div>')
    if gelecek:
        m = gelecek[0]
        rakip = m["dep"] if m["ev"] == takim else m["ev"]
        h.append(f'<h3 style="color:#ff7a00">Sıradaki Maç</h3>')
        h.append(f'<div style="border:2px solid #ff7a00;border-radius:14px;padding:18px;text-align:center">'
                 f'<div style="font-size:20px;font-weight:800">{m["ev"]} - {m["dep"]}</div>'
                 f'<div style="margin-top:8px">{m["tarih"].strftime("%d.%m.%Y")} &bull; {m["saat"]}</div>'
                 f'<div style="color:#555;margin-top:4px">{m.get("salon","")}</div></div>')
    else:
        h.append('<p>Bu hafta planlanmış maç bulunmuyor.</p>')
    if len(gelecek) > 1:
        h.append('<h3 style="color:#ff7a00">Yaklaşan Maçlar</h3><ul>')
        for m in gelecek[1:]:
            h.append(f'<li>{m["tarih"].strftime("%d.%m.%Y")} {m["saat"]} &bull; {m["ev"]} - {m["dep"]} &bull; {m.get("salon","")}</li>')
        h.append('</ul>')
    if gecmis:
        h.append('<h3 style="color:#ff7a00">Son Maçlar</h3><ul>')
        for m in gecmis[-3:]:
            h.append(f'<li>{m["tarih"].strftime("%d.%m.%Y")} &bull; {m["ev"]} - {m["dep"]}</li>')
        h.append('</ul>')
    h.append('<p style="text-align:center;color:#777">Manşet TV &bull; Altyapı Voleybolunun Sesi</p></div>')
    return "".join(h)

def publish_page(title, slug, html):
    if not WP_USER or not WP_APP_PASSWORD:
        print("WP bilgileri yok:", title); return
    base = WP_URL.split("/wp-json")[0].rstrip("/")
    headers = wp_headers()
    r = requests.get(f"{base}/?rest_route=/wp/v2/pages&slug={slug}", headers=headers, timeout=30)
    data = r.json() if r.headers.get("content-type","").startswith("application/json") else []
    payload = {"title": title, "slug": slug, "content": html, "status": "publish"}
    if isinstance(data, list) and data:
        pid = data[0]["id"]
        r = requests.post(f"{base}/?rest_route=/wp/v2/pages/{pid}", json=payload, headers=headers, timeout=30)
        print("GUNCELLE", r.status_code, title)
    else:
        r = requests.post(f"{base}/?rest_route=/wp/v2/pages", json=payload, headers=headers, timeout=30)
        print("YENI SAYFA", r.status_code, title)
    if r.status_code not in (200, 201):
        print(r.text[:500])

def main():
    xlsx = download_excel()
    bugun = datetime.datetime.now(TR).date()
    takimlar = {}
    for i in range(GUN_SAYISI):
        gun = bugun + datetime.timedelta(days=i)
        for m in parse_girls_for_date(xlsx, gun):
            if m.get("kod") != PILOT_KOD:
                continue
            m = dict(m); m["tarih"] = gun
            for takim in (m["ev"], m["dep"]):
                takimlar.setdefault(takim, []).append(m)
    print(f"Bulunan takim: {len(takimlar)}")
    for takim, maclar in sorted(takimlar.items()):
        maclar.sort(key=lambda x: (x["tarih"], x["saat"]))
        slug = "takim-" + slugify(takim) + "-genc-kiz-super"
        publish_page(f"{takim} {PILOT_AD}", slug, takim_html(takim, maclar))

if __name__ == "__main__":
    main()
