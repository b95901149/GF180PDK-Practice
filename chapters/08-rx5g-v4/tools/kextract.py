#!/usr/bin/env python3
"""Spiral-inductor partial-inductance extractor for the RX-5G chip (quasi-static, no substrate).

    python3 kextract.py geom   <gds> <out.json>        # GDS -> centerlines (runs klayout -b)
    python3 kextract.py matrix <geom.json> <out.json> [--fig f.png]
    python3 kextract.py emit   <netlist.cir> <k_matrix.json> [--out new.cir] [--kmin 1e-3] [--mode M|k]

Method
  * Each coil is the polyline kx_geom.py reads from the GDS (outer lead -> inner end -> Metal3 underpass).
    Every straight piece is a rectangular bar (width w, thickness t) at its height z.
  * A bar's cross-section is cut into nw x nt filaments.  The mutual inductance of two parallel
    filaments with arbitrary axial offsets is the closed Neumann integral (Grover)
        M = mu0/4pi [F(a2-b1) - F(a2-b2) - F(a1-b1) + F(a1-b2)],  F(z) = z asinh(z/d) - sqrt(z^2+d^2)
    A bar's partial self inductance is the average of this over all filament pairs of the same bar
    (a filament with itself uses its own GMD, 0.2235 (wf+tf)), which is the Ruehli/Grover rectangular-
    bar result without the l >> w approximation.  Perpendicular pieces do not couple.
  * L_i = sum over bars of self + signed mutuals inside the coil; M_ij = sum of signed mutuals between
    bars of coils i and j.  The sign follows the current direction from port p1 to port p2 of the
    spiral subcircuit (ind_*: Ls p1 m ...), so K lines can use the dot at p1 of both inductors.
  * Not included: eddy currents in the substrate and in ground/fill metal, skin/proximity current
    crowding, radiation, and the routing between coils.
"""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

MU0_4PI = 1e-7            # H/m
HERE = Path(__file__).resolve().parent

# PDK/stack numbers used by spiral.py (GF180MCU 5LM): MetalTop 11 kA, Metal3 underpass 1.6 um below
T_COIL = 1.1              # um, MetalTop (strapped to Metal4 by Via4 arrays; MetalTop carries most current)
T_UNDER = 0.55            # um, Metal3
Z_COIL, Z_UNDER = 0.0, -1.6

# Which end of the extracted coil (outer lead / inner end) is port p1 of the spiral subcircuit in the
# netlist.  From blocks.py (ind("lg", n1, g1l..): p1 = pad side = outer lead ...) and layout_top.py.
P1_END = {"LG": "outer", "LS": "outer", "LD": "inner", "LT1": "inner", "LT2": "inner",
          "LF": "outer", "LWB": "inner", "LWC": "inner"}
DESIGN_L_NH = None        # filled by wheeler()


def wheeler(n, w, s, dout):
    """Modified Wheeler (Mohan 1999), as in spiral.py; returns nH."""
    din = dout - 2 * n * w - 2 * (n - 1) * s
    davg = 0.5 * (dout + din)
    rho = (dout - din) / (dout + din)
    return 2.34 * 4e-7 * math.pi * n * n * davg * 1e-6 / (1 + 2.75 * rho) * 1e9


def _F(z, d):
    return z * np.arcsinh(z / d) - np.sqrt(z * z + d * d)


def mutual_par(a1, a2, b1, b2, d):
    """Parallel filaments, axial extents [a1,a2] and [b1,b2] (m), distance d (m); numpy broadcasting."""
    return MU0_4PI * (_F(a2 - b1, d) - _F(a2 - b2, d) - _F(a1 - b1, d) + _F(a1 - b2, d))


class Bar:
    __slots__ = ("ax", "f", "lo", "hi", "sgn", "w", "t", "z", "coil")

    def __init__(self, p, q, w, t, z, coil):
        (x1, y1), (x2, y2) = p, q
        if abs(y1 - y2) < 1e-6:           # along x
            self.ax, self.f = 0, y1
            a, b = x1, x2
        else:
            self.ax, self.f = 1, x1
            a, b = y1, y2
        self.sgn = 1.0 if b > a else -1.0
        self.lo, self.hi = min(a, b), max(a, b)
        self.w, self.t, self.z, self.coil = w, t, z, coil


def filaments(bar, nw, nt):
    """(transverse in-plane offsets, z offsets) of the filament centres in um."""
    u = (np.arange(nw) + 0.5) / nw * bar.w - bar.w / 2
    v = (np.arange(nt) + 0.5) / nt * bar.t - bar.t / 2
    U, V = np.meshgrid(u, v)
    return U.ravel(), V.ravel()


def bar_pair(A, B, nw, nt, self_pair=False):
    """Partial mutual (H) between two parallel bars (unsigned)."""
    ua, va = filaments(A, nw, nt)
    ub, vb = filaments(B, nw, nt)
    du = (A.f + ua)[:, None] - (B.f + ub)[None, :]
    dz = (A.z + va)[:, None] - (B.z + vb)[None, :]
    d = np.sqrt(du ** 2 + dz ** 2)
    if self_pair:
        gmd = 0.2235 * (A.w / nw + A.t / nt)
        d = np.where(d < 1e-9, gmd, d)
    d = np.maximum(d, 0.02) * 1e-6
    return mutual_par(A.lo * 1e-6, A.hi * 1e-6, B.lo * 1e-6, B.hi * 1e-6, d).mean()


def build_bars(geom, w_scale=1.0, t_coil=T_COIL, t_under=T_UNDER, z_under=Z_UNDER, p1_override=None):
    """-> {name: [Bar,...]} with current direction p1 -> p2."""
    out = {}
    for ci, s in enumerate(geom["spirals"]):
        name = s["name"]
        path = [tuple(p) for p in s["pts"]]
        bars = [Bar(path[i], path[i + 1], s["w"] * w_scale, t_coil, Z_COIL, name) for i in range(len(path) - 1)]
        u0, u1 = s["under"]
        under = Bar(tuple(u0), tuple(u1), s["w"] * w_scale, t_under, z_under, name)
        order = bars + [under]               # outer lead -> inner end -> underpass exit
        if (p1_override or P1_END)[name] == "inner":
            # p1 is the underpass exit: current runs underpass -> inner end -> ... -> outer lead
            for b in order:
                b.sgn = -b.sgn
            order = order[::-1]
        out[name] = order
    return out


def total_M(A_list, B_list, nw, nt, same=False):
    tot = 0.0
    n = len(A_list)
    for i, a in enumerate(A_list):
        for j, b in enumerate(B_list):
            if same and j < i:
                continue
            if a.ax != b.ax:
                continue
            m = bar_pair(a, b, nw, nt, self_pair=(same and i == j))
            if same and i != j:
                m *= 2.0
            tot += a.sgn * b.sgn * m
    return tot


def matrix(geom, nw=4, nt=2, **kw):
    bars = build_bars(geom, **kw)
    names = [s["name"] for s in geom["spirals"]]
    n = len(names)
    L = np.zeros(n)
    M = np.zeros((n, n))
    for i, a in enumerate(names):
        L[i] = total_M(bars[a], bars[a], nw, nt, same=True)
        for j in range(i + 1, n):
            b = names[j]
            # far pairs: coarse filaments are enough
            ca = np.mean([[(x.lo + x.hi) / 2, x.f][::1 if x.ax == 0 else -1] for x in bars[a]], axis=0)
            cb = np.mean([[(x.lo + x.hi) / 2, x.f][::1 if x.ax == 0 else -1] for x in bars[b]], axis=0)
            M[i, j] = M[j, i] = total_M(bars[a], bars[b], nw, nt)
    return names, L, M


def cmd_matrix(geom_path, out_path, fig=None, nw=4, nt=2):
    geom = json.load(open(geom_path))
    names, L, M = matrix(geom, nw, nt)
    sp = {s["name"]: s for s in geom["spirals"]}
    design = np.array([wheeler(sp[n]["n"], sp[n]["w"], sp[n]["s"], sp[n]["dout"]) for n in names])
    k = M / np.sqrt(np.outer(L, L))
    np.fill_diagonal(k, 1.0)
    kd = M * 1e9 / np.sqrt(np.outer(design, design))      # coupling seen by SPICE K when Ls = design L
    np.fill_diagonal(kd, 1.0)
    # sensitivity
    sens = {}
    for tag, kw in {"t_coil=2.5um": dict(t_coil=2.5), "w+1um": None, "fil 8x3": None}.items():
        pass
    _, L_t, M_t = matrix(geom, nw, nt, t_coil=2.5)
    _, L_f, M_f = matrix(geom, 8, 3)
    cen = {n: [(sp[n]["bbox"][0] + sp[n]["bbox"][2]) / 2, (sp[n]["bbox"][1] + sp[n]["bbox"][3]) / 2] for n in names}
    ev = np.linalg.eigvalsh(np.where(np.eye(len(names)) > 0, 1.0, k))
    res = dict(
        gds=geom["gds"], names=names, port_p1_end=P1_END, filaments=[nw, nt],
        stack=dict(t_coil_um=T_COIL, t_under_um=T_UNDER, z_under_um=Z_UNDER),
        L_extract_nH=[round(v * 1e9, 4) for v in L], L_design_nH=[round(v, 4) for v in design],
        L_err_pct=[round(100 * (a * 1e9 / b - 1), 2) for a, b in zip(L, design)],
        L_extract_t2p5_nH=[round(v * 1e9, 4) for v in L_t], L_extract_fil8x3_nH=[round(v * 1e9, 4) for v in L_f],
        M_nH=(M * 1e9).round(5).tolist(), k=k.round(5).tolist(), k_for_design_L=kd.round(5).tolist(),
        center_um=cen, k_min_eig=float(ev.min()),
        convention="M and k are for currents flowing p1 -> p2 in both spirals (K dot at p1 = first node of Ls)",
        limits="quasi-static partial inductance of the coil metal only; no substrate/ground-plane eddy currents, "
               "no current crowding, no routing, no radiation")
    json.dump(res, open(out_path, "w"), indent=1)
    print(f"{'coil':5s} {'L_extr nH':>10s} {'L_design':>9s} {'err %':>7s}  (t=2.5um: {'nH':>6s}) (8x3 fil)")
    for i, n in enumerate(names):
        print(f"{n:5s} {L[i]*1e9:10.3f} {design[i]:9.3f} {res['L_err_pct'][i]:7.1f}   {L_t[i]*1e9:11.3f} {L_f[i]*1e9:9.3f}")
    pairs = sorted(((abs(k[i, j]), i, j) for i in range(len(names)) for j in range(i + 1, len(names))), reverse=True)
    print("top |k| pairs")
    for a, i, j in pairs[:12]:
        d = math.dist(cen[names[i]], cen[names[j]])
        print(f"  {names[i]:4s}-{names[j]:4s} k={k[i,j]:+.4f}  M={M[i,j]*1e9:+.4f} nH  centre dist {d:6.0f} um")
    print("min eigenvalue of k matrix", ev.min())
    if fig:
        heatmap(names, k, fig)
    return res


def heatmap(names, k, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import SymLogNorm
    n = len(names)
    off = k.copy()
    np.fill_diagonal(off, 0)
    vmax = np.abs(off).max()
    fig, ax = plt.subplots(figsize=(6.4, 5.4), dpi=150)
    im = ax.imshow(off, cmap="RdBu_r", norm=SymLogNorm(linthresh=1e-3, vmin=-vmax, vmax=vmax))
    ax.set_xticks(range(n)); ax.set_xticklabels(names)
    ax.set_yticks(range(n)); ax.set_yticklabels(names)
    for i in range(n):
        for j in range(n):
            if i != j:
                ax.text(j, i, f"{off[i, j]*1e3:+.1f}", ha="center", va="center", fontsize=7,
                        color="w" if abs(off[i, j]) > 0.35 * vmax else "k")
            else:
                ax.text(j, i, "-", ha="center", va="center", fontsize=8, color="grey")
    ax.set_title("RX-5G v3.1 spiral coupling k (x1e-3)", fontsize=10)
    fig.colorbar(im, ax=ax, label="k (symlog)")
    fig.tight_layout()
    fig.savefig(path)
    print("wrote", path)


# --------------------------------------------------------------------------- netlist side
SPIRAL_MODELS = re.compile(r"^ind_", re.I)


def parse_subckts(text):
    """-> (subckt dict name -> [element lines], top lines).  Joins '+' continuations."""
    lines = []
    for raw in text.splitlines():
        if raw.startswith("+") and lines:
            lines[-1] += " " + raw[1:].strip()
        else:
            lines.append(raw.rstrip())
    subs, top, cur = {}, [], None
    for ln in lines:
        s = ln.strip()
        if s.lower().startswith(".subckt"):
            cur = s.split()[1].lower(); subs[cur] = []
        elif s.lower().startswith(".ends"):
            cur = None
        elif cur is not None:
            subs[cur].append(s)
        else:
            top.append(s)
    return subs, top


def spiral_paths(text, names):
    """Walk the X-instance hierarchy from the top level; return {coil name: ngspice inductor name}."""
    subs, top = parse_subckts(text)
    found = {}

    def walk(lines, prefix):
        for ln in lines:
            if not ln or ln[0] not in "xX":
                continue
            tok = ln.split()
            inst = tok[0].lower()
            model = [t for t in tok[1:] if "=" not in t][-1].lower()
            if SPIRAL_MODELS.match(model):
                nm = inst[1:].upper()
                if nm in names:
                    found[nm] = f"l.{prefix}{inst}.ls"
            elif model in subs:
                walk(subs[model], prefix + inst + ".")

    walk(top, "")
    return found


def cmd_emit(netlist, kjson, out=None, kmin=1e-3, mode="M", text=None):
    text = text if text is not None else Path(netlist).read_text()
    kd = json.load(open(kjson))
    names = kd["names"]
    paths = spiral_paths(text, set(names))
    missing = [n for n in names if n not in paths]
    key = "k_for_design_L" if mode == "M" else "k"
    K = np.array(kd[key])
    lines = [f"* K elements from {Path(kjson).name} (mode {mode}: "
             f"{'k = M/sqrt(Ldesign Ldesign), keeps the extracted M' if mode == 'M' else 'k = M/sqrt(Lextr Lextr)'}), |k| >= {kmin:g}",
             "* hierarchical inductor names: ngspice accepts K at top level for inductors inside subcircuits"]
    for i, a in enumerate(names):
        for j in range(i + 1, len(names)):
            b = names[j]
            if a in paths and b in paths and abs(K[i, j]) >= kmin:
                lines.append(f"K_{a.lower()}_{b.lower()} {paths[a]} {paths[b]} {K[i, j]:.5f}")
    block = "\n".join(lines) + "\n"
    new = re.sub(r"(?im)^\s*\.end\s*$", lambda m: block + ".end", text, count=1) if re.search(r"(?im)^\s*\.end\s*$", text) \
        else text + "\n" + block
    if out:
        Path(out).write_text(new)
    print(f"found {len(paths)} of {len(names)} coils in the netlist; missing: {missing}; wrote {len(lines)-2} K lines")
    return new, paths


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__); sys.exit(1)
    if a[0] == "geom":
        subprocess.check_call(["klayout", "-b", "-r", str(HERE / "kx_geom.py"), "-rd", f"gds={a[1]}", "-rd", f"out={a[2]}"])
    elif a[0] == "matrix":
        fig = a[a.index("--fig") + 1] if "--fig" in a else None
        cmd_matrix(a[1], a[2], fig)
    elif a[0] == "emit":
        opt = lambda f, d: a[a.index(f) + 1] if f in a else d
        cmd_emit(a[1], a[2], opt("--out", None), float(opt("--kmin", 1e-3)), opt("--mode", "M"))
