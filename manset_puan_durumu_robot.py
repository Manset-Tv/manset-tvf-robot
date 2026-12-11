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

def gruplari_cek(url):
    gruplar = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.goto(url, timeout=60000)
        pg.wait_for_timeout(4000)
        # 1. Grup zaten açık
        t = tablo_parse(pg.content())
        if t:
            gruplar.append(t)
            print("Grup 1 alindi")
        # 2'den 16'ya kadar tek tek tıkla
        for gi in range(2, 17):
            try:
                # Grup kutusuna tıkla - TVF'deki kutu
                pg.locator("div").filter(has_text="Grup").first.click(timeout=5000)
                pg.wait_for_timeout(800)
                # Açılan listeden o grubu seç
                pg.get_by_text(f"Grup {gi}", exact=True).first.click(timeout=5000)
                pg.wait_for_timeout(3000)
                t2 = tablo_parse(pg.content())
                if t2 and t2 not in gruplar:
                    gruplar.append(t2)
                    print(f"Grup {gi} alindi")
                else:
                    print(f"Grup {gi} yok / tekrar, duruldu")
                    break
            except Exception as e:
                print(f"Grup {gi} gecis hatasi:", str(e)[:200])
                break
        b.close()
    return gruplar

def cinsiyet_blogu(prefix, lst):
    # Bizim sitede de TVF'deki gibi Grup kutusu
    h = f'<div><select style="width:100%;padding:8px;margin:6px 0;font-weight:700;" onchange="'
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
    kadin = gruplari_cek("https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu")
    erkek = gruplari_cek("https://tvf.org.tr/lig/erkekler-2-ligi?sekme=puan-durumu")
    print("Kadin grup:", len(kadin), "Erkek grup:", len(erkek))
    if not kadin and not erkek:
        return
    full = '<div id="mpd2lig"><div style="display:flex;gap:4px;">'
    full += '<button id="mpd-btn-k" style="flex:1;padding:8px;border:0;cursor:pointer;background:#E85D04;color:#fff;font-weight:700;" onclick="document.getElementById(\'mpd-k\').style.display=\'block\';document.getElementById(\'mpd-e\').style.display=\'none\';document.getElementById(\'mpd-btn-k\').style.background=\'#E85D04\';document.getElementById(\'mpd-btn-k\').style.color=\'#fff\';document.getElementById(\'mpd-btn-e\').style.background=\'#eee\';document.getElementById(\'mpd-btn-e\').style.color=\'#000\';">Kadınlar</button>'
    full += '<button id="mpd-btn-e" style="flex:1;padding:8px;border:0;cursor:pointer;background:#eee;color:#000;font-weight:700;" onclick="document.getElementById(\'mpd-k\').style.display=\'none\';document.getElementById(\'mpd-e\').style.display=\'block\';document.getElementById(\'mpd-btn-e\').style.background=\'#E85D04\';document.getElementById(\'mpd-btn-e\').style.color=\'#fff\';document.getElementById(\'mpd-btn-k\').style.background=\'#eee\';document.getElementById(\'mpd-btn-k\').style.color=\'#000\';">Erkekler</button>'
    full += '</div>'
    full += f'<div id="mpd-k" style="display:block;">{cinsiyet_blogu("mpd-k", kadin)}</div><div id="mpd-e" style="display:none;">{cinsiyet_blogu("mpd-e", erkek)}</div></div>'
    res = requests.post(WP_URL, data={"key": KEY, "tip": "2lig", "html": full}, timeout=30)
    print("WP cevap:", res.status_code, res.text[:300])

if __name__ == "__main__":
    main()
