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

def getir(adres):
    try:
        with urllib.request.urlopen(adres, timeout=30) as cevap:
            return json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        govde = hata.read().decode("utf-8", "ignore")
        raise RuntimeError(govde[:400])

def api(yol, alanlar=None, ek=None):
    sorgu = {"access_token": TOKEN}
    if alanlar:
        sorgu["fields"] = alanlar
    if ek:
        sorgu.update(ek)
    return getir(
        "https://graph.facebook.com/v23.0/" + yol + "?" + urllib.parse.urlencode(sorgu)
    )

def ig_adaylari():
    adaylar = []

    try:
        bilgi = getir(
            "https://graph.facebook.com/debug_token?"
            + urllib.parse.urlencode({"input_token": TOKEN, "access_token": TOKEN})
        ).get("data", {})
        print("Izinler:", bilgi.get("scopes"))
        for kapsam in bilgi.get("granular_scopes", []):
            print("Kapsam:", kapsam.get("scope"), "| Hedefler:", kapsam.get("target_ids"))
            if "instagram" in (kapsam.get("scope") or ""):
                adaylar.extend(kapsam.get("target_ids") or [])
    except Exception as hata:
        print("Anahtar okunamadi:", hata)

    for yol in ["me/instagram_accounts", "me/assigned_instagram_accounts"]:
        try:
            veri = api(yol, "id,username")
            print(yol, "cevabi:", json.dumps(veri)[:300])
            adaylar.extend([k["id"] for k in veri.get("data", []) if k.get("id")])
        except Exception as hata:
            print(yol, "olmadi:", hata)

    return list(dict.fromkeys(adaylar))

def main():
    medya_listesi = None
    for ig_id in ig_adaylari():
        try:
            hesap = api(ig_id, "id,username")
            print("Hesap bulundu:", hesap.get("username"))
            veri = api(
                ig_id + "/media",
                "id,caption,media_type,permalink,thumbnail_url,media_url,timestamp",
                {"limit": 50},
            )
            medya_listesi = veri.get("data", [])
            break
        except Exception as hata:
            print(ig_id, "olmadi:", hata)

    if medya_listesi is None:
        raise RuntimeError("Instagram hesabina ulasilamadi")

    roportajlar = []
    for medya in medya_listesi:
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
