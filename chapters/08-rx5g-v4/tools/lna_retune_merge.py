import json
from pathlib import Path
T = Path(__file__).resolve().parents[1] / "data"
g = lambda n: json.load(open(T / f"lna_retune_{n}.json"))
b, a = g("before_0.27_1"), g("after_0.27_1")
slim = lambda r: {k: v for k, v in r.items() if k != "corners"}
out = dict(
    conditions="v4 RF pad: pd2nw 3 x 100 um (area 300p, pj 606u) + nd2ps 100 um + pad metal 55 fF at the LNA rfin node; routes_v4.json; "
               "tools/lna_retune.py; 6 LNA corners (tt/ff/ss/fs/sf 27 C, tt 85 C); 1-8 GHz, 25 MHz step; band 3.3-3.8 GHz; port-side pad 0.15 pF as in tb_lna",
    result=dict(C_EX_pF=0.27, C_EX_change="none (0.27 pF stays)", L_G="unchanged (4.5 turns, w 12, s 2, 209 um)",
                s11_worst_db=a["worst_s11"], nf_typ_before=b["nf_typ_36"], nf_typ_after=a["nf_typ_36"],
                nf_delta_typ=a["nf_typ_36"] - b["nf_typ_36"],
                nf_delta_by_corner={x["corner"]: y["nf_36"] - x["nf_36"] for x, y in zip(b["corners"], a["corners"])},
                mu_min_1_8GHz=a["mu_min"], mu_min_before=b["mu_min"]),
    before=b, after_cex_0p27=a,
    sweep_cex={str(c): slim(g(f"after_{c}_1")) for c in ("0.17", "0.22")},
    sweep_cex_corners={str(c): g(f"after_{c}_1")["corners"] for c in ("0.17", "0.22")},
    cpad_sensitivity={"40fF": slim(g("after_0.27_cpad40")), "55fF": slim(a), "70fF": slim(g("after_0.27_cpad70"))},
)
(T / "lna_retune_v4.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out["result"], indent=1))
