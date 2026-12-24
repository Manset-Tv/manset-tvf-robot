import json
import os
import urllib.error
import urllib.parse
import urllib.request

TOKEN = os.environ["INSTAGRAM_TOKEN"]
ISARET = "gelecegin yildizlarina mikrofon"

def sadelestir(metin):
    degisim = str.maketrans("çğışöüÇĞİŞÖÜ", "cgisouCGISOU")
    return (metin or "").translate(degisim).lower()

def getir(yol, alanlar, ek=None):
    sorgu = {"fields": alanlar, "access_token": TOKEN}
    if ek:
        sorgu.update(ek)
    adres = "https://graph.facebook.com/v23.0/" + yol + "?" + urllib.parse.urlencode(sorgu)
    try:
        with urllib.request.urlopen(adres, timeout=30) as cevap:
            return json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        govde = hata.read().decode("utf-8", "ignore")
        raise RuntimeError(yol + " cevabi: " + govde[:500])

def ig_bul():
    adaylar = []

    veri = getir("me/accounts", "id,name,instagram_business_account{id,username}")
    print("Sayfa sayisi:", len(veri.get("data", [])))
    for sayfa in veri.get("data", []):
        ig = sayfa.get("instagram_business_account")
        print("Sayfa:", sayfa.get("name"), "| Instagram:", (ig or {}).get("username"))
        if ig:
            adaylar.append(ig)

    if not adaylar:
        veri = getir("me/businesses", "id,name,instagram_business_accounts{id,username}")
        print("Isletme sayisi:", len(veri.get("data", [])))
        for isletme in veri.get("data", []):
            hesaplar = (isletme.get("instagram_business_accounts") or {}).get("data", [])
            for ig in hesaplar:
                print("Isletme:", isletme.get("name"), "| Instagram:", ig.get("username"))
                adaylar.append(ig)

    for ig in adaylar:
        if ig.get("username") == "mansett.tv":
            return ig["id"]
    if adaylar:
        return adaylar[0]["id"]
    raise RuntimeError("Instagram hesabi bulunamadi")

def main():
    ig_id = ig_bul()
    veri = getir(
        ig_id + "/media",
        "id,caption,media_type,permalink,thumbnail_url,media_url,timestamp",
        {"limit": 50},
    )

    roportajlar = []
    for medya in veri.get("data", []):
        if ISARET not in sadelestir(medya.get("caption")):
            continue
        kapak = medya.get("thumbnail_url") or medya.get("media_url")
        if not kapak or not medya.get("permalink"):
            continue
        roportajlar.append(
            {
                "kapak": kapak,
                "link": medya["permalink"],
                "tarih": medya.get("timestamp", ""),
            }
        )
        if len(roportajlar) >= 12:
            break

    print(len(roportajlar), "roportaj bulundu")
    if not roportajlar:
        raise RuntimeError("Hic roportaj bulunamadi, eski liste korunuyor")

    with open("roportajlar.json", "w", encoding="utf-8") as dosya:
        json.dump({"roportajlar": roportajlar}, dosya, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
