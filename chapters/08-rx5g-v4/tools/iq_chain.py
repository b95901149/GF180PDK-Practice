#!/usr/bin/env python3
"""Chapter 8, workstream 1a: quadrature LO chain test bench (no LNA / RF path).

    cd /root/rx5g_ch8/projects/rx5g_student
    python3 <tutorial>/tools/iq_chain.py vco  CORNER TEMP VTUNE [key=val ...]     # real VCO, free running
    python3 <tutorial>/tools/iq_chain.py ideal CORNER TEMP FGHZ AMP [key=val ...] # ideal differential tank source

key=val patches the design tables: R.RPHI=310 C.CPHQ=1.01e-13 C.CT=3.7e-13 V.VOS_I=0.01 FET.MQ.w=50 ... ,
or scale factors rs.RPHI=1.01 (multiply). Measurements are taken at the mixer gates:
phase of Q (lopi_q - loni_q) relative to I (lopi - loni), amplitude ratio, swings, buffer currents.
"""
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import design as D  # noqa: E402
import sim  # noqa: E402
from iqlib import lockin, quad, zero_cross_freq  # noqa: E402

TUT = Path(__file__).resolve().parents[1]


def patch(p, kv):
    for k, v in kv.items():
        parts = k.split(".")
        if parts[0] == "rs":                       # scale factor on a table entry
            for tab in ("R", "C"):
                if parts[1] in p[tab]:
                    p[tab][parts[1]] *= float(v)
        elif parts[0] == "FET":
            p["FET"][parts[1]][parts[2]] = float(v)
        else:
            p[parts[0]][parts[1]] = float(v)
    return p


def netlist(p, src):
    TB = "vbq" if p["V"].get("BQ", 1.0) else "vbt"
    return f"""
{B.all_blocks(p)}
Vdd33 vdd33 0 {D.VDD_MIX}
Vddv vddv 0 {D.VDD_VCO}
Ib vdd33 ibias {D.IBIAS}
Xbias ibias vb vbt vcmlo vcmrf vdd33 0 bias
{src}
Viso vdd33 iso_vdd 0
Vib vdd33 i_vdd 0
Vqb vdd33 q_vdd 0
Rvq1 vdd33 vcmiq {p["R"]["RVQ1"]}
Rvq2 vcmiq 0 {p["R"]["RVQ2"]}
Xbq ibias vbq vdd33 0 biasq
Xiso tp tn iso_p iso_n iso_vdd vcmiq {TB} 0 isobuf
Xph iso_p iso_n i_xp i_xn q_yp q_yn vcmiq 0 iqnet
Xib i_xp i_xn i_op i_on i_vdd vcmiq {TB} 0 iqbuf
Xqb q_yp q_yn q_op q_on q_vdd vcmiq {TB} 0 q_iqbuf
Xmix rfi i_op i_on ifp ifn vdd33 vbt vcmrf vcmlo 0 mixer
Xqmix rfq q_op q_on q_ifp q_ifn vdd33 vbt vcmrf vcmlo 0 mixer
Crfi rfi 0 5p
Crfq rfq 0 5p
"""


def measure(name, p, src, corner, temp, tstop, twin, extra_nets="", f_hint=None, with_lobuf=True):
    body = netlist(p, src)
    if with_lobuf:
        body += """Xbuf tp tn bo vddv vcmrf vbt 0 lobuf
Xlpf bo fo 0 lpf
Xw fo lo1 lo2 0 wilk
Rlo1 lo1 0 50
Rlo2 lo2 0 50
"""
    ctl = f"""
op
print -i(vddv) -i(vdd33)
tran 1p {tstop} 0 2p
wrdata {sim.wr(name)} v(tp) v(tn) v(xmix.lopi) v(xmix.loni) v(xqmix.lopi) v(xqmix.loni) v(iso_p) v(iso_n) v(i_xp) v(i_xn) v(q_yp) v(q_yn) v(i_op) v(i_on) v(q_op) v(q_on) i(viso) i(vib) i(vqb) {extra_nets}
"""
    B.write_lib(p["SP"])
    log = sim.run(name, body, ctl, corner=corner, temp=temp)
    d = sim.load(name)
    t = d["time"]
    t0 = tstop - twin
    f = f_hint or zero_cross_freq(t, d["v(tp)"] - d["v(tn)"], t0)
    vi = d["v(xmix.lopi)"] - d["v(xmix.loni)"]
    vq = d["v(xqmix.lopi)"] - d["v(xqmix.loni)"]
    dphi, damp, ai, aq = quad(t, vi, vq, t0, tstop, f)
    sel = t >= t0
    se = lambda a, b: float(0.25 * (np.ptp(d[a][sel]) + np.ptp(d[b][sel])))
    return dict(f=float(f), dphi=dphi, quad_err=float(abs(abs(dphi) - 90.0)), damp_db=damp,
                diff_pk_i=float(0.5 * np.ptp(vi[sel])), diff_pk_q=float(0.5 * np.ptp(vq[sel])),
                se_pk_i=se("v(xmix.lopi)", "v(xmix.loni)"), se_pk_q=se("v(xqmix.lopi)", "v(xqmix.loni)"),
                fund_i=ai, fund_q=aq, tank_pk=float(0.5 * np.ptp((d["v(tp)"] - d["v(tn)"])[sel])),
                stage_pk=[float(0.5*np.ptp((d[a][sel]-d[b][sel]))) for a,b in (('v(iso_p)','v(iso_n)'),('v(i_xp)','v(i_xn)'),('v(q_yp)','v(q_yn)'),('v(i_op)','v(i_on)'),('v(q_op)','v(q_on)'))],
                iso_i=float(d["i(viso)"][sel].mean()), ib_i=float(d["i(vib)"][sel].mean()),
                qb_i=float(d["i(vqb)"][sel].mean()))


def vco(p, corner, temp, vt, name=None, tstop=70e-9, twin=30e-9):
    name = name or f"iqc_vco_{corner}_{temp:g}_{vt:.3f}"
    p["V"]["VTUNE"] = vt
    src = (f"Vt vtune 0 {vt}\nXvco tp tn vddv vtune vbt 0 vco\nIkick 0 tp pulse(0 1m 0.1n 20p 20p 0.2n 1)")
    return measure(name, p, src, corner, temp, tstop, twin)


def ideal(p, corner, temp, fghz, amp, name=None, tstop=45e-9, twin=25e-9, rs=20.0):
    f = fghz * 1e9
    name = name or f"iqc_id_{corner}_{temp:g}_{fghz:.3f}_{amp:.2f}"
    src = (f"Vtp tpx 0 dc 1.8 sin(1.8 {amp/2} {f} 0 0 0)\nVtn tnx 0 dc 1.8 sin(1.8 {amp/2} {f} 0 0 180)\n"
           f"Rtp tpx tp {rs}\nRtn tnx tn {rs}")
    return measure(name, p, src, corner, temp, tstop, twin, f_hint=f, with_lobuf=False)


if __name__ == "__main__":
    mode, corner, temp = sys.argv[1], sys.argv[2], float(sys.argv[3])
    nfix = 6 if mode == "ideal" else 5
    kv = dict(a.split("=", 1) for a in sys.argv[nfix:])
    import hashlib
    TAGH = hashlib.md5(" ".join(sys.argv[1:]).encode()).hexdigest()[:6]
    p = patch(B.params(), kv)
    if mode == "vco":
        r = vco(p, corner, temp, float(sys.argv[4]), name=f"iqc_vco_{corner}_{temp:g}_{TAGH}")
    else:
        r = ideal(p, corner, temp, float(sys.argv[4]), float(sys.argv[5]), name=f"iqc_id_{corner}_{temp:g}_{TAGH}")
    print(json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()}))
