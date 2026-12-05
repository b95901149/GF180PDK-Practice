#!/usr/bin/env python3
"""Chapter 6 (v3) post-layout check 4: VCO tuning range, using the existing project testbench tb_vco.osc.

Runs f_LO at the two ends of the V_TUNE sweep (0.00 V and 1.80 V, the sweep range of sweep_vco.py),
at typical 27C, ss 27C and ff 27C. The corner is applied the same way corner_sys.py does it
(the wrapped run() is patched into tb_vco). Output: one line per run on stdout, plus a JSON file
data/vco_v31.json in the tutorial folder (the project's own data/vco_tune.json is not touched).

    cd /root/rx5g_ch7/projects/rx5g_student && python3 <tutorial>/tools/vco_v3.py
"""
import functools
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())

import blocks as B  # noqa: E402
import sim  # noqa: E402
import tb_vco as T  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
VTS = [0.0, 1.8]
CORNERS = [("typical", 27.0), ("ss", 27.0), ("ff", 27.0)]
rows = []
for corner, temp in CORNERS:
    T.run = functools.partial(sim.run, corner=corner, temp=temp)
    for vt in VTS:
        name = f"vco_v31_{corner}_{temp:g}_{vt:.2f}"
        r = T.osc(B.params(), vtune=vt, name=name)
        row = dict(corner=corner, temp=temp, vtune=vt, flo=r["fosc"], vdiff=r["amp_diff"],
                   lo1_dbm=r["lo1_dbm"], h2=r["h2"], h3=r["h3"])
        rows.append(row)
        print(f"{corner:8s} {temp:5.0f}C VT={vt:.2f}  {T.line(r)}", flush=True)
(TUT / "data" / "vco_v31.json").write_text(json.dumps(rows, indent=1))
