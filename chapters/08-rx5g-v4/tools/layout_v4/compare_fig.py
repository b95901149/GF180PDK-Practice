#!/usr/bin/env python3
"""Chapter 8: v3.1 and v4 layouts side by side at the same scale (both rendered by ch7 layout_png.py with the
pixel width proportional to the die width).

    python3 compare_fig.py v31.png 1460x1365 v4.png 1900x1700 out.png
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

a, da, b, db, out = sys.argv[1:6]
(wa, ha), (wb, hb) = [tuple(float(v) for v in d.split("x")) for d in (da, db)]
fig, axs = plt.subplots(1, 2, figsize=(14, 7.2))
for ax, f, w, h, t in ((axs[0], a, wa, ha, "v3.1"), (axs[1], b, wb, hb, "v4")):
    im = mpimg.imread(f)
    s = im.shape[1] * 0.952 / w                    # px per um (layout_png.py fits the die to 95.2 % of the width)
    mx, my = (im.shape[1] / s - w) / 2, (im.shape[0] / s - h) / 2   # centred margin of the render
    ax.imshow(im, extent=(-mx, w + mx, -my, h + my))
    ax.set_xlim(-0.025 * wb, wb * 1.025)           # both panels span the v4 die: same scale
    ax.set_ylim(-0.025 * wb, wb * 1.025)
    ax.set_aspect("equal")
    ax.set_title(f"{t}: {w:.0f} x {h:.0f} um = {w * h / 1e6:.2f} mm2", fontsize=11)
    ax.set_xlabel("um")
fig.suptitle("RX-5G v3.1 (single mixer) vs v4 (I/Q), same scale", fontsize=12)
fig.tight_layout()
fig.savefig(out, dpi=130)
print("wrote", out)
