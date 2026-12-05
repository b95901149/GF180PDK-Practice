"""Appendix B: P1dB / IIP3 from the HB sweeps, transient check points, figures b1 and b2."""
import glob
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

H = Path(__file__).resolve().parent.parent
D = H / "data"
C = {"hb": "#00b894", "vtr": "#257de0", "ntr": "#f47230", "fit": "#888888"}


def load(p):
    return json.loads((D / p).read_text())


def trans(kind, df):
    out = []
    for f in sorted(glob.glob(str(D / "tr_*.json"))):
        o = json.loads(Path(f).read_text())
        if o["kind"] == kind and o["df_MHz"] == df:
            out.append(o)
    return out


def mark(o):
    """ngspice: large hollow diamond, VACASK: small filled square, so coincident points stay visible."""
    if o["sim"] == "vacask":
        return dict(color=C["vtr"], marker="s", s=22, zorder=4, edgecolors="white", linewidths=0.5)
    return dict(facecolors="none", edgecolors=C["ntr"], marker="D", s=70, linewidths=1.5, zorder=3)


def p1db(rows):
    p = np.array([r["pav"] for r in rows]); g = np.array([r["gain_dB"] for r in rows])
    comp = g[0] - g
    i = int(np.argmax(comp >= 1.0))
    return float(np.interp(1.0, comp[i - 1:i + 1], p[i - 1:i + 1])), float(g[0])


def iip3(rows, lo=-40, hi=-25):
    sel = [r for r in rows if lo <= r["pav"] <= hi]
    p = np.array([r["pav"] for r in sel])
    res = {}
    for k in ("im3_lo_dBm", "im3_hi_dBm"):
        im = np.array([r[k] for r in sel]); fu = np.array([r["p_fund_dBm"] for r in sel])
        slope = float(np.polyfit(p, im, 1)[0])
        res[k.replace("_dBm", "")] = {"slope": slope, "iip3_dBm": float(np.mean(p + (fu - im) / 2))}
    return res


def main():
    s = {}
    h1 = load("hb1.json")
    s["p1db_in_dBm"], s["g0_dB"] = p1db(h1["rows"])
    s["hb1_wall_s"], s["hb1_points"] = h1["wall_s"], len(h1["rows"])
    for df in (10, 1):
        h2 = load(f"hb2_{df:g}.json")
        s[f"hb2_{df}MHz"] = {"wall_s": h2["wall_s"], "points": len(h2["rows"]), **iip3(h2["rows"])}
    s["transient"] = [{k: o[k] for k in ("sim", "kind", "pav", "df_MHz", "tstop_ns", "reltol", "wall_s", "last")}
                      for o in trans("1tone", 0) + trans("2tone", 10) + trans("2tone", 1)]
    (D / "rf_summary.json").write_text(json.dumps(s, indent=1))

    # b1: single tone
    r = h1["rows"]; p = np.array([x["pav"] for x in r])
    fig, (a, b) = plt.subplots(1, 2, figsize=(9.6, 3.8), dpi=150)
    a.plot(p, [x["p_fund_dBm"] for x in r], color=C["hb"], lw=2, label="fundamental (HB)")
    a.plot(p, [x["p_fund_dBm"] + x["hd2_dBc"] for x in r], color=C["hb"], lw=1.4, ls="--", label="2nd harmonic (HB)")
    a.plot(p, [x["p_fund_dBm"] + x["hd3_dBc"] for x in r], color=C["hb"], lw=1.4, ls=":", label="3rd harmonic (HB)")
    for o in trans("1tone", 0):
        if o["tstop_ns"] >= 160 and o["reltol"] <= 1e-4:
            pf = o["pav"] + o["last"]["gain_dB"]
            a.scatter([o["pav"]] * 3, [pf, pf + o["last"]["hd2_dBc"], pf + o["last"]["hd3_dBc"]], **mark(o),
                      label=f"{o['sim']} transient + FFT")
    a.set_xlabel("available input power (dBm)"); a.set_ylabel("output power (dBm)")
    a.set_ylim(-160, 20); a.grid(color="#e5e5e5"); a.legend(fontsize=7, frameon=False, loc="lower right")
    a.set_title("Single tone 3.5 GHz: output spectrum", fontsize=9, loc="left")
    b.plot(p, [x["gain_dB"] for x in r], color=C["hb"], lw=2)
    b.axhline(s["g0_dB"] - 1, color=C["fit"], lw=0.8, ls="--")
    b.axvline(s["p1db_in_dBm"], color=C["fit"], lw=0.8, ls="--")
    b.text(s["p1db_in_dBm"] + 0.7, s["g0_dB"] - 3, f"input P1dB = {s['p1db_in_dBm']:.1f} dBm", fontsize=8)
    b.set_xlabel("available input power (dBm)"); b.set_ylabel("transducer gain (dB)"); b.grid(color="#e5e5e5")
    b.set_title("Gain compression (HB)", fontsize=9, loc="left")
    for ax in (a, b):
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    fig.tight_layout(); fig.savefig(H / "img/b1_single_tone.png"); plt.close(fig)

    # b2: two tone, df = 10 MHz
    h2 = load("hb2_10.json"); r = h2["rows"]; p = np.array([x["pav"] for x in r])
    fig, a = plt.subplots(figsize=(6.4, 4.0), dpi=150)
    a.plot(p, [x["p_fund_dBm"] for x in r], color=C["hb"], lw=2, label="fundamental, 3.500 GHz (HB)")
    a.plot(p, [x["im3_lo_dBm"] for x in r], color=C["hb"], lw=1.4, ls="--", label="IM3, 3.490 GHz (HB)")
    ip = s["hb2_10MHz"]["im3_lo"]["iip3_dBm"]; g0 = r[0]["gain_dB"]
    xx = np.array([-40, ip])
    a.plot(xx, xx + g0, color=C["fit"], lw=0.8, ls=":"); a.plot(xx, 3 * xx - 2 * ip + g0, color=C["fit"], lw=0.8, ls=":")
    a.scatter([ip], [ip + g0], color=C["fit"], s=20, zorder=3)
    a.text(ip - 1, ip + g0 + 4, f"IIP3 = {ip:.1f} dBm", fontsize=8, ha="right")
    for o in trans("2tone", 10):
        a.scatter([o["pav"]] * 2, [o["last"]["p_fund_dBm"], o["last"]["im3_lo_dBm"]], **mark(o),
                  label=f"{o['sim']} transient + FFT (300 ns)")
    a.set_xlabel("available power per tone (dBm)"); a.set_ylabel("output power (dBm)")
    a.set_xlim(-41, 12); a.set_ylim(-130, 25); a.grid(color="#e5e5e5")
    a.legend(fontsize=7, frameon=False, loc="lower right")
    a.set_title("Two tones 3.500 / 3.510 GHz: IM3 and IIP3", fontsize=9, loc="left")
    for sp in ("top", "right"):
        a.spines[sp].set_visible(False)
    fig.tight_layout(); fig.savefig(H / "img/b2_two_tone.png"); plt.close(fig)
    print(json.dumps({k: v for k, v in s.items() if k != "transient"}, indent=1))


if __name__ == "__main__":
    main()
