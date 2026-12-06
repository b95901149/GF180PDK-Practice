#!/usr/bin/env python3
"""Chapter 8 topic A/B (workstream 1d): HBM sizing of the RF diodes, the three supply clamps and the signal-pad diodes.

    python3 tools/esd_plan.py rf | supply | signal | cap | all        (WSL; ngspice 45 + PDK models of the chapter 7 flow)

Reuses tools/clamp_tb.py (copy of the chapter 7 file; clamp = nfet_03v3 BigFET + 3 inverters + 280 kohm / 2.5 pF trigger) and the HBM pulse
of hbm_v31.py: 1.33 A peak (2 kV, 1.5 kohm), 10 ns rise, 150 ns decay.  Results go to data/esd_plan_raw.json, logs/clamp_*.cir|log.
Metal resistances come from data/esd_matrix_v31.json (Metal4 0.09 / 0.102 / 0.078 ohm/sq typ/ss/ff).

Model of the RF diode strip (v3.1 drawing, place_esd): N = 8 slices of the strip; every slice is a PDK diode (area, perimeter) with its own
anode and cathode metal resistance; anode (pad side, 1 um Metal1-MetalTop stack) is fed in the middle, the N-well tap stack (2.5 um Metal1-4)
is fed from the top end, then the vdd18 strap, the clamp tap, the clamp (BigFET) and the ground return as in hbm_v31.py.
LNA gate path (stress check): CIN 3 pF -> LG (4.13 nH, 6.1 ohm, spiral model of design.py) -> g1 with 0.57 pF (C_gs + C_EX) and RBG 9.83 kohm.
"""
import json
import math
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clamp_tb as T   # noqa: E402

NL = chr(10)
RM = {"typical": 0.09, "ss": 0.102, "ff": 0.078}
N = 8


def clamp_block(wbig, corner, r_cl, r_gnd, node="vtap", lbig=0.28, rc_r=T.RC_R, rc_c=T.RC_C):
    k = RM[corner] / RM["typical"]
    return [T.clamp_subckt(wbig, lbig, "mim", rc_r, rc_c).replace(" gnd", " vss"),
            f"Rcl {node} vc {max(r_cl * k, 1e-4):.4f}", "Vsns vc vcs 0", "Xclamp vcs cg clamp", f"Rcg cg 0 {max(r_gnd * k, 1e-4):.4f}"]


def hbm(pol=+1, ipk=1.33):
    pwl = T.hbm_pwl(ipk)
    return f"Ihbm 0 pad pwl({pwl})" if pol > 0 else f"Ihbm pad 0 pwl({pwl})"


def lna_gate():
    return ["Ccin pad n1 3p", "Lg n1 g1m 4.13n", "Rlg g1m g1 6.15", "Cg1 g1 0 0.57p", "Rvb g1 0 9830"]


# ----------------------------------------------------------------------------------------------------------- RF pad
GEOM = {
    # r_a, r_c: metal resistance per slice (ohm, typ) on the anode (pad) side / cathode side; feed: 'mid'/'top'/'both'
    "v31": dict(r_a=0.178, r_c=0.111, r_run=1.188, r_cl=0.38, r_gnd=0.10, r_pl=0.256, r_link=0.28, feed_c="top",
                note="as drawn: 1 um Metal1-MT anode stack fed mid, 2.5 um Metal1-4 N-well stack fed at the top, 10 um Metal4 strap 133 um"),
    "new": dict(r_a=0.03, r_c=0.03, r_run=0.40, r_cl=0.30, r_gnd=0.10, r_pl=0.03, r_link=0.05, feed_c="both",
                note="multi-finger, wide Metal4/MT rails along both long sides (fed from both ends), 30 um Metal4 strap 130 um, 40 um clamp bus"),
}


def rf_case(tag, corner, ld, wbig, geom, pol=+1, ipk=1.33):
    g = GEOM[geom]
    k = RM[corner] / RM["typical"]
    ls = ld / N
    L = []
    if pol > 0:
        # anode chain a1..aN (a4/a5 fed from the pad), cathode chain c1..cN (fed at c1 [top] or both ends)
        L.append(f"Rfeed pad a4 {0.07 * k:.4f}")
        L.append(f"Rfeed2 pad a5 {0.07 * k:.4f}")
        for i in range(1, N + 1):
            L.append(f"Dd{i} a{i} c{i} diode_pd2nw_03v3 area={ls}p pj={2 * ls + 2}u")
        for i in (1, 2, 3):
            L.append(f"Ra{i} a{i} a{i + 1} {g['r_a'] * k:.4f}")
        for i in (5, 6, 7):
            L.append(f"Ra{i} a{i} a{i + 1} {g['r_a'] * k:.4f}")
        for i in range(1, N):
            L.append(f"Rc{i} c{i} c{i + 1} {g['r_c'] * k:.4f}")
        L.append(f"Rrun c1 vtap {g['r_run'] * k:.4f}")
        if g["feed_c"] == "both":
            L.append(f"Rrun2 c{N} vtap {g['r_run'] * k + g['r_c'] * k * N / 4:.4f}")
        L += ["Rris vtap bank " + f"{RM[corner] * T.L_RISER / T.W_RISER:.4f}", f"Cbank bank 0 {T.C_BANK}",
              f"Rcd vtap cdl {RM[corner] * 165 / T.W_RISER:.4f}", f"Ccdl cdl 0 {T.C_CDL}", "Cp pad 0 0.3p"]
        L += clamp_block(wbig, corner, g["r_cl"], g["r_gnd"])
        # nd2ps is reverse biased for pad > 0: keep it for the capacitance/leak model
        L.append(f"Dn 0 pad diode_nd2ps_03v3 area={ld}p pj={2 * ld + 2}u")
        ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vg1_pk MAX v(g1)", "meas tran vtap_pk MAX v(vtap)",
               "meas tran iclamp_pk MAX i(Vsns)", "meas tran vclamp_pk MAX v(vcs)"]
    else:
        # negative: gnd -> plate -> nd2ps (forward) -> pad; cathode (pad side) fed mid
        L.append(f"Rfeed pad k4 {0.07 * k:.4f}")
        L.append(f"Rfeed2 pad k5 {0.07 * k:.4f}")
        for i in range(1, N + 1):
            L.append(f"Dn{i} p{i} k{i} diode_nd2ps_03v3 area={ls}p pj={2 * ls + 2}u")
        for i in (1, 2, 3, 5, 6, 7):
            L.append(f"Rk{i} k{i} k{i + 1} {g['r_a'] * k:.4f}")
        for i in range(1, N):
            L.append(f"Rp{i} p{i} p{i + 1} {g['r_pl'] * k:.4f}")
        L.append(f"Rlink p{N} pg {g['r_link'] * k:.4f}")
        if g["feed_c"] == "both":
            L.append(f"Rlink2 p1 pg {g['r_link'] * k:.4f}")
        L.append(f"Rgret pg 0 {g['r_gnd'] * k:.4f}")
        L += ["Cp pad 0 0.3p", f"Dp pad vtap diode_pd2nw_03v3 area={ld}p pj={2 * ld + 2}u", "Vv vtap 0 1.8"]
        ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MIN v(pad)", "meas tran vg1_pk MIN v(g1)"]
    L += lna_gate() + [hbm(pol, ipk)]
    nm = f"{tag}_{geom}_{'p' if pol > 0 else 'n'}_{corner}_L{ld:g}_W{wbig:g}"
    r = T.run(nm, NL.join(L), NL.join(ctl), corner)
    r.update(tag=tag, geom=geom, pol=pol, corner=corner, ld=ld, wbig=wbig)
    return r


def rf_all(ex):
    jobs = []
    for corner in ("typical", "ss"):
        for geom, lds in (("v31", (100,)), ("new", (100, 150, 200, 300, 400, 600))):
            for ld in lds:
                for w in (2000, 3000, 4000):
                    jobs.append((corner, ld, w, geom, +1))
    for corner in ("typical", "ss"):
        for geom, ld in (("v31", 100), ("new", 200), ("new", 300), ("new", 400), ("new", 600)):
            jobs.append((corner, ld, 2000, geom, -1))
    res = list(ex.map(lambda j: rf_case("rf", j[0], j[1], j[2], j[3], j[4]), jobs))
    return res


# ----------------------------------------------------------------------------------------------------------- supply pads
def supply_case(tag, rail_v, corner, wbig, r_pad_cl=0.20, r_cl=0.38, r_gnd=0.10, c_dec=80e-12, r_dec=0.5, pol=+1):
    """HBM into a supply pad with a local clamp: pad -> r_pad_cl (wide Metal4 trunk) -> clamp tap -> BigFET -> ground return."""
    k = RM[corner] / RM["typical"]
    L = ["Cp pad 0 0.3p", f"Rpc pad vtap {r_pad_cl * k:.4f}", f"Cbank bank 0 {c_dec}", f"Rdec vtap bank {r_dec * k:.4f}"]
    L += clamp_block(wbig, corner, r_cl, r_gnd)
    L += [f"Ihbm 0 pad pwl({T.hbm_pwl()})"]
    ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vclamp_pk MAX v(vcs)", "meas tran iclamp_pk MAX i(Vsns)"]
    nm = f"{tag}_{corner}_W{wbig:g}_R{r_pad_cl:g}"
    r = T.run(nm, NL.join(L), NL.join(ctl), corner)
    r.update(tag=tag, corner=corner, wbig=wbig, r_pad_cl=r_pad_cl, r_cl=r_cl, r_gnd=r_gnd)
    return r


def ramp_case(tag, vdd, tramp, corner, temp, wbig, rc_r=T.RC_R, rc_c=T.RC_C, lbig=0.28):
    tstop = tramp + 15e-6
    tmax = max(tramp / 4000, 0.2e-9)
    body = NL.join([T.clamp_subckt(wbig, lbig, "mim", rc_r, rc_c), f"Vd vd 0 pwl(0 0 {tramp:.4e} {vdd} {tstop:.4e} {vdd})", "Vs vd vc 0", "Xclamp vc 0 clamp"])
    t1 = tstop - 1e-6
    ctl = NL.join([f"tran {tmax:.3e} {tstop:.4e} 0 {tmax:.3e}", "meas tran ipk MAX i(Vs)",
                   f"meas tran iend AVG i(Vs) from={t1:.4e} to={tstop:.4e}"])
    r = T.run(f"{tag}_ramp_V{vdd}_{tramp * 1e6:g}us_{corner}{temp:g}_W{wbig:g}_L{lbig}", body, ctl, corner, temp)
    r.update(tag=tag, vdd=vdd, tramp=tramp, corner=corner, temp=temp, wbig=wbig, lbig=lbig)
    return r


def leak_case(tag, vdd, corner, temp, wbig, lbig=0.28):
    body = T.clamp_subckt(wbig, lbig, "mim") + NL + f"Vsup vdd 0 {vdd}" + NL + "Xclamp vdd 0 clamp"
    nm = f"{tag}_leak_V{vdd}_{corner}{temp:g}_W{wbig:g}_L{lbig}"
    T.run(nm, body, "op" + NL + "print vsup#branch", corner, temp)
    log = (T.LOGS / f"clamp_{nm}.log").read_text(errors="replace")
    m = re.search(r"vsup#branch\s*=\s*([-+0-9.eE]+)", log, re.I)
    return dict(tag=tag, vdd=vdd, corner=corner, temp=temp, wbig=wbig, lbig=lbig, ileak=-float(m.group(1)))


def supply_all(ex):
    jobs = []
    for tag in ("vdd18pad", "vddv", "vdd33"):
        for corner in ("typical", "ss"):
            for w in (1000, 2000, 3000, 4000):
                jobs.append(lambda tag=tag, corner=corner, w=w: supply_case(tag, 0, corner, w))
    # trunk-resistance budget for the one chosen W (pad -> clamp resistance sweep), typical and ss
    for corner in ("typical", "ss"):
        for w in (2000, 3000):
            for rp in (0.1, 0.5, 1.0, 2.0, 4.0):
                jobs.append(lambda corner=corner, w=w, rp=rp: supply_case("trunk", 0, corner, w, r_pad_cl=rp))
    # false-trigger and leakage: 1.8 V rails and the 3.3 V rail
    for vdd in (1.8, 3.3):
        for (corner, temp) in (("typical", 27.0), ("ff", 85.0), ("ff", -40.0), ("ss", -40.0)):
            for tr in (10e-6, 1e-6):
                jobs.append(lambda vdd=vdd, corner=corner, temp=temp, tr=tr: ramp_case("sup", vdd, tr, corner, temp, 2000))
            jobs.append(lambda vdd=vdd, corner=corner, temp=temp: leak_case("sup", vdd, corner, temp, 2000))
    res = list(ex.map(lambda f: f(), jobs))
    return res


# ----------------------------------------------------------------------------------------------------------- signal pads
def signal_case(tag, corner, ld, wclamp, r_trunk, extra, ipk=1.33, r_gnd=0.10, rail_v=0.0):
    """Pad with diode pair to its rail (pd2nw) and gnd (nd2ps); rail trunk r_trunk to the rail clamp (wclamp).  `extra`: pad-specific loads."""
    k = RM[corner] / RM["typical"]
    L = ["Cp pad 0 0.2p",
         f"Dp pad rail diode_pd2nw_03v3 area={ld}p pj={2 * ld + 2}u", f"Dn 0 pad diode_nd2ps_03v3 area={ld}p pj={2 * ld + 2}u",
         f"Rtr rail vtap {r_trunk * k:.4f}", f"Cbank vtap 0 80p"]
    L += clamp_block(wclamp, corner, 0.38, r_gnd)
    L += extra + [f"Ihbm 0 pad pwl({T.hbm_pwl(ipk)})"]
    return L


def signal_run(nm, L, ctl, corner, meta):
    r = T.run(nm, NL.join(L), NL.join(ctl), corner)
    r.update(meta)
    return r


def signal_all(ex, wclamp=2000):
    jobs = []
    base_ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vrail_pk MAX v(rail)", "meas tran iclamp_pk MAX i(Vsns)"]
    for corner in ("typical", "ss"):
        for ld in (100, 200, 300, 400):
            for rtr in (0.5, 1.0, 2.0):
                # IF pad: CL 0.5 pF to gnd on the pad, RL 1 kohm to vdd33 (the rail), MLO drain junction 2 x 20 um quad drains (reverse nd2ps)
                ifx = ["Cl pad 0 0.5p", "Rl pad rail 1000", "Dmlo 0 pad diode_nd2ps_03v3 area=24p pj=50u"]
                jobs.append(lambda c=corner, ld=ld, rtr=rtr, ifx=ifx: signal_run(
                    f"sig_if_{c}_L{ld}_R{rtr}", signal_case("if", c, ld, wclamp, rtr, ifx), base_ctl + ["meas tran vmim_pk MAX v(pad)"], c,
                    dict(pad="if", corner=c, ld=ld, r_trunk=rtr, wclamp=wclamp)))
                # LO pad: CW 0.64 pF to gnd on the pad (DC floating) + RISO 100 ohm to the other port
                lox = ["Cw pad 0 0.64p", "Riso pad pad2 100", "Cw2 pad2 0 0.64p"]
                jobs.append(lambda c=corner, ld=ld, rtr=rtr, lox=lox: signal_run(
                    f"sig_lo_{c}_L{ld}_R{rtr}", signal_case("lo", c, ld, wclamp, rtr, lox), base_ctl, c,
                    dict(pad="lo", corner=c, ld=ld, r_trunk=rtr, wclamp=wclamp)))
                # vtune: varactor gate-to-S/D oxide to the tank at 1.8 V; model as gate cap 2 pF from the pad to a node held at 1.8 V by the tank (vddv)
                vx = ["Cvar pad 0 2p", "Rvt pad vt2 53"]
                jobs.append(lambda c=corner, ld=ld, rtr=rtr, vx=vx: signal_run(
                    f"sig_vt_{c}_L{ld}_R{rtr}", signal_case("vt", c, ld, wclamp, rtr, vx), base_ctl, c,
                    dict(pad="vtune", corner=c, ld=ld, r_trunk=rtr, wclamp=wclamp)))
    # ibias: primary diodes at the pad (L), series R, secondary diodes 20 um at the gate node (to the rail and gnd), gate cap 30 fF
    for corner in ("typical", "ss"):
        for ld in (100, 200):
            for rs in (0, 200, 500, 1000):
                for rtr in (0.5, 2.0):
                    ib = [f"Rs pad gate {max(rs, 0.01)}", "Dg1 gate rail diode_pd2nw_03v3 area=20p pj=42u", "Dg2 0 gate diode_nd2ps_03v3 area=20p pj=42u",
                          "Cgate gate 0 30f", "Cp2 pad 0 0.2p"]
                    ctl = base_ctl + ["meas tran vgate_pk MAX v(gate)"]
                    jobs.append(lambda c=corner, ld=ld, rs=rs, rtr=rtr, ib=ib, ctl=ctl: signal_run(
                        f"sig_ib_{c}_L{ld}_Rs{rs}_R{rtr}", signal_case("ib", c, ld, wclamp, rtr, ib), ctl, c,
                        dict(pad="ibias", corner=c, ld=ld, rs=rs, r_trunk=rtr, wclamp=wclamp)))
    return list(ex.map(lambda f: f(), jobs))


def signal_big(ex):
    """chosen-rail-clamp check: the same pad circuits with the vdd33 / vddv clamp scaled to 3000 and 4000 um."""
    jobs = []
    base_ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vrail_pk MAX v(rail)", "meas tran iclamp_pk MAX i(Vsns)"]
    for corner in ("typical", "ss"):
        for wc in (3000, 4000):
            for ld, rtr in ((100, 0.5), (200, 0.5), (200, 1.0), (300, 0.5), (600, 0.3)):
                ifx = ["Cl pad 0 0.5p", "Rl pad rail 1000", "Dmlo 0 pad diode_nd2ps_03v3 area=24p pj=50u"]
                jobs.append(lambda c=corner, wc=wc, ld=ld, rtr=rtr, ifx=ifx: signal_run(
                    f"sigb_if_{c}_L{ld}_R{rtr}_W{wc}", signal_case("if", c, ld, wc, rtr, ifx), base_ctl, c,
                    dict(pad="if", corner=c, ld=ld, r_trunk=rtr, wclamp=wc)))
            for ld, rtr in ((200, 0.5), (300, 0.5)):
                lox = ["Cw pad 0 0.64p", "Riso pad pad2 100", "Cw2 pad2 0 0.64p"]
                jobs.append(lambda c=corner, wc=wc, ld=ld, rtr=rtr, lox=lox: signal_run(
                    f"sigb_lo_{c}_L{ld}_R{rtr}_W{wc}", signal_case("lo", c, ld, wc, rtr, lox), base_ctl, c,
                    dict(pad="lo", corner=c, ld=ld, r_trunk=rtr, wclamp=wc)))
            for ld, rs, rtr in ((100, 500, 0.5), (100, 500, 1.0), (200, 500, 0.5), (100, 1000, 1.0)):
                ib = [f"Rs pad gate {rs}", "Dg1 gate rail diode_pd2nw_03v3 area=20p pj=42u", "Dg2 0 gate diode_nd2ps_03v3 area=20p pj=42u", "Cgate gate 0 30f", "Cp2 pad 0 0.2p"]
                ctl = base_ctl + ["meas tran vgate_pk MAX v(gate)"]
                jobs.append(lambda c=corner, wc=wc, ld=ld, rs=rs, rtr=rtr, ib=ib, ctl=ctl: signal_run(
                    f"sigb_ib_{c}_L{ld}_Rs{rs}_R{rtr}_W{wc}", signal_case("ib", c, ld, wc, rtr, ib), ctl, c,
                    dict(pad="ibias", corner=c, ld=ld, rs=rs, r_trunk=rtr, wclamp=wc)))
    return list(ex.map(lambda f: f(), jobs))


# ----------------------------------------------------------------------------------------------------------- capacitance
def cap_one(kind, ld, vrev, f=3.5e9):
    """small-signal capacitance of one diode (strip length ld, 1 um wide) at frequency f and reverse bias vrev (V)."""
    mod = "diode_pd2nw_03v3" if kind == "pd2nw" else "diode_nd2ps_03v3"
    # pd2nw: anode = pad, cathode = rail (held at +vrev from the pad); nd2ps: anode = gnd, cathode = pad (pad at +vrev)
    if kind == "pd2nw":
        body = f"D1 pad vr {mod} area={ld}p pj={2 * ld + 2}u" + NL + f"Vr vr 0 dc {vrev}" + NL + "Vp pad 0 dc 0 ac 1"
    else:
        body = f"D1 0 pad {mod} area={ld}p pj={2 * ld + 2}u" + NL + f"Vp pad 0 dc {vrev} ac 1"
    nm = f"cap_{kind}_L{ld:g}_V{vrev:g}_{f / 1e9:g}G"
    T.run(nm, body, f"ac lin 1 {f:g} {f:g}" + NL + "print imag(vp#branch)")
    log = (T.LOGS / f"clamp_{nm}.log").read_text(errors="replace")
    m = re.search(r"imag\(vp#branch\)\s*=\s*([-+0-9.eE]+)", log, re.I)
    return -float(m.group(1)) / (2 * math.pi * f) * 1e15     # fF (branch current flows into the + node)


def cap_all(ex):
    rows = []
    for ld in (100, 150, 200, 300, 400, 600):
        for f in (3.5e9, 3.6e9):
            rows.append(dict(ld=ld, f=f, pd2nw_vdd18_1p8V=cap_one("pd2nw", ld, 1.8, f), pd2nw_0p9V=cap_one("pd2nw", ld, 0.9, f),
                             nd2ps_0V=cap_one("nd2ps", ld, 0.0, f), nd2ps_0p9V=cap_one("nd2ps", ld, 0.9, f)))
    return rows


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    out = {}
    raw = T.DATA / "esd_plan_raw.json"
    if raw.exists():
        out = json.loads(raw.read_text())
    with ThreadPoolExecutor(max_workers=4) as ex:
        for key, fn in (("rf", rf_all), ("supply", supply_all), ("signal", signal_all), ("signal_big", signal_big), ("cap", cap_all)):
            if what in (key, "all"):
                out[key] = fn(ex)
                raw.write_text(json.dumps(out, indent=1))
                print(key, "done", len(out[key]), flush=True)
