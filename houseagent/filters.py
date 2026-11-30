"""Hard filters, country-club detection and text-distress scoring for Zillow detail records."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def load_config(path=None):
    with open(path or os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def military_lon_at(lat, pts):
    """Linear interpolation of Military Trail's longitude at a given latitude."""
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
    if not (g["south_lat"] <= lat <= g["north_lat"]) or lon < g["west_lon"]:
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


def evaluate(rec, cfg):
    f = facts(rec)
    c = cfg["criteria"]
    fails = []
    if f["home_type"] != "SINGLE_FAMILY":
        fails.append(f"type={f['home_type']}")
    addr = (f["address"] or "")
    if f["attached"] or re.search(r"(#|\bapt\b|\bunit\b)", addr, re.I):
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

    d_hits = _hits(f["description"], cfg["distress_terms"])
    p_hits = _hits(f["description"], cfg["polish_terms"])
    text_score = sum(cfg["distress_terms"][t] for t in d_hits) + sum(cfg["polish_terms"][t] for t in p_hits)

    pref_blob = " ".join([f["subdivision"] or "", f["community"] or "", f["description"]]).lower()
    preferred = [n for n in cfg.get("preferred_communities", [])
                 if re.search(r"(?<![a-z])" + re.escape(n.replace("the ", "", 1) if n.startswith("the ") else n) + r"(?![a-z])", pref_blob)]

    f.update(preferred=preferred, fails=fails, passes=not fails, club_hits=club, distress_hits=d_hits,
             polish_hits=p_hits, text_score=text_score)
    return f
