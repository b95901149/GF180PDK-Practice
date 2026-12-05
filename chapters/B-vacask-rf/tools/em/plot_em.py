#!/usr/bin/env python
"""Figures: img/em_lg_geometry.png (top view) and img/em_lg_LQ.png (L, Q vs f)."""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = os.environ.get("TUT_ROOT", "/mnt/d/cursor/openPDK/docs/vacask_rf_tutorial")
sys.path.insert(0, os.path.join(ROOT, "tools", "em"))
from spiral_openems import geometry, s2y, metrics, analytic  # noqa: E402
from fit_pi import read_s2p  # noqa: E402

os.makedirs(os.path.join(ROOT, "img"), exist_ok=True)


def fig_geometry():
    boxes, ports, g = geometry()
    fig, ax = plt.subplots(figsize=(7.2, 7.2))
    col = dict(ring="#b2bec3", strap="#257de0", m3="#e17055")
    for nm, x0, x1, y0, y1, z0, z1 in boxes:
        if nm == "ring":
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=col["ring"], ec="none", alpha=0.8, zorder=1))
    for nm, x0, x1, y0, y1, z0, z1 in boxes:
        if nm == "m3":
            if z1 - z0 > 1:  # via stack
                ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#2d3436", ec="none", zorder=4))
            else:
                ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=col["m3"], ec="none", alpha=0.85, zorder=2))
    for nm, x0, x1, y0, y1, z0, z1 in boxes:
        if nm == "strap":
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=col["strap"], ec="none", alpha=0.9, zorder=3))
    for k, key in enumerate(("p1", "p2")):
        p = ports[key]
        ax.add_patch(Rectangle((p["x"][0], p["y"][0]), p["x"][1] - p["x"][0], p["y"][1] - p["y"][0],
                               fc="#d63031", ec="k", lw=0.8, zorder=5))
        yy = p["y"][0] - 14 if k == 0 else p["y"][1] + 6
        ax.text(np.mean(p["x"]), yy, "port %d (50 ohm, z-directed, ring to stub)" % (k + 1), ha="center",
                fontsize=8, color="#d63031")
    ax.set_aspect("equal")
    lim = g["ring_out"] + 12
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim)
    ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)")
    ax.set_title("LG spiral, openEMS model (top view): n=3.5, w=10, s=2, dout=223.5 um", fontsize=10)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([0], [0], color=col["strap"], lw=6, label="Metal4+Via4+MetalTop strap (z 4.68-6.83 um)"),
                       Line2D([0], [0], color=col["m3"], lw=6, label="Metal3 underpass (z 3.53-4.08 um) + via stack"),
                       Line2D([0], [0], color=col["ring"], lw=6, label="PEC ground ring on silicon (z 0-1 um), 15 um wide"),
                       Line2D([0], [0], color="#d63031", lw=6, label="lumped port footprints")],
              loc="upper left", fontsize=7, framealpha=0.9)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(os.path.join(ROOT, "img/em_lg_geometry.png"), dpi=150)


def fig_lq():
    sp = analytic()
    f = np.arange(0.5e9, 15.0e9 + 1, 0.05e9)
    la = np.array([sp.leff(x) for x in f]) * 1e9
    qa = np.array([sp.q(x) for x in f])
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.4))
    for lab, nm, c, ls in (("EM coarse (synthetic, PDK stack)", "pdk_coarse", "#f2a600", "--"), ("EM fine (synthetic, PDK stack)", "pdk_fine", "#00b894", "-"), ("EM GDS import (ch5 LG: n=4.5, w=12, dout=209)", "gds", "#6c5ce7", "-.")):
        p = os.path.join(ROOT, "data/em/lg_%s.s2p" % nm)
        if not os.path.exists(p):
            continue
        fe, S = read_s2p(p)
        M = metrics(fe, s2y(S))
        m = fe >= 0.5e9
        axs[0].plot(fe[m] / 1e9, M["L"][m] * 1e9, color=c, ls=ls, lw=2, label=lab)
        axs[1].plot(fe[m] / 1e9, M["Q"][m], color=c, ls=ls, lw=2, label=lab)
    from spiral_openems import analytic as an
    sp2 = an("pdk")
    axs[0].plot(f / 1e9, la, color="#257de0", lw=2, label="analytic (spiral.py, old stack)")
    axs[1].plot(f / 1e9, qa, color="#257de0", lw=2, label="analytic (spiral.py, old stack)")
    axs[0].plot(f / 1e9, [sp2.leff(x) * 1e9 for x in f], color="#257de0", lw=1.2, ls=":", label="analytic (PDK stack)")
    axs[1].plot(f / 1e9, [sp2.q(x) for x in f], color="#257de0", lw=1.2, ls=":", label="analytic (PDK stack)")
    for ax, yl, ttl in ((axs[0], "L = -1/(w Im Y11)  (nH)", "Inductance"), (axs[1], "Q = -Im Y11 / Re Y11", "Quality factor")):
        ax.axvline(3.5, color="k", ls=":", lw=1)
        ax.text(3.6, ax.get_ylim()[1] * 0.97, "3.5 GHz", fontsize=8, va="top")
        ax.set_xlabel("frequency (GHz)"); ax.set_ylabel(yl); ax.set_title(ttl)
        ax.grid(alpha=0.3); ax.legend(fontsize=8)
    axs[0].set_ylim(0, 12)
    axs[1].set_ylim(-2, 12)
    fig.suptitle("Inductor LG: openEMS vs analytic pi model (port 2 grounded). Analytic L/Q are Leff/Q of y11 (spiral.py), n=3.5 w=10 s=2 dout=223.5", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(ROOT, "img/em_lg_LQ.png"), dpi=150)


if __name__ == "__main__":
    fig_geometry()
    fig_lq()
