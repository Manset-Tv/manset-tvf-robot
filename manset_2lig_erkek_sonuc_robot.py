import os
import re
import requests
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "")
WP_URL = WP_URL.rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_2LIG_ERKEK", "")
IL_URL = "https://istanbul.voleyboliltemsilciligi.com/"
SLUG = "erkekler-2-lig"

def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()

def tr_today(ago):
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz)
    d = d - timedelta(days=ago)
    return d.strftime("%d.%m.%Y")

def wp_get(path, params=None):
    tries = []
    tries.append(WP_URL + "/wp-json/" + path)
    tries.append(WP_URL + "/?rest_route=/" + path)
    for u in tries:
        try:
            r = requests.get(u, params=params, auth=(WP_USER, WP_PASS), timeout=30)
            if r.status_code == 200 and r.text.strip().startswith("["):
                return r.json()
            if r.status_code == 200 and r.text.strip().startswith("{"):
                return r.json()
            print("WP GET olmadi:", r.status_code, u)
        except Exception as e:
            print("WP GET hata:", e)
    return None

def wp_post(path, data):
    tries = []
    tries.append(WP_URL + "/wp-json/" + path)
    tries.append(WP_URL + "/?rest_route=/" + path)
    for u in tries:
       