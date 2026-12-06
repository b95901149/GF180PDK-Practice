import json, glob, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
rows = {}
for f in sorted(glob.glob(os.path.join(D, "iq_corner_sens_*.jsonl"))):
    r = json.loads(open(f).readline()); rows[os.path.basename(f)[15:-6]] = r
out = {}
nom = rows["nom"]
for k, r in rows.items():
    out[k] = dict(irr_raw_db=r["irr_raw_db"], irr_corr_db=r["irr_corr_db"], lo_dphi=r["lo_dphi"], lo_damp_db=r["lo_damp_db"], cg_i=r["cg_i"], cg_q=r["cg_q"])
    print(f"{k:18s} IRR raw {r['irr_raw_db']:5.1f} corr {r['irr_corr_db']:5.1f} | LO dphi {r['lo_dphi']:.2f} damp {r['lo_damp_db']:.2f} | CGi {r['cg_i']:.2f} CGq {r['cg_q']:.2f}")
json.dump(out, open(os.path.join(D, "iq_sens.json"), "w"), indent=1)
