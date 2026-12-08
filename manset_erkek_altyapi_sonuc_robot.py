import os
import re
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
U = os.environ.get("WP_URL", "").rstrip("/")
WU = os.environ.get("WP_USER", "")
WP = os.environ.get("WP_APP_PASSWORD", "")
CV = os.environ.get("WP_COVER_ID_ERKEK", "")
TD = os.environ.get("TARGET_DATE", "")
IL = "https://istanbul.voleyboliltemsilciligi.com/"
SL = "altyapi-maclari"
def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()
def is_erkek(v):
    v = clean(v).upper().replace(".", "")
    if re.match(r"^(GE|YE|KE|ME|MD)(SL|1L|2L)?$", v):
        return True
    return False
def today():
    if TD:
        return TD.strip()
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz)
    return d.strftime("%d.%m.%Y")
def getcat():
    u = U + "/?rest_route=/wp/v2/categories&slug=" + SL
    try:
        r = requests.get(u, auth=(WU, WP), timeout=30)
        d = r.json()
        if isinstance(d, list) and len(d) > 0:
            return d[0]["id"]
    except Exception as e:
        print("Kat hata:", e)
    return None
def dopost(data):
    u = U + "/?rest_route=/wp/v2/posts"
    r = requests.post(u, json=data, auth=(WU, WP), timeout=30)
    print("WP POST:", r.status_code)
    return r
def getres(target):
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page