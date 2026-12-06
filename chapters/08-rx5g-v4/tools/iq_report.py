#!/usr/bin/env python3
"""Collect the I/Q runs into data/iq_baseline.json, data/iq_corners.json and print the acceptance table."""
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "data"
rows = lambda f: [json.loads(l) for l in open(D / f)] if (D / f).exists() else []
base, iq = rows("iq_corner_base.jsonl"), rows("iq_corner_iq.jsonl")
key = lambda r: (r["corner"], r["temp"])
bm, im = {key(r): r for r in base}, {key(r): r for r in iq}
v7 = {}
for ln in open(D.parent.parent / "rx5g_v7_tutorial" / "data" / "corner_lock.jsonl"):
    r = json.loads(ln)
    v7[key(r)] = r
out = dict(baseline=base, iq=iq)
(D / "iq_corners.json").write_text(json.dumps(out, indent=1))
typ = (("typical", 27.0))
b = bm.get(typ)
if b:
    (D / "iq_baseline.json").write_text(json.dumps(dict(
        note="v3.1 design in the ch8 copy, real VCO + lobuf path unchanged, mixer LO from the tank through CLO; ch7 definitions",
        typical=b, corners=base, vco_range_ch7=str(D.parent.parent / "rx5g_v7_tutorial" / "data" / "vco_v31.json")), indent=1))
print(f"{'corner':8s} {'T':>4s} | {'VT':>5s} lock | CGi   CGq  | LOdiffpk I/Q (base) | quad  damp | IRRraw corr | IIP3lo  hi (base hi) | I18/Iv/I33 mA | Iiso/Ii/Iq")
for k in sorted(im, key=lambda k: (k[0], k[1])):
    r = im[k]
    bb = bm.get(k, {})
    print(f"{k[0]:8s} {k[1]:4.0f} | {r['vt']:5.3f} {str(r['locked'])[0]}  | {r['cg_i']:5.2f} {r['cg_q']:5.2f} | {r['lo_diff_pk']:.3f}/{r['q_lo_diff_pk']:.3f} ({bb.get('lo_diff_pk', float('nan')):.3f}) | "
          f"{r['lo_quad_err']:.2f} {r['lo_damp_db']:5.2f} | {r.get('irr_raw_db', float('nan')):5.1f} {r.get('irr_corr_db', float('nan')):5.1f} | "
          f"{r.get('iip3_dbm', float('nan')):6.2f} {r.get('iip3_hi_dbm', float('nan')):6.2f} ({bb.get('iip3_hi_dbm', float('nan')):6.2f}) | "
          f"{r['i18']*1e3:.1f}/{r['iv']*1e3:.1f}/{r['i33']*1e3:.1f} | {r['i_viso']*1e3:.1f}/{r['i_vib']*1e3:.1f}/{r['i_vqb']*1e3:.1f}")
if im:
    g = lambda f, fn: fn(r[f] for r in im.values() if f in r)
    print("\nworst: quad err %.2f deg, min IRR raw %.1f corr %.1f, min CGi %.2f, worst IIP3 lo %.2f hi %.2f, all locked %s, min LO I %.3f Q %.3f"
          % (g("lo_quad_err", max), g("irr_raw_db", min), g("irr_corr_db", min), g("cg_i", min), g("iip3_dbm", min), g("iip3_hi_dbm", min),
             all(r["locked"] for r in im.values()), g("lo_diff_pk", min), g("q_lo_diff_pk", min)))
