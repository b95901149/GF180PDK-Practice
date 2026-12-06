#!/usr/bin/env python3
"""Chapter 6 topic C: RC-triggered NMOS power clamp on VDD18 (3.3 V devices only).  Run inside WSL:

    python3 tools/clamp_tb.py hbm | ramp | leak | cap | all

Files written (all under the v3 tutorial folder): logs/clamp_*.cir|log, data/clamp_*.json.
ngspice file names are all prefixed clamp_ (other agents run ngspice in parallel).

Circuit (VDD18 = rail, 1.8 V on nfet_03v3/pfet_03v3):
  R (ppolyf_u_2k, 280 kohm) rail -> a, C (MIM 2 fF/um2, 2.5 pF) a -> gnd, RC = 0.7 us
  3 inverters a -> n1 -> n2 -> n3 (6x each, last stage nW = Wbig/10, pW = 2 nW), BigFET nfet_03v3 rail-n3-gnd.
ESD path model of the RF pad (layout_top.py place_esd/place_supplies):
  pad -> pd2nw diode (100 x 1 um, split in 4 slices) -> Metal4 strap (2.5 um, run along the diode 99 um,
  then 121.5 + 10.55 um to the vdd18 riser at (125,921)) -> riser (6 um, ~544 um to the decap bank at (300,1290))
  -> 4 x 20 pF decap (+7 pF LNA cascode decap near the riser end).
Metal4 sheet resistance: rsh_rm4 = 0.09 ohm/sq typical, 0.078 ff, 0.102 ss (sm141064.ngspice lines 413/444/475).
"""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

NL = chr(10)
TUT = Path(__file__).resolve().parents[1]   # chapter 8 copy of rx5g_v7_tutorial/tools/clamp_tb.py: logs and data go to the v8 folder
LOGS, DATA = TUT / "logs", TUT / "data"
LOGS.mkdir(exist_ok=True)
DATA.mkdir(exist_ok=True)
M = "/mnt/d/cursor/openPDK/pdk/Chipathon2025/models_updated_2025.07.19/ngspice"

RM4 = {"typical": 0.09, "ff": 0.078, "ss": 0.102}
L_DIODE, L_RUN, L_RISER, W_RISER = 99.0, 121.5 + 10.55, 544.0, 6.0   # um
C_BANK, C_CDL = 80e-12, 7e-12
R_DIODE_SERIES = 0.0005     # extra series R per diode (ohm): none, the PDK diode model already has ~2 ohm effective Rs at 100 um (tools check: 1.2 A -> 3.6 V)
RC_R, RC_C = 280e3, 2.5e-12


def header(corner="typical", temp=27.0):
    c = corner
    return NL.join([f".include {M}/design.ngspice", f".lib {M}/sm141064.ngspice {c}",
                    f".lib {M}/sm141064.ngspice mimcap_{c}", f".lib {M}/sm141064.ngspice res_{c}",
                    f".lib {M}/sm141064.ngspice diode_{c}", f".lib {M}/sm141064.ngspice moscap_{c}",
                    f".temp {temp}", ""])


def clamp_subckt(wbig, lbig=0.28, cap="mim", rc_r=RC_R, rc_c=RC_C):
    """.subckt text; wbig = total BigFET width in um, built as m copies of a 10 um finger."""
    n3 = wbig / 10.0
    n2, n1 = n3 / 6.0, n3 / 36.0
    def fet(nm, d, g, s_, b, mod, w):
        mm = max(1, math.ceil(w / 40.0))
        return f"X{nm} {d} {g} {s_} {b} {mod} w={w / mm:.3f}u l=0.28u m={mm}"
    rl = max(rc_r / 2000.0, 2.0)
    dens = 2.0e-15 if cap == "mim" else 3.9e-15            # F/um2
    side = math.sqrt(rc_c / dens) * 1e3                    # um  (rc_c/dens in um2 -> sqrt; dens in F/um2 with 1e-15)
    side = math.sqrt(rc_c / dens)
    dev = "cap_mim_2f0_m2m3_noshield" if cap == "mim" else "cap_nmos_03v3"
    m = max(1, round(wbig / 10.0))
    return NL.join([
        "", ".subckt clamp vdd gnd",
        f"Xr vdd a gnd ppolyf_u_2k r_length={rl:.2f}u r_width=1u",
        f"Xc a gnd {dev} c_width={side:.2f}u c_length={side:.2f}u",
        fet("p1", "n1", "a", "vdd", "vdd", "pfet_03v3", 2 * n1), fet("n1", "n1", "a", "gnd", "gnd", "nfet_03v3", n1),
        fet("p2", "n2", "n1", "vdd", "vdd", "pfet_03v3", 2 * n2), fet("n2", "n2", "n1", "gnd", "gnd", "nfet_03v3", n2),
        fet("p3", "n3", "n2", "vdd", "vdd", "pfet_03v3", 2 * n3), fet("n3", "n3", "n2", "gnd", "gnd", "nfet_03v3", n3),
        f"Xbig vdd n3 gnd gnd nfet_03v3 w=10u l={lbig}u nf=1 m={m} ad=4p as=4p pd=21u ps=21u",
        ".ends clamp", ""])


def run(name, body, ctl, corner="typical", temp=27.0):
    cir, log = LOGS / f"clamp_{name}.cir", LOGS / f"clamp_{name}.log"
    text = NL.join([f"* clamp_{name}", header(corner, temp), body, ".control", "set noaskquit", ctl, "quit", ".endc", ".end", ""])
    cir.write_text(text)
    subprocess.run(["ngspice", "-b", "-o", str(log), str(cir)], capture_output=True, text=True, timeout=3000)
    out = log.read_text(errors="replace")
    if re.search(r"^\s*(Error|fatal)|could not find", out, re.M | re.I):
        raise RuntimeError(f"ngspice failed for {name}:" + NL + out[-2500:])
    return {k: float(v) for k, v in re.findall(r"^([a-z_0-9]+)\s+=\s+([-+0-9.eE]+)", out, re.M)}


def hbm_pwl(ipk=1.33, trise=10e-9, tau=150e-9, tend=1.0e-6):
    pts = [(0, 0), (trise, ipk)]
    t = trise
    while t < tend:
        t += 5e-9 if t < 400e-9 else 40e-9
        pts.append((t, ipk * math.exp(-(t - trise) / tau)))
    pts.append((tend + 20e-9, 0))
    return " ".join(f"{a:.4e} {b:.4f}" for a, b in pts)


def hbm_case(wbig, strap_w, loc="far", clamp=True, corner="typical", cap="mim", lbig=0.28, ld=1.0):
    """HBM current pulse into the RF pad. loc: 'far' = clamp at the vdd18 riser (125,921) as routed in v2;
    'near' = clamp tapped at the diode end of the strap (n4)."""
    rs = lambda l, w=strap_w: RM4[corner] * l / w
    seg = L_DIODE / 4
    dl = 100.0 * ld            # diode length in um (ld = scale vs the 100 um of v2)
    lines = []
    for k in range(1, 5):
        lines += [f"Dd{k} pad e{k} diode_pd2nw_03v3 area={dl / 4}p pj={2 * dl / 4 + 2}u", f"Rds{k} e{k} n{k} {4 * R_DIODE_SERIES}"]
    for k in range(1, 4):
        lines.append(f"Rst{k} n{k} n{k + 1} {rs(seg):.4f}")
    lines += [f"Rrun n4 vtap {rs(L_RUN):.4f}", f"Rris vtap bank {RM4[corner] * L_RISER / W_RISER:.4f}",
              f"Cbank bank 0 {C_BANK}", f"Rcd vtap cdl {RM4[corner] * 165 / W_RISER:.4f}", f"Ccdl cdl 0 {C_CDL}",
              f"Dn 0 pad diode_nd2ps_03v3 area={dl}p pj={2 * dl + 2}u", "Cp pad 0 0.3p"]
    ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vdiode_pk MAX v(n4)",
           "meas tran vtap_pk MAX v(vtap)", "meas tran vbank_pk MAX v(bank)"]
    tap = "vtap" if loc == "far" else "n4"
    if clamp:
        lines += [clamp_subckt(wbig, lbig, cap), f"Vsns {tap} vc 0", "Xclamp vc 0 clamp"]
        ctl += ["meas tran iclamp_pk MAX i(Vsns)", "meas tran vclamp_pk MAX v(vc)"]
    lines.append(f"Ihbm 0 pad pwl({hbm_pwl()})")
    nm = f"hbm_{'noclamp' if not clamp else f'w{wbig:g}_{cap}_L{lbig}'}_s{strap_w:g}_{loc}_{corner}_d{dl:g}"
    r = run(nm, NL.join(lines), NL.join(ctl), corner)
    r.update(wbig=wbig if clamp else 0, diode_um=dl, strap_w=strap_w, loc=loc, corner=corner, cap=cap, lbig=lbig)
    return r


def power_case(wbig, tramp, corner="typical", temp=27.0, cap="mim", lbig=0.28):
    tstop = tramp + 15e-6
    tmax = max(tramp / 4000, 0.2e-9)
    body = NL.join([clamp_subckt(wbig, lbig, cap), f"Vd vd 0 pwl(0 0 {tramp:.4e} 1.8 {tstop:.4e} 1.8)",
                    "Vs vd vc 0", "Xclamp vc 0 clamp"])
    t1 = tstop - 1e-6
    ctl = NL.join([f"tran {tmax:.3e} {tstop:.4e} 0 {tmax:.3e}", "meas tran ipk MAX i(Vs)",
                   f"meas tran ipk_ramp MAX i(Vs) from=0 to={tramp:.4e}",
                   f"meas tran iend AVG i(Vs) from={t1:.4e} to={tstop:.4e}"])
    r = run(f"ramp_w{wbig:g}_{cap}_L{lbig}_{tramp * 1e6:g}us_{corner}{temp:g}", body, ctl, corner, temp)
    r.update(wbig=wbig, tramp=tramp, corner=corner, temp=temp, cap=cap, lbig=lbig)
    return r


def leak_case(wbig, corner, temp, cap="mim", lbig=0.28):
    body = clamp_subckt(wbig, lbig, cap) + NL + "Vsup vdd 0 1.8" + NL + "Xclamp vdd 0 clamp"
    nm = f"leak_w{wbig:g}_{cap}_L{lbig}_{corner}{temp:g}"
    run(nm, body, "op" + NL + "print vsup#branch", corner, temp)
    log = (LOGS / f"clamp_{nm}.log").read_text(errors="replace")
    mm = re.search(r"vsup#branch\s*=\s*([-+0-9.eE]+)", log, re.I)
    return dict(wbig=wbig, corner=corner, temp=temp, cap=cap, lbig=lbig, ileak=-float(mm.group(1)))


def cap_case(wbig, cap="mim", lbig=0.28):
    """small-signal capacitance of the clamp seen at the rail, biased at 1.8 V."""
    out = {}
    for f in (1e4, 1e8, 3.5e9):
        body = clamp_subckt(wbig, lbig, cap) + NL + "Vsup vdd 0 1.8 ac 1" + NL + "Xclamp vdd 0 clamp"
        nm = f"cap_w{wbig:g}_{cap}_L{lbig}_{f:g}"
        run(nm, body, f"ac lin 1 {f} {f}" + NL + "print imag(vsup#branch)")
        log = (LOGS / f"clamp_{nm}.log").read_text(errors="replace")
        mm = re.search(r"imag\(vsup#branch\)\s*=\s*([-+0-9.eE]+)", log, re.I)
        out[f"{f:g}"] = float(mm.group(1)) if mm else None
    # branch current flows into the + node, so the current into the clamp is -i: C = -Im(i)/w
    return dict(wbig=wbig, cap=cap, lbig=lbig,
                C_fF={k: (-v / (2 * math.pi * float(k)) * 1e15 if v is not None else None) for k, v in out.items()})


def save(name, obj):
    (DATA / f"clamp_{name}.json").write_text(json.dumps(obj, indent=1))


def extra():
    rows = []
    for ld in (1.0, 2.0):
        r = hbm_case(0, 20.0, clamp=False, ld=ld); r["tag"] = "noclamp"; rows.append(r)
        r = hbm_case(2000, 20.0, loc="near", ld=ld); r["tag"] = "chosen"; rows.append(r)
    for cap in ("mos",):
        r = hbm_case(2000, 20.0, loc="near", cap=cap); r["tag"] = "moscap"; rows.append(r)
        for tr in (1e-6, 10e-6):
            r = power_case(2000, tr, cap=cap); r["tag"] = "moscap"; rows.append(r)
        r = leak_case(2000, "ff", 85.0, cap=cap); r["tag"] = "moscap"; rows.append(r)
        r = cap_case(2000, cap=cap); r["tag"] = "moscap"; rows.append(r)
    for c, t in (("ff", 85.0), ("ss", -40.0), ("ff", -40.0)):
        for tr in (10e-6, 1e-6):
            r = power_case(2000, tr, c, t); r["tag"] = "ramp_corner"; rows.append(r)
    for c in ("ff", "ss"):
        r = hbm_case(2000, 20.0, loc="near", corner=c); r["tag"] = "hbm_corner"; rows.append(r)
    for r in rows:
        print(r, flush=True)
    save("extra", rows)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    W = [1000, 2000, 4000]
    if what == "extra":
        extra()
    if what in ("hbm", "all"):
        rows = []
        for sw in (2.5, 20.0):
            r = hbm_case(0, sw, clamp=False)
            rows.append(r)
            print(f"HBM noclamp strap {sw}: pad {r['vpad_pk']:.2f}  diode-end {r['vdiode_pk']:.2f}  tap {r['vtap_pk']:.2f} V", flush=True)
            for loc in ("far", "near"):
                for w in W:
                    r = hbm_case(w, sw, loc=loc)
                    rows.append(r)
                    print(f"HBM W={w} strap {sw} {loc}: pad {r['vpad_pk']:.2f}  clampnode {r['vclamp_pk']:.2f}  "
                          f"diode-end {r['vdiode_pk']:.2f}  tap {r['vtap_pk']:.2f}  Iclamp {r['iclamp_pk']:.2f} A", flush=True)
        save("hbm", rows)
    if what in ("ramp", "all"):
        rows = []
        for w in W:
            for tr in (1e-6, 10e-6, 100e-6, 1e-3):
                r = power_case(w, tr)
                rows.append(r)
                print(f"ramp W={w} {tr * 1e6:g}us: Ipk {r['ipk']:.3e} A  Iend {r['iend']:.3e} A", flush=True)
        save("ramp", rows)
    if what in ("leak", "all"):
        rows = []
        for w in W:
            for c, t in (("typical", 27.0), ("typical", 85.0), ("ff", 85.0)):
                r = leak_case(w, c, t)
                rows.append(r)
                print(f"leak W={w} {c} {t:g}C: {r['ileak']:.3e} A", flush=True)
        save("leak", rows)
    if what in ("cap", "all"):
        rows = [cap_case(w) for w in W]
        for r in rows:
            print(r, flush=True)
        save("cap", rows)
