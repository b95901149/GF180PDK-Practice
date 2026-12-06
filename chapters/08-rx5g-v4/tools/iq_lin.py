#!/usr/bin/env python3
"""IIP3 / CG of LNA + mixer + bias with an ideal differential LO (the ch6/ch7 lin_tb method), with a design patch.

    cd /root/rx5g_ch8/projects/rx5g_student
    TAG=v31 PATCH="C.CD=0.17e-12;C.CC=0.70e-12;R.RDEG=180" python3 iq_lin.py CORNER TEMP [lo=0.55]
Same bench as rx5g_v7_tutorial/tools/lin_tb.py (one tone -40 dBm for CG; two tones 3.500/3.540 GHz at -45/-40/-35 dBm,
lower IM3 product at 2 f1 - f2 ... IIP3 from the -40 dBm point). Appends to data/iq_lin_<TAG>.jsonl.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import design as D  # noqa: E402
import dsp  # noqa: E402
import sim  # noqa: E402
import system as S  # noqa: E402
import iq_chain as K  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
F1, F2 = 3.500e9, 3.540e9
CORNER, TEMP = sys.argv[1], float(sys.argv[2])
LOPK = float(dict(a.split("=") for a in sys.argv[3:]).get("lo", 0.55))
TAG = os.environ.get("TAG", "new")
PATCH = dict(a.split("=", 1) for a in os.environ.get("PATCH", "").split(";") if a)


def bench(p, tones, name):
    body = [B.lna(p), B.mixer(p), B.bias(p),
            f"Vdd18 vdd18 0 {D.VDD_LNA}", f"Vdd33 vdd33 0 {D.VDD_MIX}", f"Ib vdd33 ibias {D.IBIAS}",
            "Xb ibias vb vbt vcmlo vcmrf vdd33 0 bias",
            "Xl rfin lnaout vdd18 vb 0 lna",
            "Xm lnaout lop lon ifp ifn vdd33 vbt vcmrf vcmlo 0 mixer",
            f"Vlop lop 0 dc 0 sin(0 {LOPK} {D.F_LO})", f"Vlon lon 0 dc 0 sin(0 {-LOPK} {D.F_LO})",
            f"Crfpad rfin 0 {S.PAD_C}", f"Cifp ifp 0 {1e-12 + S.PAD_C}", f"Cifn ifn 0 {1e-12 + S.PAD_C}",
            "Rifpl ifp 0 10k", "Rifnl ifn 0 10k"]
    for i, (f, pdbm) in enumerate(tones):
        body.append(f"Vrf{i} s{i} s{i+1} dc 0 sin(0 {2 * dsp.vpk_from_dbm(pdbm):.6e} {f})")
    body += [f"Vrfg s{len(tones)} 0 0", "Rs s0 rfin 50"]
    B.write_lib(p["SP"])
    ctl = f"tran 2p 230n 0 2p\nwrdata {sim.wr(name)} v(ifp) v(ifn)"
    sim.run(name, "\n".join(body), ctl, corner=CORNER, temp=TEMP)
    d = sim.load(name)
    return dsp.spectrum(d["time"], d["v(ifp)"] - d["v(ifn)"], 30e-9, 230e-9, window="bh")


def job(arg):
    kind, pin = arg
    p = K.patch(B.params(), PATCH)
    import hashlib
    hh = hashlib.md5((os.environ.get("PATCH", "") + str(LOPK)).encode()).hexdigest()[:6]
    tag = f"iqlin_{TAG}_{hh}_{CORNER}_{TEMP:g}_{kind}_{pin:+.0f}".replace("+", "p").replace("-", "m")
    if kind == "cg":
        f, a = bench(p, [(D.F_RF, pin)], tag)
        return kind, pin, float(dsp.tone(f, a, D.F_LO - D.F_RF))
    f, a = bench(p, [(F1, pin), (F2, pin)], tag)
    fa, fb = D.F_LO - F1, D.F_LO - F2
    return kind, pin, (float(dsp.tone(f, a, fa)), float(dsp.tone(f, a, 2 * fa - fb)), float(dsp.tone(f, a, 2 * fb - fa)))


if __name__ == "__main__":
    pins = [-45.0, -40.0, -35.0]
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(job, [("cg", -40.0)] + [("tt", x) for x in pins]))
    cg = 20 * np.log10(res[0][2] / dsp.vpk_from_dbm(-40.0))
    fund = np.array([dsp.dbm(r[2][0]) for r in res[1:]])
    im3 = np.array([dsp.dbm(r[2][1]) for r in res[1:]])
    im3u = np.array([dsp.dbm(r[2][2]) for r in res[1:]])
    iip3 = pins[1] + (fund[1] - im3[1]) / 2
    iip3u = pins[1] + (fund[1] - im3u[1]) / 2
    row = dict(tag=TAG, patch=PATCH, corner=CORNER, temp=TEMP, lo=LOPK, cg=float(cg), iip3=float(iip3), iip3_upper=float(iip3u),
               slope_im3=float(np.polyfit(pins, im3, 1)[0]), rdeg=B.params()["R"]["RDEG"] if "R.RDEG" not in PATCH else float(PATCH["R.RDEG"]))
    print(json.dumps(row), flush=True)
    with open(TUT / "data" / f"iq_lin_{TAG}.jsonl", "a") as fh:
        fh.write(json.dumps(row) + "\n")
