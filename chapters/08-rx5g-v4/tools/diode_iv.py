#!/usr/bin/env python3
"""Chapter 8 topic B: DC I-V of the PDK ESD diodes vs size (quasi-static HBM drop), typical and ss.   python3 tools/diode_iv.py  (WSL)
Writes data/diode_iv.json.  Diode of total length L (strip 1 um wide): area = L p, pj = 2 L + 2 u (as place_esd / hbm_v31)."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import clamp_tb as T

NL = T.NL
out = {}
for corner in ("typical", "ss"):
    for kind, mod, nodes in (("pd2nw", "diode_pd2nw_03v3", "pad 0"), ("nd2ps", "diode_nd2ps_03v3", "0 pad")):
        for L in (100, 200, 300, 400, 600, 800):
            iv = (0.2, 0.5, 1.0, 1.33, 1.6)
            vs = {}
            for i in iv:
                b = f"D1 {nodes} {mod} area={L}p pj={2 * L + 2}u" + NL + (f"Ib 0 pad dc {i}" if kind == "pd2nw" else f"Ib pad 0 dc {i}")
                r = T.run(f"div_{kind}_{corner}_{L}_{i}", b, "op" + NL + "print v(pad)", corner)
                log = (T.LOGS / f"clamp_div_{kind}_{corner}_{L}_{i}.log").read_text(errors="replace")
                m = re.search(r"v\(pad\)\s*=\s*([-+0-9.eE]+)", log)
                vs[i] = float(m.group(1)) if m else None
            out[f"{kind}_{corner}_{L}"] = vs
            print(kind, corner, L, vs, flush=True)
(T.DATA / "diode_iv.json").write_text(json.dumps(out, indent=1))
