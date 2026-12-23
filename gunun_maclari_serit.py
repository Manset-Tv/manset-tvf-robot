import json
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup

URL = "https://istanbul.voleyboliltemsilciligi.com/"
bugun = (datetime.now(ZoneInfo("Europe/Istanbul")) - timedelta(hours=1)).strftime("%d.%m.%Y")

KATEGORILER = {
    "2LK": (1, "2. LİG KADIN"),
    "2LE": (2, "2. LİG ERKEK"),
    "GKSL": (3, "GENÇ KIZ SÜPER LİG"),
    "YKSL": (4, "YILDIZ KIZ SÜPER LİG"),
    "KKSL": (5, "KÜÇÜK KIZ SÜPER LİG"),
    "MDKSL": (6, "MİDİ KIZ SÜPER LİG"),
    "GESL": (7, "GENÇ ERKEK SÜPER LİG"),
    "YESL": (8, "YILDIZ ERKEK SÜPER LİG"),
    "KESL": (9, "KÜÇÜK ERKEK SÜPER LİG"),
    "MDESL": (10, "MİDİ ERKEK SÜPER LİG"),
    "GK1L": (11, "GENÇ KIZ İSTANBUL LİGİ"),
    "YK1L": (12, "YILDIZ KIZ İSTANBUL LİGİ"),
    "KK1L": (13, "KÜÇÜK KIZ İSTANBUL LİGİ"),
    "MDK1L": (14, "MİDİ KIZ İSTANBUL LİGİ"),
    "GE1L": (15, "GENÇ ERKEK İSTANBUL LİGİ"),
    "YE1L": (16, "YILDIZ ERKEK İSTANBUL LİGİ"),
    "KE1L": (17, "KÜÇÜK ERKEK İSTANBUL LİGİ"),
    "MDE1L": (18, "MİDİ ERKEK İSTANBUL LİGİ"),
    "GK2L": (19, "GENÇ KIZ GELİŞİM LİGİ"),
    "YK2L": (20, "YILDIZ KIZ GELİŞİM LİGİ"),
    "KK2L": (21, "KÜÇÜK KIZ GELİŞİM LİGİ"),
    "MDK2L": (22, "MİDİ KIZ GELİŞİM LİGİ"),
    "GE2L": (23, "GENÇ ERKEK GELİŞİM LİGİ"),
    "YE2L": (24, "YILDIZ ERKEK GELİŞİM LİGİ"),
    "KE2L": (25, "KÜÇÜK ERKEK GELİŞİM LİGİ"),
    "MDE2L": (26, "MİDİ ERKEK GELİŞİM LİGİ"),
}

html = requests.get(URL, timeout=30, headers={"User-Agent": "Mozilla/5.0"}).text
soup = BeautifulSoup(html, "html.parser")

gruplar = {}
aktif_tarih = ""
tarih_deseni = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
saat_deseni = re.compile(r"^\d{1,2}:\d{2}$")

for tr in soup.find_all("tr"):
    hucreler = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
    if not hucreler:
        continue
    if tarih_deseni.match(hucreler[0]):
        aktif_tarih = hucreler[0]
    if aktif_tarih != bugun:
        continue

    kume = next((h.upper() for h in hucreler if h.upper() in KATEGORILER), None)
    saat_index = next((i for i, h in enumerate(hucreler) if saat_deseni.match(h)), None)
    if not kume or saat_index is None or saat_index + 4 >= len(hucreler):
        continue

    saat = hucreler[saat_index]
    ev = hucreler[saat_index + 1]
    skor_a = hucreler[saat_index + 2]
    skor_b = hucreler[saat_index + 3]
    dep = hucreler[saat_index + 4]
    if not ev or not dep:
        continue

    sira, kat = KATEGORILER[kume]
    skor = f"{skor_a}-{skor_b}" if skor_a.isdigit() and skor_b.isdigit() else ""
    gruplar.setdefault(kat, {"sira": sira, "kat": kat, "maclar": []})
    gruplar[kat]["maclar"].append({"saat": saat.replace(":", "."), "ev": ev, "dep": dep, "skor": skor})

cikti = {
    "tarih": bugun,
    "gruplar": [
        {"kat": g["kat"], "maclar": sorted(g["maclar"], key=lambda m: m["saat"])}
        for g in sorted(gruplar.values(), key=lambda x: x["sira"])
    ],
}

with open("gunun_maclari.json", "w", encoding="utf-8") as f:
    json.dump(cikti, f, ensure_ascii=False, indent=2)

print(bugun, "grup:", len(cikti["gruplar"]))
for g in cikti["gruplar"]:
    print(g["kat"], len(g["maclar"]))
