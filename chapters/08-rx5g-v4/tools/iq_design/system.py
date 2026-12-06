"""Top-level netlist of the whole receiver front-end and system-level measurements.

pads=True adds pad capacitance and bond-wire inductance on every supply/ground pad.
routes: optional dict {net: (R_ohm, C_F)} extracted from the layout; each listed net is
split at the driver with a series R and the C to substrate (lumped pi-half model).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

import blocks as B
import design as D
import dsp
from sim import ROOT, load, run, wr

PAD_C = 0.15e-12          # 80 x 80 um MetalTop pad over field oxide plus stacked metal
BOND_L = 1.0e-9           # 1 mm gold wire
BOND_R = 0.1


def load_routes(path=ROOT / "lay" / "routes.json"):
    """{tag: (R ohm, C F, L H)} written by layout_top.py."""
    raw = json.loads(Path(path).read_text())
    return {k: (v["R"], v["C"], v["L"]) for k, v in raw.items()}


def top(p, pads=False, routes=None, iq=False):
    """routes: {tag: (R, C, L)}. Inter-block wires become series R-L with C/2 at both ends,
    block-internal tags are handled inside blocks.py through p["PAR"]."""
    par = routes or {}
    p = dict(p, PAR=par)
    lines = [B.all_blocks(p), ""]

    def seg(tag, a):
        b, x = B.series(par, tag, a)
        lines.extend(x)
        return b

    sup = {"vdd18": D.VDD_LNA, "vddv": D.VDD_VCO, "vdd33": D.VDD_MIX}
    rail = {}
    decn = {}
    for net, v in sup.items():
        # pad -> <net> wire -> decap bank (+ <net>_bus strap) -> <net>_br wire -> loads
        if pads:
            lines += [f"V{net} {net}_ext 0 {v}", f"L{net} {net}_ext {net}_b {BOND_L}",
                      f"R{net}b {net}_b {net} {BOND_R}", f"C{net}p {net} 0 {PAD_C}"]
        else:
            lines.append(f"V{net} {net} 0 {v}")
        dec = seg(net, net)
        if pads:
            lines.append(B.mim(f"dec_{net}", dec, "0", D.C["CDEC"] * 4))
        lines += B.shunt(par, f"{net}_bus", dec) + B.shunt(par, f"{net}_bias", dec)
        rail[net] = seg(f"{net}_br", dec)
        decn[net] = dec
    lines += [f"Ib {rail['vdd33']} ibias {D.IBIAS}", f"Vt vtune 0 {p['V']['VTUNE']}"]
    if pads:
        lines += [f"Crfpad rfin 0 {PAD_C}", f"Clo1pad lo1 0 {PAD_C}", f"Clo2pad lo2 0 {PAD_C}",
                  f"Cifppad ifp 0 {PAD_C}", f"Cifnpad ifn 0 {PAD_C}"]
    rf = seg("rfin", "rfin")
    ibias = seg("ibias", "ibias")
    vtune = seg("vtune", "vtune")
    vb = seg("vb", "vb")
    vbt = seg("vbt", "vbt")
    vcmrf = seg("vcmrf", "vcmrf")
    vcmlo = seg("vcmlo", "vcmlo")
    lnaout = seg("lnaout", "lnaout")
    tpm, tnm = ("tp", "tn") if iq else (seg("tp_mix", "tp"), seg("tn_mix", "tn"))
    tpb, tnb = seg("tp_buf", "tp"), seg("tn_buf", "tn")
    bo = seg("bo", "bo")
    fo = seg("fo", "fo")
    lo1, lo2 = seg("lo1", "lo1w"), seg("lo2", "lo2w")
    ifp, ifn = seg("ifp", "ifpm"), seg("ifn", "ifnm")
    if iq:
        # ch8: tank -> Xiso -> RC-CR -> I / Q buffers -> two mixers (lobuf / lpf / Wilkinson untouched).
        # The three new buffers hang on the vdd33 decap bank (own branch) and a local 1.6 V divider (vcmiq).
        v33 = decn["vdd33"]
        tb = "vbq" if p["V"].get("BQ", 1.0) else vbt
        tpi, tni = seg("tp_iso", "tp"), seg("tn_iso", "tn")
        lna_i, lna_q = seg("lnaout_i", lnaout), seg("lnaout_q", lnaout)
        lines += [f"Viso {v33} iso_vdd 0", f"Vib {v33} i_vdd 0", f"Vqb {v33} q_vdd 0",
                  B.res("rvq1", v33, "vcmiq", D.R["RVQ1"], "hi"), B.res("rvq2", "vcmiq", "0", D.R["RVQ2"], "hi"),
                  B.mim("cvq", "vcmiq", "0", D.C["CDEC"]),
                  f"Xbq {ibias} vbq {v33} 0 biasq"]
        isp, isn = seg("iso_p", "iso_p"), seg("iso_n", "iso_n")
        # driver side of every wire is the node named in the Xiso/Xph/Xib line; far end feeds the next block
        ixp, ixn = seg("i_xp", "i_xp"), seg("i_xn", "i_xn")
        qyp, qyn = seg("q_yp", "q_yp"), seg("q_yn", "q_yn")
        iop, ion = seg("i_op", "i_op"), seg("i_on", "i_on")
        qop, qon = seg("q_op", "q_op"), seg("q_on", "q_on")
        qifp = seg("q_ifp", "q_ifpm") if os.environ.get("IQROUTE", "1") == "1" else "q_ifpm"
        lines += [f"Xiso {tpi} {tni} iso_p iso_n iso_vdd vcmiq {tb} 0 isobuf",
                  f"Xph {isp} {isn} i_xp i_xn q_yp q_yn vcmiq 0 iqnet",
                  f"Xib {ixp} {ixn} i_op i_on i_vdd vcmiq {tb} 0 iqbuf",
                  f"Xqb {qyp} {qyn} q_op q_on q_vdd vcmiq {tb} 0 q_iqbuf",
                  f"Xmix {lna_i} {iop} {ion} ifpm ifnm {rail['vdd33']} {vbt} {vcmrf} {vcmlo} 0 mixer",
                  f"Xqmix {lna_q} {qop} {qon} q_ifpm q_ifnm {rail['vdd33']} {vbt} {vcmrf} {vcmlo} 0 mixer",
                  f"Rqifp {qifp} q_ifp 1m", f"Rqifn q_ifnm q_ifn 1m",
                  "Cqifp q_ifp 0 1p", "Cqifn q_ifn 0 1p", "Rqifpl q_ifp 0 10k", "Rqifnl q_ifn 0 10k"]
        if pads:
            lines += [f"Cqifppad q_ifp 0 {PAD_C}", f"Cqifnpad q_ifn 0 {PAD_C}"]
        mixer_line = ""
    else:
        mixer_line = f"Xmix {lnaout} {tpm} {tnm} ifpm ifnm {rail['vdd33']} {vbt} {vcmrf} {vcmlo} 0 mixer"
    lines += [f"Xbias {ibias} {vb} vbt vcmlo vcmrf {rail['vdd33']} 0 bias",
              f"Xlna {rf} lnaout {rail['vdd18']} {vb} 0 lna",
              mixer_line,
              f"Xvco tp tn {rail['vddv']} {vtune} {vbt} 0 vco",
              f"Xbuf {tpb} {tnb} bo {rail['vddv']} {vcmrf} {vbt} 0 lobuf",
              f"Xlpf {bo} fo 0 lpf",
              f"Xw {fo} lo1w lo2w 0 wilk",
              f"Rlo1 {lo1} lo1 1m", f"Rlo2 {lo2} lo2 1m",
              "Rlo1l lo1 0 50", "Rlo2l lo2 0 50",
              f"Rifp {ifp} ifp 1m", f"Rifn {ifn} ifn 1m",
              "Cifp ifp 0 1p", "Cifn ifn 0 1p", "Rifpl ifp 0 10k", "Rifnl ifn 0 10k",
              "Ikick 0 tp pulse(0 1m 0.1n 20p 20p 0.2n 1)"]
    return "\n".join(lines)


def tran(p, tones, name, pads=False, routes=None, tstop=230e-9, twin=200e-9, save_extra="", iq=False):
    """tones: list of (freq, available power dBm) applied from a 50 ohm source."""
    B.write_lib(p["SP"])
    src = " ".join([])
    vs = []
    for i, (f, pdbm) in enumerate(tones):
        emf = 2 * dsp.vpk_from_dbm(pdbm)
        vs.append(f"Vrf{i} s{i} s{i+1} dc 0 sin(0 {emf:.6e} {f})")
    vs.append(f"Vrfg s{len(tones)} 0 0")
    body = top(p, pads, routes, iq) + "\n" + "\n".join(vs) + "\nRs s0 rfin 50\n"
    ctl = f"""
op
print -i(vdd18)
print -i(vddv)
print -i(vdd33)
tran 2p {tstop} 0 2p
wrdata {wr(name)} v(ifp) v(ifn) v(rfin) v(tp) v(tn) v(lo1) v(lo2) {save_extra}
"""
    if pads:
        ctl = ctl.replace("-i(vdd18)", "-i(vvdd18)").replace("-i(vddv)", "-i(vvddv)").replace("-i(vdd33)", "-i(vvdd33)")
    log = run(name, body, ctl, timeout=7200)
    d = load(name)
    t = d["time"]
    t0 = tstop - twin
    vif = d["v(ifp)"] - d["v(ifn)"]
    f, a = dsp.spectrum(t, vif, t0, tstop, window="hann")
    vd = d["v(tp)"] - d["v(tn)"]
    fl, al = dsp.spectrum(t, vd, t0, tstop, window="hann")
    flo = fl[int(np.argmax(al))]
    m = (fl > flo - 20e6) & (fl < flo + 20e6)
    w = al[m] ** 2
    flo = float((fl[m] * w).sum() / w.sum())
    return dict(log=log, t=t, d=d, f=f, a=a, flo=flo)


def conversion(p, pin=-40.0, name="sys_cg", **kw):
    r = tran(p, [(D.F_RF, pin)], name, **kw)
    fif = r["flo"] - D.F_RF
    vif = dsp.tone(r["f"], r["a"], fif)
    vin = dsp.vpk_from_dbm(pin)                   # voltage at a matched input
    r.update(fif=fif, vif=vif, cg=20 * np.log10(vif / vin))
    return r


if __name__ == "__main__":
    p = B.params()
    for a in sys.argv[1:]:
        if a.startswith("cd="):
            p["C"]["CD"] = float(a[3:]) * 1e-12
        if a.startswith("vt="):
            p["V"]["VTUNE"] = float(a[3:])
    post = "post" in sys.argv
    pads = post or "pads" in sys.argv
    tag = "_".join(a.replace("=", "") for a in sys.argv[1:] if "=" in a)
    r = conversion(p, -40.0, name=("sys_cg_post" if post else "sys_cg") + tag, pads=pads,
                   routes=load_routes() if post else None)
    print(f"LO={r['flo']/1e9:.5f} GHz IF={r['fif']/1e6:.2f} MHz VIF={r['vif']*1e3:.3f} mV CG={r['cg']:.2f} dB")
    for line in r["log"].splitlines():
        if line.startswith("-i("):
            print(line)
