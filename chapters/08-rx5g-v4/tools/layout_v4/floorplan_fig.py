#!/usr/bin/env python3
"""Chapter 8: annotated v4 floorplan (block boxes from lay/area.json, pads from layout_v4.place_pads values,
largest inductor couplings v3.1 -> v4 from data/k_matrix_v31.json / k_matrix_v4.json).

    python3 floorplan_fig.py data/area_v4.json data/k_matrix_v31.json data/k_matrix_v4.json img/l_floorplan_v4.png
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

area, k31, k4, out = sys.argv[1:5]
A = json.load(open(area))
K31, K4 = json.load(open(k31)), json.load(open(k4))
DIE_W, DIE_H, SEAL, PAD = A["die"]["w"], A["die"]["h"], 40.0, 80.0
c = SEAL + PAD / 2
PADS = [("gnd_rf1", c, 950), ("rfin", c, 1050), ("gnd_rf2", c, 1150), ("vdd18", c, 1580)]
PADS += [(n, x, c) for n, x in (("gnd_b1", 200), ("ibias", 640), ("ifp", 760), ("ifn", 880), ("q_ifp", 1000),
                                 ("q_ifn", 1120), ("vdd33", 1260), ("gnd_lo_a", 1428), ("lo1", 1528),
                                 ("gnd_lo_b", 1628), ("lo2", 1728), ("gnd_lo_c", 1828))]
PADS += [(n, x, DIE_H - c) for n, x in (("gnd_t1", 760), ("vddv", 1560), ("gnd_t2", 1680), ("vtune", 1800))]

COL = {"ind": "#c9a227", "esd": "#c0392b", "clamp": "#8e44ad", "dec": "#7f8c8d", "iq": "#1f77b4", "rf": "#2e8b57"}


def kind(n):
    if n in ("LD", "LG", "LS", "LT1", "LT2", "LF", "LWB", "LWC"):
        return "ind"
    if "ESD" in n:
        return "esd"
    if n.startswith("Clamp"):
        return "clamp"
    if "decap" in n:
        return "dec"
    if n in ("isobuf", "RC-CR", "I buffer", "Q buffer", "biasq", "vcmiq divider", "Mixer Q"):
        return "iq"
    return "rf"


fig, ax = plt.subplots(figsize=(10, 9.2))
ax.add_patch(Rectangle((0, 0), DIE_W, DIE_H, fill=False, lw=1.5, color="k"))
ax.add_patch(Rectangle((SEAL / 2, SEAL / 2), DIE_W - SEAL, DIE_H - SEAL, fill=False, lw=0.6, ls=":", color="k"))
for n, x, y in PADS:
    g = n.startswith("gnd")
    ax.add_patch(Rectangle((x - 40, y - 40), 80, 80, color="#555" if g else "#222", alpha=0.35 if g else 0.6))
    if not g:
        ax.add_patch(Rectangle((x - 56, y - 56), 112, 112, fill=False, lw=0.6, ls="--", color="#c0392b"))
    ax.text(x, y, n, ha="center", va="center", fontsize=5.5, color="w", rotation=90 if y < 200 or y > 1500 else 0)
for n, v in A.items():
    if n == "die":
        continue
    x0, y0, x1, y1 = v["box"]
    k = kind(n)
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=True, alpha=0.18, color=COL[k], lw=0))
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, lw=0.8, color=COL[k]))
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, n, ha="center", va="center", fontsize=6.5 if k != "ind" else 8,
            weight="bold" if k == "ind" else None, color="k")
# couplings: the four largest v3.1 pairs, v3.1 -> v4
names, cen = K4["names"], K4["center_um"]
n31 = K31["names"]
pairs = []
for i, a in enumerate(n31):
    for j, b in enumerate(n31):
        if j > i:
            pairs.append((abs(K31["k"][i][j]), a, b))
for _, a, b in sorted(pairs, reverse=True)[:4]:
    i, j = names.index(a), names.index(b)
    (xa, ya), (xb, yb) = (cen[a], cen[b]) if isinstance(cen, dict) else (cen[i], cen[j])
    kv31 = K31["k"][n31.index(a)][n31.index(b)]
    kv4 = K4["k"][i][j]
    ax.plot([xa, xb], [ya, yb], color="#d35400", lw=1, ls="-.")
    ax.text((xa + xb) / 2, (ya + yb) / 2, f"{a}-{b}\nk {kv31:+.3f} -> {kv4:+.3f}", fontsize=6.5, color="#d35400",
            ha="center", va="center", bbox=dict(fc="w", ec="none", alpha=0.8, pad=0.5))
ax.set_xlim(-20, DIE_W + 20)
ax.set_ylim(-20, DIE_H + 20)
ax.set_aspect("equal")
ax.set_xlabel("x (um)")
ax.set_ylabel("y (um)")
ax.set_title(f"RX-5G v4 floorplan: die {DIE_W:.0f} x {DIE_H:.0f} um = {DIE_W * DIE_H / 1e6:.2f} mm2 "
             f"(v3.1: 2.0 mm2); dashed red = 20 um pad keep-out", fontsize=9)
fig.tight_layout()
fig.savefig(out, dpi=150)
print("wrote", out)
