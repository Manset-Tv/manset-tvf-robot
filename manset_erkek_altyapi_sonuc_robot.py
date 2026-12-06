import os
import re
import requests
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
U=os.environ.get("WP_URL","").rstrip("/")
WU=os.environ.get("WP_USER","")
WP=os.environ.get("WP_APP_PASSWORD","")
CV=os.environ.get("WP_COVER_ID_ALTYAPI_ERKEK","")
IL="https://istanbul.voleyboliltemsilciligi.com/"
SL="altyapi-maclari"
PAT=r"^(GE|YE|KE|ME|MD|MN)"
def clean(t):
 t=t or ""
 t=re.sub(r"\s+"," ",t)
 return t.strip()
def today(ago):
 tz=ZoneInfo("Europe/Istanbul")
 d=datetime.now(tz)-timedelta(days=ago)
 return d.strftime("%d.%m.%Y")
def getcat():
 u=U+"/?rest_route=/wp/v2/categories"
 u=u+"&slug="+SL
 try:
  r=requests.get(u,auth=(WU,WP),timeout=30)
  d=r.json()
  if isinstance(d,list) and len(d)>0:
   return d[0]["id"]
 except Exception as e:
  print("Kat hata:",e)
 return None
def dopost(data):
 u=U+"/?rest_route=/wp/v2/posts"
 a=(WU,WP)
 r=requests.post(u,json=data,auth=a,timeout=30)
 print("WP POST:",r.status_code)
 return r
def parse(cells):
 kume=""
 ki=-1
 for i,c in enumerate(cells):
  v=clean(c).upper()
  if re.match(PAT,v):
   kume=v
   ki=i
   break
 if not kume:
  return None
 si=-1
 for i,c in enumerate(cells):
  if re.match(r"^\d{2}:\d{2}$",clean(c)):
   si=i
   break
 if si<0:
  return None
 ev=""
 a=""
 bb=""
 mis=""
 st=""
 try:
  cand=clean(cells[si+1])
  bad=cand.upper() in ["K","E","B",""]
  isk=bool(re.match(PAT,cand.upper()))
  if cand and not bad and not isk:
   ev=clean(cells[si+1])
   a=clean(cells[si+2])
   v=clean(cells[si+3])
   if re.match(r"^\d+$",v):
    bb=v
    mis=clean(cells[si+4])
    st=clean(cells[si+5])
   else:
    bb=clean(cells[si+4])
    mis=clean(cells[si+5])
    st=clean(cells[si+6])
  else:
   j=ki+1
   while j<len(cells) and clean(cells[j])=="":
    j+=1
   ev=clean(cells[j])
   j+=1
   while j<len(cells) and clean(cells[j])=="":
    j+=1
   a