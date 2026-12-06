#!/usr/bin/env python3
"""Phase 5: iq_corner.py with the v4 k matrix (K lines) added to the top-level netlist.
usage (cwd = sim copy): ROUTES=.../routes_v4.json TAG=post_v4 python3 post_v4_corner.py CORNER TEMP lock V1 V2
Env KSCALE (default 1; 0 = no K)."""
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(HERE))
import kextract as kx  # noqa: E402
import system  # noqa: E402

KJ = str(HERE.parent / "data" / "k_matrix_v4.json")
_top = system.top


def top_k(*a, **kw):
    net = _top(*a, **kw)
    if os.environ.get("KSCALE", "1") == "0":
        return net
    new, _ = kx.cmd_emit(None, KJ, None, 0.0, "M", text=net)
    return new


system.top = top_k
runpy.run_path(str(HERE / "iq_corner.py"), run_name="__main__")
