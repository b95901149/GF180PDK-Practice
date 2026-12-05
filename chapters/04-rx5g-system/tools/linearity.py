"""Same P1dB / IIP3 extraction as projects/rx5g_student/figs.py (sys_lin)."""
import json, sys, numpy as np
def lin(p1f, itf):
    p1 = json.load(open(p1f)); it = json.load(open(itf))
    pin = np.array([r["pin"] for r in p1]); cg = np.array([r["cg"] for r in p1])
    g0 = cg[:5].mean(); m = pin >= -35
    p1db = float(np.interp(g0 - 1, cg[m][::-1], pin[m][::-1]))
    pin2 = np.array([r["pin"] for r in it]); fund = np.array([r["fund_a"]["dbm"] for r in it])
    im3 = np.array([0.5 * (r["im3_a"]["dbm"] + r["im3_b"]["dbm"]) for r in it])
    fit = (pin2 >= -40) & (pin2 <= -35)
    a1 = np.mean(fund[fit] - pin2[fit]); a3 = np.mean(im3[fit] - 3 * pin2[fit])
    slope = np.polyfit(pin2[:4], im3[:4], 1)[0]
    return g0, p1db, (a1 - a3) / 2, slope, it[0]["flo"] / 1e9
for name, a, b in (("reference v1.0", "reference/data/sys_p1db.json", "reference/data/sys_iip3.json"),
                   (sys.argv[1], "data/sys_p1db.json", "data/sys_iip3.json")):
    g0, p1, ip3, s, flo = lin(a, b)
    print(f"{name:26s} LO={flo:.4f} GHz  CG0={g0:.2f} dB  P1dB={p1:.1f} dBm  IIP3={ip3:.1f} dBm  IM3 slope={s:.2f}")


def per_product(itf):
    """IIP3 from each IM3 product separately, with its slope (a true IM3 rises 3 dB per dB)."""
    it = json.load(open(itf))
    pin = np.array([r["pin"] for r in it]); fund = np.array([r["fund_a"]["dbm"] for r in it])
    out = {}
    for k in ("im3_a", "im3_b"):
        im = np.array([r[k]["dbm"] for r in it]); fit = (pin >= -40) & (pin <= -35)
        a1 = np.mean(fund[fit] - pin[fit]); a3 = np.mean(im[fit] - 3 * pin[fit])
        out[k] = dict(freq=it[0][k].get("f", None), slope=float(np.polyfit(pin[:4], im[:4], 1)[0]), iip3=float((a1 - a3) / 2))
    return out


for name, f in (("reference v1.0", "reference/data/sys_iip3.json"), (sys.argv[1], "data/sys_iip3.json")):
    for k, v in per_product(f).items():
        print(f"{name:26s} {k}: IF={v['freq']}  slope={v['slope']:.2f}  IIP3 from this product = {v['iip3']:.1f} dBm")
