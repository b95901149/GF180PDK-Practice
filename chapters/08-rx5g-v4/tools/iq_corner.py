#!/usr/bin/env python3
"""Whole-system corner run of the chapter-8 receiver (post-layout style netlist: pads + routes.json).

    cd /root/rx5g_ch8/projects/rx5g_student
    IQ=1 TAG=iq python3 <tutorial>/tools/iq_corner.py CORNER TEMP lock V1 V2     # lock f_LO = 3.600 GHz, then extras
    IQ=0 TAG=base ...                                                           # v3.1 baseline (old mixer path)
Env: IQ (0/1), TAG, EXTRA (1: image + two-tone runs after the lock), PATCH="R.RPHI=380;C.CT=3.5e-13" (design patch),
     FIXVT=1 (no lock: run once at V1).
Per corner it records: f_LO, per-path conversion gain (lock-in at the IF, so no window scalloping), LNA gain, LO
swing at the mixer gate(s), quadrature phase of the LO gates, supply currents (also the new buffers), and with EXTRA:
IRR (I + jQ, wanted vs image, raw and LNA-corrected) and IIP3 (I path, two tones 3.500/3.540 GHz at -40 dBm).
Appends to data/iq_corner_<TAG>.jsonl.
"""
import functools
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import design as D  # noqa: E402
import dsp  # noqa: E402
import sim  # noqa: E402
import system  # noqa: E402
import iq_chain as K  # noqa: E402
from iqlib2 import li  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
F_TARGET = 3.6e9
corner, temp = sys.argv[1], float(sys.argv[2])
system.run = functools.partial(sim.run, corner=corner, temp=temp)
IQ = os.environ.get("IQ", "1") == "1"
TAG = os.environ.get("TAG", "iq")
EXTRA_MODE = os.environ.get("EXTRA", "1")        # 1 = image + IIP3, img = image only, 0 = none
EXTRA = EXTRA_MODE != "0"
PATCH = dict(a.split("=", 1) for a in os.environ.get("PATCH", "").split(";") if a)
PIN = -40.0
VIN = dsp.vpk_from_dbm(PIN)
SAVE = ("v(lnaout) v(xmix.lopi) v(xmix.loni) i(viso) i(vib) i(vqb)" if IQ else "v(lnaout) v(xmix.lopi) v(xmix.loni)")
if IQ:
    SAVE += " v(xqmix.lopi) v(xqmix.loni) v(q_ifp) v(q_ifn)"


def sim_tones(vt, tones, name):
    p = K.patch(B.params(), PATCH)
    p["V"]["VTUNE"] = vt
    routes = system.load_routes(os.environ["ROUTES"]) if os.environ.get("ROUTES") else system.load_routes()
    for kv in filter(None, os.environ.get("RSCALE", "").split(",")):   # e.g. iso_p:0.2,iso_n:0.2 (R, C, L scaled)
        k, f = kv.split(":"); routes[k] = tuple(x * float(f) for x in routes[k])
    return system.tran(p, tones, name, pads=True, routes=routes, iq=IQ, save_extra=SAVE)


def tag_of(vt, kind):
    return f"c8_{TAG}_{os.getpid()}_{corner}_{temp:g}_{vt:.4f}_{kind}"


def analyse_one(r, frf, tag):
    d, t = r["d"], r["t"]
    t0, t1 = t[-1] - 200e-9, t[-1]
    flo = r["flo"]
    fif = abs(flo - frf)
    out = dict(flo=flo, fif=fif)
    i = d["v(ifp)"] - d["v(ifn)"]
    ci = li(t, i, t0, t1, fif)
    out["cg_i"] = float(20 * np.log10(abs(ci) / VIN))
    out["g_lna"] = float(20 * np.log10(abs(li(t, d["v(lnaout)"], t0, t1, frf)) / VIN))
    sel = t >= t0
    lp, ln = d["v(xmix.lopi)"][sel], d["v(xmix.loni)"][sel]
    out["lo_diff_pk"] = float(0.5 * np.ptp(lp - ln))
    out["lo_se_pk"] = float(0.25 * (np.ptp(lp) + np.ptp(ln)))
    out["lo_pk_v31def"] = float(0.25 * np.ptp(lp - ln))        # definition used by ch7 corner_sys (= diff_pk / 2)
    if IQ:
        q = d["v(q_ifp)"] - d["v(q_ifn)"]
        cq = li(t, q, t0, t1, fif)
        out["cg_q"] = float(20 * np.log10(abs(cq) / VIN))
        z = i + 1j * q
        out["z_pos"] = float(abs(li(t, z, t0, t1, +fif)))
        out["z_neg"] = float(abs(li(t, z, t0, t1, -fif)))
        qp, qn = d["v(xqmix.lopi)"][sel], d["v(xqmix.loni)"][sel]
        out["q_lo_diff_pk"] = float(0.5 * np.ptp(qp - qn))
        vi, vq = d["v(xmix.lopi)"] - d["v(xmix.loni)"], d["v(xqmix.lopi)"] - d["v(xqmix.loni)"]
        cI, cQ = li(t, vi, t0, t1, flo), li(t, vq, t0, t1, flo)
        out["lo_dphi"] = float(np.degrees(np.angle(cQ / cI)))
        out["lo_quad_err"] = float(abs(abs(out["lo_dphi"]) - 90.0))
        out["lo_damp_db"] = float(20 * np.log10(abs(cQ) / abs(cI)))
        for k in ("viso", "vib", "vqb"):
            out["i_" + k] = float(d[f"i({k})"][sel].mean())
    cur = dict(re.findall(r"-i\((vvdd\w+)\) = (\S+)", r["log"]))
    out.update(i18=float(cur["vvdd18"]), iv=float(cur["vvddv"]), i33=float(cur["vvdd33"]))
    return out


def one(vt, frf=D.F_RF):
    r = sim_tones(vt, [(frf, PIN)], tag_of(vt, "1t"))
    row = analyse_one(r, frf, "1t")
    row["vt"] = vt
    print(f"{TAG} {corner:8s} {temp:5.0f}C VT={vt:.3f} LO={row['flo']/1e9:.4f} GHz CG_i={row['cg_i']:6.2f}"
          + (f" CG_q={row['cg_q']:6.2f}" if IQ else "") + f" LO diffpk={row['lo_diff_pk']:.3f}"
          + (f" Q={row['q_lo_diff_pk']:.3f} quad={row['lo_dphi']:.2f}" if IQ else "")
          + f" I={row['i18']*1e3:.1f}/{row['iv']*1e3:.1f}/{row['i33']*1e3:.1f}", flush=True)
    return row, r


def extras(vt, row, r_w):
    flo = row["flo"]
    out = {}
    if IQ:
        f_img = 2 * flo - D.F_RF
        r_i = sim_tones(vt, [(f_img, PIN)], tag_of(vt, "img"))
        im = analyse_one(r_i, f_img, "img")
        # wanted tone sits on one sign of the complex IF (z = I + jQ); compare the image on that same sign
        w_key = "z_pos" if row["z_pos"] > row["z_neg"] else "z_neg"
        out.update(img_z_pos=im["z_pos"], img_z_neg=im["z_neg"], g_lna_img=im["g_lna"], cg_i_img=im["cg_i"], w_key=w_key)
        out["irr_raw_db"] = float(20 * np.log10(row[w_key] / im[w_key]))
        # remove the LNA's own selectivity (3.5 vs 3.7 GHz): refer both to the LNA output
        out["irr_corr_db"] = float(out["irr_raw_db"] + (im["g_lna"] - row["g_lna"]))
    if EXTRA_MODE == "img":
        return out
    # two tones for IIP3 (I path)
    f1, f2 = 3.500e9, 3.540e9
    res = []
    for pin in (-40.0, -35.0):
        r2 = sim_tones(vt, [(f1, pin), (f2, pin)], tag_of(vt, f"2t{pin:g}"))
        t, d = r2["t"], r2["d"]
        t0, t1 = t[-1] - 200e-9, t[-1]
        i = d["v(ifp)"] - d["v(ifn)"]
        fa, fb = r2["flo"] - f1, r2["flo"] - f2
        fund = abs(li(t, i, t0, t1, fa))
        im3 = abs(li(t, i, t0, t1, 2 * fb - fa))
        im3u = abs(li(t, i, t0, t1, 2 * fa - fb))
        res.append((pin, fund, im3, im3u))
    pin, fund, im3, im3u = res[0]
    out["iip3_dbm"] = float(pin + (dsp.dbm(fund) - dsp.dbm(im3)) / 2)
    out["iip3_hi_dbm"] = float(pin + (dsp.dbm(fund) - dsp.dbm(im3u)) / 2)
    out["iip3_m35_dbm"] = float(res[1][0] + (dsp.dbm(res[1][1]) - dsp.dbm(res[1][2])) / 2)
    out["im3_slope"] = float((dsp.dbm(res[1][2]) - dsp.dbm(res[0][2])) / 5.0)
    return out


if __name__ == "__main__":
    mode = sys.argv[3]
    final = None
    if mode == "lock":
        v1, v2 = float(sys.argv[4]), float(sys.argv[5])
        r1, _ = one(v1)
        r2, rr = one(v2)
        for _ in range(7):
            if abs(r2["flo"] - F_TARGET) < 1.5e6 or r2["flo"] == r1["flo"]:
                break
            v3 = float(np.clip(v2 + (F_TARGET - r2["flo"]) * (v2 - v1) / (r2["flo"] - r1["flo"]), 0.0, 1.8))
            v1, r1, v2 = v2, r2, v3
            r2, rr = one(v2)
        final, rfin = r2, rr
        final["locked"] = bool(abs(final["flo"] - F_TARGET) < 1.5e6)
    else:
        final, rfin = one(float(mode))
        final["locked"] = None
    final.update(tag=TAG, iq=IQ, corner=corner, temp=temp, patch=PATCH)
    if EXTRA:
        final.update(extras(final["vt"], final, rfin))
    with open(TUT / "data" / f"iq_corner_{TAG}.jsonl", "a") as fh:
        fh.write(json.dumps(final) + "\n")
    print("DONE", json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in final.items() if k not in ("patch",)}), flush=True)
