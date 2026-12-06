import os
import re
import requests
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

WP_URL = os.environ.get("WP_URL", "").rstrip("/")
WP_USER = os.environ.get("WP_USER", "")
WP_PASS = os.environ.get("WP_APP_PASSWORD", "")
COVER_ID = os.environ.get("WP_COVER_ID_ALTYAPI_ERKEK", "")
IL_URL = "https://istanbul.voleyboliltemsilciligi.com/"
SLUG = "altyapi-maclari"
PAT = r"^(GE|YE|KE|ME|MD|MN)"

def clean(t):
    t = t or ""
    t = re.sub(r"\s+", " ", t)
    return t.strip()

def tr_today(ago):
    tz = ZoneInfo("Europe/Istanbul")
    d = datetime.now(tz) - timedelta(days=ago)
    return d.strftime("%d.%m.%Y")

def wp_get_cat():
    u = WP_URL + "/?rest_route=/wp/v2/categories&slug=" + SLUG
    try:
        r = requests.get(u, auth=(WP_USER, WP_PASS), timeout=30)
        d = r.json()
        if isinstance(d, list) and len(d) > 0:
            return d[0]["id"]
    except Exception as e:
        print("Kat hata:", e)
    return None

def wp_post_post(data):
    u = WP_URL + "/?rest_route=/wp/v2/posts"
    r = requests.post(u, json=data, auth=(WP_USER