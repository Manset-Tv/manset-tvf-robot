import requests
from bs4 import BeautifulSoup

WP_URL = "https://mansett-tv.com.tr/?rest_route=/manset/v1/puan-durumu"
KEY = "manset2026"

LIGLER = {
    "kadin": "https://tvf.org.tr/lig/kadinlar-2-ligi?sekme=puan-durumu",
    "erkek": "https://tvf.org.tr/lig/erkekler-2-ligi?sekme=puan-durumu",
}

def tablo_html(url):
    r = requests.get(url, headers={"User-Agent":"Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    # TVF tablosunu bul
    table = soup.find("table")
    if not table:
        return ""
    rows = table.find_all("tr")
    html = '<table style="width:100%;border-collapse:collapse;font-size:13px;background:#fff;">'
    html += '<tr style="background:#E85D04;color:#fff;"><th style="padding:6px;text-align:left;">#</th><th style="padding:6px;text-align:left;">Takım</th><th style="padding:6px;">O</th><th style="padding:6px;">G</th><th style="padding:6px;">M</th><th style="padding:6px;">P</th></tr>'
    for tr in rows[1:]:
        tds = [c.get_text(strip=True) for c in tr.find_all(["td","th"])]
        if len(tds) < 6:
            continue
        # S, Takım, O, G, M, P -> index 0,1,2,3,4,5
        html += f'<tr style="border-bottom:1px solid #eee;"><td style="padding:6px;">{tds[0]}</td><td style="padding:6px;font-weight:600;">{tds[1]}</td><td style="padding:6px;text-align:center;">{tds[2]}</td><td style="padding:6px;text-align:center;">{tds[3]}</td><td style="padding:6px;text-align:center;">{tds[4]}</td><td style="padding:6px;text-align:center;font-weight:700;">{tds[5]}</td></tr>'
    html += '</table>'
    return html

def main():
    kadin_html = tablo_html(LIGLER["kadin"])
    erkek_html = tablo_html(LIGLER["erkek"])
    print("Kadin tablo uzunluk:", len(kadin_html))
    print("Erkek tablo uzunluk:", len(erkek_html))
    if not kadin_html and not erkek_html:
        print("HIC TABLO BULUNAMADI")
        return
    full = '<style>.mpd-tab{display:none}.mpd-tab.active{display:block}.mpd-btn{flex:1;padding:8px;border:0;cursor:pointer;background:#eee;font-weight:700}.mpd-btn.active{background:#E85D04;color:#fff}</style>'
    full += '<div id="mpd2lig"><div style="display:flex;gap:4px;"><button class="mpd-btn active" onclick="mpdSec(\'mpd2lig\',0,this)">Kadınlar</button><button class="mpd-btn" onclick="mpdSec(\'mpd2lig\',1,this)">Erkekler</button></div>'
    full += f'<div class="mpd-tab active">{kadin_html}</div><div class="mpd-tab">{erkek_html}</div></div>'
    full += '<script>function mpdSec(id,i,btn){var w=document.getElementById(id);var tabs=w.querySelectorAll(".mpd-tab");var btns=w.querySelectorAll(".mpd-btn");tabs.forEach(function(t,j){t.classList.toggle("active",j===i)});btns.forEach(function(b,j){b.classList.toggle("active",j===i)});}</script>'
    res = requests.post(WP_URL, data={"key": KEY, "tip": "2lig", "html": full}, timeout=30)
    print("WP cevap:", res.status_code, res.text[:500])

if __name__ == "__main__":
    main()
