#!/usr/bin/env python3
"""One contact sheet per listing: first N photos in a grid, numbered.
Usage: listing_sheet.py raw.json outdir round_name first_idx count addr_substr [addr_substr ...]"""
import io, json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont

raw_path, outdir, name, first, count = sys.argv[1:6]; first, count = int(first), int(count)
subs = sys.argv[6:]
raw = json.load(open(raw_path)); os.makedirs(outdir, exist_ok=True)
TW, TH, COLS = 480, 320, 4
font = ImageFont.load_default(size=34); small = ImageFont.load_default(size=26)

def fetch(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGB")
    except Exception: return None

LETTERS = os.environ.get("LETTERS", "ABCDEFGHIJ")
for letter, sub in zip(LETTERS, subs):
    rec = next(r for r in raw if (str(r["zpid"]) == sub if sub.isdigit() else sub.lower() in (r["listingAddress"]["street"] or "").lower()))
    photos = rec["listingPhotos"][first:first+count]
    urls = [p["mixedSources"]["jpeg"][0]["url"] for p in photos]
    with ThreadPoolExecutor(6) as ex: imgs = list(ex.map(fetch, urls))
    if not [i for i in imgs if i]:
        print('SKIP (no photos):', rec['listingAddress']['street']); continue
    rows = (len(imgs)+COLS-1)//COLS
    sheet = Image.new("RGB", (COLS*TW, rows*TH), (0, 0, 0)); d = ImageDraw.Draw(sheet)
    for k, im in enumerate(imgs):
        x, y = (k % COLS)*TW, (k // COLS)*TH
        if im:
            im.thumbnail((TW-4, TH-4)); sheet.paste(im, (x+2+(TW-4-im.width)//2, y+2+(TH-4-im.height)//2))
        lab = f"{letter}{k+1}"; d.rectangle([x+6, y+6, x+16+20*len(lab), y+46], fill=(0, 0, 0)); d.text((x+10, y+8), lab, fill=(255, 220, 0), font=font)
    p = os.path.join(outdir, f"{name}_{letter}.jpg"); sheet.save(p, quality=82)
    print(p, "|", rec["listingAddress"]["street"], rec["listingAddress"].get("subdivision"), rec.get("yearBuilt"), f"{rec.get('daysOnZillow')}d", (rec.get("listingPrice") or {}).get("formatted"), f"{rec.get('livingArea')}sf")
