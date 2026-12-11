import requests
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

WP_URL = "https://mansett-tv.com.tr/?rest_route=/manset/v1/puan-durumu"
KEY = "manset2026"

def tablo_parse(html):
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        return ""
    rows = table.find_all("tr")
    h = '<table style="width:100%;border-collapse:collapse;font-size:13px;background:#fff;">'
    h += '<tr style="background:#E85D04;color:#fff;"><th style="padding:6px;text-align:left;">#</th><th style="padding:6px;text-align:left;">Takım</th><th style="padding:6px;">O</th><th style="padding:6px;">G</th><th style="padding:6px;">M</th><th style="padding:6px;">P</th></tr>'
    cnt = 0
    for tr in rows[1:]:
        tds = [c.get_text(strip=True) for c in tr.find_all(["td","th"])]
        if len(tds) < 6:
            continue
        h += f'<tr style="border-bottom:1px solid #eee;"><td style="padding:6px;">{tds[0]}</td><td style="padding:6px;font-weight:600;">{tds[1]}</td><td style="padding:6px;text-align:center;">{tds[2]}</td><td style="padding:6px;text-align:center;">{tds[3]}</td><td style="padding:6px;text-align:center;">{tds[4]}</td><td style="padding:6px;text-align:center;font-weight:700;">{tds[5]}</td></tr>'
        cnt += 1
    h += '</table>'
    return h if cnt > 0 else ""

def gruplari_cek(url, max_grup):
    gruplar = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(url, timeout=60000)
        pg.wait_for_timeout(4000)
        t = tablo_parse(pg.content())
        if t:
            gruplar.append(t)
            print("Grup 1 alindi")
        for gi in range(2, max_grup + 1):
            try:
                pg.wait_for_timeout(2500)
                sel = pg.locator("select:has(option[value='2'])").first
                if sel.count() == 0:
                    sel = pg.locator("select").first
                sel.select_option(str(gi), timeout=5000)
                pg.wait_for_timeout(2500)
                t2 = tablo_parse(pg.content())
                if t2 and t2 not in gruplar:
                    gruplar.append(t2)
                    print(f"Grup {gi} alindi")
                else:
                    print(f"Grup {gi} yok, duruldu")
                    break
            except Exception as e:
                print(f"Grup {gi} yok, bitti")
                break
        b.close()
    return gruplar

def cinsiyet_blogu(prefix, lst, baslik):
    # Kadınlar altında 1 kutu, Erkekler altında 1 kutu
    h = f'<div style="margin:10px 0;"><div style="background:#E85D04;color:#fff;padding:8px;font-weight:700;">{baslik}</div>'
    h += f'<select style="width:100%;padding:10px;margin:6px 0;font-weight:700;font-size:14px;border:1px solid #ddd;background:#fff;cursor:pointer;" onchange="'
    for i in range(len(lst)):
        h += f'document.getElementById(\'{prefix}-{i}\').style.display=(this.value==\'{i}\'?\'block\':\'none\');'
    h += '">'
    for i in range(len(lst)):
        h += f'<option value="{i}">{i+1}. Grup</option>'
    h += '</select>'
    for i, t in enumerate(lst):
        disp = 'block' if i == 0 else 'none'
        h += f'<div id="{prefix}-{i}" style="display:{disp};">{t}</div>'
    h += '</div>'
    return h

def main():
    kadin = gruplari_cek("https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu", 16)
    erkek = gruplari_cek("https://tvf.org.tr/lig/erkekler-2-ligi?sekme=puan-durumu", 8)
    print("Kadin grup:", len(kadin), "Erkek grup:", len(erkek))
    if not kadin and not erkek:
        return
    full = '<div id="mpd2lig">'
    full += cinsiyet_blogu("mpd-k", kadin, "Kadınlar")
    full += cinsiyet_blogu("mpd-e", erkek, "Erkekler")
    full += '</div>'
    res = requests.post(WP_URL, data={"key": KEY, "tip": "2lig", "html": full}, timeout=30)
    print("WP cevap:", res.status_code, res.text[:300])

if __name__ == "__main__":
    main()
