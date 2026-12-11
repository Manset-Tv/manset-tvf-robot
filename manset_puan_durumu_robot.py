import requests
from bs4 import BeautifulSoup

WP_URL = "https://mansett-tv.com.tr/?rest_route=/manset/v1/puan-durumu"
KEY = "manset2026"

def tablolar(url):
    r = requests.get(url, headers={"User-Agent":"Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    tables = soup.find_all("table")
    print(url, "bulunan tablo sayisi:", len(tables))
    out = []
    for ti, table in enumerate(tables):
        rows = table.find_all("tr")
        html = '<table style="width:100%;border-collapse:collapse;font-size:13px;background:#fff;">'
        html += '<tr style="background:#E85D04;color:#fff;"><th style="padding:6px;text-align:left;">#</th><th style="padding:6px;text-align:left;">Takım</th><th style="padding:6px;">O</th><th style="padding:6px;">G</th><th style="padding:6px;">M</th><th style="padding:6px;">P</th></tr>'
        cnt = 0
        for tr in rows[1:]:
            tds = [c.get_text(strip=True) for c in tr.find_all(["td","th"])]
            if len(tds) < 6:
                continue
            html += f'<tr style="border-bottom:1px solid #eee;"><td style="padding:6px;">{tds[0]}</td><td style="padding:6px;font-weight:600;">{tds[1]}</td><td style="padding:6px;text-align:center;">{tds[2]}</td><td style="padding:6px;text-align:center;">{tds[3]}</td><td style="padding:6px;text-align:center;">{tds[4]}</td><td style="padding:6px;text-align:center;font-weight:700;">{tds[5]}</td></tr>'
            cnt += 1
        html += '</table>'
        if cnt > 0:
            out.append(html)
    return out

def cinsiyet_blogu(prefix, tablolar_list):
    # Grup seçme - TVF'deki gibi
    h = f'<div><select style="width:100%;padding:8px;margin:6px 0;font-weight:700;" onchange="'
    for i in range(len(tablolar_list)):
        h += f'document.getElementById(\'{prefix}-{i}\').style.display=(this.value==\'{i}\'?\'block\':\'none\');'
    h += '">'
    for i in range(len(tablolar_list)):
        h += f'<option value="{i}">{i+1}. Grup</option>'
    h += '</select>'
    for i, t in enumerate(tablolar_list):
        disp = 'block' if i == 0 else 'none'
        h += f'<div id="{prefix}-{i}" style="display:{disp};">{t}</div>'
    h += '</div>'
    return h

def main():
    kadin = tablolar("https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu")
    erkek = tablolar("https://tvf.org.tr/lig/erkekler-2-ligi?sekme=puan-durumu")
    print("Kadin grup sayisi:", len(kadin), "Erkek grup sayisi:", len(erkek))
    if not kadin and not erkek:
        print("HIC TABLO BULUNAMADI")
        return
    full = '<div id="mpd2lig">'
    full += '<div style="display:flex;gap:4px;">'
    full += '<button id="mpd-btn-k" style="flex:1;padding:8px;border:0;cursor:pointer;background:#E85D04;color:#fff;font-weight:700;" onclick="document.getElementById(\'mpd-k\').style.display=\'block\';document.getElementById(\'mpd-e\').style.display=\'none\';document.getElementById(\'mpd-btn-k\').style.background=\'#E85D04\';document.getElementById(\'mpd-btn-k\').style.color=\'#fff\';document.getElementById(\'mpd-btn-e\').style.background=\'#eee\';document.getElementById(\'mpd-btn-e\').style.color=\'#000\';">Kadınlar</button>'
    full += '<button id="mpd-btn-e" style="flex:1;padding:8px;border:0;cursor:pointer;background:#eee;color:#000;font-weight:700;" onclick="document.getElementById(\'mpd-k\').style.display=\'none\';document.getElementById(\'mpd-e\').style.display=\'block\';document.getElementById(\'mpd-btn-e\').style.background=\'#E85D04\';document.getElementById(\'mpd-btn-e\').style.color=\'#fff\';document.getElementById(\'mpd-btn-k\').style.background=\'#eee\';document.getElementById(\'mpd-btn-k\').style.color=\'#000\';">Erkekler</button>'
    full += '</div>'
    full += f'<div id="mpd-k" style="display:block;">{cinsiyet_blogu("mpd-k", kadin)}</div><div id="mpd-e" style="display:none;">{cinsiyet_blogu("mpd-e", erkek)}</div></div>'
    res = requests.post(WP_URL, data={"key": KEY, "tip": "2lig", "html": full}, timeout=30)
    print("WP cevap:", res.status_code, res.text[:500])

if __name__ == "__main__":
    main()
