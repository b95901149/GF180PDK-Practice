#!/usr/bin/env python3
"""Topic 2: make S11 < -10 dB cover 3.3-3.8 GHz in every corner (post-layout LNA).

At the ff corner C_gs is smaller and the input match moves up (band starts at 3.45 GHz). The cheapest
knob is C_EX (extra gate-source MIM): only the size of one capacitor changes in the layout, no spiral.
Sweep C_EX, run all six corners each time, report the worst-case band edges, NF and S21.

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/lna_ff_fix.py
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import system as S  # noqa: E402
import tb_lna  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
CORNERS = [("typical", None), ("ff", None), ("ss", None), ("fs", None), ("sf", None), ("typical", 85.0)]
BAND = (3.3e9, 3.8e9)
rows = []
cex_list = [float(a) for a in sys.argv[1:]] or [0.13, 0.16, 0.19, 0.22, 0.25, 0.28, 0.31]
for cex in cex_list:
    p = {**B.params(), "PAR": S.load_routes()}
    p["C"]["CEX"] = cex * 1e-12
    res = []
    for c, t in CORNERS:
        r = tb_lna.evaluate(p, name=f"ff_fix_{c}_{t}", corner=c, temp=t, f1=3.0e9, f2=4.2e9, npts=121)
        m = (r["f"] >= BAND[0]) & (r["f"] <= BAND[1])
        s11max = float(20 * np.log10(abs(r["s11"][m])).max())
        nfmax = float(r["nf"][m].max())
        res.append(dict(corner=c if t is None else f"{c}{t:g}C", s11max=s11max, nf=r["at"]["nf"], nfmax=nfmax,
                        s21=r["at"]["s21"], lo=r["s11_band"][0], hi=r["s11_band"][1]))
    worst = max(x["s11max"] for x in res)
    typ = res[0]
    row = dict(cex=cex, worst_s11_in_band=worst, typ_nf=typ["nf"], typ_s21=typ["s21"],
               worst_nf_in_band=max(x["nfmax"] for x in res), corners=res)
    rows.append(row)
    print(f"C_EX={cex:.2f} pF  worst S11 in 3.3-3.8 GHz = {worst:6.1f} dB   typical: NF {typ['nf']:.2f} dB, "
          f"S21 {typ['s21']:.2f} dB, band {typ['lo']/1e9:.2f}-{typ['hi']/1e9:.2f} GHz   "
          f"worst NF in band {row['worst_nf_in_band']:.2f} dB")
    print("     " + "  ".join(f"{x['corner']}:{x['lo']/1e9:.2f}-{x['hi']/1e9:.2f}" for x in res))
(TUT / "data" / "lna_ff_fix.json").write_text(json.dumps(rows, indent=1))
