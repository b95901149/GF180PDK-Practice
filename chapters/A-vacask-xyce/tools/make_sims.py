"""Generate the appendix netlists (VACASK and ngspice) from chapter 0's data.

Writes
  sim/device/dev_M1.sim, dev_M2.sim          VACASK: op, finite-difference gm/gds, 3-port S
  sim/ngspice/dev_M{1,2}_{v45,v48}.cir        ngspice: same test (T10 of chapter 0)
  sim/ngspice/lna_{sp,noise,nzc}_{v45,v48}.cir ngspice: chapter 0 LNA S, .noise, noise at 3.5 GHz
  sim/ngspice/v48/                             PDK cards with "version = 4.8" (BSIM4 4.8 in ngspice)
v45 = the PDK cards as shipped (version = 4.5 -> ngspice runs its BSIM4v5 code).
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # docs/vacask_tutorial
REPO = HERE.parents[1]                                 # openPDK
CH0 = REPO / "projects/rx5g_student/export/ads_lna/consistency/out"
PDK = REPO / "pdk/Chipathon2025/models_updated_2025.07.19/ngspice"
SIM = HERE / "sim"

# chapter 0, T3/T10: bias of each transistor inside the LNA (from ng_extract.json)
DEV = {
    "M1": dict(g=0.9013332, d=0.6666975, s=0.00923899, m=2),
    "M2": dict(g=1.8, d=1.769098, s=0.6666975, m=1),
}
GEOM = "w=100u l=0.28u nf=10 ad=31p as=37.2p pd=106.2u ps=127.44u"
DV = 0.5e-3  # finite-difference step (V)


def vacask_device(name: str, b: dict) -> str:
    g, d = b["g"], b["d"]
    return f"""GF180 nfet_03v3 {name}: op, gm/gds by finite differences, 3-port S (chapter 0 T10)

include "gf180_vacask_common.lib"
include "design.lib"
include "mos_tt.lib"

load "inductor.osdi"
load "capacitor.osdi"
model v vsource
model l inductor
model c capacitor
model r sp_resistor

// bias through ideal bias tees (1 H / 1 F), bulk = ground
vg (vg 0) v dc={g}
vd (vd 0) v dc={d}
vs (vs 0) v dc={b['s']}
lg (vg g) l l=1
ld (vd d) l l=1
ls (vs s) l l=1
cg (pg g) c c=1
cd (pd d) c c=1
cs (ps s) c c=1
// 50-ohm ports: vsource + series resistor
vp1 (a1 0) v dc=0
rp1 (a1 pg) r r=50
vp2 (a2 0) v dc=0
rp2 (a2 pd) r r=50
vp3 (a3 0) v dc=0
rp3 (a3 ps) r r=50

xm (d g s 0) nfet_03v3 {GEOM} m={b['m']}

control
  options temp=27
  save default p("xm:m0","id")
  analysis op1 op
  sweep vgs instance="vg" parameter="dc" values=[{g-DV:.7f}, {g:.7f}, {g+DV:.7f}]
    analysis gmop op
  sweep vds instance="vd" parameter="dc" values=[{d-DV:.7f}, {d:.7f}, {d+DV:.7f}]
    analysis gdsop op
  analysis sp1 acsp ports=["vp1","rp1","vp2","rp2","vp3","rp3"] from=1e8 to=1e10 step=1e7
endc
"""


def lib_lines(ver: str) -> str:
    p = "../../../../pdk/Chipathon2025/models_updated_2025.07.19/ngspice" if ver == "v45" else "v48"
    return (f".include {p}/design.ngspice\n"
            f".lib {p}/sm141064.ngspice typical\n"
            f".lib {p}/sm141064.ngspice mimcap_typical\n"
            f".lib {p}/sm141064.ngspice res_typical\n")


def ngspice_device(name: str, b: dict, ver: str) -> str:
    out = f"dev_{name}_{ver}"
    return f"""* {name} {ver}: op + 3-port S with ideal bias tees (chapter 0 T3/T10)
{lib_lines(ver)}
Vg vg 0 {b['g']}
Vd vd 0 {b['d']}
Vs vs 0 {b['s']}
Lg vg g 1
Ld vd d 1
Ls vs s 1
Cg pg g 1
Cd pd d 1
Cs ps s 1
V1 pg 0 dc 0 ac 1 portnum 1 z0 50
V2 pd 0 dc 0 ac 1 portnum 2 z0 50
V3 ps 0 dc 0 ac 1 portnum 3 z0 50
Xm d g s 0 nfet_03v3 {GEOM} m={b['m']}
.control
set wr_singlescale
set wr_vecnames
op
let id_ = @m.xm.m0[id]
let gm_ = @m.xm.m0[gm]
let gds_ = @m.xm.m0[gds]
wrdata {out}_op id_ gm_ gds_
sp lin 991 1e8 1e10 0
wrdata {out}_sp S_1_1 S_1_2 S_1_3 S_2_1 S_2_2 S_2_3 S_3_1 S_3_2 S_3_3
.endc
.end
"""


def lna_body() -> str:
    """Circuit part of chapter 0's t4_lna.cir (spiral inductors, LNA, bias, supplies)."""
    t = (CH0 / "t4_lna.cir").read_text()
    a = t.index(".subckt ind_lg")
    b = t.index("Xlna rfin out vdd vb 0 lna")
    return t[a:b] + "Xlna rfin out vdd vb 0 lna\n"


def ngspice_lna(kind: str, ver: str) -> str:
    out = f"lna_{kind}_{ver}"
    if kind == "sp":
        tail = f"""V1 rfin 0 dc 0 ac 1 portnum 1 z0 50
V2 out 0 dc 0 ac 1 portnum 2 z0 50
.control
set wr_singlescale
set wr_vecnames
op
let id1 = @m.xlna.xm1.m0[id]
let id2 = @m.xlna.xm2.m0[id]
wrdata {out}_op id1 id2
sp lin 201 2.5e9 4.5e9 1
wrdata {out} S_1_1 S_2_1 S_1_2 S_2_2 NF NFmin
.endc
"""
    elif kind == "noise":
        tail = f"""Vs src 0 dc 0 ac 1
Rs src rfin 50
RL out 0 50 noisy=0
.control
set wr_singlescale
noise v(out) Vs lin 201 2.5e9 4.5e9
setplot noise1
wrdata {out} inoise_spectrum onoise_spectrum
.endc
"""
    else:  # nzc: per-device contributions at 3.5 GHz
        tail = f"""Vs src 0 dc 0 ac 1
Rs src rfin 50
RL out 0 50 noisy=0
.control
noise v(out) Vs lin 1 3.5e9 3.5e9 1
setplot noise1
print all > {out}.txt
.endc
"""
    return f"* chapter 0 LNA ({kind}, {ver})\n{lib_lines(ver)}\n{lna_body()}\n{tail}.end\n"


def main():
    (SIM / "device").mkdir(parents=True, exist_ok=True)
    ng = SIM / "ngspice"
    (ng / "v48").mkdir(parents=True, exist_ok=True)
    for f in ("design.ngspice", "sm141064.ngspice", "sm141064_mim.ngspice", "smbb000149.ngspice"):
        t = (PDK / f).read_text(encoding="latin1")
        t = re.sub(r"version\s*=\s*4\.[56]", "version = 4.8", t)
        # ngspice-45 BSIM4.8 has no instance parameter mulu0 (=1 with mismatch off): drop it
        t = re.sub(r"\s+mulu0\s*=\s*'[^']*'", "", t)
        (ng / "v48" / f).write_text(t, encoding="latin1")
    for name, b in DEV.items():
        (SIM / "device" / f"dev_{name}.sim").write_text(vacask_device(name, b))
        for ver in ("v45", "v48"):
            (ng / f"dev_{name}_{ver}.cir").write_text(ngspice_device(name, b, ver))
    for kind in ("sp", "noise", "nzc"):
        for ver in ("v45", "v48"):
            (ng / f"lna_{kind}_{ver}.cir").write_text(ngspice_lna(kind, ver))
    (SIM / "lna" / "lna_body.cir").write_text(
        "* chapter 0 LNA + bias (t4_lna.cir): circuit only, no models, no sources\n"
        + lna_body().replace("Xlna rfin out vdd vb 0 lna\n", "")
        .split("Vdd vdd 0 1.8")[0])
    print("netlists written under", SIM)


if __name__ == "__main__":
    main()
