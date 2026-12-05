#!/usr/bin/env python3
"""python3 lock_summary.py FILE.jsonl TAG  -> table + min/max of the locked 15-corner run"""
import json
import sys
rows = [json.loads(l) for l in open(sys.argv[1])]
rows = [r for r in rows if r.get("tag") == sys.argv[2]]
for r in sorted(rows, key=lambda r: (r["corner"], r["temp"])):
    print(f'{r["corner"]:8s} {r["temp"]:5.0f}C VT={r["vt"]:.4f} LO={r["flo"]/1e9:.4f} CG={r["cg"]:6.2f} LNA={r["g_lna"]:5.2f} mix={r["g_mix"]:5.2f} LOpk={r["lo_pk"]:.3f} locked={r["locked"]}')
cg = [r["cg"] for r in rows]
print(f"n={len(rows)} all_locked={all(r['locked'] for r in rows)} CG min={min(cg):.2f} max={max(cg):.2f}")
