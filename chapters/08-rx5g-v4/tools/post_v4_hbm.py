#!/usr/bin/env python3
"""Phase 5 HBM, all 20 pads of v4, typical and ss (27 C).  python3 post_v4_hbm.py   (WSL)
Reuses esd_plan.py (HBM 1.33 A, PDK diodes, RC-trigger BigFET clamp) with the v4 as-drawn clamp sizes and the pad -> clamp
metal resistances of logs/rcheck_v4.json (network solve of the GDS, metal only; 0.02 ohm minimum where a series
element is not separately extracted).  Ground return 0.10 ohm per esd_plan (not extracted).  Writes data/post_v4_hbm.json."""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import esd_plan as E  # noqa: E402
import clamp_tb as T  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
txt = (TUT / "logs" / "rcheck_v4.txt").read_text()
R = {}
for ln in txt.splitlines():
    m = re.match(r"(\S+) (?:pad|pd2nw) -> .*?R =\s+([0-9.]+) ohm", ln)
    if m:
        R[m.group(1)] = float(m.group(2))
E.GEOM["v4"] = dict(r_a=0.03, r_c=0.03, r_run=R["rfin"], r_cl=0.02, r_gnd=0.10, r_pl=0.03, r_link=0.05, feed_c="both", note="v4 as drawn")
BC = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vrail_pk MAX v(rail)", "meas tran iclamp_pk MAX i(Vsns)"]
jobs = []
for c in ("typical", "ss"):
    jobs.append(("rfin", c, lambda c=c: E.rf_case("p4rf", c, 300, 4000, "v4", +1)))
    jobs.append(("rfin_neg", c, lambda c=c: E.rf_case("p4rf", c, 100, 4000, "v4", -1)))
    for pad, w, key in (("vdd18", 4000, "vdd18"), ("vddv", 2000, "vddv"), ("vdd33", 4000, "vdd33")):
        jobs.append((pad, c, lambda c=c, w=w, key=key, pad=pad: E.supply_case("p4" + pad, 0, c, w, r_pad_cl=R[key], r_cl=0.02)))
    for pad in ("ifp", "ifn", "q_ifp", "q_ifn"):
        ifx = ["Cl pad 0 0.109p", "Rl pad rail 1000", "Dmlo 0 pad diode_nd2ps_03v3 area=24p pj=50u"]
        jobs.append((pad, c, lambda c=c, pad=pad, ifx=ifx: E.signal_run(f"p4_{pad}_{c}", E.signal_case("if", c, 200, 4000, R[pad], ifx), BC, c, dict(pad=pad))))
    for pad in ("lo1", "lo2"):
        lox = ["Cw pad 0 0.267p", "Riso pad pad2 100", "Cw2 pad2 0 0.267p"]
        jobs.append((pad, c, lambda c=c, pad=pad, lox=lox: E.signal_run(f"p4_{pad}_{c}", E.signal_case("lo", c, 200, 4000, R[pad], lox), BC, c, dict(pad=pad))))
    vx = ["Cvar pad 0 2p", "Rvt pad vt2 53"]
    jobs.append(("vtune", c, lambda c=c, vx=vx: E.signal_run(f"p4_vtune_{c}", E.signal_case("vt", c, 100, 2000, R["vtune"], vx), BC, c, dict(pad="vtune"))))
    ib = ["Rs pad gate 500", "Dg1 gate rail diode_pd2nw_03v3 area=20p pj=42u", "Dg2 0 gate diode_nd2ps_03v3 area=20p pj=42u", "Cgate gate 0 30f", "Cp2 pad 0 0.2p"]
    jobs.append(("ibias", c, lambda c=c, ib=ib: E.signal_run(f"p4_ibias_{c}", E.signal_case("ib", c, 100, 4000, R["ibias"], ib), BC + ["meas tran vgate_pk MAX v(gate)"], c, dict(pad="ibias"))))
with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(lambda j: (j[0], j[1], j[2]()), jobs))
out = {"R_used": R, "cases": [dict(pad=p, corner=c, **{k: v for k, v in r.items() if isinstance(v, (int, float))}) for p, c, r in res]}
(TUT / "data" / "post_v4_hbm.json").write_text(json.dumps(out, indent=1))
for p, c, r in res:
    print(p, c, {k: round(v, 3) for k, v in r.items() if k.startswith("v") and isinstance(v, float)})
