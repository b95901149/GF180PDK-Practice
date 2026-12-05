#!/usr/bin/env python
"""Fit spiral.py's pi topology (Ls, Rs, Cs, Cox1/2, Rsi1/2, Csi1/2) to the EM Y-parameters of the LG run.

Series branch  : Ys = -Y12            = 1/(Rs + jw Ls) + jw Cs
Shunt branch k : Yk = Y11+Y12 (k=1), Y22+Y12 (k=2) = 1/(1/(jw Cox) + 1/(1/Rsi + jw Csi))
Band 2.5-4.5 GHz, relative complex least squares (scipy), log-parametrised, multi-start.
Writes data/em/lg_pi_fit.json and sim/em/ind_lg_em.inc (VACASK subckt ind_lg_em).
"""
import argparse, json, os, sys
import numpy as np
from scipy.optimize import least_squares

ROOT = os.environ.get("TUT_ROOT", "/mnt/d/cursor/openPDK/docs/vacask_rf_tutorial")
sys.path.insert(0, os.path.join(ROOT, "tools", "em"))
from spiral_openems import s2y, metrics, analytic  # noqa: E402


GEOM = {"gds": "geometry as drawn in rx5g_top_v31.gds: n=4.5 w=12u s=2u dout=209u (chapter 5 optimised LG)",
        "synthetic": "synthetic LG: n=3.5 w=10u s=2u dout=223.5u din=143.5u"}


def read_s2p(path):
    d = np.loadtxt(path, comments="!", skiprows=0) if False else None
    rows = [l.split() for l in open(path) if l.strip() and l[0] not in "!#"]
    a = np.array(rows, float)
    f = a[:, 0] * 1e9
    S = np.zeros((len(f), 2, 2), complex)
    S[:, 0, 0] = a[:, 1] + 1j * a[:, 2]
    S[:, 1, 0] = a[:, 3] + 1j * a[:, 4]
    S[:, 0, 1] = a[:, 5] + 1j * a[:, 6]
    S[:, 1, 1] = a[:, 7] + 1j * a[:, 8]
    return f, S


def ys_model(p, w):
    Ls, Rs, Cs = p
    return 1 / (Rs + 1j * w * Ls) + 1j * w * Cs


def ysub_model(p, w):
    Cox, Rsi, Csi = p
    return 1 / (1 / (1j * w * Cox) + 1 / (1 / Rsi + 1j * w * Csi))


def fit(model, y, w, starts, scale):
    best = None
    for s in starts:
        x0 = np.log(np.array(s) / scale)

        def res(x):
            m = model(np.exp(x) * scale, w)
            r = (m - y) / np.abs(y)
            return np.concatenate([r.real, r.imag])
        try:
            sol = least_squares(res, x0, method="trf", x_scale=1.0, max_nfev=4000)
        except Exception:
            continue
        if best is None or sol.cost < best.cost:
            best = sol
    return np.exp(best.x) * scale, best.cost


def model_y11(P, w):
    ys = ys_model((P["Ls"], P["Rs"], P["Cs"]), w)
    return ys + ysub_model((P["Cox1"], P["Rsi1"], P["Csi1"]), w)


def LQ(y, w):
    return -1.0 / (w * y.imag), -y.imag / y.real


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="fine")
    ap.add_argument("--fmin", type=float, default=2.5e9)
    ap.add_argument("--fmax", type=float, default=4.5e9)
    ap.add_argument("--write-main", action="store_true", help="also write lg_pi_fit.json and sim/em/ind_lg_em.inc")
    a = ap.parse_args()
    f, S = read_s2p(os.path.join(ROOT, "data/em/lg_%s.s2p" % a.run))
    Y = s2y(S)
    sel = (f >= a.fmin - 1) & (f <= a.fmax + 1)
    fb, w = f[sel], 2 * np.pi * f[sel]
    ys = -Y[sel, 0, 1]
    y1 = Y[sel, 0, 0] + Y[sel, 0, 1]
    y2 = Y[sel, 1, 1] + Y[sel, 0, 1]
    sp = analytic()
    d = sp.data
    # series branch
    starts = [(l, r, c) for l in (d["L"], 0.8 * d["L"], 1.2 * d["L"]) for r in (d["R"], 2 * d["R"])
              for c in (d["Cs"], 0.2 * d["Cs"], 5 * d["Cs"])]
    ps, cs_ = fit(ys_model, ys, w, starts, np.array([1e-9, 1.0, 1e-15]))
    # shunt branches
    st = [(c, r, cc) for c in (d["Cox"], 0.5 * d["Cox"], 2 * d["Cox"]) for r in (d["Rsi"], 0.1 * d["Rsi"], 10 * d["Rsi"])
          for cc in (d["Csi"], 0.2 * d["Csi"], 5 * d["Csi"])]
    sc = np.array([1e-13, 1e3, 1e-13])
    p1, c1 = fit(ysub_model, y1, w, st, sc)
    p2, c2 = fit(ysub_model, y2, w, st, sc)
    P = dict(Ls=ps[0], Rs=ps[1], Cs=ps[2], Cox1=p1[0], Rsi1=p1[1], Csi1=p1[2], Cox2=p2[0], Rsi2=p2[1], Csi2=p2[2])
    # errors of L, Q of the fitted model (port-2-grounded Y11) vs the EM
    wf = 2 * np.pi * f
    ym = model_y11(P, wf)
    Le, Qe = LQ(Y[:, 0, 0], wf)
    Lm, Qm = LQ(ym, wf)
    inb = (f >= a.fmin - 1) & (f <= a.fmax + 1)
    errL = (Lm - Le) / Le
    errQ = (Qm - Qe) / Qe
    out = dict(run=a.run, band_GHz=[a.fmin / 1e9, a.fmax / 1e9],
               params={k: float(v) for k, v in P.items()},
               analytic={"Ls": d["L"], "Rs": d["R"], "Cs": d["Cs"], "Cox": d["Cox"], "Rsi": d["Rsi"], "Csi": d["Csi"]},
               fit_cost=dict(series=cs_, shunt1=c1, shunt2=c2),
               errors_in_band=dict(L_rms_pct=float(100 * np.sqrt(np.mean(errL[inb] ** 2))),
                                   L_max_pct=float(100 * np.abs(errL[inb]).max()),
                                   Q_rms_pct=float(100 * np.sqrt(np.mean(errQ[inb] ** 2))),
                                   Q_max_pct=float(100 * np.abs(errQ[inb]).max())),
               errors_at={})
    for f0 in (3.5e9, 7e9, 10.5e9):
        out["errors_at"]["%.1f" % (f0 / 1e9)] = dict(
            L_EM_nH=float(np.interp(f0, f, Le) * 1e9), L_fit_nH=float(np.interp(f0, f, Lm) * 1e9),
            L_err_pct=float(100 * np.interp(f0, f, errL)),
            Q_EM=float(np.interp(f0, f, Qe)), Q_fit=float(np.interp(f0, f, Qm)),
            Q_err_pct=float(100 * np.interp(f0, f, errQ)))
    # SRF of the fitted model
    imm = ym.imag
    i = np.where((imm[:-1] < 0) & (imm[1:] >= 0))[0]
    out["SRF_fit_GHz"] = float(f[i[0]] / 1e9) if len(i) else None
    json.dump(out, open(os.path.join(ROOT, "data/em/lg_pi_fit_%s.json" % a.run), "w"), indent=1)
    if a.write_main:
        json.dump(out, open(os.path.join(ROOT, "data/em/lg_pi_fit.json"), "w"), indent=1)
    SRF_EM = json.load(open(os.path.join(ROOT, "data/em/lg_summary.json")))[a.run]["SRF_GHz"]
    inc = (
        "// EM-fitted pi model of inductor LG (openEMS FDTD, run '%s', fitted 2.5-4.5 GHz, tools/em/fit_pi.py)\n"
        "// replaces the analytic ind_lg of lna_body.inc; ports p1=outer end, p2=inner end (underpass), sub=substrate/ground ring\n"
        "subckt ind_lg_em(p1 p2 sub)\n"
        "//* n=3.5 w=10u s=2u dout=223.5u din=143.5u\n"
        "//* L=%.3fn Rs=%.2f Q(3.5G)=%.2f SRF(EM)=%.1fG\n"
        "ls (p1 m) defmod_l l=%.5e\n"
        "rs (m p2) defmod_r  r=%.4f\n"
        "cs (p1 p2) defmod_c c=%.4e\n"
        "cox1 (p1 x1) defmod_c c=%.4e\n"
        "cox2 (p2 x2) defmod_c c=%.4e\n"
        "rsi1 (x1 sub) defmod_r  r=%.4e\n"
        "csi1 (x1 sub) defmod_c c=%.4e\n"
        "rsi2 (x2 sub) defmod_r  r=%.4e\n"
        "csi2 (x2 sub) defmod_c c=%.4e\n"
        "ends\n" % (a.run, P["Ls"] * 1e9, P["Rs"], out["errors_at"]["3.5"]["Q_EM"], SRF_EM,
                    P["Ls"], P["Rs"], P["Cs"], P["Cox1"], P["Cox2"], P["Rsi1"], P["Csi1"], P["Rsi2"], P["Csi2"]))
    os.makedirs(os.path.join(ROOT, "sim/em"), exist_ok=True)
    open(os.path.join(ROOT, "sim/em/ind_lg_em.inc"), "w", newline="\n").write(inc)
    print(json.dumps(out, indent=1))
    print(inc)


if __name__ == "__main__":
    main()
