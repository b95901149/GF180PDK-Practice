#!/usr/bin/env python3
"""Chapter 8: LNA input retune for the v4 RF pad (pd2nw 3 x 100 um + nd2ps 100 um + 55 fF pad metal).

    cd /root/rx5g_ch8/projects/rx5g_student
    python3 <tutorial>/tools/lna_retune.py before|after cex=0.27 [lgscale=1.0] [cpad=55] [tag=x]

6 LNA corners (tt/ff/ss/fs/sf 27 C, tt 85 C), 1-8 GHz S-parameters (25 MHz step, 281 points), routes_v4.json.
Reports worst S11 in 3.3-3.8 GHz, NF at 3.6 GHz and band mean, S21, mu min 1-8 GHz, and the -10 dB S11 band.
"""
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, os.getcwd())
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import design as D  # noqa: E402
import system as S  # noqa: E402
import tb_lna  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
CORNERS = [("typical", None), ("ff", None), ("ss", None), ("fs", None), ("sf", None), ("typical", 85.0)]
mode = sys.argv[1]
opt = dict(a.split("=") for a in sys.argv[2:])
CEX = float(opt.get("cex", 0.27))
CPAD = float(opt.get("cpad", 55.0))
TAG = opt.get("tag", f"{mode}_{CEX:g}_{opt.get('lg', '1')}")
_lna = B.lna


def lna_v4(p):
    s = _lna(p)
    if mode == "after":
        s = re.sub(r"(Desdp rfin vdd diode_pd2nw_03v3) area=\S+ pj=\S+", r"\1 area=300p pj=606u", s)
        s = s.replace(".subckt lna rfin out vdd vb gnd", f".subckt lna rfin out vdd vb gnd\nCpadmetal rfin gnd {CPAD}f", 1)
    return s


B.lna = lna_v4


def one(ct):
    corner, temp = ct
    p = {**B.params(), "PAR": S.load_routes(TUT / "data" / "routes_v4.json")}
    p["C"]["CEX"] = CEX * 1e-12
    if "lg" in opt:                       # hook for an L_G change: "turns,w,s,outer"
        from spiral import Spiral
        t, w, s_, o = map(float, opt["lg"].split(","))
        p["SP"]["LG"] = Spiral("ind_lg", t, w, s_, o)
    r = tb_lna.evaluate(p, name=f"lnaret_{TAG}_{corner}_{temp}", corner=corner, temp=temp, f1=1e9, f2=8e9, npts=281)
    f = r["f"]
    m = (f >= 3.3e9) & (f <= 3.8e9)
    i36 = int(np.argmin(abs(f - 3.6e9)))
    db11 = 20 * np.log10(abs(r["s11"]))
    return dict(corner=corner if temp is None else f"{corner}{temp:g}C",
                s11_worst=float(db11[m].max()), s11_36=float(db11[i36]), nf_36=float(r["nf"][i36].real),
                nf_band_mean=float(r["nf"][m].real.mean()), nf_band_max=float(r["nf"][m].real.max()),
                s21_36=float(20 * np.log10(abs(r["s21"][i36]))), mu_min=float(min(r["mu"])),
                mu_min_f=float(f[int(np.argmin(r["mu"]))]), k_min=float(r["k"].min()),
                s11_band_lo=float(r["s11_band"][0]), s11_band_hi=float(r["s11_band"][1]),
                idd_ma=float(r["op"]["idd"] * 1e3))


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(one, CORNERS))
    row = dict(mode=mode, cex_pF=CEX, cpad_fF=CPAD if mode == "after" else 0, lg=opt.get("lg", "design"),
               worst_s11=max(x["s11_worst"] for x in res), nf_typ_36=res[0]["nf_36"],
               nf_worst_36=max(x["nf_36"] for x in res), mu_min=min(x["mu_min"] for x in res), corners=res)
    print(f"{mode} cex={CEX} lg={row['lg']}: worst S11 3.3-3.8 {row['worst_s11']:.2f} dB, NF typ {row['nf_typ_36']:.3f}, "
          f"mu_min {row['mu_min']:.2f}")
    for x in res:
        print(f"  {x['corner']:10s} S11w {x['s11_worst']:6.2f} S11@3.6 {x['s11_36']:6.2f} NF36 {x['nf_36']:.3f} "
              f"NFbm {x['nf_band_mean']:.3f} S21 {x['s21_36']:5.2f} mu {x['mu_min']:.2f}@{x['mu_min_f']/1e9:.2f} "
              f"band {x['s11_band_lo']/1e9:.2f}-{x['s11_band_hi']/1e9:.2f}")
    out = TUT / "data" / f"lna_retune_{TAG}.json"
    out.write_text(json.dumps(row, indent=1))
