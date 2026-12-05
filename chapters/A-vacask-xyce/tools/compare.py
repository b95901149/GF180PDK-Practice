"""Appendix A: compare VACASK and Xyce with ngspice and ADS on chapter 0's tests.

Inputs (made by run_all.sh): sim/device, sim/lna (VACASK), sim/ngspice, sim/xyce (optional),
and chapter 0's stored ADS results. Outputs: data/results.json and img/a*.png.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from rawfile import rawread  # noqa: E402  (VACASK python helpers, PYTHONPATH from ~/.vacask_env)

H = Path(__file__).resolve().parent.parent
REPO = H.parents[1]
CH0 = REPO / "projects/rx5g_student/export/ads_lna/consistency"
SIM, DATA, IMG = H / "sim", H / "data", H / "img"
DATA.mkdir(exist_ok=True)
IMG.mkdir(exist_ok=True)
K, T0, RS = 1.380649e-23, 290.0, 50.0
T = 300.15
MULT = {"M1": 2, "M2": 1}

# fixed categorical order (reference palette slots 1-5); line style/marker as second cue
STY = {
    "ngspice": dict(color="#257de0", ls="-", label="ngspice (PDK as shipped, BSIM4 4.5)"),
    "ADS": dict(color="#f47230", ls="--", label="ADS 2025 (chapter 0)"),
    "VACASK": dict(color="#00b894", ls="none", marker="o", ms=4, markevery=10, label="VACASK 0.3.4"),
    "Xyce": dict(color="#f2a600", ls="none", marker="s", ms=4, markevery=10, label="Xyce 7.10"),
    "ngspice48": dict(color="#ee7fac", ls=":", label="ngspice, cards set to BSIM4 4.8"),
}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
                     "axes.edgecolor": "#999999", "lines.linewidth": 1.6})
db = lambda x: 20 * np.log10(np.abs(x))  # noqa: E731


# ---------------------------------------------------------------- readers
def ads_mds(path: Path, plot_prefix: bytes = b"SP SP1") -> tuple[np.ndarray, np.ndarray]:
    """ADS spectra.raw (MDS, binary, complex): frequency and S (N x n x n)."""
    b = path.read_bytes()
    i = b.index(b"Plotname: " + plot_prefix)
    head = b[i:b.index(b"Binary:", i)].decode("latin1")
    names = re.findall(r"\t\d+\t(\S+)\t", head)
    j = b.index(b"\n", b.index(b"Binary:", i)) + 1
    nv = len(names)
    arr = np.frombuffer(b[j:j + (len(b) - j) // (16 * nv) * 16 * nv], "<f8").reshape(-1, nv, 2)
    # the block is followed by a short trailer: keep the rows whose frequency keeps increasing
    f = arr[:, 0, 0]
    bad = np.nonzero(~(np.isfinite(f[1:]) & (np.diff(f) > 0)))[0]
    npts = int(bad[0]) + 1 if len(bad) else len(f)
    arr, f = arr[:npts], f[:npts]
    sn = [n for n in names if n.startswith("S[")]
    n = int(round(len(sn) ** 0.5))
    S = np.zeros((len(f), n, n), complex)
    for k, name in enumerate(names):
        m = re.match(r"S\[(\d+),(\d+)\]", name)
        if m:
            S[:, int(m[1]) - 1, int(m[2]) - 1] = arr[:, k, 0] + 1j * arr[:, k, 1]
    return f, S


def ng_table(path: Path) -> np.ndarray:
    return np.loadtxt(path, skiprows=1, ndmin=2)


def ng_s(path: Path, n: int) -> tuple[np.ndarray, np.ndarray]:
    d = ng_table(path)
    S = (d[:, 1:2 * n * n:2] + 1j * d[:, 2:2 * n * n + 1:2]).reshape(-1, n, n)
    return d[:, 0], S


def nf_from_vin2(vin2):
    return 10 * np.log10(1 + (vin2 - 4 * K * T * RS) / (4 * K * T0 * RS))


def vacask_device(m: str) -> dict:
    d = SIM / "device" / m
    sp = rawread(str(d / "sp1.raw")).get()
    S = np.array([[sp[f"s({r},{c})"] for c in (1, 2, 3)] for r in (1, 2, 3)]).transpose(2, 0, 1)
    out = {"f": sp["frequency"].real, "S": S}
    for an, key in (("gmop", "gm"), ("gdsop", "gds")):
        p = rawread(str(d / f"{an}.raw")).get(sweeps=1)
        i = [-p[k, "vd:flow(br)"][0].real for k in range(3)]
        out[key] = (i[2] - i[0]) / 1e-3
        out["id"] = i[1]
    return out


def ngspice_device(m: str, ver: str) -> dict:
    op = ng_table(SIM / "ngspice" / f"dev_{m}_{ver}_op")[0]
    f, S = ng_s(SIM / "ngspice" / f"dev_{m}_{ver}_sp", 3)
    return {"f": f, "S": S, "id": op[-3], "gm": op[-2], "gds": op[-1]}


def xyce_available() -> bool:
    return (SIM / "xyce" / "lna_sp.cir.s2p").exists()


def touchstone(path: Path, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Xyce .sNp (Touchstone 2.0, '# Hz S RI R 50'): row-major S11 S12 ... per frequency.

    Touchstone 1.x 2-port files use S11 S21 S12 S22; v2.0 says which in [Two-Port Data Order].
    """
    vals, unit, order21 = [], 1.0, False
    for line in path.read_text().splitlines():
        s = line.split("!")[0].strip()
        if not s:
            continue
        if s.startswith("["):
            if s.lower().startswith("[two-port data order]"):
                order21 = s.split()[-1] == "21_12"
            continue
        if s.startswith("#"):
            unit = {"HZ": 1, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}[s.split()[1].upper()]
            continue
        vals += [float(x) for x in s.split()]
    a = np.array(vals).reshape(-1, 1 + 2 * n * n)
    S = (a[:, 1::2] + 1j * a[:, 2::2]).reshape(-1, n, n)
    if n == 2 and order21:
        S = S.transpose(0, 2, 1)
    return a[:, 0] * unit, S


def xyce_device(m: str) -> dict:
    d = SIM / "xyce"
    f, S = touchstone(d / f"dev_{m}.cir.s3p", 3)
    # .DC LIST (v0-dv, v0, v0+dv); columns Index V(VG) V(VD) I(VD)
    ig = -np.loadtxt(d / f"dev_{m}_gm.cir.prn", skiprows=1, ndmin=2, usecols=(1, 2, 3), comments="End")[:, 2]
    idd = -np.loadtxt(d / f"dev_{m}_gds.cir.prn", skiprows=1, ndmin=2, usecols=(1, 2, 3), comments="End")[:, 2]
    return {"f": f, "S": S, "id": ig[1], "gm": (ig[2] - ig[0]) / 1e-3, "gds": (idd[2] - idd[0]) / 1e-3}


def s_err(fa, Sa, fb, Sb, fmax=10e9):
    """max |dB| and |deg| over entries with |S| > 1e-3 on a's grid."""
    k = fa <= fmax
    Sb_i = np.stack([np.interp(fa[k], fb, Sb[:, r, c].real) + 1j * np.interp(fa[k], fb, Sb[:, r, c].imag)
                     for r in range(Sa.shape[1]) for c in range(Sa.shape[2])], -1).reshape(-1, *Sa.shape[1:])
    A, B = Sa[k], Sb_i
    mask = (np.abs(A) > 1e-3) & (np.abs(B) > 1e-3)
    ddb = np.abs(db(A) - db(B))[mask]
    ddeg = np.abs(np.rad2deg(np.angle(A / np.where(mask, B, 1))))[mask]
    return float(ddb.max()), float(ddeg.max())


# ---------------------------------------------------------------- device (T10)
def device_block() -> dict:
    ads_op = json.loads((CH0 / "bsim4/out/device_check.json").read_text())
    res = {}
    for m in ("M1", "M2"):
        src = {"VACASK": vacask_device(m), "ngspice": ngspice_device(m, "v45"),
               "ngspice48": ngspice_device(m, "v48")}
        fa, Sa = ads_mds(CH0 / f"bsim4/out/dev_{m}/spectra.raw")
        a = ads_op[m]["ads"]
        src["ADS"] = {"f": fa, "S": Sa, "id": a["Id"], "gm": a["Gm"], "gds": a["Gds"]}
        if xyce_available():
            src["Xyce"] = xyce_device(m)
        ref, ref48 = src["ngspice"], src["ngspice48"]
        r = {}
        for k, v in src.items():
            r[k] = {"id_mA": v["id"] * 1e3, "gm_mS": v["gm"] * 1e3, "gds_mS": v["gds"] * 1e3,
                    "id_err_vs_ng45_pct": 100 * (v["id"] / ref["id"] - 1),
                    "id_err_vs_ng48_pct": 100 * (v["id"] / ref48["id"] - 1),
                    "gm_err_vs_ng45_pct": 100 * (v["gm"] / ref["gm"] - 1),
                    "gm_err_vs_ng48_pct": 100 * (v["gm"] / ref48["gm"] - 1)}
            if k != "ngspice":
                r[k]["S3P_vs_ng45_dB_deg"] = s_err(v["f"], v["S"], ref["f"], ref["S"])
            if k != "ngspice48":
                r[k]["S3P_vs_ng48_dB_deg"] = s_err(v["f"], v["S"], ref48["f"], ref48["S"])
        if xyce_available():  # the PDK's own Xyce cards, which do not pass NF to the transistor
            fc, Sc = touchstone(SIM / "xyce" / f"dev_{m}_ciel.cir.s3p", 3)
            r["Xyce_ciel_noNF"] = {"S3P_vs_ng45_dB_deg": s_err(fc, Sc, ref["f"], ref["S"]),
                                   "S3P_vs_ng48_dB_deg": s_err(fc, Sc, ref48["f"], ref48["S"]),
                                   "S21_3p5_dB": float(db(Sc[np.argmin(abs(fc - 3.5e9)), 1, 0])),
                                   "S21_3p5_dB_ng45": float(db(ref["S"][np.argmin(abs(ref["f"] - 3.5e9)), 1, 0]))}
        res[m] = r
        if m == "M1":
            fig, ax = plt.subplots(figsize=(6.4, 3.0))
            for k in ("ADS", "VACASK", "Xyce", "ngspice48"):
                if k not in src:
                    continue
                v = src[k]
                Sb = np.stack([np.interp(v["f"], ref["f"], ref["S"][:, i, j].real)
                               + 1j * np.interp(v["f"], ref["f"], ref["S"][:, i, j].imag)
                               for i in range(3) for j in range(3)], -1).reshape(-1, 3, 3)
                e = np.abs(db(v["S"][:, 1, 0]) - db(Sb[:, 1, 0]))
                st = dict(STY[k]); st.pop("markevery", None)
                if st.get("ls") == "none":
                    st["ls"] = "-"; st["lw"] = 1.0; st["markevery"] = 60
                ax.semilogy(v["f"] / 1e9, np.maximum(e, 1e-6), **st)
            ax.set_xlabel("Frequency (GHz)")
            ax.set_ylabel("|ΔS21| vs ngspice 4.5 (dB)")
            ax.set_title("M1 alone, ideal bias tees: S21 difference from ngspice (PDK as shipped)", fontsize=9, loc="left")
            ax.legend(frameon=False, fontsize=7.5, loc="lower right")
            fig.tight_layout()
            fig.savefig(IMG / "a3_device_s21_delta.png", dpi=170)
            plt.close(fig)
    return res


# ---------------------------------------------------------------- LNA (T5, T9, T12)
def lna_block() -> dict:
    out = {}
    sp = rawread(str(SIM / "lna/sp1.raw")).get()
    vac = {"f": sp["frequency"].real}
    for k in ("s11", "s21", "s12", "s22"):
        vac[k] = sp[f"s({k[1]},{k[2]})"]
    nz = rawread(str(SIM / "lna/noise1.raw")).get()
    vac["nf"] = nf_from_vin2(nz["onoise"].real / nz["gain"].real)
    op = rawread(str(SIM / "lna/op1.raw")).get()
    vac["id"] = [float(op["xlna:xm1:m0.id"][0].real) * 2, float(op["xlna:xm2:m0.id"][0].real)]

    def ngl(ver):
        d = ng_table(SIM / "ngspice" / f"lna_sp_{ver}")
        r = {"f": d[:, 0], "s11": d[:, 1] + 1j * d[:, 2], "s21": d[:, 3] + 1j * d[:, 4],
             "s12": d[:, 5] + 1j * d[:, 6], "s22": d[:, 7] + 1j * d[:, 8]}
        n = np.loadtxt(SIM / "ngspice" / f"lna_noise_{ver}", ndmin=2)
        r["nf"] = nf_from_vin2(n[:, 1] ** 2)
        o = ng_table(SIM / "ngspice" / f"lna_sp_{ver}_op")[0]
        r["id"] = [o[-2], o[-1]]
        return r

    ng, ng48 = ngl("v45"), ngl("v48")
    a = np.load(CH0 / "bsim4/out/lna_bsim4_curves.npz")
    ads = {"f": a["ours_f"], "nf": a["ours_nf"], **{k: a["ours_" + k] for k in ("s11", "s21", "s12", "s22")}}
    srcs = {"ngspice": ng, "ADS": ads, "VACASK": vac, "ngspice48": ng48}
    if xyce_available():
        xf, xS = touchstone(SIM / "xyce/lna_sp.cir.s2p", 2)
        xy = {"f": xf, "s11": xS[:, 0, 0], "s21": xS[:, 1, 0], "s12": xS[:, 0, 1], "s22": xS[:, 1, 1]}
        xn = np.loadtxt(SIM / "xyce/lna_noise.cir.NOISE.prn", skiprows=1, ndmin=2, usecols=(1, 2, 3), comments="End")
        xy["nf"] = np.interp(xf, xn[:, 0], nf_from_vin2(xn[:, 1]))  # Xyce INOISE is already V^2/Hz
        srcs["Xyce"] = xy
    i35 = int(np.argmin(np.abs(ng["f"] - 3.5e9)))
    for name, s in srcs.items():
        r = {"at_3p5": {k: float(db(s[k][i35])) for k in ("s11", "s21", "s12", "s22")}}
        r["at_3p5"]["nf"] = float(s["nf"][i35])
        if "id" in s:
            r["id_mA"] = [x * 1e3 for x in s["id"]]
        for refname in ("ngspice", "ADS", "ngspice48"):
            if refname == name:
                continue
            ref = srcs[refname]
            r[f"max_abs_vs_{refname}"] = {k: float(np.max(np.abs(db(s[k]) - db(ref[k])))) for k in ("s11", "s21", "s12", "s22")}
            r[f"max_abs_vs_{refname}"]["nf"] = float(np.max(np.abs(s["nf"] - ref["nf"])))
        out[name] = r

    # figure: S-parameters overlay + difference from ngspice
    fig, axs = plt.subplots(2, 1, figsize=(6.4, 5.2), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    for name in ("ngspice", "ADS", "Xyce", "VACASK"):
        if name not in srcs:
            continue
        s = srcs[name]
        for k, lab in (("s11", "S11"), ("s21", "S21"), ("s22", "S22")):
            st = dict(STY[name]); st["label"] = st["label"] if k == "s11" else None
            axs[0].plot(s["f"] / 1e9, db(s[k]), **st)
        if name != "ngspice":
            st = dict(STY[name]); st.pop("markevery", None)
            if st.get("ls") == "none":
                st["ls"] = "-"; st["lw"] = 1.0; st["markevery"] = 20
            e = np.max([np.abs(db(s[k]) - db(ng[k])) for k in ("s11", "s21", "s12", "s22")], 0)
            axs[1].semilogy(s["f"] / 1e9, np.maximum(e, 1e-6), **st)
    for k, lab, y in (("s21", "S21", 0), ("s22", "S22", 0), ("s11", "S11", 0)):
        axs[0].annotate(lab, (4.5, float(db(ng[k][-1]))), xytext=(3, 0), textcoords="offset points",
                        va="center", fontsize=8, color="#191919")
    axs[0].set_ylabel("dB")
    axs[0].set_title("Chapter 0 LNA, pre-layout: S-parameters from four simulators", fontsize=9, loc="left")
    axs[0].legend(frameon=False, fontsize=7.5, loc="lower left")
    axs[1].set_ylabel("max |Δ| vs ngspice (dB)")
    axs[1].set_xlabel("Frequency (GHz)")
    axs[0].set_xlim(2.5, 4.75)
    fig.tight_layout()
    fig.savefig(IMG / "a1_lna_sparam.png", dpi=170)
    plt.close(fig)

    # figure: NF
    fig, ax = plt.subplots(figsize=(6.4, 3.3))
    for name in ("ngspice", "ADS", "ngspice48", "Xyce", "VACASK"):
        if name in srcs:
            ax.plot(srcs[name]["f"] / 1e9, srcs[name]["nf"], **STY[name])
    ax.set_xlabel("Frequency (GHz)")
    ax.set_ylabel("NF (dB, T0 = 290 K)")
    ax.set_title("LNA noise figure: the BSIM4 version, not the simulator, sets the gap", fontsize=9, loc="left")
    ax.legend(frameon=False, fontsize=7.5)
    fig.tight_layout()
    fig.savefig(IMG / "a2_lna_nf.png", dpi=170)
    plt.close(fig)
    return out


# ---------------------------------------------------------------- noise breakdown at 3.5 GHz
GROUPS = [("Source Rs", r"^rs$|^onoise_rs$"),
          ("M1 (input FET)", r"xm1"),
          ("M2 (cascode)", r"xm2"),
          ("Lg series R", r"xlg[:.]rs$"),
          ("Ld series R", r"xld[:.]rs$"),
          ("Ls series R", r"xls[:.]rs$"),
          ("Gate R (Rm1g, Rm2g)", r"rm[12]g"),
          ("ppolyf body (RBG)", r"xrbg"),
          ]


def group(contrib: dict[str, float]) -> dict[str, float]:
    g = {k: 0.0 for k, _ in GROUPS}
    g["other"] = 0.0
    for name, v in contrib.items():
        for k, pat in GROUPS:
            if re.search(pat, name):
                g[k] += v
                break
        else:
            g["other"] += v
    return g


def noise_block() -> dict:
    p = rawread(str(SIM / "lna/nzc.raw")).get()
    vac = {k[2:-1]: float(p[k].real[0]) for k in p.names if k.startswith("n(") and "," not in k}
    res = {"VACASK": group(vac)}
    res["VACASK_total"] = float(p["onoise"].real[0])
    for ver, name in (("v45", "ngspice"), ("v48", "ngspice48")):
        t = (SIM / "ngspice" / f"lna_nzc_{ver}.txt").read_text(encoding="latin1")
        vals = {m[1]: float(m[2]) ** 2 for m in re.finditer(r"^(onoise\S*)\s*=\s*(\S+)", t, re.M)}
        # one entry per device: resistors "<name>_thermal" (or plain), MOSFETs "onoise.m.<path>"
        dev = {}
        for k, v in vals.items():
            if k == "onoise_spectrum":
                continue
            if k.startswith("onoise.m.") and k.count(".") == 4:
                dev[k[len("onoise.m."):]] = v
            elif k.startswith("onoise_") and not k.startswith("onoise_spectrum"):
                base = k[len("onoise_"):]
                if base.endswith("_thermal"):
                    dev[base[:-8]] = v
                elif base + "_thermal" not in [x[len("onoise_"):] for x in vals]:
                    dev.setdefault(base, v)
        res[name] = group(dev)
        res[name + "_total"] = vals["onoise_spectrum"]
    labels = [k for k, _ in GROUPS] + ["other"]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    y = np.arange(len(labels))
    h = 0.26
    for j, name in enumerate(("ngspice", "ngspice48", "VACASK")):
        vals = [res[name][k] * 1e20 for k in labels]
        ax.barh(y + (j - 1) * h, vals, height=h - 0.03, color=STY[name]["color"], label=STY[name]["label"])
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlabel("Output noise PSD at 3.5 GHz (×1e-20 V²/Hz)")
    ax.set_title("Where the noise comes from: only the FETs and the ppolyf body differ", fontsize=9, loc="left")
    ax.legend(frameon=False, fontsize=7.5, loc="lower right")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(IMG / "a4_noise_breakdown.png", dpi=170)
    plt.close(fig)
    return res


def main():
    res = {"device": device_block(), "lna": lna_block(), "noise_3p5": noise_block()}
    (DATA / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    d, l_ = res["device"], res["lna"]
    for m in ("M1", "M2"):
        for k, v in d[m].items():
            if "id_mA" not in v:          # S-parameter-only entries (Xyce_ciel_noNF)
                print(f"{m} {k:9s} S3P(v45) {v.get('S3P_vs_ng45_dB_deg')}")
                continue
            print(f"{m} {k:9s} Id {v['id_mA']:.6f} mA  gm {v['gm_mS']:.4f} mS  "
                  f"dId(v45) {v['id_err_vs_ng45_pct']:+.4f}%  dId(v48) {v['id_err_vs_ng48_pct']:+.5f}%  "
                  f"S3P(v45) {v.get('S3P_vs_ng45_dB_deg')}")
    for k, v in l_.items():
        print(f"LNA {k:9s} {v['at_3p5']}  vs ngspice {v.get('max_abs_vs_ngspice')}")
    print("written", DATA / "results.json")


if __name__ == "__main__":
    main()
