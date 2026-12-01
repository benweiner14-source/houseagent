"""Hard filters, country-club detection and text-distress scoring for Zillow detail records."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def load_config(path=None):
    with open(path or os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def interp_lon(lat, pts):
    return military_lon_at(lat, pts)


def military_lon_at(lat, pts):
    """Linear interpolation of a north-south road's longitude at a given latitude."""
    pts = sorted(pts)
    if lat <= pts[0][0]:
        return pts[0][1]
    if lat >= pts[-1][0]:
        return pts[-1][1]
    for (la0, lo0), (la1, lo1) in zip(pts, pts[1:]):
        if la0 <= lat <= la1:
            return lo0 + (lo1 - lo0) * (lat - la0) / (la1 - la0)


def in_geofence(lat, lon, cfg):
    g = cfg["geofence"]
    if lat is None or lon is None:
        return False
    if not (g["south_lat"] <= lat <= g["north_lat"]) or lon < interp_lon(lat, g["turnpike"]):
        return False
    return lon < military_lon_at(lat, g["military_trail"]) - g["military_buffer_deg"]


def _hits(text, terms):
    text = text.lower()
    found = []
    for t in terms:
        # word-ish boundary so "gut" doesn't match "gutter" and "leak" doesn't match "leaked" falsely
        if re.search(r"(?<![a-z])" + re.escape(t) + r"(?![a-z])", text):
            found.append(t)
    return found


def facts(rec):
    r = rec.get("resoFacts") or {}
    addr = rec.get("listingAddress") or {}
    coords = rec.get("coordinates") or {}
    price = (rec.get("listingPrice") or {}).get("amount")
    return {
        "zpid": rec.get("zpid"),
        "address": addr.get("street"),
        "city": addr.get("city"),
        "zip": addr.get("zipCode"),
        "subdivision": addr.get("subdivision"),
        "price": price,
        "sqft": rec.get("livingArea"),
        "beds": rec.get("bedrooms"),
        "baths": rec.get("bathrooms"),
        "year_built": rec.get("yearBuilt"),
        "dom": rec.get("daysOnZillow"),
        "lat": coords.get("latitude"),
        "lon": coords.get("longitude"),
        "home_type": rec.get("homeType"),
        "attached": bool(r.get("hasAttachedProperty")),
        "senior": bool(r.get("isSeniorCommunity")),
        "hoa_monthly": rec.get("monthlyHoaFee"),
        "community": (rec.get("hoa") or {}).get("associationName") or r.get("associationName"),
        "photo_count": rec.get("photoCount"),
        "url": rec.get("propertyUrl"),
        "description": rec.get("description") or "",
        "amenities": ", ".join(r.get("associationAmenities") or []),
        "community_features": ", ".join(r.get("communityFeatures") or []),
    }


def lot_sqft(rec):
    la = rec.get("lotArea") or {}
    v, u = la.get("value"), (la.get("unit") or "").lower()
    if v is None:
        return None
    return v * 43560 if u.startswith("acre") else v


def attached_check(rec, f, cfg):
    """Returns (is_attached, reason, verify). verify=True means 'Villa' with a big lot - could be detached."""
    r = rec.get("resoFacts") or {}
    struct = (r.get("structureType") or "").lower()
    subtype = str(r.get("propertySubType") or "").lower()
    desc = (f["description"] or "").lower()
    if r.get("hasAttachedProperty"):
        return True, "zillow-attached-flag", False
    if "attached" in struct.replace("detached", ""):
        return True, "structureType=" + struct, False
    if "villa" in struct:
        return True, "structureType=" + struct, False
    hits = _hits(desc, cfg["attached_terms"])
    if hits:
        return True, "description:" + ",".join(hits), False
    if "villa" in subtype:
        lot = lot_sqft(rec)
        if lot is None or lot < cfg["criteria"]["villa_min_lot_sqft_detached"]:
            return True, f"villa-small-lot({lot})", False
        return False, "villa-large-lot", True
    return False, "", False


NEW_ROOF = re.compile(r"(new|newer|replaced|brand[- ]new|recent(?:ly)?|re-?roof(?:ed)?|updated|installed|\bin 20\d\d)", re.I)
OLD_ROOF = re.compile(r"(original|older|old roof|needs? (?:a )?(?:new )?roof|roof needs?|aging|aged|end of (?:its )?life|worn|leak|as[- ]is roof|roof (?:is )?(?:\d{2}|thirty|twenty) years)", re.I)
YEAR = re.compile(r"\b(19[89]\d|20[0-2]\d)\b")


def roof_info(desc, reso):
    """Scan description sentences that mention a roof. Returns (status, year, snippets)."""
    sents = [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n", desc or "") if re.search(r"\broof", x, re.I)]
    status, year = "not mentioned", None
    for sn in sents:
        yrs = YEAR.findall(sn)
        if OLD_ROOF.search(sn) and not re.search(r"(new|replaced) roof", sn, re.I):
            status = "ORIGINAL/OLD"
        elif NEW_ROOF.search(sn) or yrs:
            if status != "ORIGINAL/OLD":
                status = "replaced/new"
            if yrs:
                year = max(int(y) for y in yrs)
        elif status == "not mentioned":
            status = "mentioned (unclear)"
    return status, year, [x[:160] for x in sents[:3]]


def evaluate(rec, cfg):
    f = facts(rec)
    c = cfg["criteria"]
    fails = []
    if f["home_type"] != "SINGLE_FAMILY":
        fails.append(f"type={f['home_type']}")
    addr = (f["address"] or "")
    is_att, att_reason, verify = attached_check(rec, f, cfg)
    f["attached_reason"], f["verify_detached"] = att_reason, verify
    if is_att or re.search(r"(#|\bapt\b|\bunit\b)", addr, re.I):
        fails.append("attached/unit")
    if f["price"] is None or f["price"] > c["max_price"]:
        fails.append("price")
    if f["sqft"] is None or f["sqft"] > c["max_sqft"]:
        fails.append("sqft")
    if f["dom"] is None or f["dom"] < c["min_days_on_market"]:
        fails.append("dom<30")
    if not in_geofence(f["lat"], f["lon"], cfg):
        fails.append("outside-area")

    blob = " ".join([f["description"], f["amenities"], f["community_features"], f["community"] or "", f["subdivision"] or ""])
    club = _hits(blob, cfg["country_club_terms"])
    if c["exclude_country_clubs"] and club:
        fails.append("country-club?")

    ex_blob = (f["subdivision"] or "").upper()   # plat name only: Parkwalk homes list an Aberdeen HOA but include amenities with no membership fee
    if any(t in ex_blob for t in cfg.get("excluded_communities", [])):
        fails.append("excluded-community")

    if (f["address"] or "").strip().lower() in {a.lower() for a in cfg.get("owner_removed_addresses", [])}:
        fails.append("owner-removed")

    d_hits = _hits(f["description"], cfg["distress_terms"])
    p_hits = _hits(f["description"], cfg["polish_terms"])
    text_score = sum(cfg["distress_terms"][t] for t in d_hits) + sum(cfg["polish_terms"][t] for t in p_hits)

    pref_blob = " ".join([f["subdivision"] or "", f["community"] or "", f["description"]]).lower()
    preferred = [n for n in cfg.get("preferred_communities", [])
                 if re.search(r"(?<![a-z])" + re.escape(n.replace("the ", "", 1) if n.startswith("the ") else n) + r"(?![a-z])", pref_blob)]

    roof_status, roof_year, roof_snips = roof_info(f["description"], rec.get("resoFacts") or {})
    f.update(roof_status=roof_status, roof_year=roof_year, roof_snippets=roof_snips,
             roof_type=(rec.get("resoFacts") or {}).get("roofType"), preferred=preferred, fails=fails, passes=not fails, club_hits=club, distress_hits=d_hits,
             polish_hits=p_hits, text_score=text_score)
    return f
