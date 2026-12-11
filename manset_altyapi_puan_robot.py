import os, json, time, requests
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "https://mansett-tv.com.tr")
WP_KEY = os.environ.get("WP_KEY", "manset2026")
BASE = "https://istanbul.voleyboliltemsilciligi.com/PuanDurumu"

def get_options(page, idx):
    # idx: sayfadaki select sırası -> 0:İl, 1:Cinsiyet, 2:Kategori, 3:Küme, 4:Yarışma
    sel = page.locator("select").nth(idx)
    opts = sel.locator("option").all_inner_texts()
    # Seçiniz / boşları at
    out = []
    for o in opts:
        o = o.strip()
        if not o: continue
        if "Seç" in o or "Sec" in o: continue
        if o == "İSTANBUL": continue
        out.append(o)
    return out

def select_by_text(page, idx, text):
    sel = page.locator("select").nth(idx)
    # value yerine label ile seç
    sel.select_option(label=text)
    time.sleep(1.5)

def get_table_html(page):
    # Puan tablosu olan ilk table
    tables = page.locator("table")
    if tables.count() == 0:
        return ""
    # En büyük tabloyu al
    best = ""
    for i in range(tables.count()):
        h = tables.nth(i).evaluate("el => el.outerHTML")
        if len(h) > len(best):
            best = h
    return best

def main():
    data = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE, timeout=60000)
        page.wait_for_timeout(3000)

        # İl sabit İstanbul - 0. select zaten İstanbul, dokunmuyoruz
        cinsiyetler = get_options(page, 1)
        print("Cinsiyetler:", cinsiyetler)

        for cins in cinsiyetler:
            select_by_text(page, 1, cins)
            page.wait_for_timeout(2000)
            kategoriler = get_options(page, 2)
            print(f"{cins} -> Kategoriler:", kategoriler)
            for kat in kategoriler:
                select_by_text(page, 2, kat)
                page.wait_for_timeout(2000)
                kumeler = get_options(page, 3)
                print(f"  {cins} / {kat} -> Kümeler:", kumeler)
                for kume in kumeler:
                    select_by_text(page, 3, kume)
                    page.wait_for_timeout(2000)
                    yarismalar = get_options(page, 4)
                    print(f"    {cins} / {kat} / {kume} -> Yarışmalar:", yarismalar)
                    for yar in yarismalar:
                        select_by_text(page, 4, yar)
                        page.wait_for_timeout(2500)
                        html = get_table_html(page)
                        if html:
                            data.append({
                                "cinsiyet": cins,
                                "kategori": kat,
                                "kume": kume,
                                "yarisma": yar,
                                "html": html
                            })
                            print(f"      OK {yar} - {len(html)} karakter")
                        else:
                            print(f"      BOŞ {yar}")
                    # Bir sonraki küme için kategori tekrar seç (sayfa sıfırlanabilir)
                    select_by_text(page, 2, kat)
                    page.wait_for_timeout(1500)
                # Bir sonraki kategori için cinsiyet tekrar seç
                select_by_text(page, 1, cins)
                page.wait_for_timeout(1500)
        browser.close()

    print(f"Toplam: {len(data)} yarışma")
    # WordPress'e gönder - functions.php'deki endpoint JSON olarak saklayacak
    r = requests.post(
        f"{WP_URL}/?rest_route=/manset/v1/puan-durumu-altyapi",
        json={"key": WP_KEY, "tip": "altyapi", "data": data},
        timeout=120
    )
    print("WP cevap:", r.status_code, r.text[:500])

if __name__ == "__main__":
    main()
