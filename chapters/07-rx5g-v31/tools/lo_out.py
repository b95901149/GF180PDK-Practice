#!/usr/bin/env python3
"""Topic D: post-layout LO output bench (real VCO -> LO buffer -> LPF -> Wilkinson -> lo1/lo2, 50 ohm loads).

    cd /root/rx5g_ch7/projects/rx5g_student
    python3 <tutorial>/tools/lo_out.py --corner typical --temp 27 --out <tutorial>/data/lo_out_typ.json [--vtune 0.68]

Netlist = system.top(pads=True, routes=lay/routes.json): the complete v3 chip (supply pads + bond wires, every routed
wire as series R-L with C/2 at each end), so the LO buffer is driven by the real VCO tank exactly as in the system
benches (the mixer gate also loads the tank). The RF input is terminated in 50 ohm, no RF tone.
Measured: fundamental / 2nd harmonic at lo1, lo2 (Hann-windowed DFT over the last 60 ns, same window for both ports so the
phase difference is valid), and S22 at 3.6 GHz from a small-signal AC run (current probe at the pad, oscillator at its
DC operating point, buffer biased, the other port terminated in 50 ohm; Zout = Zpar || -50 removed analytically).
Mutual coupling between the spirals is not modelled (blocks.ind uses isolated spiral models), so phase/amplitude
imbalance is only the imbalance from layout routes (lo1 vs lo2 wires, pads) - a lower bound.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import design as D  # noqa: E402
import dsp  # noqa: E402
import sim  # noqa: E402
import system as S  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--corner", default="typical", choices=["typical", "ss", "ff"])
ap.add_argument("--temp", type=float, default=27.0)
ap.add_argument("--vtune", type=float, default=None, help="default: design V_TUNE (3.6 GHz, PLL-locked value)")
ap.add_argument("--out", default=None)
ap.add_argument("--tstop", type=float, default=130e-9)
ap.add_argument("--twin", type=float, default=60e-9)
a = ap.parse_args()

p = B.params()
if a.vtune is not None:
    p["V"]["VTUNE"] = a.vtune
name = f"lo_out_{a.corner}_{a.temp:g}"
B.write_lib(p["SP"])
body = S.top(p, pads=True, routes=S.load_routes()) + """
Rrfs rfin 0 50
Iac1 0 lo1 dc 0 ac 1
Iac2 0 lo2 dc 0 ac 0
"""
ctl = f"""
op
ac lin 1 3.6g 3.6g
wrdata {sim.wr(name + '_ac1')} v(lo1)
alter Iac1 ac = 0
alter Iac2 ac = 1
ac lin 1 3.6g 3.6g
wrdata {sim.wr(name + '_ac2')} v(lo2)
tran 2p {a.tstop} 0 2p
wrdata {sim.wr(name)} v(lo1) v(lo2) v(tp) v(tn)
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

res = dict(corner=a.corner, temp=a.temp, vtune=p["V"]["VTUNE"], f_osc_GHz=f0 / 1e9,
           drive="real VCO tank (system.top, pads+routes)")
X = {}
for port in ("lo1", "lo2"):
    v = d[f"v({port})"]
    f1, f2 = dft(v, f0), dft(v, 2 * f0)
    X[port] = f1
    res[f"p_{port}_dBm"] = float(dsp.dbm(abs(f1)))
    res[f"h2_{port}_dBc"] = float(20 * np.log10(abs(f2) / abs(f1)))
res["dA_dB"] = res["p_lo1_dBm"] - res["p_lo2_dBm"]
res["dphi_deg"] = float(np.degrees(np.angle(X["lo1"] / X["lo2"])))
for i, port in ((1, "lo1"), (2, "lo2")):
    z = sim.load(f"{name}_ac{i}")[f"v({port})"][0]          # current probe: Z of (Zout || 50)
    zo = 1 / (1 / z - 1 / 50)
    res[f"s22_{port}_dB"] = float(20 * np.log10(abs((zo - 50) / (zo + 50))))
    res[f"zout_{port}_ohm"] = [float(zo.real), float(zo.imag)]
print(json.dumps(res, indent=1))
if a.out:
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
