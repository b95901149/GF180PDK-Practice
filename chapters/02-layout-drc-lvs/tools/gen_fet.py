"""Step 1 of the layout: generate the transistor M1 with gLayout (GF180MCU).

M1 = nfet_03v3, W = 10 um total (4 fingers x 2.5 um), L = 0.28 um, with substrate tie ring and
dummy fingers on both sides. gLayout draws the transistor so that it is DRC clean; the rest of the
cell (MIM capacitors, routing, pins) is drawn by tools/assemble.py in KLayout.

Run with the gLayout conda environment on Windows (PowerShell):
    D:\\cursor\\openPDK\\tools\\glayout-venv\\python.exe tools\\gen_fet.py
Output: layout/m1_nfet.gds and layout/m1_ports.json (terminal positions for the router)
"""
from __future__ import annotations

import json
import os
from pathlib import Path

TUT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PDK_ROOT", str(TUT.parents[1] / "pdk"))   # gLayout only checks that it exists

from glayout.pdk.gf180_mapped.gf180_mapped import gf180_mapped_pdk as PDK   # noqa: E402
from glayout.primitives.fet import nmos                                       # noqa: E402

KEEP = ("multiplier_0_gate_", "multiplier_0_drain_", "multiplier_0_source_", "tie_N_top_met_",
        "tie_S_top_met_", "tie_E_top_met_", "tie_W_top_met_")


def main():
    out = TUT / "layout"
    out.mkdir(exist_ok=True)
    c = nmos(PDK, width=2.5, fingers=4, multipliers=1, length=0.28, with_tie=True, with_dummy=(True, True),
             with_dnwell=False, with_substrate_tap=False, sd_route_topmet="met2", gate_route_topmet="met2")
    c.name = "m1_nfet"
    c.write_gds(out / "m1_nfet.gds")
    bb = c.bbox
    ports = {n: dict(c=[round(float(p.center[0]), 4), round(float(p.center[1]), 4)], w=round(float(p.width), 4),
                     o=float(p.orientation), layer=list(p.layer))
             for n, p in c.ports.items() if n.startswith(KEEP) and "array" not in n}
    info = dict(bbox=[float(bb[0][0]), float(bb[0][1]), float(bb[1][0]), float(bb[1][1])], ports=ports)
    (out / "m1_ports.json").write_text(json.dumps(info, indent=1))
    print(f"m1_nfet: {bb[1][0] - bb[0][0]:.2f} x {bb[1][1] - bb[0][1]:.2f} um, {len(ports)} ports")
    for n in sorted(ports):
        if n.endswith(("_W", "_E", "_N", "_S")) and ("gate" in n or "drain" in n or "source" in n or "tie_S" in n):
            p = ports[n]
            print(f"  {n:34s} c=({p['c'][0]:7.3f},{p['c'][1]:7.3f}) w={p['w']:.3f} layer={p['layer']}")


if __name__ == "__main__":
    main()
