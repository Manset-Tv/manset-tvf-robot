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
    alanlar = "id,name,instagram_business_account{id,username}"
    url = "https://graph.facebook.com/v23.0/me/accounts?" + urllib.parse.urlencode(
        {"fields": alanlar, "access_token": TOKEN}
    )
    veri = getir(url)
    for sayfa in veri.get("data", []):
        ig = sayfa.get("instagram_business_account")
        if ig and ig.get("username") == "mansett.tv":
            return ig["id"]
    for sayfa in veri.get("data", []):
        ig = sayfa.get("instagram_business_account")
        if ig:
            return ig["id"]
    raise RuntimeError("Instagram hesabi bulunamadi: " + json.dumps(veri)[:500])

def medyalari_getir():
    alanlar = "id,caption,media_type,permalink,thumbnail_url,media_url,timestamp"
    try:
        ig_id = ig_kimligi_bul()
        url = f"https://graph.facebook.com/v23.0/{ig_id}/media?" + urllib.parse.urlencode(
            {"fields": alanlar, "limit": 50, "access_token": TOKEN}
        )
        return getir(url).get("data", [])
    except Exception as hata:
        print("Facebook yolu olmadi:", hata)
        print("Instagram yolu deneniyor")
        url = "https://graph.instagram.com/me/media?" + urllib.parse.urlencode(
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
