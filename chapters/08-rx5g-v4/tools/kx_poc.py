#!/usr/bin/env python3
"""Proof of concept: K coupling between spiral inductors that sit in different subcircuits.

    cd /root/ch8_kx/projects/rx5g_student && python3 <tutorial>/tools/kx_poc.py

The spiral subcircuit keeps its series inductor `Ls` inside (ind_xx p1 p2 sub), so `K Ls_a Ls_b k`
written next to the spirals cannot reach it.  ngspice flattens the hierarchy with names
l.<inst path>.ls, and a K line at the TOP level may use those flattened names; no change to the
spiral subcircuit is needed.  Here LG sits in block `blka` (instance Xlna) and LD in a block nested
two levels deep (Xmid/Xlnb).  kextract.emit finds both through the X-hierarchy and writes the K line.
The AC transfer between the two spirals (50 ohm in, 50 ohm out, other ends grounded) is compared with
an independent nodal solution of the same lumped model with the mutual inductance M = k sqrt(L1 L2)
inserted by hand (numpy).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kextract as kx  # noqa: E402

TUT = HERE.parent
W = Path(os.getcwd())
LIB = (W / "lib" / "passives.lib").read_text()


def spiral_params(name):
    m = re.search(rf"\.subckt {name} .*?\.ends {name}", LIB, re.S).group(0)
    g = lambda pat: float(re.search(pat, m).group(1))
    return dict(L=g(r"Ls p1 m (\S+)"), R=g(r"Rs m p2 (\S+)"), Cs=g(r"Cs p1 p2 (\S+)"), Cox=g(r"Cox1 p1 x1 (\S+)"),
                Rsi=g(r"Rsi1 x1 sub (\S+)"), Csi=g(r"Csi1 x1 sub (\S+)"))


NET = f"""* PoC: spirals in different subcircuits
.include {W.as_posix()}/lib/passives.lib
.subckt blka a g
Xlg a g g ind_lg
.ends blka
.subckt blkb a g
Xld a g g ind_ld
.ends blkb
.subckt mid a g
Xlnb a g blkb
.ends mid
V1 s 0 dc 0 ac 1
Rs s a 50
Xlna a 0 blka
Xmid b 0 mid
Rl b 0 50
.end
"""


def ngspice_s21(netlist, tag):
    cir = W / "run" / f"poc_{tag}.cir"
    out = W / "run" / f"poc_{tag}.txt"
    body = re.sub(r"(?im)^\s*\.end\s*$", "", netlist)
    cir.write_text(body + f"\n.control\nset wr_singlescale\nset wr_vecnames\nac dec 40 1e9 8e9\n"
                   f"wrdata {out.as_posix()} v(b)\nquit\n.endc\n.end\n")
    subprocess.run(["ngspice", "-b", "-o", str(cir.with_suffix(".log")), str(cir)], check=True, capture_output=True)
    d = np.loadtxt(out, skiprows=1)
    f = d[:, 0]
    v = d[:, 1] + 1j * d[:, 2]
    return f, 2 * v                       # S21 = 2 V(load)/V(source) with 50/50


def mna_s21(f, pa, pb, M):
    """Same lumped model, spiral p2 grounded, nodal analysis with a coupled inductor pair."""
    out = []
    for fr in f:
        w = 2 * np.pi * fr
        # nodes: 0 a, 1 ma, 2 xa, 3 b, 4 mb, 5 xb ; branch currents 6 (La), 7 (Lb); source via Norton
        n = 8
        Y = np.zeros((n, n), complex)

        def y(i, j, val):
            if i is not None:
                Y[i, i] += val
            if j is not None:
                Y[j, j] += val
            if i is not None and j is not None:
                Y[i, j] -= val
                Y[j, i] -= val
        for (a, m, x, p, br) in ((0, 1, 2, pa, 6), (3, 4, 5, pb, 7)):
            y(m, None, 1 / p["R"])                       # Rs m -> p2 = gnd
            y(a, None, 1j * w * p["Cs"])                 # Cs p1 p2(gnd)
            y(a, x, 1j * w * p["Cox"])
            y(x, None, 1 / p["Rsi"] + 1j * w * p["Csi"])
            # branch: V(a)-V(m) = jw (L i + M i_other); KCL: +i leaves a, enters m
            Y[a, br] += 1
            Y[m, br] -= 1
            Y[br, a] += 1
            Y[br, m] -= 1
        Y[6, 6] -= 1j * w * pa["L"]
        Y[7, 7] -= 1j * w * pb["L"]
        Y[6, 7] -= 1j * w * M
        Y[7, 6] -= 1j * w * M
        y(0, None, 1 / 50)                               # source 1 V with 50 ohm -> Norton 1/50 A
        y(3, None, 1 / 50)
        rhs = np.zeros(n, complex)
        rhs[0] = 1 / 50
        v = np.linalg.solve(Y, rhs)
        out.append(2 * v[3])
    return np.array(out)


def main():
    kj = TUT / "data" / "k_matrix_v31.json"
    kd = json.load(open(kj))
    names = kd["names"]
    pa, pb = spiral_params("ind_lg"), spiral_params("ind_ld")
    i, j = names.index("LG"), names.index("LD")
    rows = {}
    for tag, scale in (("k0", 0.0), ("v31", 1.0), ("x5", 5.0), ("neg", -5.0)):
        net = NET
        if scale != 0.0:
            # run the real helper on the netlist, then scale the number to test other couplings
            new, paths = kx.cmd_emit(None, str(kj), None, 0.0, "M", text=net)
            line = [l for l in new.splitlines() if l.startswith("K_")][0]
            kval = float(line.split()[-1])
            new = new.replace(line, f"{line.split()[0]} {line.split()[1]} {line.split()[2]} {kval * scale:.5f}")
            net = new
        else:
            kval = float(np.array(kd["k_for_design_L"])[i, j])
        f, s21 = ngspice_s21(net, tag)
        kk = kval * scale
        M = kk * np.sqrt(pa["L"] * pb["L"])
        ref = mna_s21(f, pa, pb, M)
        ok = np.abs(ref) > 1e-12
        err = np.max(np.abs(20 * np.log10(np.abs(s21[ok]) / np.abs(ref[ok])))) if ok.any() else 0.0
        errp = np.max(np.abs(np.angle(s21[ok] / ref[ok], deg=True))) if ok.any() else 0.0
        i35 = int(np.argmin(abs(f - 3.5e9)))
        rows[tag] = dict(k=kk, M_nH=M * 1e9, s21_3p5GHz_dB_ngspice=20 * np.log10(abs(s21[i35]) + 1e-30),
                         s21_3p5GHz_dB_numpy=20 * np.log10(abs(ref[i35]) + 1e-30),
                         s21_3p5GHz_phase_ngspice_deg=float(np.degrees(np.angle(s21[i35]))),
                         max_mag_err_dB=float(err), max_phase_err_deg=float(errp))
        print(f"{tag:5s} k={kk:+.4f}  S21(3.5G) ngspice {rows[tag]['s21_3p5GHz_dB_ngspice']:7.2f} dB "
              f"{rows[tag]['s21_3p5GHz_phase_ngspice_deg']:7.1f} deg | numpy {rows[tag]['s21_3p5GHz_dB_numpy']:7.2f} dB "
              f"| max |dmag| {err:.3f} dB  max |dphase| {errp:.2f} deg  (1-8 GHz)")
        if tag == "v31":
            sv = (f, s21, ref)
        if tag == "x5":
            sx = (f, s21, ref)
        if tag == "neg":
            sn = (f, s21, ref)
        if tag == "k0":
            s0 = (f, s21, ref)
    # sign check: k and -k differ by 180 degrees in the transfer phase
    dph = np.degrees(np.angle(sx[1][20] / sn[1][20]))
    rows["sign_check_deg_between_+k_and_-k"] = float(dph)
    print("phase(+k)/phase(-k) at", sx[0][20] / 1e9, "GHz:", round(dph, 1), "deg")
    json.dump(rows, open(TUT / "data" / "kx_poc.json", "w"), indent=1)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.4, 4), dpi=150)
    for lab, s, c in (("k = 0", s0, "grey"), ("k = +0.018 (v3.1 LG-LD)", sv, "C0"), ("k = +0.09", sx, "C1"), ("k = -0.09", sn, "C3")):
        ax.plot(s[0] / 1e9, 20 * np.log10(abs(s[1])), color=c, label=f"ngspice, {lab}")
        ax.plot(s[0][::6] / 1e9, 20 * np.log10(abs(s[2][::6])), "k.", ms=3)
    ax.plot([], [], "k.", label="independent nodal solution")
    ax.set_xlabel("f (GHz)"); ax.set_ylabel("|S21| LG -> LD (dB)"); ax.grid(alpha=.3); ax.legend(fontsize=7)
    ax.set_title("K across subcircuits: LG in Xlna, LD in Xmid.Xlnb", fontsize=9)
    fig.tight_layout()
    fig.savefig(TUT / "img" / "f_kx_poc.png")


if __name__ == "__main__":
    main()
