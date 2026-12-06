#!/usr/bin/env python3
"""Whole-chip LO bench with spiral coupling: LO leakage at the RF pad and lo1/lo2 amplitude/phase.

    cd /root/ch8_kx/projects/rx5g_student && python3 <tutorial>/tools/kx_lo.py --scale 1 --out <tutorial>/data/kx_lo_s1.json

Same bench as rx5g_v7_tutorial/tools/lo_out.py (system.top with pads and routed wires, RF input in 50 ohm, lo1/lo2 in
50 ohm, Hann-windowed DFT over the last 60 ns) plus: K lines from k_matrix_v4.json appended at the top level
(--scale multiplies every k, 0 = no coupling), and v(rfin) measured (the 50 ohm termination at the pad, so the level is the
LO power that leaks out through the LNA input).  No design file is modified.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import blocks as B  # noqa: E402
import dsp  # noqa: E402
import kextract as kx  # noqa: E402
import sim  # noqa: E402
import system as S  # noqa: E402

TUT = HERE.parent
ap = argparse.ArgumentParser()
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--pairs", default=None, help="keep only these pairs, e.g. LS-LT1,LG-LD (others k=0); default all")
ap.add_argument("--tag", default="")
ap.add_argument("--corner", default="typical")
ap.add_argument("--temp", type=float, default=27.0)
ap.add_argument("--out", default=None)
ap.add_argument("--tstop", type=float, default=130e-9)
ap.add_argument("--twin", type=float, default=60e-9)
a = ap.parse_args()

p = B.params()
name = f"kx_lo_s{a.scale:g}{a.tag}_{a.corner}_{a.temp:g}"
B.write_lib(p["SP"])
body = S.top(p, pads=True, routes=S.load_routes(TUT / "data" / "routes_v4.json"), iq=True) + """
Rrfs rfin 0 50
"""
npaths = None
if a.scale != 0:
    kd = json.load(open(TUT / "data" / "k_matrix_v4.json"))
    K_ = np.array(kd["k_for_design_L"]) * a.scale
    if a.pairs:
        keep = np.zeros_like(K_)
        for pr in a.pairs.split(","):
            x, y = pr.split("-")
            i, j = kd["names"].index(x), kd["names"].index(y)
            keep[i, j] = keep[j, i] = 1
        K_ = K_ * keep
    kd["k_for_design_L"] = K_.tolist()
    tmp = TUT / "data" / f"_k_scaled_{os.getpid()}.json"
    tmp.write_text(json.dumps(kd))
    body, paths = kx.cmd_emit(None, str(tmp), None, 0.0, "M", text=body)
    tmp.unlink()
    npaths = sorted(paths)
ctl = f"""
op
tran 2p {a.tstop} 0 2p
wrdata {sim.wr(name)} v(lo1) v(lo2) v(tp) v(tn) v(rfin)
"""
sim.run(name, body, ctl, timeout=7200, corner=a.corner, temp=a.temp)
d = sim.load(name)
t = d["time"]
t1, t0 = a.tstop, a.tstop - a.twin
tu = np.arange(t0, t1, 2e-12)
w = np.hanning(len(tu))


def dft(v, f):
    x = np.interp(tu, t, v) * w
    return 2 * np.sum(x * np.exp(-2j * np.pi * f * (tu - t0))) / w.sum()


vd = np.interp(tu, t, d["v(tp)"] - d["v(tn)"]) * w
fr = np.fft.rfftfreq(len(tu), 2e-12)
sp = np.abs(np.fft.rfft(vd))
m = (fr > 3.0e9) & (fr < 4.2e9)
k = np.argmax(np.where(m, sp, 0))
msk = (fr > fr[k] - 20e6) & (fr < fr[k] + 20e6)
f0 = float((fr[msk] * sp[msk] ** 2).sum() / (sp[msk] ** 2).sum())
res = dict(scale=a.scale, pairs=a.pairs, corner=a.corner, temp=a.temp, f_osc_GHz=f0 / 1e9, coils=npaths)
X = {}
for port in ("lo1", "lo2", "rfin"):
    v = d[f"v({port})"]
    X[port] = dft(v, f0)
    res[f"p_{port}_dBm"] = float(dsp.dbm(abs(X[port])))
    res[f"h2_{port}_dBc"] = float(20 * np.log10(abs(dft(v, 2 * f0)) / abs(X[port])))
res["dA_dB"] = res["p_lo1_dBm"] - res["p_lo2_dBm"]
res["dphi_deg"] = float(np.degrees(np.angle(X["lo1"] / X["lo2"])))
res["lo_leak_rfin_dBm"] = res["p_rfin_dBm"]
print(json.dumps(res, indent=1))
if a.out:
    Path(a.out).write_text(json.dumps(res, indent=1))
