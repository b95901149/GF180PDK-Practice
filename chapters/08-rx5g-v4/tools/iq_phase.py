#!/usr/bin/env python3
"""Quadrature phase error / amplitude imbalance of the LO chain at the mixer gates.

    cd /root/rx5g_ch8/projects/rx5g_student && python3 <tutorial>/tools/iq_phase.py [band|pvt|sens]

band : LO 3.4-3.9 GHz x (resistor scale 0.85/1/1.15) x (MIM scale 0.9/1/1.1), ideal tank source (1.39 V diff peak)
pvt  : tt/ss/ff x -40/27/85 C at the locked LO frequency of that corner, real VCO (VTUNE from the lock runs)
sens : R +-1/2 %, C +-1 %, 10 mV Vth offset (phase part; the IRR part is iq_irr.py)
Results: data/iq_phase_<mode>.json
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import blocks as B  # noqa: E402
import iq_chain as K  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
TANK = float(os.environ.get("TANKPK", "1.39"))


def scaled(rs=1.0, cs=1.0, extra=None):
    p = B.params()
    for k in p["R"]:
        p["R"][k] *= rs
    for k in p["C"]:
        p["C"][k] *= cs
    return K.patch(p, extra or {})


def job_band(a):
    f, rs, cs = a
    r = K.ideal(scaled(rs, cs), "typical", 27, f, TANK, name=f"iqp{os.environ.get('SUF', '')}_b_{f:.2f}_{rs:.2f}_{cs:.2f}")
    return dict(fghz=f, rs=rs, cs=cs, **r)


def job_pvt(a):
    corner, temp, vt = a
    r = K.vco(scaled(), corner, temp, vt, name=f"iqp_p_{corner}_{temp:g}")
    return dict(corner=corner, temp=temp, vt=vt, **r)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "band"
    with ProcessPoolExecutor(12) as ex:
        if mode == "band":
            jobs = [(f, rs, cs) for f in (3.4, 3.5, 3.6, 3.7, 3.8, 3.9) for rs in (0.85, 1.0, 1.15) for cs in (0.9, 1.0, 1.1)]
            rows = list(ex.map(job_band, jobs))
        elif mode == "pvt":
            lock = {}
            for ln in open(TUT / "data" / "iq_corner_lock.jsonl"):
                r = json.loads(ln)
                if r.get("iq") and r["tag"] == os.environ.get("TAG", "iq"):
                    lock[(r["corner"], r["temp"])] = r["vt"]
            jobs = [(c, t, lock[(c, t)]) for c in ("typical", "ss", "ff") for t in (-40.0, 27.0, 85.0) if (c, t) in lock]
            rows = list(ex.map(job_pvt, jobs))
    for r in rows:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k not in ("stage_pk",)})
    (TUT / "data" / f"iq_phase_{mode}{os.environ.get('SUF', '')}.json").write_text(json.dumps(rows, indent=1))
    ok = max(r["quad_err"] for r in rows)
    print(f"worst quadrature error {ok:.2f} deg over {len(rows)} cases")
