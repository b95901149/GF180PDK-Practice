#!/usr/bin/env python3
"""Chapter 7 topic A: HBM on the RF pad with the clamp as drawn in v3.1 (layout_top.place_clamp), vs the v3 assumption.

    python3 tools/hbm_v31.py            (WSL; writes logs/clamp_*.cir|log and data/hbm_v31.json)

Path model (Metal4 0.09 ohm/sq typical, 0.102 ss, 0.078 ff):
  pad -> pd2nw diode (4 slices) -> 2.5 um strap along the diode (99 um) -> n4
  v3   : n4 -> 132 um of 2.5 um strap -> vtap (riser at (125, 921)); clamp assumed right at vtap, ideal ground
  v3.1 : n4 -> 118 um x 10 um + 10 um x 10 um -> vtap; clamp branch from vtap:
         5 drain straps 5 um x 87 um in parallel + gLayout Metal2 rails/vias (estimate 0.3 ohm for the 5 blocks)
         and the ground return: tie ring + Metal1 plane to gnd_rf2 (estimate 0.2 ohm)
LNA gate: CIN 3 pF pad -> g1, g1 to ground: C_gs + C_EX ~ 0.57 pF, RVB 9.83 kohm (gate stress estimate).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clamp_tb as T   # noqa: E402

NL = chr(10)


def case(tag, r_run, r_cl, r_gnd, corner="typical", ld=1.0, wbig=2000):
    rs = lambda l, w: T.RM4[corner] * l / w
    seg = T.L_DIODE / 4
    dl = 100.0 * ld
    k_ = T.RM4[corner] / T.RM4["typical"]
    lines = []
    for k in range(1, 5):
        lines.append(f"Dd{k} pad n{k} diode_pd2nw_03v3 area={dl / 4}p pj={2 * dl / 4 + 2}u")
    for k in range(1, 4):
        lines.append(f"Rst{k} n{k} n{k + 1} {rs(seg, 2.5):.4f}")
    lines += [f"Rrun n4 vtap {r_run * k_:.4f}", f"Rris vtap bank {rs(T.L_RISER, T.W_RISER):.4f}",
              f"Cbank bank 0 {T.C_BANK}", f"Rcd vtap cdl {rs(165, T.W_RISER):.4f}", f"Ccdl cdl 0 {T.C_CDL}",
              f"Dn 0 pad diode_nd2ps_03v3 area={dl}p pj={2 * dl + 2}u", "Cp pad 0 0.3p",
              "Ccin pad g1 3p", "Cg1 g1 0 0.57p", "Rvb g1 0 9830",
              T.clamp_subckt(wbig, 0.28, "mim").replace(" gnd", " vss"),   # ngspice treats "gnd" as node 0
              f"Rcl vtap vc {max(r_cl * k_, 1e-4):.4f}", "Vsns vc vcs 0", f"Xclamp vcs cg clamp", f"Rcg cg 0 {max(r_gnd * k_, 1e-4):.4f}",
              f"Ihbm 0 pad pwl({T.hbm_pwl()})"]
    ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vtap_pk MAX v(vtap)",
           "meas tran vclamp_pk MAX v(vcs)", "meas tran vg1_pk MAX v(g1)", "meas tran iclamp_pk MAX i(Vsns)",
           "meas tran vgnd_pk MAX v(cg)"]
    r = T.run(f"hbm31_{tag}_{corner}_d{dl:g}", NL.join(lines), NL.join(ctl), corner)
    r.update(tag=tag, corner=corner, diode_um=dl, r_run=r_run, r_cl=r_cl, r_gnd=r_gnd)
    return r


def vdd18_case(corner, casc_w, r_cl=0.2, r_gnd=0.1):
    """HBM into the vdd18 pad (Fable review item 5): pad (620, 1305) -> 70 um x 6 um -> decap bank
    -> (300,1290)-(300,1218) 6 um -> (125,1218) casc strap (casc_w) -> riser 6 um down to ~(125, 990) -> clamp."""
    rm = T.RM4[corner]
    r1 = rm * 70.0 / 6.0
    r2 = rm * (72.0 / 6.0 + 175.0 / casc_w + 228.0 / 6.0)
    k_ = rm / T.RM4["typical"]
    lines = [f"Rp1 pad bank {r1:.4f}", f"Cbank bank 0 {T.C_BANK}", f"Rp2 bank vtap {r2:.4f}", "Cp pad 0 0.3p",
             T.clamp_subckt(2000, 0.28, "mim").replace(" gnd", " vss"),
             f"Rcl vtap vc {r_cl * k_:.4f}", "Vsns vc vcs 0", "Xclamp vcs cg clamp", f"Rcg cg 0 {r_gnd * k_:.4f}",
             f"Ihbm 0 pad pwl({T.hbm_pwl()})"]
    ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vbank_pk MAX v(bank)",
           "meas tran vclamp_pk MAX v(vcs)", "meas tran iclamp_pk MAX i(Vsns)"]
    r = T.run(f"hbm31_vdd18pad_{corner}_c{casc_w:g}", NL.join(lines), NL.join(ctl), corner)
    r.update(corner=corner, casc_w=casc_w, r1=r1, r2=r2)
    return r


def main():
    r_run_v3 = T.RM4["typical"] * T.L_RUN / 2.5
    # after the Fable layout review: 10 um strap from y 800.1, 22 um drain straps, 28 um bus, 4 taps per rail
    r_run_v31 = T.RM4["typical"] * (121.0 / 10.0 + 11.0 / 10.0)
    r_cl_v31 = T.RM4["typical"] * (69.0 / 22.0 / 5.0 + 140.0 / 28.0 / 2.0) + 0.1
    res = []
    for corner in ("typical", "ss"):
        res.append(case("v3", r_run_v3, 0.0, 0.0, corner))
        res.append(case("v31", r_run_v31, r_cl_v31, 0.1, corner))
        res.append(case("v31", r_run_v31, r_cl_v31, 0.1, corner, ld=2.0))
    for r in res:
        print(f"{r['tag']:4s} {r['corner']:8s} diode {r['diode_um']:5.0f} um  Vpad {r['vpad_pk']:.2f} V  Vtap {r['vtap_pk']:.2f}"
              f"  Vclamp {r['vclamp_pk']:.2f}  Vg1 {r['vg1_pk']:.2f}  Vgnd {r['vgnd_pk']:.2f}  Iclamp {r['iclamp_pk']:.2f} A")
    vp = [vdd18_case(c, casc_w) for c in ("typical", "ss") for casc_w in (6.0, 12.0)]
    for r in vp:
        print(f"vdd18 pad {r['corner']:8s} casc strap {r['casc_w']:4.0f} um  Vpad {r['vpad_pk']:.2f} V  Vbank {r['vbank_pk']:.2f}  Vclamp {r['vclamp_pk']:.2f}  Iclamp {r['iclamp_pk']:.2f} A")
    out = T.DATA / "hbm_v31.json"
    out.write_text(json.dumps(dict(r_run_v3=r_run_v3, r_run_v31=r_run_v31, r_cl_v31=r_cl_v31, r_gnd_v31=0.1, vdd18_pad=vp, cases=res), indent=1))
    print("wrote", out)


if __name__ == "__main__":
    main()
