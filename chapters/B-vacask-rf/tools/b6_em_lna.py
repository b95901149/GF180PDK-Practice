"""Appendix B, B6: the chapter 0 LNA with LG = analytic model vs LG = openEMS-fitted pi model.

Both variants run the same flow in VACASK: S parameters and noise (2.5-4.5 GHz, 201 points),
single-tone HB sweep (P1dB, HD2/HD3) and two-tone HB sweep at df = 10 MHz (IIP3).
Only xlg changes; every other inductor keeps its analytic model.

Run in WSL after `rf_lab.py setup` and tools/em/fit_pi.py (needs sim/em/ind_lg_em.inc):
    source ~/.vacask_env && python3 tools/b6_em_lna.py
-> data/b6/<variant>/hb*.json, data/b6/summary.json, img/b6_em_vs_analytic.png
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rf_lab as L  # noqa: E402
import rf_plots as RP  # noqa: E402
sys.path.insert(0, str(L.A / "tools"))
from compare import nf_from_vin2  # noqa: E402  (appendix A: NF from input-referred noise, T0 = 290 K)
from rawfile import rawread  # noqa: E402

H = L.H
EM_INC = Path(sys.argv[1]) if len(sys.argv) > 1 else H / "sim/em/ind_lg_em.inc"   # optional override (pipeline test)
VARIANTS = ("analytic", "em")
COL = {"analytic": "#257de0", "em": "#00b894"}

SPNZ = """{title}

include "lna_common.inc"

vp1 (a1 0) v dc=0
rp1 (a1 rfin) defmod_r r=50
vp2 (a2 0) v dc=0
rp2 (a2 out) defmod_r r=50
control
  options temp=27
  analysis sp1 acsp ports=["vp1","rp1","vp2","rp2"] from=2.5e9 to=4.5e9 mode="lin" points=200
endc
"""
NZ = """{title}

include "lna_common.inc"

vs (src 0) v dc=0 mag=1
rs (src rfin) defmod_r r=50
rl (out 0) defmod_r r=50 noisy=0
control
  options temp=27
  analysis noise1 noise out="out" in="vs" from=2.5e9 to=4.5e9 mode="lin" points=200
endc
"""


def prepare(v: str) -> Path:
    d = H / "sim/b6" / v / "hb"          # rf_lab.run_hb writes into <SIM>/hb
    d.mkdir(parents=True, exist_ok=True)
    src = H / "sim/hb"
    (d / "lna_common.inc").write_text((src / "lna_common.inc").read_text())
    body = (src / "lna_body.inc").read_text()
    if v == "em":
        old = "xlg (n1 g1l gnd) ind_lg "
        assert body.count(old) == 1, "xlg line not found"
        body = body.replace(old, "xlg (n1 g1l gnd) ind_lg_em ")
        body = '// LG replaced by the openEMS-fitted pi model (appendix B, B6)\ninclude "ind_lg_em.inc"\n\n' + body
        (d / "ind_lg_em.inc").write_text(EM_INC.read_text())
    (d / "lna_body.inc").write_text(body)
    return d


def vacask(d: Path, name: str, text: str):
    (d / f"{name}.sim").write_text(text)
    p = subprocess.run(["vacask", "-qp", f"{name}.sim"], cwd=d, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(p.stdout[-2000:] + p.stderr[-2000:])


def small_signal(d: Path, v: str) -> dict:
    vacask(d, "sp", SPNZ.format(title=f"B6 {v}: S parameters"))
    vacask(d, "nz", NZ.format(title=f"B6 {v}: noise"))
    sp = rawread(str(d / "sp1.raw")).get()
    nz = rawread(str(d / "noise1.raw")).get()
    out = {"f": sp["frequency"].real.tolist()}
    for k in ("s11", "s21", "s22"):
        out[k + "_dB"] = (20 * np.log10(np.abs(sp[f"s({k[1]},{k[2]})"]))).tolist()
    out["nf_dB"] = nf_from_vin2(nz["onoise"].real / nz["gain"].real).tolist()
    return out


def main():
    if not EM_INC.exists():
        raise SystemExit(f"missing {EM_INC}: run tools/em/fit_pi.py first")
    summ, curves = {}, {}
    for v in VARIANTS:
        d = prepare(v)
        L.SIM, L.DATA = d.parent, H / "data/b6" / v
        L.DATA.mkdir(parents=True, exist_ok=True)
        ss = small_signal(d, v)
        curves[v] = ss
        f = np.array(ss["f"]); i0 = int(np.argmin(np.abs(f - L.F0)))
        h1 = L.run_hb("1tone", 0, [float(x) for x in np.arange(-40, 10.5, 1)])
        h2 = L.run_hb("2tone", 10, [float(x) for x in np.arange(-40, -4.5, 1)], nharm=5, immax=5)
        p1, g0 = RP.p1db(h1["rows"])
        r10 = next(r for r in h1["rows"] if r["pav"] == -10.0)
        summ[v] = {"S11_dB": ss["s11_dB"][i0], "S21_dB": ss["s21_dB"][i0], "S22_dB": ss["s22_dB"][i0],
                   "NF_dB": ss["nf_dB"][i0], "NFmin_band_dB": float(min(ss["nf_dB"])),
                   "S11_min_dB": float(min(ss["s11_dB"])), "S11_min_GHz": float(f[int(np.argmin(ss["s11_dB"]))] / 1e9),
                   "G0_HB_dB": g0, "P1dB_in_dBm": p1,
                   "HD2_dBc_at_-10": r10["hd2_dBc"], "HD3_dBc_at_-10": r10["hd3_dBc"],
                   "IIP3_10MHz": RP.iip3(h2["rows"]), "hb1_wall_s": h1["wall_s"], "hb2_wall_s": h2["wall_s"]}
        print(v, json.dumps(summ[v], indent=1), flush=True)
    summ["delta_em_minus_analytic"] = {k: summ["em"][k] - summ["analytic"][k] for k in summ["em"]
                                       if isinstance(summ["em"][k], float) and "wall" not in k}
    for side in ("im3_lo", "im3_hi"):
        summ["delta_em_minus_analytic"][f"IIP3_10MHz_{side}"] = (summ["em"]["IIP3_10MHz"][side]["iip3_dBm"]
                                                               - summ["analytic"]["IIP3_10MHz"][side]["iip3_dBm"])
    (H / "data/b6/summary.json").write_text(json.dumps(summ, indent=1))

    fig, (a, b) = plt.subplots(1, 2, figsize=(9.6, 3.6), dpi=150)
    for v in VARIANTS:
        c = curves[v]; f = np.array(c["f"]) / 1e9
        lab = "LG analytic (spiral.py)" if v == "analytic" else "LG openEMS pi fit"
        a.plot(f, c["s21_dB"], color=COL[v], lw=2, label=f"S21, {lab}")
        a.plot(f, c["s11_dB"], color=COL[v], lw=1.4, ls="--", label=f"S11, {lab}")
        b.plot(f, c["nf_dB"], color=COL[v], lw=2, label=lab)
    for ax in (a, b):
        ax.axvline(3.5, color="#888888", lw=0.8, ls=":")
        ax.set_xlabel("frequency (GHz)"); ax.grid(color="#e5e5e5")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    a.set_ylabel("dB"); a.legend(fontsize=7, frameon=False, loc="lower left")
    a.set_title("LNA S parameters: LG model swapped", fontsize=9, loc="left")
    b.set_ylabel("NF (dB)"); b.legend(fontsize=7, frameon=False)
    b.set_title("LNA noise figure", fontsize=9, loc="left")
    fig.tight_layout(); fig.savefig(H / "img/b6_em_vs_analytic.png"); plt.close(fig)
    print("delta", json.dumps(summ["delta_em_minus_analytic"], indent=1))


if __name__ == "__main__":
    main()
