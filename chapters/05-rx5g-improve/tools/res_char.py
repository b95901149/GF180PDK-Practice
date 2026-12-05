#!/usr/bin/env python3
"""Topic 1: resistance of the two poly resistor types across corners (what the corner libraries do).

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/res_char.py
"""
import os
import re
import sys

sys.path.insert(0, os.getcwd())
import sim  # noqa: E402

CASES = [("ppolyf_s", 137.0, 2.0), ("ppolyf_s", 13.7, 2.0), ("ppolyf_u_1k", 2.0, 1.0), ("ppolyf_u_1k", 2.0, 2.0),
         ("ppolyf_u_1k", 2.0, 4.0), ("ppolyf_u_1k", 2.0, 40.0), ("ppolyf_u_1k", 9.83, 1.0)]
body = "\n".join(f"V{i} n{i} 0 0.1\nXr{i} n{i} 0 0 {m} r_length={l}u r_width={w}u" for i, (m, l, w) in enumerate(CASES))
ctl = "op\nprint " + " ".join(f"i(v{i})" for i in range(len(CASES)))
res = {}
for corner in ("typical", "ss", "ff"):
    for t in (27, 85):
        log = sim.run(f"c5_res_{corner}_{t}", body, ctl, corner=corner, temp=t)
        res[(corner, t)] = [0.1 / -float(x) for x in re.findall(r"i\(v\d+\)\s*=\s*(\S+)", log)]
print(f"{'model':12s} {'l':>6s} {'w':>5s} " + " ".join(f"{c}/{t}C".rjust(11) for c, t in res))
for i, (m, l, w) in enumerate(CASES):
    print(f"{m:12s} {l:6.2f} {w:5.1f} " + " ".join(f"{res[k][i]:11.1f}" for k in res))
