#!/usr/bin/env python3
"""Sum the gLayout dummy transistors of an extracted LVS netlist (all four terminals on one net) per
(model, L, net) -> JSON list [model, L, net, W_total] for lvs_netlist_v4.py.
    python3 count_dummies.py extracted.cir dummies.json"""
import json
import re
import sys

tot = {}
txt = open(sys.argv[1]).read().replace("\n+", " ")
for ln in txt.splitlines():
    t = ln.split()
    if not t or not t[0].upper().startswith("M") or len(t) < 6:
        continue
    nets, model = t[1:5], t[5]
    if len(set(nets)) != 1:
        continue
    L = float(re.search(r"\bL=([0-9.eE+-]+)", ln, re.I).group(1))
    W = float(re.search(r"\bW=([0-9.eE+-]+)", ln, re.I).group(1))
    if L < 1e-3:                       # metres -> um
        L, W = L * 1e6, W * 1e6
    k = (model, round(L, 3), nets[0])
    tot[k] = tot.get(k, 0.0) + W
out = [[m, l, n, round(w, 3)] for (m, l, n), w in sorted(tot.items())]
json.dump(out, open(sys.argv[2], "w"), indent=1)
print(out)
