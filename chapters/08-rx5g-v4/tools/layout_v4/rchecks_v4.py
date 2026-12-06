#!/usr/bin/env python3
"""Chapter 8 phase 4a: write the rcheck.py check list for the v4 chip from lay/area.json + lay/terminals.json.

Budgets (data/esd_plan.md section 4): supply pad -> its clamp <= 0.5 ohm; signal-pad diode return (pd2nw cathode
ties) -> rail clamp <= 0.5 ohm (ibias <= 1.0); RF diode cathodes -> RF clamps: strap 0.39 + bus 0.3 = 0.69 ohm.
The clamp terminal is all of the rail's metal inside the clamp block box; the pad terminal is the 80 um pad metal.
IR: DC currents of data/iq_summary.md (iteration 2: isobuf 6.7 mA, each buffer 8.9 mA = preamp 3.0 + output 5.9);
mixers 1.5 mA each (assumed: the v3.1 VDD33 base of 3.0 mA covers one mixer and the bias).

    python3 rchecks_v4.py lay/area.json lay/terminals.json out.json
"""
import json
import sys

area, term, out = sys.argv[1:4]
A = json.load(open(area))
E = json.load(open(term))["esd"]
AX = 770.0


def box(n):
    return A[n]["box"]


def pad(x, y):
    return [x - 40.0, y - 40.0, x + 40.0, y + 40.0]


def esd_at(x, y):
    for b in E:
        if b[0] <= x <= b[2] and b[1] - 30 <= y <= b[3] + 30:
            return b
    raise SystemExit(f"no ESD box at {x}, {y}")


V18, VV, V33 = ("mt", 80.0, 1580.0), ("mt", 1560.0, 1620.0), ("mt", 1260.0, 80.0)
cl18 = [box("Clamp RF1"), box("Clamp RF2")]
clv = [box("Clamp vddv")]
cl33 = [box("Clamp vdd33 a"), box("Clamp vdd33 b")]
C = [dict(name="vdd18 pad -> Clamp RF1+RF2", probe=V18, a=[pad(80, 1580)], b=cl18, budget=0.5),
     dict(name="vddv pad -> Clamp vddv", probe=VV, a=[pad(1560, 1620)], b=clv, budget=0.5),
     dict(name="vdd33 pad -> Clamp vdd33 a+b", probe=V33, a=[pad(1260, 80)], b=cl33, budget=0.5),
     dict(name="rfin pd2nw -> Clamp RF1+RF2", probe=V18, a=[esd_at(140, 1050)], b=cl18, budget=0.69),
     dict(name="vtune pd2nw -> Clamp vddv", probe=VV, a=[esd_at(1800, 1540)], b=clv, budget=0.5)]
for n, x in (("ifp", 760), ("ifn", 880), ("q_ifp", 1000), ("q_ifn", 1120), ("lo1", 1528), ("lo2", 1728)):
    C.append(dict(name=f"{n} pd2nw -> Clamp vdd33 a+b", probe=V33, a=[esd_at(x, 150)], b=cl33, budget=0.5))
C.append(dict(name="ibias pd2nw -> Clamp vdd33 a+b", probe=V33, a=[esd_at(640, 150)], b=cl33, budget=1.0))
# IR drop of the I/Q chain from the vdd33 pad (rail boxes: stage load rail at cy + 48, buffer centre x 1250)
loads = []
for nm, y, amp in (("I preamp", AX + 158, 3.0e-3), ("I output", AX + 303, 5.9e-3),
                   ("Q preamp", AX - 158, 3.0e-3), ("Q output", AX - 303, 5.9e-3)):
    loads.append([nm, [1222.0, y - 2.0, 1278.0, y + 2.0], amp])
loads.append(["isobuf", [1282.0, 1196.0, 1338.0, 1200.0], 6.7e-3])
loads.append(["mixer I", [811.0, 1041.0, 819.0, 1049.0], 1.5e-3])
loads.append(["mixer Q", [811.0, 491.0, 819.0, 499.0], 1.5e-3])
C.append(dict(name="vdd33 IR", mode="IR", probe=V33, feed=[pad(1260, 80)], loads=loads, margin=20.0))
json.dump(C, open(out, "w"), indent=1)
print("wrote", out, len(C), "checks")
