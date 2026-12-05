"""Chapter 7 topic A: gLayout transistors of the VDD18 power clamp (run with the gLayout venv python).

    tools/glayout-venv/python.exe clamp_fets.py <project dir>

Adds to <project>/lay/fets/: MCB (BigFET finger block), MCN3/MCP3, MCN2/MCP2, MCN1/MCP1 (inverters),
and merges their ports into ports.json. Sizes follow chapter 6 clamp_tb.py with Wbig = 2000 um:
  BigFET: nfet_03v3 L 0.28, built as NB copies of one block (fingers x finger width below)
  inverter 3: n 200 / p 400 um, inverter 2: n 33.3 / p 66.7 um, inverter 1: n 5.6 / p 11.1 um
"""
import json
import os
import sys
from pathlib import Path

P = Path(sys.argv[1]).resolve()
os.environ["PDK_ROOT"] = str(P.parents[1] / "pdk")
from glayout.pdk.gf180_mapped.gf180_mapped import gf180_mapped_pdk as PDK   # noqa: E402
from glayout.primitives.fet import nmos, pmos                                 # noqa: E402

KEEP = ("gate_", "drain_", "source_", "tie_N_top_met_", "tie_S_top_met_", "tie_E_top_met_", "tie_W_top_met_")
# key: (pch, finger width um, fingers)
SPEC = {
    "MCB": (False, 20.0, 20),     # 400 um per block, 5 blocks = 2000 um
    "MCN3": (False, 10.0, 20), "MCP3": (True, 20.0, 20),
    "MCN2": (False, 8.4, 4), "MCP2": (True, 8.4, 8),
    "MCN1": (False, 5.6, 1), "MCP1": (True, 5.6, 2),
}
OUT = P / "lay" / "fets"
ports = json.loads((OUT / "ports.json").read_text())
for key, (pch, w, nf) in SPEC.items():
    kw = dict(width=w, fingers=nf, multipliers=1, length=0.28, with_tie=True, with_dummy=(True, True),
              with_substrate_tap=False)
    if not pch:
        kw["with_dnwell"] = False
    c = (pmos if pch else nmos)(PDK, **kw)
    c.name = f"fet_{key.lower()}"
    c.write_gds(OUT / f"{key}.gds")
    bb = c.bbox
    ports[key] = dict(bbox=[float(bb[0][0]), float(bb[0][1]), float(bb[1][0]), float(bb[1][1])], pch=pch,
                      ports={n: dict(c=[float(p.center[0]), float(p.center[1])], w=float(p.width),
                                     o=float(p.orientation), layer=list(p.layer))
                             for n, p in c.ports.items() if n.startswith(KEEP) and "array" not in n})
    print(key, round(float(bb[1][0] - bb[0][0]), 2), "x", round(float(bb[1][1] - bb[0][1]), 2), flush=True)
(OUT / "ports.json").write_text(json.dumps(ports, indent=1))
