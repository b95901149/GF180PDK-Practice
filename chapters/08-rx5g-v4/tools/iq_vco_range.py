#!/usr/bin/env python3
"""VCO tuning range of the retuned tank (CT) with the new isolation buffer: f_osc at VTUNE = 0 and 1.8 V, tt/ss/ff, 27 C (+ hot/cold ends).
    cd /root/rx5g_ch8/projects/rx5g_student && python3 <tutorial>/tools/iq_vco_range.py  -> data/iq_vco_range.json"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, os.getcwd()); sys.path.insert(0, str(Path(__file__).resolve().parent))
import blocks as B
import iq_chain as K
TUT = Path(__file__).resolve().parents[1]
def job(a):
    c, t, vt = a
    r = K.vco(B.params(), c, t, vt, name=f"iqv{os.environ.get('SUF', '')}_{c}_{t:g}_{vt:.1f}")
    return dict(corner=c, temp=t, vtune=vt, f=r["f"], tank_pk=r["tank_pk"])
if __name__ == "__main__":
    jobs = [(c, t, vt) for c, t in (("typical", 27.0), ("ss", 27.0), ("ff", 27.0), ("ss", 85.0), ("ff", -40.0)) for vt in (0.0, 1.8)]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(job, jobs))
    for r in rows: print(r)
    (TUT / "data" / f"iq_vco_range{os.environ.get('SUF', '')}.json").write_text(json.dumps(rows, indent=1))
