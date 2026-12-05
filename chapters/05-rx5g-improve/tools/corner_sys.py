#!/usr/bin/env python3
"""Topic 1: whole-system process corners (post-layout netlist, pads + routes.json).

    cd /root/rx5g_ch5/projects/rx5g_student
    python3 <tutorial>/tools/corner_sys.py CORNER TEMP VTUNE          # one run at a fixed V_TUNE
    python3 <tutorial>/tools/corner_sys.py CORNER TEMP lock V1 V2     # secant search for f_LO = 3.600 GHz
                                                                      # (what a PLL does), start V1, V2
Every run appends one JSON line to <tutorial>/data/corner_sys.jsonl, with the split of the gain into
LNA (v(lnaout) / v_in at f_RF) and the rest (mixer, incl. the route), and the LO amplitude at the mixer gate.

sim.run() takes corner= and temp=, but system.py calls it without them; here it is wrapped so that every
ngspice run of this process uses the requested corner (FET + MIM + resistor libraries for ff/ss).
"""
import functools
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())          # the project modules live in the working copy
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import design as D  # noqa: E402
import dsp  # noqa: E402
import sim  # noqa: E402
import system  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
F_TARGET = 3.6e9
corner, temp = sys.argv[1], float(sys.argv[2])
system.run = functools.partial(sim.run, corner=corner, temp=temp)
CEX = float(os.environ.get("CEX", "0")) or None
TAG = os.environ.get("TAG", "v11")
SCALE = float(os.environ.get("LNAOUT_SCALE", "1"))


def one(vt):
    p = B.params()
    p["V"]["VTUNE"] = vt
    if CEX:
        p["C"]["CEX"] = CEX * 1e-12
    name = f"c5_{TAG}_{corner}_{temp:g}_{vt:.4f}"
    routes = system.load_routes()
    if SCALE != 1.0:                       # topic 4: what a shorter LNA -> mixer wire would give
        routes["lnaout"] = tuple(v * SCALE for v in routes["lnaout"])     # (R, C, L)
        name += f"_lo{SCALE:g}"
    r = system.conversion(p, -40.0, name=name, pads=True, routes=routes,
                          save_extra="v(lnaout) v(xmix.lopi) v(xmix.loni)")
    d, t = r["d"], r["t"]
    t0 = t[-1] - 200e-9
    f, a = dsp.spectrum(t, d["v(lnaout)"], t0, t[-1], window="hann")
    g_lna = 20 * np.log10(dsp.tone(f, a, D.F_RF) / dsp.vpk_from_dbm(-40.0))
    sel = t >= t0
    lo = d["v(xmix.lopi)"][sel] - d["v(xmix.loni)"][sel]
    cur = dict(re.findall(r"-i\((vvdd\w+)\) = (\S+)", r["log"]))
    row = dict(tag=TAG, cex=CEX, lnaout_scale=SCALE, corner=corner, temp=temp, vt=vt, flo=r["flo"], fif=r["fif"], cg=float(r["cg"]),
               g_lna=float(g_lna), g_mix=float(r["cg"] - g_lna), lo_pk=float(0.25 * (lo.max() - lo.min())),
               i18=float(cur["vvdd18"]), iv=float(cur["vvddv"]), i33=float(cur["vvdd33"]))
    print(f"{TAG} {corner:8s} {temp:5.0f}C VT={vt:.3f}  LO={r['flo']/1e9:.4f} GHz  IF={r['fif']/1e6:6.1f} MHz  "
          f"CG={r['cg']:6.2f} dB (LNA {g_lna:5.2f} + mixer {row['g_mix']:5.2f})  LO,pk={row['lo_pk']:.3f} V  "
          f"I={row['i18']*1e3:.2f}/{row['iv']*1e3:.2f}/{row['i33']*1e3:.2f} mA", flush=True)
    with open(TUT / "data" / "corner_sys.jsonl", "a") as fh:
        fh.write(json.dumps(row) + "\n")
    return row


if sys.argv[3] == "lock":
    v1, v2 = float(sys.argv[4]), float(sys.argv[5])
    r1, r2 = one(v1), one(v2)
    for _ in range(6):
        if abs(r2["flo"] - F_TARGET) < 3e6 or r2["flo"] == r1["flo"]:
            break
        v3 = v2 + (F_TARGET - r2["flo"]) * (v2 - v1) / (r2["flo"] - r1["flo"])
        v3 = float(np.clip(v3, 0.0, 1.8))
        v1, r1, v2 = v2, r2, v3
        r2 = one(v2)
    r2["locked"] = abs(r2["flo"] - F_TARGET) < 3e6
    with open(TUT / "data" / "corner_lock.jsonl", "a") as fh:
        fh.write(json.dumps(r2) + "\n")
    print(f"LOCK {TAG} {corner} {temp:g}C  VT={r2['vt']:.3f}  locked={r2['locked']}  CG={r2['cg']:.2f} dB", flush=True)
else:
    one(float(sys.argv[3]))
