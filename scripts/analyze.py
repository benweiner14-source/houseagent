#!/usr/bin/env python3
"""Apply hard filters + text scoring to raw Zillow detail data. Usage: analyze.py raw.json out.json"""
import collections, json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.filters import load_config, evaluate

raw = json.load(open(sys.argv[1]))
cfg = load_config()
rows = [evaluate(r, cfg) for r in raw]
json.dump(rows, open(sys.argv[2], "w"), indent=1)

print(f"{len(rows)} listings | pass ALL hard filters: {sum(r['passes'] for r in rows)}")
c = collections.Counter(x for r in rows for x in r["fails"])
print("fail reasons (a listing can have several):", dict(c))
print("only failing 'country-club?' :", sum(r["fails"] == ["country-club?"] for r in rows))
print("\n== PASSING, ranked by text distress score ==")
for r in sorted((r for r in rows if r["passes"]), key=lambda r: -r["text_score"]):
    print(f"{r['text_score']:>4} | {r['address'][:26]:26} | {(r['subdivision'] or '')[:18]:18} | ${r['price']:>7,} | {r['sqft']}sf | {r['dom']}d | yr {r['year_built']} | +{r['distress_hits']} -{r['polish_hits']}")
