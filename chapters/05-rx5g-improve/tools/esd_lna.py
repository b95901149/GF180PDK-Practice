#!/usr/bin/env python3
"""Topic 5: dual-diode ESD protection at the RF input pad, and what it costs the LNA.

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/esd_lna.py [L1 L2 ...] [cex=0.21]

Classic RF ESD: diode_pd2nw_03v3 from the pad to VDD18 (P+ in N-well) and diode_nd2ps_03v3 from GND
to the pad (N+ in P-sub). An ESD current goes to a rail through a forward diode; rail clamps are not
part of this check. Each diode is a strip 1 um wide and L um long (area L um^2, perimeter 2L + 2 um);
HBM robustness scales with the perimeter, roughly 2 kV HBM for L ~ 100 um in a 3.3 V process
(order of magnitude; the foundry ESD guide sets the real number).
The diodes add junction capacitance at the pad, ahead of the gate inductor: the match moves down.
For every size, all six corners are run (post-layout LNA, C_EX from topic 2).
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import sim  # noqa: E402
import system as S  # noqa: E402
import tb_lna  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
CORNERS = [("typical", None), ("ff", None), ("ss", None), ("fs", None), ("sf", None), ("typical", 85.0)]
BAND = (3.3e9, 3.8e9)
args = [a for a in sys.argv[1:] if "=" not in a]
opt = dict(a.split("=") for a in sys.argv[1:] if "=" in a)
CEX = float(opt.get("cex", 0.21))
TAG = opt.get("tag", "")          # e.g. tag=_v2: the v2 project already has the ESD diodes in blocks.lna -> run with L = 0
sizes = [float(a) for a in args] or [0.0, 50.0, 100.0, 150.0]

_netlist = tb_lna.netlist
STATE = {}


def netlist_esd(p):
    s = _netlist(p)
    L = STATE["L"]
    if L <= 0:
        return s
    lib = STATE["corner"] if STATE["corner"] in ("ss", "ff") else "typical"
    return s + (f"\n.lib {sim.MODELS}/sm141064.ngspice diode_{lib}\n"
                f"Desdp rfin vdd diode_pd2nw_03v3 area={L}p pj={2 * L + 2}u\n"
                f"Desdn 0 rfin diode_nd2ps_03v3 area={L}p pj={2 * L + 2}u\n")


tb_lna.netlist = netlist_esd
rows = []
for L in sizes:
    p = {**B.params(), "PAR": S.load_routes()}
    p["C"]["CEX"] = CEX * 1e-12
    STATE["L"] = L
    res = []
    for c, t in CORNERS:
        STATE["corner"] = c
        r = tb_lna.evaluate(p, name=f"c5_esd{TAG}_{L:g}_{CEX:g}_{c}_{t}", corner=c, temp=t, f1=3.0e9, f2=4.2e9, npts=121)
        m = (r["f"] >= BAND[0]) & (r["f"] <= BAND[1])
        res.append(dict(corner=c if t is None else f"{c}{t:g}C", s11max=float(20 * np.log10(abs(r["s11"][m])).max()),
                        nf=float(r["at"]["nf"]), nfmax=float(r["nf"][m].max()), s21=float(r["at"]["s21"]),
                        lo=float(r["s11_band"][0]), hi=float(r["s11_band"][1])))
    typ = res[0]
    row = dict(L=L, cex=CEX, worst_s11_in_band=max(x["s11max"] for x in res), typ_nf=typ["nf"], typ_s21=typ["s21"],
               worst_nf_in_band=max(x["nfmax"] for x in res), corners=res)
    rows.append(row)
    print(f"L={L:5.0f} um  C_EX={CEX:.2f} pF  worst S11 in band {row['worst_s11_in_band']:6.1f} dB  typical NF "
          f"{typ['nf']:.2f} dB  S21 {typ['s21']:.2f} dB  band {typ['lo']/1e9:.2f}-{typ['hi']/1e9:.2f} GHz  "
          f"worst NF in band {row['worst_nf_in_band']:.2f} dB", flush=True)
    print("     " + "  ".join(f"{x['corner']}:{x['lo']/1e9:.2f}-{x['hi']/1e9:.2f}" for x in res), flush=True)
out = TUT / "data" / f"esd_lna_cex{CEX:g}{TAG}.json"
out.write_text(json.dumps(rows, indent=1))
