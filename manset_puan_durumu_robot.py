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
        t = tablo_parse(pg.content())
        if t:
            gruplar.append(t)
            print("Grup 1 alindi")
        for gi in range(2, 17):
            ok = False
            for deneme in range(5):
                try:
                    # TVF yuklenirken kutu kilitli oluyor, acilmasini bekle
                    pg.wait_for_timeout(2000)
                    sel = pg.locator("select").first
                    sel.wait_for(state="visible", timeout=10000)
                    # disabled ise bekle, tekrar dene
                    if sel.is_disabled():
                        print(f"Grup {gi} kutu kilitli, bekleniyor...")
                        pg.wait_for_timeout(3000)
                        continue
                    sel.select_option(str(gi), timeout=8000)
                    pg.wait_for_timeout(3000)
                    t2 = tablo_parse(pg.content())
                    if t2 and t2 not in gruplar:
                        gruplar.append(t2)
                        print(f"Grup {gi} alindi")
                    else:
                        print(f"Grup {gi} yok, duruldu")
                    ok = True
                    break
                except Exception as e:
                    print(f"Grup {gi} deneme {deneme+1} hatasi:", str(e)[:150])
                    pg.wait_for_timeout(2000)
            if not ok:
                print(f"Grup {gi} alinamadi, duruldu")
                break
        b.close()
    return gruplar

def cinsiyet_blogu(prefix, lst):
    # WordPress select siliyor, o yuzden butonlu acilir kutu
    h = f'<div style="position:relative;margin:6px 0;">'
    h += f'<button onclick="var l=document.getElementById(\'{prefix}-liste\');l.style.display=(l.style.display==\'block\'?\'none\':\'block\');return false;" style="width:100%;padding:8px;font-weight:700;text-align:left;background:#fff;border:1px solid #ddd;cursor:pointer;"><span id="{prefix}-baslik">1. Grup</span> ▼</button>'
    h += f'<div id="{prefix}-liste" style="display:none;position:absolute;left:0;right:0;top:100%;background:#fff;border:1px solid #ddd;z-index:99;max-height:200px;overflow:auto;">'
    for i in range(len(lst)):
        h += f'<button onclick="document.getElementById(\'{prefix}-baslik\').innerText=\'{i+1}. Grup\';'
        for j in range(len(lst)):
            h += f'document.getElementById(\'{prefix}-{j}\').style.display=( {j}=={i} ?\'block\':\'none\');'
        h += f'document.getElementById(\'{prefix}-liste\').style.display=\'none\';return false;" style="display:block;width:100%;padding:8px;text-align:left;background:#fff;border:0;border-bottom:1px solid #eee;cursor:pointer;">{i+1}. Grup</button>'
    h += '</div></div>'
    for i, t in enumerate(lst):
        disp = 'block' if i == 0 else 'none'
        h += f'<div id="{prefix}-{i}" style="display:{disp};">{t}</div>'
    return h

def main():
    kadin = gruplari_cek("https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu")
    erkek = gruplari_cek("https://tvf.org.tr/lig/erkekler-2-ligi?sekme=puan-durumu")
    print("Kadin grup:", len(kadin), "Erkek grup:", len(erkek))
    if not kadin and not erkek:
        return
    full = '<div id="mpd2lig"><div style="display:flex;gap:4px;">'
    full += '<button style="flex:1;padding:8px;border:0;cursor:pointer;background:#E85D04;color:#fff;font-weight:700;" onclick="document.getElementById(\'mpd-k\').style.display=\'block\';document.getElementById(\'mpd-e\').style.display=\'none\';return false;">Kadınlar</button>'
    full += '<button style="flex:1;padding:8px;border:0;cursor:pointer;background:#eee;color:#000;font-weight:700;" onclick="document.getElementById(\'mpd-k\').style.display=\'none\';document.getElementById(\'mpd-e\').style.display=\'block\';return false;">Erkekler</button>'
    full += '</div>'
    full += f'<div id="mpd-k" style="display:block;">{cinsiyet_blogu("mpd-k", kadin)}</div><div id="mpd-e" style="display:none;">{cinsiyet_blogu("mpd-e", erkek)}</div></div>'
    res = requests.post(WP_URL, data={"key": KEY, "tip": "2lig", "html": full}, timeout=30)
    print("WP cevap:", res.status_code, res.text[:300])

if __name__ == "__main__":
    main()
