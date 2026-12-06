#!/usr/bin/env python3
"""Chapter 8 topic B extras: negative HBM with the nd2ps kept at 100 / 150 um in the redrawn geometry; diode capacitance on the LO pads
at the bias of a DC-floating pad (rail = vdd33 3.3 V).   python3 tools/esd_plan_extra.py   (WSL)  -> data/esd_plan_extra.json"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import clamp_tb as T
import esd_plan as E

out = dict(neg=[], lo_cap=[])
for corner in ("typical", "ss"):
    for ld in (100, 150):
        r = E.rf_case("rfn", corner, ld, 2000, "new", -1)
        out["neg"].append(r)
        print("neg", corner, ld, r["vpad_pk"], r["vg1_pk"], flush=True)
for ld in (100, 150, 200):
    for f in (3.6e9,):
        row = dict(ld=ld, f=f)
        for vp in (0.0, 1.65, 3.3):          # pad DC level between 0 and the 3.3 V rail
            row[f"pd2nw_rev{3.3 - vp:g}V"] = E.cap_one("pd2nw", ld, 3.3 - vp, f)
            row[f"nd2ps_rev{vp:g}V"] = E.cap_one("nd2ps", ld, vp, f)
        out["lo_cap"].append(row)
        print(row, flush=True)
(T.DATA / "esd_plan_extra.json").write_text(json.dumps(out, indent=1))

# IF pads: pad DC ~ vdd33 - I*RL (about 2.9 V): pd2nw reverse = 3.3 - 2.9, nd2ps reverse = 2.9; capacitance at the 100 MHz IF
out["if_cap"] = []
for ld in (100, 200, 300):
    row = dict(ld=ld, f=1e8)
    for vp in (2.9,):
        row["pd2nw_rev0.4V"] = E.cap_one("pd2nw", ld, 3.3 - vp, 1e8)
        row["nd2ps_rev2.9V"] = E.cap_one("nd2ps", ld, vp, 1e8)
    row["total_fF"] = row["pd2nw_rev0.4V"] + row["nd2ps_rev2.9V"]
    out["if_cap"].append(row)
    print(row, flush=True)
(T.DATA / "esd_plan_extra.json").write_text(json.dumps(out, indent=1))

# vtune: varactor gate oxide = pad - tank node; tank node = rail through LT (1.22 nH, 2.4 ohm, two in parallel), 1 pF to gnd; 2 x 0.54 pF varactor gate caps
out["vtune"] = []
for corner in ("typical", "ss"):
    for ld in (100, 200):
        ex = ["Cvar pad tk 1.1p", "Llt rail tk1 0.61n", "Rlt tk1 tk 1.2", "Ctk tk 0 1p", "Bvox vox 0 V=v(pad)-v(tk)"]
        L = E.signal_case("vt", corner, ld, 2000, 0.5, ex)
        ctl = ["tran 50p 1.0u 0 50p", "meas tran vpad_pk MAX v(pad)", "meas tran vrail_pk MAX v(rail)", "meas tran vox_pk MAX v(vox)", "meas tran vtk_pk MAX v(tk)"]
        r = E.signal_run(f"sig_vtosc_{corner}_L{ld}", L, ctl, corner, dict(corner=corner, ld=ld, r_trunk=0.5, wclamp=2000))
        out["vtune"].append(r)
        print("vtune", corner, ld, r["vpad_pk"], r["vox_pk"], r["vtk_pk"], flush=True)
(T.DATA / "esd_plan_extra.json").write_text(json.dumps(out, indent=1))
