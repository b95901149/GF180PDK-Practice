"""Chapter 8 (v4): gLayout transistors of the quadrature LO chain (run with the gLayout venv python).

    tools/glayout-venv/python.exe iq_fets.py <project dir>

Adds to <project>/lay/fets/ the keys of design.FET that have no GDS yet (MBI, MTBI, MQ, MTQ, MQP, MTQP,
MQR1, MPQ) and merges their ports into ports.json (same recipe as lay_fets.py / clamp_fets.py).
"""
import json
import os
import sys
from pathlib import Path

P = Path(sys.argv[1]).resolve()
os.environ["PDK_ROOT"] = str(P.parents[1] / "pdk")
sys.path.insert(0, str(P))
from glayout.pdk.gf180_mapped.gf180_mapped import gf180_mapped_pdk as PDK   # noqa: E402
from glayout.primitives.fet import nmos, pmos                                 # noqa: E402
import design as D                                                            # noqa: E402

KEEP = ("gate_", "drain_", "source_", "tie_N_top_met_", "tie_S_top_met_", "tie_E_top_met_", "tie_W_top_met_")
PCH = {"MP1", "MP2", "MPQ"}
OUT = P / "lay" / "fets"
ports = json.loads((OUT / "ports.json").read_text())
for key, s in D.FET.items():
    if key in ports and (OUT / f"{key}.gds").exists():
        continue
    pch = key in PCH
    kw = dict(width=s["w"] / s["nf"], fingers=s["nf"], multipliers=s["m"], length=s["l"], with_tie=True,
              with_dummy=(True, True), with_substrate_tap=False)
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
