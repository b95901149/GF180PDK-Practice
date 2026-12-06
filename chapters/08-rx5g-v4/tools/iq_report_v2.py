#!/usr/bin/env python3
"""Iteration 2: collect data/iq_corner_iq2.jsonl (+ iteration 1, v3.1 baseline) into data/iq_corners_v2.json and
the IIP3 method comparison (data/iq_lin_*.jsonl lin_tb-style, full chain) into data/iq_iip3_v2.json."""
import glob
import json
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "data"
rows = lambda f: [json.loads(l) for l in open(D / f)] if (D / f).exists() else []
key = lambda r: (r["corner"], r["temp"])
base, it1, it2 = ({key(r): r for r in rows(f)} for f in ("iq_corner_base.jsonl", "iq_corner_iq.jsonl", "iq_corner_iq2.jsonl"))
(D / "iq_corners_v2.json").write_text(json.dumps(dict(
    note="iteration 2 (dedicated vbq bias, CT 0.362 pF, R_DEG 100); it1 = iteration 1; base = v3.1 in the ch8 copy",
    iq2=list(it2.values()), iq1=list(it1.values()), baseline=list(base.values())), indent=1))
lin = [json.loads(l) for f in sorted(glob.glob(str(D / "iq_lin_*.jsonl"))) for l in open(f)]
tab = []
for r in lin:
    if r["tag"] == "lo":
        continue
    tab.append(dict(design=r["tag"], rdeg=r["rdeg"], corner=r["corner"], temp=r["temp"], cg=r["cg"],
                    iip3_lin_tb=r["iip3"], iip3_other_product=r["iip3_upper"]))
full = []
for name, d in (("v3.1 (ch8 copy)", base), ("iteration 1", it1), ("iteration 2", it2)):
    for k in ((("typical", 27.0), ("ff", -40.0))):
        if k in d:
            full.append(dict(design=name, corner=k[0], temp=k[1], iip3_lin_tb_product=d[k]["iip3_hi_dbm"], iip3_other_product=d[k]["iip3_dbm"]))
    full.append(dict(design=name, corner="worst of 15", iip3_lin_tb_product=min(r["iip3_hi_dbm"] for r in d.values()),
                     iip3_other_product=min(r["iip3_dbm"] for r in d.values())))
(D / "iq_iip3_v2.json").write_text(json.dumps(dict(
    note="ideal-LO lin_tb bench (LNA + one mixer, LO 0.55 V per side, -40 dBm two tones 3.500/3.540 GHz) vs full chain (real VCO + buffers, two mixers, pads + routes); "
         "iip3_lin_tb* = IM3 at 2 f1 - f2 in RF terms (140 MHz IF), the product used in the documented -10.97 dBm",
    lin_tb_bench=tab, full_chain=full), indent=1))
for t in tab:
    print(t)
for t in full:
    print(t)
