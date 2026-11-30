#!/usr/bin/env python3
"""Build numbered photo contact sheets for the visual-training exercise.
Usage: contact_sheet.py raw.json analyzed.json outdir round_name n_listings photo_idx[,photo_idx...]
"""
import io, json, os, sys, urllib.request
from PIL import Image, ImageDraw, ImageFont

raw_path, ana_path, outdir, name, n, idxs = sys.argv[1:7]
n = int(n); idxs = [int(i) for i in idxs.split(",")]
raw = {r["zpid"]: r for r in json.load(open(raw_path))}
rows = [r for r in json.load(open(ana_path)) if r["passes"]]
# spread across the list sorted oldest-first so the sheet spans dated -> updated
rows.sort(key=lambda r: (r["year_built"] or 9999, -(r["dom"] or 0)))
step = max(1, len(rows) // n)
picked = rows[::step][:n]
os.makedirs(outdir, exist_ok=True)

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGB")

TW, TH = 640, 430
tiles, meta = [], []
for r in picked:
    photos = raw[r["zpid"]]["listingPhotos"]
    for i in idxs:
        if i >= len(photos): continue
        url = photos[i]["mixedSources"]["jpeg"][0]["url"]   # 800px wide
        try: im = fetch(url)
        except Exception as e: print("skip", r["address"], i, e); continue
        im.thumbnail((TW, TH)); tile = Image.new("RGB", (TW, TH), (20, 20, 20))
        tile.paste(im, ((TW - im.width)//2, (TH - im.height)//2))
        tiles.append(tile)
        meta.append({"n": len(tiles), "address": r["address"], "zpid": r["zpid"], "photo_idx": i,
                     "year": r["year_built"], "dom": r["dom"], "price": r["price"], "url": url,
                     "caption": photos[i].get("caption")})
font = ImageFont.load_default(size=44)
COLS, PER = 3, 6
for s in range(0, len(tiles), PER):
    chunk = tiles[s:s+PER]; rows_n = (len(chunk)+COLS-1)//COLS
    sheet = Image.new("RGB", (COLS*TW, rows_n*TH), (0, 0, 0))
    for k, t in enumerate(chunk):
        x, y = (k % COLS)*TW, (k // COLS)*TH
        sheet.paste(t, (x, y)); d = ImageDraw.Draw(sheet)
        label = str(s + k + 1)
        d.rectangle([x+8, y+8, x+8+22*len(label)+26, y+62], fill=(0, 0, 0)); d.text((x+16, y+10), label, fill=(255, 220, 0), font=font)
    p = os.path.join(outdir, f"{name}_sheet{s//PER+1}.jpg"); sheet.save(p, quality=85); print("wrote", p)
json.dump(meta, open(os.path.join(outdir, f"{name}_meta.json"), "w"), indent=1)
for m in meta: print(m["n"], m["address"], m["year"], f"{m['dom']}d", f"${m['price']:,}", m["caption"])
