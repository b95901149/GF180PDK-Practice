import json
from pathlib import Path
T = Path(__file__).resolve().parents[1] / "data"
rows = json.load(open(T / "iq_post_rows.json"))
iso = {  # fixed V_TUNE (typical 0.7043, ss85 0.954), 1-tone run, LO diff pk I / Q at the mixer gates [V]; from logs/iq_<tag>_*.log
 "all I/Q routes (post, iteration 1 of the lock)": {"typical": [1.136, 1.129], "ss85": [0.687, 0.805]},
 "no I/Q routes (RSCALE 0.001; v4 routes elsewhere)": {"typical": [1.407, 1.400], "ss85": [0.937, 1.092]},
 "only iso_p/iso_n routed": {"ss85": [0.868, 1.016]},
 "only buffer-output routes i_op/i_on/q_op/q_on routed": {"ss85": [0.778, 0.909]},
 "all but buffer-output routes": {"typical": [1.291, 1.281], "ss85": [0.829, 0.972]},
 "iso_p/iso_n x0.08 (about 42 um, isobuf next to RC-CR), rest as drawn": {"typical": [1.196, 1.190], "ss85": [0.739, 0.864]},
 "iso x0.08 + buffer outputs x0.3 (about 210 / 125 um)": {"typical": [1.306, 1.298], "ss85": [0.840, 0.982]},
}
out = dict(
 conditions="Full chain (tools/iq_corner.py, system.py with I/Q route hooks), routes_v4.json for every net (I/Q nets: iso_p/n, tp_iso/tn_iso, i_xp/xn, q_yp/yn, i_op/on, q_op/on, lnaout_i/q, q_ifp as R-L with C/2 at both ends), "
            "iteration-2 design (R_DEG 100, CT 0.362 pF); 5 corners locked to 3.600 GHz by V_TUNE; pre = data/iq_corner_iq2.jsonl (old v3.1 routes, no I/Q routes). "
            "LNA still the old ESD (not retuned in this bench).",
 corners=rows, route_isolation_fixed_vt=iso,
 isobuf_move_answer="NO: shortening iso_p/iso_n alone recovers 0.6 dB of the 2.6 dB ss85 loss; the buffer-output routes cost more.",
)
(T / "iq_postroute_v4.json").write_text(json.dumps(out, indent=1))
