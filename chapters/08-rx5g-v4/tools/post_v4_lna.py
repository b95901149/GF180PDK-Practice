#!/usr/bin/env python3
"""Phase 5 LNA: 6 corners, v4 ESD + 55 fF pad metal, routes_v4, C_EX 0.27, plus the v4 k matrix (LD-LG etc.)
cd /root/rx5g_ch8/projects/rx5g_student; python3 post_v4_lna.py [k|nok]"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
TUT = HERE.parent
KMODE = sys.argv[1] if len(sys.argv) > 1 else "k"
sys.argv = ["lna_retune.py", "before", "cex=0.27", f"tag=post_v4_{KMODE}"]  # blocks.py already holds the v4 ESD + 55 fF (mode before = no re-patch)
sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(HERE))
import tb_lna  # noqa: E402
import kextract as kx  # noqa: E402

_net = tb_lna.netlist


def _net_k(*a, **kw):
    n = _net(*a, **kw)
    return kx.cmd_emit(None, str(TUT / "data" / "k_matrix_v4.json"), None, 0.0, "M", text=n)[0] if KMODE == "k" else n


tb_lna.netlist = _net_k

import lna_retune as L  # noqa: E402

if __name__ == "__main__":
    res = []
    import numpy as np
    import tb_lna as TL
    _ev = TL.evaluate
    cur = {}

    def ev(*a, **kw):
        r = _ev(*a, **kw)
        cur["f"] = (r["f"] / 1e9).tolist()
        cur["s11"] = (20 * np.log10(abs(r["s11"]))).tolist()
        cur["nf"] = r["nf"].real.tolist()
        return r
    TL.evaluate = ev
    for c in L.CORNERS:
        res.append(L.one(c))
        res[-1].update(f_GHz=cur["f"], s11_db=cur["s11"], nf_db=cur["nf"])
        res[-1]["k_lines_in_cir"] = open(f"run/lnaret_post_v4_{KMODE}_{c[0]}_{c[1]}.cir").read().count("K_")
    row = dict(k=KMODE, worst_s11=max(x["s11_worst"] for x in res), nf_typ_36=res[0]["nf_36"],
               nf_worst_36=max(x["nf_36"] for x in res), mu_min=min(x["mu_min"] for x in res), corners=res)
    for x in res:
        print(x)
    (TUT / "data" / f"post_v4_lna_{KMODE}.json").write_text(json.dumps(row, indent=1))
    print({k: v for k, v in row.items() if k != "corners"})
