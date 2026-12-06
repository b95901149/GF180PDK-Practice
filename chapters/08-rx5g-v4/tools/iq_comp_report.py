import json
from pathlib import Path
T = Path(__file__).resolve().parents[1] / "data"
rd = lambda f: [json.loads(l) for l in open(T / f)]
post = {(r["corner"], r["temp"]): r for r in rd("iq_corner_post.jsonl")}
comp = {(r["corner"], r["temp"]): r for r in rd("iq_corner_comp.jsonl")}
rows = []
for k in [("typical", 27.0), ("ss", 85.0), ("ff", 85.0), ("ff", -40.0), ("fs", -40.0)]:
    a, b = post[k], comp[k]
    rows.append(dict(corner=k[0], temp=k[1], locked=b["locked"], flo=b["flo"], vt=b["vt"],
        lo_i=b["lo_diff_pk"], lo_q=b["q_lo_diff_pk"], lo_i_post=a["lo_diff_pk"], lo_q_post=a["q_lo_diff_pk"],
        cg_i=b["cg_i"], cg_q=b["cg_q"], cg_i_post=a["cg_i"], cg_q_post=a["cg_q"],
        irr_raw=b["irr_raw_db"], irr_corr=b["irr_corr_db"], irr_corr_post=a["irr_corr_db"],
        quad_err=b["lo_quad_err"], dphi=b["lo_dphi"], i33_mA=b["i33"] * 1e3, i33_post_mA=a["i33"] * 1e3))
    print(f"{k[0]:7s}{k[1]:4.0f} lock={b['locked']} LO {b['lo_diff_pk']:.3f}/{b['q_lo_diff_pk']:.3f} (post {a['lo_diff_pk']:.3f}/{a['q_lo_diff_pk']:.3f}) "
          f"CG {b['cg_i']:.2f}/{b['cg_q']:.2f} (post {a['cg_i']:.2f}/{a['cg_q']:.2f}) IRR raw/corr {b['irr_raw_db']:.1f}/{b['irr_corr_db']:.1f} "
          f"phase {b['lo_dphi']:.2f} i33 {b['i33']*1e3:.2f} (post {a['i33']*1e3:.2f})")
json.dump(dict(changes={"C.CD": "0.10 pF -> 0.065 pF", "R.RDEG": "100 -> 80 ohm", "RDQ": "750 (unchanged, tried 500-950)",
    "MTQ": "m 6 (unchanged, tried 5,7,8)"}, esd="pd2nw 300p/606u + nd2ps 100 um + 55 fF at rfin, CEX 0.27 pF",
    rows=rows,
    typical_sweep_note="see logs/iqc_*_typical_27.log"), open(T / "iq_comp_v4.json", "w"), indent=1)
