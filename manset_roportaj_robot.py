import json
import os
import urllib.error
import urllib.parse
import urllib.request

TOKEN = os.environ["INSTAGRAM_TOKEN"]

def getir(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as cevap:
            return json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        govde = hata.read().decode("utf-8", "ignore")
        raise RuntimeError(f"HTTP {hata.code}: {govde[:500]}")

def sadelestir(metin):
    metin = (metin or "").lower()
    for eski, yeni in [("ç", "c"), ("ğ", "g"), ("ı", "i"), ("ö", "o"), ("ş", "s"), ("ü", "u")]:
        metin = metin.replace(eski, yeni)
    return metin

def ig_kimligi_bul():
    denemeler = [
        ("me/accounts", "id,name,instagram_business_account{id,username}"),
        ("me/businesses", "id,name,instagram_business_accounts{id,username}"),
        ("me/instagram_accounts", "id,username"),
    ]
    bulunanlar = []
    for yol, alanlar in denemeler:
        url = f"https://graph.facebook.com/v23.0/{yol}?" + urllib.parse.urlencode(
            {"fields": alanlar, "access_token": TOKEN}
        )
        try:
            veri = getir(url)
            print(yol, "cevabi:", json.dumps(veri)[:400])
        except Exception as hata:
            print(yol, "olmadi:", hata)
            continue
        for kayit in veri.get("data", []):
            ig = kayit.get("instagram_business_account")
            if ig:
                bulunanlar.append(ig)
            for ig in kayit.get("instagram_business_accounts", {}).get("data", []):
                bulunanlar.append(ig)
            if kayit.get("username"):
                bulunanlar.append(kayit)
    for ig in bulunanlar:
        if ig.get("username") == "mansett.tv":
            return ig["id"]
    if bulunanlar:
        return bulunanlar[0]["id"]
    raise RuntimeError("Instagram hesabi hicbir yoldan bulunamadi")

def medyalari_getir():
    alanlar = "id,caption,media_type,permalink,thumbnail_url,media_url,timestamp"
    ig_id = ig_kimligi_bul()
    print("Instagram kimligi bulundu")
    url = f"https://graph.facebook.com/v23.0/{ig_id}/media?" + urllib.parse.urlencode(
        {"fields": alanlar, "limit": 50, "access_token": TOKEN}
    )
    return getir(url).get("data", [])

def main():
    roportajlar = []
    for medya in medyalari_getir():
        aciklama = sadelestir(medya.get("caption"))
        if "gelecegin yildizlarina mikrofon" not in aciklama:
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
