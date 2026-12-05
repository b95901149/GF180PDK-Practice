#!/usr/bin/env python3
"""All experiments of the LNA design chapter. Each one changes ONE thing in the final LNA and re-simulates.

    python3 tools/experiments.py          # -> img/e*.png and data/results.json  (~2 min)
"""
from __future__ import annotations

import csv
import json
import sys
from math import pi, sqrt
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lna_lab as L  # noqa: E402

TUT = L.TUT
IMG, DATA = TUT / "img", TUT / "data"
IMG.mkdir(exist_ok=True)
DATA.mkdir(exist_ok=True)
RX = L.REPO / "projects" / "rx5g_student"
sys.path.insert(0, str(RX))
from spiral import Spiral  # noqa: E402  (the inductor model the design used)

plt.rcParams.update({"font.size": 11, "axes.grid": True, "grid.alpha": .35, "figure.dpi": 110})
for f in ("Noto Sans CJK TC", "Noto Sans CJK JP"):
    plt.rcParams["font.sans-serif"] = [f] + plt.rcParams["font.sans-serif"]
RES = {}
F0 = L.F0
GHZ = 1e9


def save(fig, name):
    fig.tight_layout()
    fig.savefig(IMG / name)
    plt.close(fig)
    print("figure", name, flush=True)


def band_s11(r, lim=-10):
    ok = L.db(r["s11"]) < lim
    return (float(r["f"][ok].min()), float(r["f"][ok].max())) if ok.any() else (None, None)


def mim_side(c):        # um, 2 fF/um^2 square
    return sqrt(c / 2e-15)


# ------------------------------------------------------------------ E0 baseline + hand calculation
base = L.sim()
op = base["op"]
cgs = op["cgg"] + op["cgso"] + op["cgdo"]     # total gate capacitance of M1 (2 x 100 um)
CEX, LS, LG = 0.13e-12, 0.559481e-9, 4.13262e-9
wt = op["gm"] / (cgs + CEX)
i0 = int(np.argmin(L.db(base["s11"])))
z_res = base["zin"][int(np.argmin(np.abs(base["zin"].imag)))]
RES["E0"] = dict(
    s11=float(L.db(L.at(base, "s11"))), s21=float(L.db(L.at(base, "s21"))), s22=float(L.db(L.at(base, "s22"))),
    s12=float(L.db(L.at(base, "s12"))), nf=L.at(base, "nf"), id_mA=op["id"] * 1e3, gm_mS=op["gm"] * 1e3,
    cgs_fF=cgs * 1e15, cex_fF=CEX * 1e15, fT_GHz=wt / 2 / pi / GHZ, fT_dev_GHz=op["gm"] / cgs / 2 / pi / GHZ,
    re_zin_formula=wt * LS, f0_formula_GHz=1 / (2 * pi * sqrt((LG + LS) * (cgs + CEX))) / GHZ,
    s11_min=float(L.db(base["s11"][i0])), f_s11_min_GHz=float(base["f"][i0] / GHZ),
    zin_at_f0=[float(L.at(base, "zin").real), float(L.at(base, "zin").imag)],
    f_im0_GHz=float(base["f"][int(np.argmin(np.abs(base["zin"].imag)))] / GHZ), re_zin_at_im0=float(z_res.real),
    kmin=float(base["k"].min()), band=band_s11(base), vb=op["vb"], pdc_mW=1.8 * op["id"] * 1e3)
print("E0", RES["E0"], flush=True)

fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
f = base["f"] / GHZ
ax[0].plot(f, L.db(base["s11"]), label="S11")
ax[0].plot(f, L.db(base["s21"]), label="S21")
ax[0].plot(f, L.db(base["s22"]), label="S22")
ax[0].axhline(-10, color="k", ls=":", lw=1)
ax[0].axvspan(3.3, 3.8, color="C2", alpha=.08)
ax[0].set(xlabel="GHz", ylabel="dB", title="S-parameters (n78 band shaded)")
ax[0].legend()
ax[1].plot(f, base["nf"], color="C3")
ax[1].set(xlabel="GHz", ylabel="NF (dB)", title="Noise figure (.noise)", ylim=(2, 3.2))
ax[1].axvspan(3.3, 3.8, color="C2", alpha=.08)
ax[2].plot(f, base["zin"].real, label="Re{Zin}")
ax[2].plot(f, base["zin"].imag, label="Im{Zin}")
ax[2].axhline(50, color="k", ls=":", lw=1)
ax[2].axhline(0, color="k", lw=.6)
ax[2].set(xlabel="GHz", ylabel="ohm", title="Input impedance")
ax[2].legend()
save(fig, "e0_baseline.png")

# Smith chart of S11
fig, axs = plt.subplots(figsize=(5.2, 5.2))
th = np.linspace(0, 2 * pi, 400)
axs.plot(np.cos(th), np.sin(th), "k", lw=1)
for rr in (0.2, 0.5, 1, 2, 5):
    c, rad = rr / (1 + rr), 1 / (1 + rr)
    axs.plot(c + rad * np.cos(th), rad * np.sin(th), color="0.8", lw=.7)
for xx in (0.2, 0.5, 1, 2, 5):
    for s in (1, -1):
        c, rad = (1, s / xx), 1 / xx
        z = c[0] + 1j * c[1] + rad * np.exp(1j * th)
        z[np.abs(z) > 1.0001] = np.nan
        axs.plot(z.real, z.imag, color="0.8", lw=.7)
axs.axhline(0, color="0.7", lw=.7)
axs.plot(base["s11"].real, base["s11"].imag, lw=2, color="C0")
for fm, mk in ((3.3e9, "o"), (3.5e9, "s"), (3.8e9, "^")):
    p = L.at(base, "s11", fm)
    axs.plot(p.real, p.imag, mk, color="C3", label=f"{fm/GHZ:.1f} GHz")
axs.add_patch(plt.Circle((0, 0), 10 ** (-10 / 20), fill=False, ls="--", color="C2"))
axs.set(xlim=(-1.05, 1.05), ylim=(-1.05, 1.05), aspect="equal", title="S11 on the Smith chart (2.5-4.5 GHz)")
axs.legend(loc="lower left", fontsize=9)
axs.grid(False)
save(fig, "e0_smith.png")

# ------------------------------------------------------------------ E1 source inductor Ls
ls_pat = r"^Ls p1 m 5\.59481e-10"
rows, curves = [], []
for k in (0.6, 0.8, 1.0, 1.25, 1.5):
    r = L.sim([(ls_pat, f"Ls p1 m {0.559481e-9 * k:.5e}")])
    i = int(np.argmin(np.abs(r["zin"].imag)))
    rows.append(dict(k=k, Ls_nH=0.559 * k, s11=float(L.db(L.at(r, "s11"))), nf=L.at(r, "nf"),
                     s21=float(L.db(L.at(r, "s21"))), re_zin=float(L.at(r, "zin").real),
                     f_s11min=float(r["f"][int(np.argmin(L.db(r["s11"])))] / GHZ), band=band_s11(r)))
    curves.append((k, r))
RES["E1_Ls"] = rows
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
for k, r in curves:
    ax[0].plot(r["f"] / GHZ, L.db(r["s11"]), label=f"Ls x{k}  ({0.559*k:.2f} nH)")
ax[0].axhline(-10, color="k", ls=":", lw=1)
ax[0].set(xlabel="GHz", ylabel="S11 (dB)", title="Sweep of the source inductor Ls")
ax[0].legend(fontsize=9)
lsv = np.array([x["Ls_nH"] for x in rows])
ax[1].plot(lsv, [x["re_zin"] for x in rows], "o-", label="simulated Re{Zin} @3.5 GHz")
ax[1].plot(lsv, wt * lsv * 1e-9, "--", label=f"formula  wT*Ls  (fT={wt/2/pi/GHZ:.1f} GHz)")
ax[1].axhline(50, color="k", ls=":", lw=1)
ax[1].set(xlabel="Ls (nH)", ylabel="ohm", title="Re{Zin} grows with Ls")
ax[1].legend(fontsize=9)
save(fig, "e1_ls.png")

# ------------------------------------------------------------------ E2 extra gate-source capacitance CEX
cex_pat = r"^Xcex g1l s1 cap_mim_2f0_m2m3_noshield c_width=8\.062u c_length=8\.062u"
rows, curves = [], []
for c in (0.03e-12, 0.13e-12, 0.26e-12, 0.40e-12):
    s = mim_side(c)
    r = L.sim([(cex_pat, f"Xcex g1l s1 cap_mim_2f0_m2m3_noshield c_width={s:.3f}u c_length={s:.3f}u")])
    rows.append(dict(cex_pF=c * 1e12, s11=float(L.db(L.at(r, "s11"))), nf=L.at(r, "nf"), s21=float(L.db(L.at(r, "s21"))),
                     re_zin=float(L.at(r, "zin").real), f_s11min=float(r["f"][int(np.argmin(L.db(r["s11"])))] / GHZ),
                     fT=op["gm"] / (cgs + c) / 2 / pi / GHZ))
    curves.append((c, r))
RES["E2_Cex"] = rows
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
for c, r in curves:
    ax[0].plot(r["f"] / GHZ, L.db(r["s11"]), label=f"CEX = {c*1e12:.2f} pF")
    ax[1].plot(r["f"] / GHZ, r["nf"], label=f"CEX = {c*1e12:.2f} pF")
ax[0].axhline(-10, color="k", ls=":", lw=1)
ax[0].set(xlabel="GHz", ylabel="S11 (dB)", title="CEX moves the match")
ax[1].set(xlabel="GHz", ylabel="NF (dB)", title="...and costs noise", ylim=(2, 4))
ax[0].legend(fontsize=9)
ax[1].legend(fontsize=9)
save(fig, "e2_cex.png")

# ------------------------------------------------------------------ E3 inductor loss (Q) -> NF
pats = {"LG": r"^Rs m p2 9\.5307", "LS": r"^Rs m p2 2\.5932", "LD": r"^Rs m p2 8\.6737"}
vals = {"LG": 9.5307, "LS": 2.5932, "LD": 8.6737}
rows = []
for ind, pat in pats.items():
    for k in (0.0, 0.5, 1.0, 2.0):
        r = L.sim([(pat, f"Rs m p2 {vals[ind] * k:.4f}" if k > 0 else "Rs m p2 1e-3")])
        rows.append(dict(ind=ind, k=k, nf=L.at(r, "nf"), s21=float(L.db(L.at(r, "s21"))), s11=float(L.db(L.at(r, "s11")))))
RES["E3_Q"] = rows
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
for ind in pats:
    ks = [x["k"] for x in rows if x["ind"] == ind]
    ax[0].plot(ks, [x["nf"] for x in rows if x["ind"] == ind], "o-", label=ind)
    ax[1].plot(ks, [x["s21"] for x in rows if x["ind"] == ind], "o-", label=ind)
ax[0].set(xlabel="series resistance / design value  (0 = ideal, 1 = design, 2 = half the Q)", ylabel="NF @3.5 GHz (dB)",
          title="Which inductor's loss costs noise?")
ax[1].set(xlabel="series resistance / design value", ylabel="S21 @3.5 GHz (dB)", title="...and gain")
ax[0].legend()
ax[1].legend()
save(fig, "e3_q.png")

# ------------------------------------------------------------------ E4 bias current
rows = []
for ib in (50e-6, 75e-6, 100e-6, 125e-6, 150e-6):
    r = L.sim(ib=ib)
    rows.append(dict(ib_uA=ib * 1e6, id_mA=r["op"]["id"] * 1e3, gm_mS=r["op"]["gm"] * 1e3, pdc_mW=1.8 * r["op"]["id"] * 1e3,
                     nf=L.at(r, "nf"), s21=float(L.db(L.at(r, "s21"))), s11=float(L.db(L.at(r, "s11")))))
RES["E4_bias"] = rows
fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
idv = [x["id_mA"] for x in rows]
ax[0].plot(idv, [x["nf"] for x in rows], "o-", color="C3")
ax[0].set(xlabel="LNA current Id (mA)", ylabel="NF @3.5 GHz (dB)", title="Noise vs current")
ax[1].plot(idv, [x["s21"] for x in rows], "o-")
ax[1].set(xlabel="LNA current Id (mA)", ylabel="S21 @3.5 GHz (dB)", title="Gain vs current")
ax[2].plot(idv, [x["s11"] for x in rows], "o-", color="C2")
ax[2].axhline(-10, color="k", ls=":", lw=1)
ax[2].set(xlabel="LNA current Id (mA)", ylabel="S11 @3.5 GHz (dB)", title="Match vs current (Re{Zin}=gm*Ls/Cgs)")
for a in ax:
    a.axvline(op["id"] * 1e3, color="k", lw=.8, ls="--")
save(fig, "e4_bias.png")

# ------------------------------------------------------------------ E5 cascode on / off (wide band for stability)
wide = dict(f1=0.5e9, f2=10e9, n=191, noise=False)
rc, rn = L.sim(**wide), L.sim(cascode=False, **wide)
rn35 = L.sim(cascode=False)
RES["E5_cascode"] = dict(
    with_=dict(s21=float(L.db(L.at(rc, "s21"))), s12=float(L.db(L.at(rc, "s12"))), kmin=float(rc["k"].min())),
    without=dict(s21=float(L.db(L.at(rn, "s21"))), s12=float(L.db(L.at(rn, "s12"))), kmin=float(rn["k"].min()),
                 nf=L.at(rn35, "nf"), s11=float(L.db(L.at(rn35, "s11")))))
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
ax[0].plot(rc["f"] / GHZ, L.db(rc["s12"]), label="cascode (M2)")
ax[0].plot(rn["f"] / GHZ, L.db(rn["s12"]), label="no cascode")
ax[0].set(xlabel="GHz", ylabel="S12 (dB)", title="Reverse isolation")
ax[1].semilogy(rc["f"] / GHZ, rc["k"], label="cascode (M2)")
ax[1].semilogy(rn["f"] / GHZ, rn["k"], label="no cascode")
ax[1].axhline(1, color="k", ls=":", lw=1)
ax[1].set(xlabel="GHz", ylabel="Rollett K", title="Stability factor (K > 1 needed)")
for a in ax:
    a.legend()
save(fig, "e5_cascode.png")

# ------------------------------------------------------------------ E6 process corners and temperature (pre-layout)
rows = []
for name, kw in (("typical", {}), ("ff", dict(corner="ff")), ("ss", dict(corner="ss")), ("fs", dict(corner="fs")),
                 ("sf", dict(corner="sf")), ("typical 85C", dict(temp=85.0))):
    r = L.sim(**kw)
    lo, hi = band_s11(r)
    rows.append(dict(corner=name, s11=float(L.db(L.at(r, "s11"))), s21=float(L.db(L.at(r, "s21"))), nf=L.at(r, "nf"),
                     id_mA=r["op"]["id"] * 1e3, band=[lo, hi]))
RES["E6_corners"] = rows

# ------------------------------------------------------------------ E7 spiral inductor design space (model of spiral.py)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
for n, c in ((1.5, "C0"), (2.5, "C1"), (3.5, "C2"), (4.5, "C3")):
    ds = np.arange(2 * n * 12 + 20, 320, 2.0)
    Ls_, Qs = [], []
    for d in ds:
        try:
            s = Spiral("x", n, 10, 2, d)
        except ValueError:
            Ls_.append(np.nan)
            Qs.append(np.nan)
            continue
        Ls_.append(s.leff(F0) * 1e9)
        Qs.append(s.q(F0))
    ax[0].plot(ds, Ls_, color=c, label=f"{n} turns")
    ax[1].plot(ds, Qs, color=c, label=f"{n} turns")
chosen = {"LG": (3.5, 223.5), "LS": (1.5, 132.5), "LD": (3.5, 207.0)}
sp_rows = []
for k, (n, d) in chosen.items():
    s = Spiral(k, n, 10, 2, d)
    sp_rows.append(dict(name=k, n=n, dout=d, L=s.L * 1e9, Leff=s.leff(F0) * 1e9, Q=s.q(F0), R=s.data["R"], srf=s.srf() / GHZ,
                        din=s.data["din"]))
    ax[0].plot(d, s.leff(F0) * 1e9, "k*", ms=12)
    ax[0].annotate(k, (d, s.leff(F0) * 1e9), textcoords="offset points", xytext=(6, -12))
    ax[1].plot(d, s.q(F0), "k*", ms=12)
    ax[1].annotate(k, (d, s.q(F0)), textcoords="offset points", xytext=(6, -12))
ax[0].set(xlabel="outer dimension (um)", ylabel="Leff @3.5 GHz (nH)", title="Spiral: w = 10 um, s = 2 um", ylim=(0, 12))
ax[1].set(xlabel="outer dimension (um)", ylabel="Q @3.5 GHz", title="Quality factor (Metal5 + Metal4)", ylim=(0, 10))
ax[0].legend()
ax[1].legend()
save(fig, "e7_spiral.png")
# width trade-off for LG-like inductor
w_rows = []
for w in (6, 8, 10, 12, 15):
    from spiral import solve_dout
    s = solve_dout("x", 4.13, 3.5, w, 2)
    w_rows.append(dict(w=w, dout=s.dout, Q=s.q(F0), srf=s.srf() / GHZ, Leff=s.leff(F0) * 1e9))
RES["E7_spirals"] = dict(chosen=sp_rows, width_tradeoff_LG=w_rows)

# ------------------------------------------------------------------ E8 the optimisation record of the original project
grid = list(csv.DictReader(open(RX / "reference" / "data" / "lna_grid.csv")))
log = list(csv.DictReader(open(RX / "reference" / "data" / "lna_opt_log.csv")))
gs = np.array([float(x["score"]) for x in grid])
fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
ax[0].scatter([float(x["nf"]) for x in grid], [float(x["av"]) for x in grid], s=8, c=gs, cmap="viridis")
ax[0].set(xlabel="NF (dB)", ylabel="AV to mixer gate (dB)", title=f"Coarse grid: {len(grid)} points")
sc = np.array([float(x["score"]) for x in log])
ax[1].plot(sc, ".-", lw=.8)
ax[1].plot(np.maximum.accumulate(sc), "r-", lw=2, label="best so far")
ax[1].set(xlabel="evaluation", ylabel="score J (dB)", title=f"Nelder-Mead: {len(log)} evaluations", ylim=(0, 22))
ax[1].legend()
ax[2].plot([float(x["nf"]) for x in log], [float(x["av"]) for x in log], ".", alpha=.6)
b = max(log, key=lambda x: float(x["score"]))
ax[2].plot(float(b["nf"]), float(b["av"]), "r*", ms=15, label="best")
ax[2].set(xlabel="NF (dB)", ylabel="AV (dB)", title="Search path", xlim=(2, 4), ylim=(5, 30))
ax[2].legend()
save(fig, "e8_optimisation.png")
gb = max(grid, key=lambda x: float(x["score"]))
RES["E8_opt"] = dict(grid_n=len(grid), grid_best=dict(av=float(gb["av"]), nf=float(gb["nf"]), s11=float(gb["s11"]), pk=float(gb["pk"]) / GHZ,
                                                         score=float(gb["score"])),
                     grid_peak_at_edge=sum(1 for x in grid if float(x["pk"]) >= 4.19e9),
                     opt_n=len(log), opt_best={k: float(b[k]) for k in ("lg", "ls", "ld", "cex", "cd", "cc", "av", "nf", "s11", "kmin", "score")})

# ------------------------------------------------------------------ E9 noise budget at 3.5 GHz
import re as _re
import subprocess as _sp
import tempfile as _tf
nb = L.build() + """
Xlna rfin out vdd vb 0 lna
Vs src 0 dc 0 ac 1
Rs src rfin 50
RL out 0 50 noisy=0
.control
noise v(out) Vs lin 3 3.49g 3.51g 1
setplot noise1
set filetype=ascii
write nb.raw
.endc
.end
"""
with _tf.TemporaryDirectory() as td:
    (Path(td) / "n.cir").write_text(nb)
    _sp.run(["ngspice", "-b", "n.cir"], capture_output=True, cwd=td)
    raw = (Path(td) / "nb.raw").read_text()
hdr, body = raw.split("\nValues:\n")
names = [ln.split()[1] for ln in hdr.split("\nVariables:\n")[1].splitlines() if ln.strip()]
vals = np.array([float(x) for x in body.split()])
npts = 3
nv = len(names)
tab = vals.reshape(npts, nv + 1)[:, 1:] if vals.size == npts * (nv + 1) else vals.reshape(npts, nv)
mid = tab[1]
dens = dict(zip(names, mid))
groups = [("50 ohm source (reference)", lambda n: n == "onoise_rs"),
          ("M1 channel + gate noise", lambda n: "xm1.m0" in n),
          ("LG series loss", lambda n: n == "onoise_r.xlna.xlg.rs"),
          ("LG substrate loss", lambda n: "xlg.rsi" in n),
          ("M1 gate resistance", lambda n: n == "onoise_r.xlna.rm1g"),
          ("LS loss", lambda n: n.startswith("onoise_r.xlna.xls.")),
          ("M2 (cascode)", lambda n: "xm2.m0" in n or n == "onoise_r.xlna.rm2g"),
          ("LD loss", lambda n: n.startswith("onoise_r.xlna.xld.")),
          ("RBG bias resistor", lambda n: "xrbg" in n),
          ("bias circuit", lambda n: "xbias" in n)]
# one aggregate vector per device: resistors "onoise_r.<path>" (without _thermal/_1overf sub-parts),
# MOSFETs "onoise.m.<path>.m0" (without the .id/.rg/... sub-parts), the source "onoise_rs"
base_names = [n for n in names
              if (n.startswith("onoise_r.") and not n.endswith(("_1overf", "_thermal")))
              or _re.fullmatch(r"onoise\.m\..*\.m0", n) or n == "onoise_rs"]
total = float(dens["onoise_spectrum"]) ** 2
budget = []
used = set()
for label, fn in groups:
    sel = [n for n in base_names if fn(n) and n not in used]
    used.update(sel)
    pw = sum(float(dens[n]) ** 2 for n in sel)
    budget.append(dict(part=label, share=pw / total, power=pw))
other = sum(float(dens[n]) ** 2 for n in base_names if n not in used)
budget.append(dict(part="others (MIM leakage, ...)", share=other / total, power=other))
# F = 1 + (added noise) / (source noise at T0 = 290 K); the circuit itself runs at 27 C (300.15 K)
p_src290 = budget[0]["power"] * 290 / 300.15
for b_ in budget[1:]:
    b_["f_minus_1_part"] = b_["power"] / p_src290
F = 1 + sum(b_["f_minus_1_part"] for b_ in budget[1:])
RES["E9_noise_budget"] = dict(budget=budget, F=F, NF_dB=10 * np.log10(F), sum_shares=sum(b_["share"] for b_ in budget),
                              names_used=sorted(used))
fig, ax = plt.subplots(figsize=(9.5, 4.6))
lab = [b_["part"] for b_ in budget][::-1]
val = [100 * b_["share"] for b_ in budget][::-1]
ax.barh(lab, val, color=["C7" if "source" in x else "C3" for x in lab])
for y, v in enumerate(val):
    ax.text(v + 0.5, y, f"{v:.1f} %", va="center", fontsize=9)
ax.set(xlabel="share of the output noise power at 3.5 GHz (%)", xlim=(0, 70),
       title=f"Noise budget at 3.5 GHz  (F = {F:.3f}  ->  NF {10*np.log10(F):.2f} dB)")
save(fig, "e9_noise_budget.png")

(DATA / "results.json").write_text(json.dumps(RES, indent=1, default=float), encoding="utf-8")
print("wrote", DATA / "results.json")
