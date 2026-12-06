#!/usr/bin/env python3
"""Compare data/iq_corner_post.jsonl (routes_v4.json, I/Q nets routed) with data/iq_corner_iq2.jsonl (iteration 2, pre-layout)."""
import json
from pathlib import Path
T = Path(__file__).resolve().parents[1] / "data"
rd = lambda f: [json.loads(l) for l in open(T / f)]
pre = {(r["corner"], r["temp"]): r for r in rd("iq_corner_iq2.jsonl")}
post = {(r["corner"], r["temp"]): r for r in rd("iq_corner_post.jsonl")}
out = []
print("corner  | LO I/Q pre -> post (V diff pk) | dB I/Q | quad err pre->post | IRR raw pre->post | IRR corr | CG_i pre->post | CG_q | VT pre->post | locked")
for k in [("typical", 27.0), ("ss", 85.0), ("ff", 85.0), ("ff", -40.0), ("fs", -40.0)]:
    a, b = pre[k], post[k]
    db = lambda x, y: 20 * __import__("math").log10(x / y)
    row = dict(corner=k[0], temp=k[1],
               lo_i_pre=a["lo_diff_pk"], lo_q_pre=a["q_lo_diff_pk"], lo_i_post=b["lo_diff_pk"], lo_q_post=b["q_lo_diff_pk"],
               lo_i_delta_db=db(b["lo_diff_pk"], a["lo_diff_pk"]), lo_q_delta_db=db(b["q_lo_diff_pk"], a["q_lo_diff_pk"]),
               dphi_pre=a["lo_dphi"], dphi_post=b["lo_dphi"], quad_err_pre=a["lo_quad_err"], quad_err_post=b["lo_quad_err"],
               irr_raw_pre=a["irr_raw_db"], irr_raw_post=b["irr_raw_db"], irr_corr_pre=a["irr_corr_db"], irr_corr_post=b["irr_corr_db"],
               cg_i_pre=a["cg_i"], cg_i_post=b["cg_i"], cg_q_pre=a["cg_q"], cg_q_post=b["cg_q"],
               vt_pre=a["vt"], vt_post=b["vt"], flo_post=b["flo"], locked=b["locked"],
               i33_pre_mA=a["i33"] * 1e3, i33_post_mA=b["i33"] * 1e3)
    out.append(row)
    print(f"{k[0]:7s}{k[1]:4.0f} | {a['lo_diff_pk']:.3f}/{a['q_lo_diff_pk']:.3f} -> {b['lo_diff_pk']:.3f}/{b['q_lo_diff_pk']:.3f} | "
          f"{row['lo_i_delta_db']:+.2f}/{row['lo_q_delta_db']:+.2f} | {a['lo_quad_err']:.2f}->{b['lo_quad_err']:.2f} | "
          f"{a['irr_raw_db']:.1f}->{b['irr_raw_db']:.1f} | {a['irr_corr_db']:.1f}->{b['irr_corr_db']:.1f} | "
          f"{a['cg_i']:.2f}->{b['cg_i']:.2f} | {a['cg_q']:.2f}->{b['cg_q']:.2f} | {a['vt']:.3f}->{b['vt']:.3f} | {b['locked']}")
json.dump(out, open(T / "iq_post_rows.json", "w"), indent=1)
