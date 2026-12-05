#!/usr/bin/env python3
"""Inductor optimization: same inductance, highest Q, for every spiral of the project.

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/spiral_opt.py

All six spirals of the original design use one geometry recipe (w = 10 um, s = 2 um) and only the
turns / outer size differ; their Q at 3.5 GHz is 4.7-7.8. Here every spiral is searched over turns
n, trace width w and spacing s; for each combination the outer size dout is solved so that L stays
the same (spiral.solve_dout, modified Wheeler formula), then Q(f0) and the self-resonance come from
the project's Yue-Wong model (spiral.py). Constraints: dout <= 1.15 x the original (the floorplan has
little spare room), SRF >= 2 x f0, extra parasitic capacitance within BUDGET (the parasitic C is part of every LC
tank: a wider spiral pulls the LNA load / VCO down unless the tank's tuning C is reduced as much), the inner hole din >= 0.3 dout (flux must pass through the centre,
otherwise the inner turns only add resistance), s >= 2 um (DRC with margin), and the same fraction
of a turn as before (terminals on the same sides, so the floorplan routes still fit).
Writes data/spiral_opt.json and prints a table; the choice is applied with patch_project.py.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
import design as D  # noqa: E402
from spiral import Spiral, solve_dout  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
# How much extra spiral capacitance each tank can absorb: the LC tanks have a tuning capacitor that is
# reduced by the same amount afterwards (retune_v2.py). LD: C_D 0.21 pF (keep 0.05); LT: per side of
# the differential tank (C_T 0.38 pF differential = 0.76 pF per side, varactors stay); LF/LW: the
# shunt MIMs C_F/C_W; LG: input node, the match absorbs a little through C_EX; LS: no tank.
BUDGET = {"LG": 0.03e-12, "LS": 1e-12, "LD": 0.15e-12, "LT": 0.3e-12, "LF": 0.35e-12, "LW": 0.3e-12}


def cp(sp):
    """Effective parallel capacitance of a spiral, from its self-resonance."""
    return 1.0 / (sp.L * (2 * 3.141592653589793 * sp.srf()) ** 2)
F0 = {"LG": 3.5e9, "LS": 3.5e9, "LD": 3.5e9, "LT": 3.6e9, "LF": 3.6e9, "LW": 3.6e9}
rows = {}
for key, sp in D.SPIRALS.items():
    f0 = F0[key]
    ref = Spiral(sp.name, sp.n, sp.w, sp.s, sp.dout, f0)
    L0 = ref.L
    best = None
    # keep the turn count fraction of the original (x.5 stays x.5): the terminals then leave on the same
    # sides as in the existing floorplan, so the layout routes still reach them
    for n in [x / 2 for x in range(3, 12) if (x / 2) % 1 == sp.n % 1]:
        for w in (6, 8, 10, 12, 14, 16, 18, 20):
            for s in (2, 3, 4):
                try:
                    c = solve_dout(sp.name, L0 * 1e9, n, w, s, f0)
                except Exception:
                    continue
                if c.dout > 1.15 * sp.dout or c.data["din"] < 0.3 * c.dout:
                    continue
                if abs(c.L / L0 - 1) > 0.02 or c.srf() < 2.0 * f0:
                    continue
                if cp(c) - cp(ref) > BUDGET[key]:          # extra parasitic C must fit the tank's tuning C
                    continue
                q = c.q(f0)
                if best is None or q > best[0]:
                    best = (q, c)
    q, c = best
    rows[key] = dict(L_nH=L0 * 1e9, f0=f0,
                     old=dict(n=sp.n, w=sp.w, s=sp.s, dout=sp.dout, q=ref.q(f0), srf=ref.srf()),
                     new=dict(n=c.n, w=c.w, s=c.s, dout=c.dout, q=q, srf=c.srf(), L_nH=c.L * 1e9),
                     dcp=cp(c) - cp(ref))
    print(f"{key}: L={L0*1e9:5.2f} nH  old n={sp.n} w={sp.w} s={sp.s} dout={sp.dout:6.1f} Q={ref.q(f0):4.2f}   "
          f"new n={c.n} w={c.w} s={c.s} dout={c.dout:6.1f} Q={q:4.2f} (L {c.L*1e9:5.2f} nH, SRF {c.srf()/1e9:4.1f} GHz, extra Cp {(cp(c)-cp(ref))*1e15:5.1f} fF)",
          flush=True)
(TUT / "data" / "spiral_opt.json").write_text(json.dumps(rows, indent=1))
