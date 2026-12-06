#!/usr/bin/env python3
"""Chapter 8 phase 4b: density table from the PDK density deck logs (unfilled / filled v4 chip).

    python3 density_table.py logs/density_v4_nofill.log logs/density_v4_fill.log logs/fill_v4_post.json data/density_v4
writes data/density_v4.json and data/density_v4.md
"""
import json
import re
import sys

nof, fil, post, out = sys.argv[1:5]
# rule, minimum (%), maximum (%) as in rule_decks/density.drc (GF180, 5LM, MetalTop 11K)
RULES = {"COMP": ("DCF.1b", 25.0, 70.0), "Poly2": ("PL.8", 14.0, None), "Metal1": ("M1.4", 30.0, None),
         "Metal2": ("M2.4", 30.0, None), "Metal3": ("M3.4", 30.0, None), "Metal4": ("M4.4", 30.0, None),
         "Metal5": ("M5.4", 30.0, None), "MetalTop": ("MT.3", 30.0, None)}


def ratios(f):
    d, err = {}, set()
    for line in open(f):
        m = re.search(r": (\w+) ratio: ([0-9.]+) %", line)
        if m:
            d[m.group(1)] = float(m.group(2))
        m = re.search(r"\[ERROR\] ([\w.]+) ", line)
        if m:
            err.add(m.group(1))
    return d, err


(a, ea), (b, eb) = ratios(nof), ratios(fil)
rep = json.load(open(post))
rows = []
for lay, (rule, lo, hi) in RULES.items():
    if lay not in b:
        continue
    st = "pass" if rule not in eb else "waiver"
    rows.append(dict(layer=lay, rule=rule, min_pct=lo, max_pct=hi, before_fill_pct=round(a.get(lay, float("nan")), 2),
                     after_fill_pct=round(b[lay], 2), status=st,
                     deck_error_before=rule in ea, deck_error_after=rule in eb))
res = dict(source=dict(unfilled=nof, filled=fil, fill_post=post), deck="gf180mcuD rule_decks/density.drc "
           "metal_level=5LM metal_top=11K", fill="PDK filler_generation/fill_all.rb (Metal2-5 ignore_active) + "
           "tools/layout_v4/fill_post.py; " + rep.get("fill", ""), layers=rows,
           fill_post={k: v for k, v in rep.items() if k != "fill"})
json.dump(res, open(out + ".json", "w"), indent=1)
L = ["# RX-5G v4: density before and after fill (PDK density deck)", "",
     f"Deck: {res['deck']}. Logs: `{nof}`, `{fil}`. Fill: {res['fill']}.", "",
     "| Layer | Rule | Min % | Before fill % | After fill % | Status |", "|---|---|---|---|---|---|"]
for r in rows:
    mn = f"{r['min_pct']:.0f}" + (f" (max {r['max_pct']:.0f})" if r["max_pct"] else "")
    L.append(f"| {r['layer']} | {r['rule']} | {mn} | {r['before_fill_pct']:.2f} | {r['after_fill_pct']:.2f} | "
             f"{r['status']} |")
L += ["", "Fill squares per container cell (fill_post.py, `" + post + "`):", "",
      "| Cell | Squares (PDK filler) | Squares kept | I/Q mirror pairs | Instances / arrays |", "|---|---|---|---|---|"]
for k, v in rep["layers"].items():
    L.append(f"| {k} | {v['squares_before']} | {v['squares_after']} | {v['iq_mirror_pairs']} | {v['instances']} |")
open(out + ".md", "w").write("\n".join(L) + "\n")
print("\n".join(L))
