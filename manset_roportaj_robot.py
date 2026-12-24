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

def getir(yol, alanlar):
    adres = "https://graph.instagram.com/" + yol + "?" + urllib.parse.urlencode(
        {"fields": alanlar, "limit": 50, "access_token": TOKEN}
    )
    try:
        with urllib.request.urlopen(adres, timeout=30) as cevap:
            return json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        govde = hata.read().decode("utf-8", "ignore")
        raise RuntimeError(yol + " cevabi: " + govde[:500])

def main():
    ben = getir("me", "id,username")
    print("Hesap:", ben.get("username"))

    veri = getir(
        "me/media",
        "id,caption,media_type,permalink,thumbnail_url,media_url,timestamp",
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
