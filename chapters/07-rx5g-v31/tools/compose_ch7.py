"""Chapter 7: side-by-side v3 / v3.1 layout figures (same um-per-pixel in each pair)."""
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in ("/mnt/c/Windows/Fonts/msjh.ttc",):
    if Path(f).exists():
        font_manager.fontManager.addfont(f)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
W = Path(sys.argv[1]); IMG = Path(__file__).resolve().parents[1] / "img"

def pair(a, b, ta, tb, out, wr=None):
    import numpy as np
    ia, ib = plt.imread(W / a)[..., :3], plt.imread(W / b)[..., :3]
    h = max(ia.shape[0], ib.shape[0]); gap = 40

    def pad(im):  # same um per pixel: pad, never rescale
        p = np.ones((h, im.shape[1], 3)); p[h - im.shape[0]:, :, :] = im; return p
    img = np.concatenate([pad(ia), np.ones((h, gap, 3)), pad(ib)], axis=1)
    fig = plt.figure(figsize=(img.shape[1] / 110, h / 110 + 0.6))
    ax = fig.add_axes([0, 0, 1, h / (h + 66)]); ax.imshow(img); ax.axis("off")
    fig.text(ia.shape[1] / 2 / img.shape[1], 0.985, ta, ha="center", va="top", fontsize=12)
    fig.text((ia.shape[1] + gap + ib.shape[1] / 2) / img.shape[1], 0.985, tb, ha="center", va="top", fontsize=12)
    fig.savefig(IMG / out, dpi=110); print("wrote", out)


pair("chip_v3.png", "chip_v31.png", "v3：1460 × 1500 µm = 2.19 mm²", "v3.1：1460 × 1365 µm = 1.993 mm²（比例相差約 3%）", "l_chip_v3_v31.png")
pair("top_v3.png", "top_v31.png", "v3：上排焊墊在 y = 1440", "v3.1：下移 135 µm，vdd18／gnd_t1 移到 decap 右側", "l_top_v3_v31.png")
