"""Map Zillow plat/subdivision names to the community names buyers actually use.

Zillow's `subdivision` field is the legal plat (e.g. "HUNTINGTON WALK POD H"), which is often a phase or
sub-community of the marketed community (e.g. "Villa Borghese"). We fix that two ways:
  1. ALIASES: plat-name prefix -> community (owner-confirmed or evidence-based).
  2. Street evidence: if homes on a street are explicitly tied to a community (association name, plat name or
     description), every home on that street inherits it.
"""
import collections
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
# plat-name prefix -> community. Huntington Walk (not Huntington Pointe) is part of Villa Borghese (owner-confirmed).
ALIASES = {"HUNTINGTON WALK": "VILLA BORGHESE"}


def norm_plat(s):
    s = (s or "UNKNOWN").upper().strip()
    s = re.sub(r"\b(SEC(?:TION)?|PH(?:ASE)?|UNIT|PLAT|REPLAT|AMD|AMENDED)\b\.?\s*[A-Z0-9\-]*\s*$", "", s).strip()
    s = re.sub(r"[\s\-]+(\d+|[IVX]+)$", "", s).strip()
    s = re.sub(r"\s+(\d+|[IVX]+)$", "", s).strip()
    s = re.sub(r"\s+POD\s+[A-Z0-9]+$", "", s).strip()
    s = re.sub(r"\s*[-,].*$", "", s).strip() if "BORGHESE" not in s else "VILLA BORGHESE"
    return s or "UNKNOWN"


def street_key(addr):
    a = re.sub(r"[#].*$", "", addr or "").upper()
    a = re.sub(r"^\d+\s*[A-Z]?\s+", "", a)
    a = a.replace("Í", "I").replace("Á", "A")
    a = re.sub(r"\b(DRIVE|DR)\b", "DR", a); a = re.sub(r"\b(CIRCLE|CIR)\b", "CIR", a)
    a = re.sub(r"\b(LANE|LN)\b", "LN", a); a = re.sub(r"\b(ROAD|RD)\b", "RD", a)
    a = re.sub(r"\b(AVENUE|AVE)\b", "AVE", a); a = re.sub(r"\b(COURT|CT)\b", "CT", a)
    a = re.sub(r"\b(BOULEVARD|BLVD)\b", "BLVD", a); a = re.sub(r"\b(STREET|ST)\b", "ST", a)
    a = re.sub(r"\b(NORTH|SOUTH|EAST|WEST|N|S|E|W)\b$", "", a)
    return re.sub(r"\s+", " ", a).strip()


def _alias(plat_norm):
    for pre, comm in ALIASES.items():
        if plat_norm.startswith(pre):
            return comm
    return plat_norm


def own_community(rec, preferred):
    """Community explicitly evidenced on this record: (name, strength) or (None, 0)."""
    a = rec.get("listingAddress") or {}
    plat = _alias(norm_plat(a.get("subdivision")))
    rf = rec.get("resoFacts") or {}; ho = rec.get("hoa") or {}
    assoc = " ".join(str(x or "") for x in (ho.get("associationName"), rf.get("associationName"), rf.get("associationName2"), rf.get("subdivisionName"))).lower()
    desc = (rec.get("description") or "").lower()
    for p in preferred:
        if p.upper() == plat or p in assoc:
            return p.upper(), 2
    for p in preferred:
        if p in desc:
            return p.upper(), 1
    return None, 0


def build_street_map(records, preferred):
    votes = collections.defaultdict(collections.Counter)
    for r in records:
        c, w = own_community(r, preferred)
        if c:
            votes[street_key((r.get("listingAddress") or {}).get("street"))][c] += w
    smap = {}
    for st, v in votes.items():
        (c, n), tot = v.most_common(1)[0], sum(v.values())
        if n >= 2 and n / tot >= 0.6:
            smap[st] = c
    return smap


def community(rec, smap, preferred):
    a = rec.get("listingAddress") or {}
    own, w = own_community(rec, preferred)
    if own and w == 2:
        return own
    st = smap.get(street_key(a.get("street")))
    if st:
        return st
    if own:
        return own
    return _alias(norm_plat(a.get("subdivision")))
