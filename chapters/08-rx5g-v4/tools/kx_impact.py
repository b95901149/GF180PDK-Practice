#!/usr/bin/env python3
"""Impact of spiral mutual coupling on the v3.1 LNA and VCO (post-layout routes, K from k_matrix_v31.json).

    cd /root/ch8_kx/projects/rx5g_student && python3 <tutorial>/tools/kx_impact.py lna|vco

Nothing in the design files is edited: tb_lna.netlist / tb_vco.netlist are wrapped so the K lines made by
kextract.cmd_emit are appended at the top level of the bench netlist.  `scale` multiplies every k
(1 = extracted, 3 = what a larger ground-plane-free uncertainty would look like) so the sensitivity is visible.
"""
import functools
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kextract as kx  # noqa: E402

TUT = HERE.parent
KJ = TUT / "data" / "k_matrix_v31.json"
SCALE = {"scale": 0.0}


def with_k(net_fn, kmin=0.0):
    @functools.wraps(net_fn)
    def f(*a, **kw):
        net = net_fn(*a, **kw)
        s = SCALE["scale"]
        if s == 0.0:
            return net
        kd = json.load(open(KJ))
        kd["k_for_design_L"] = (np.array(kd["k_for_design_L"]) * s).tolist()
        tmp = TUT / "data" / "_k_scaled.json"
        tmp.write_text(json.dumps(kd))
        new, paths = kx.cmd_emit(None, str(tmp), None, kmin, "M", text=net)
        tmp.unlink()
        SCALE["paths"] = sorted(paths)
        return new
    return f


def lna():
    import blocks as B
    import system as S
    import tb_lna
    tb_lna.netlist = with_k(tb_lna.netlist)
    rows = {}
    for corner, temp in (("typical", None), ("ss", None), ("ff", None), ("typical", 85.0)):
        for tag, sc in (("k0", 0.0), ("k1", 1.0), ("k3", 3.0)):
            SCALE["scale"] = sc
            p = {**B.params(), "PAR": S.load_routes()}
            p["C"]["CEX"] = 0.27e-12
            nm = f"kx_lna_{corner}_{temp}_{tag}"
            r = tb_lna.evaluate(p, name=nm, corner=corner, temp=temp, f1=1e9, f2=8e9, npts=281)
            f = r["f"]
            i35 = int(np.argmin(abs(f - 3.5e9)))
            band = (f >= 3.3e9) & (f <= 3.8e9)
            s11db = 20 * np.log10(abs(r["s11"]))
            row = dict(s11_3p5=float(s11db[i35]), s21_3p5=float(20 * np.log10(abs(r["s21"][i35]))),
                       s21_phase_3p5=float(np.degrees(np.angle(r["s21"][i35]))),
                       s12_3p5=float(20 * np.log10(abs(r["s12"][i35]))), nf_3p5=float(r["nf"][i35]),
                       s11_worst_band=float(s11db[band].max()), s11_max_1_8=float(s11db.max()),
                       s11_band_lo=float(r["s11_band"][0]), s11_band_hi=float(r["s11_band"][1]),
                       mu_min=float(r["mu"].min()), f_mu_min=float(f[np.argmin(r["mu"])]),
                       k_min=float(r["k"].min()), f_k_min=float(f[np.argmin(r["k"])]),
                       coils=SCALE.get("paths"))
            rows[f"{corner}{'' if temp is None else temp}_{tag}"] = row
            print(f"{corner:7s} {str(temp):5s} {tag}: S11 {row['s11_3p5']:6.2f} S21 {row['s21_3p5']:5.2f} dB "
                  f"S12 {row['s12_3p5']:6.1f} NF {row['nf_3p5']:4.2f} | worst S11 3.3-3.8 {row['s11_worst_band']:6.2f} | "
                  f"mu_min {row['mu_min']:.3f}@{row['f_mu_min']/1e9:.2f}G Kf_min {row['k_min']:.2f}@{row['f_k_min']/1e9:.2f}G "
                  f"| S11<-10 {row['s11_band_lo']/1e9:.2f}-{row['s11_band_hi']/1e9:.2f}", flush=True)
    (TUT / "data" / "kx_impact_lna.json").write_text(json.dumps(rows, indent=1))


def vco():
    import blocks as B
    import tb_vco
    tb_vco.netlist = with_k(tb_vco.netlist)
    rows = []
    for vt in (None, 0.0, 1.8):
        for tag, sc in (("k0", 0.0), ("k1", 1.0), ("k3", 3.0)):
            SCALE["scale"] = sc
            p = B.params()
            nm = f"kx_vco_{vt}_{tag}"
            r = tb_vco.osc(p, vtune=vt, name=nm)
            rows.append(dict(vtune=p["V"]["VTUNE"] if vt is None else vt, case=tag, scale=sc, flo_GHz=r["fosc"] / 1e9,
                             vdiff=r["amp_diff"], lo1_dbm=float(r["lo1_dbm"]), h2=float(r["h2"]), lopi_amp=float(r["lopi_amp"]),
                             coils=SCALE.get("paths") if sc else None))
            print(f"VT={rows[-1]['vtune']:.2f} {tag}: {tb_vco.line(r)}", flush=True)
    (TUT / "data" / "kx_impact_vco.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    {"lna": lna, "vco": vco}[sys.argv[1]]()
