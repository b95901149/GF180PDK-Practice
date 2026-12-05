#!/usr/bin/env python3
"""Block diagrams and schematics of chapter 6 (RX-5G v3), matplotlib only.

    MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash -c 'cd /mnt/d/cursor/openPDK/docs/rx5g_v3_tutorial && python3 tools/schem_ch6.py'

Writes img/b_system.png, s_mixer_rdeg.png, b_nf_friis.png, b_esd_path.png, s_clamp.png.
Drawing helpers (Sch, save, colours, fonts) are shared with figs_ch6.py (data plots).
Every number printed on a figure is read from data/*.json(l) or taken from PLAN_v3.md.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager, patches  # noqa: E402
import numpy as np  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
IMG = TUT / "img"
DATA = TUT / "data"
IMG.mkdir(exist_ok=True)
for f in ("/mnt/c/Windows/Fonts/msjh.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
    if Path(f).exists():
        font_manager.fontManager.addfont(f)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
        break
plt.rcParams.update({"axes.unicode_minus": False, "font.size": 11})
BLUE, ORANGE, GRAY, RED, K = "#2a6fdb", "#e8833a", "#8a8f98", "#c43c39", "#222222"
GREEN, LBLUE, LRED, LGRAY = "#3a9a5b", "#e6efff", "#fbe4e3", "#f1f2f4"


def jl(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]


def save(fig, name):
    fig.savefig(IMG / name, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", name)


# ---------------------------------------------------------------- block diagram helpers ----------
def B(ax, x, y, w, h, s, ec=K, fc="white", size=11, lw=1.8, ls="-", tc=None):
    ax.add_patch(patches.FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.04,rounding_size=0.12",
                                        ec=ec, fc=fc, lw=lw, ls=ls))
    ax.text(x, y, s, ha="center", va="center", fontsize=size, color=tc or K, linespacing=1.3)


def A(ax, p1, p2, c=K, lw=1.8, ls="-", rad=0.0):
    ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="-|>", color=c, lw=lw, ls=ls,
                                                       connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))


def L(ax, *pts, c=K, lw=1.8, ls="-"):
    x, y = zip(*pts)
    ax.plot(x, y, color=c, lw=lw, ls=ls, solid_capstyle="round")


def T(ax, x, y, s, c=K, ha="center", va="center", size=10.5, **kw):
    ax.text(x, y, s, color=c, ha=ha, va=va, fontsize=size, linespacing=1.35, **kw)


def blank(ax, xl, yl):
    ax.set_xlim(*xl), ax.set_ylim(*yl)
    ax.set_aspect("equal"), ax.axis("off")


# ---------------------------------------------------------------- symbol primitives (from ch5) ---
class Sch:
    def __init__(self, ax):
        self.ax = ax
        ax.set_aspect("equal")
        ax.axis("off")

    def w(self, *pts, c=K, lw=1.6):
        x, y = zip(*pts)
        self.ax.plot(x, y, color=c, lw=lw, solid_capstyle="round")

    def dot(self, x, y, c=K):
        self.ax.plot([x], [y], "o", color=c, ms=4.5)

    def t(self, x, y, s, c=K, ha="center", va="center", size=None, **kw):
        self.ax.text(x, y, s, color=c, ha=ha, va=va, fontsize=size or plt.rcParams["font.size"], **kw)

    def _seg(self, p1, p2):
        (x1, y1), (x2, y2) = p1, p2
        L_ = np.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / L_, (y2 - y1) / L_
        return (x1, y1), (ux, uy), (-uy, ux), (L_ - 1.0) / 2, L_

    def _two(self, p1, p2, pts_local, c):
        o, (ux, uy), (vx, vy), a, L_ = self._seg(p1, p2)
        self.w(p1, (o[0] + ux * a, o[1] + uy * a), c=c)
        self.w((o[0] + ux * (a + 1), o[1] + uy * (a + 1)), p2, c=c)
        for line in pts_local:
            self.w(*[(o[0] + ux * (a + u) + vx * v, o[1] + uy * (a + u) + vy * v) for u, v in line], c=c)

    def res(self, p1, p2, label="", c=K, side=1, lo=0.45, size=None):
        z = [(0, 0)] + [((i + 0.5) / 6, 0.18 * (1 if i % 2 == 0 else -1)) for i in range(6)] + [(1, 0)]
        self._two(p1, p2, [z], c)
        self._label(p1, p2, label, c, side, lo, size)

    def cap(self, p1, p2, label="", c=K, side=1, lo=0.45, size=None):
        self._two(p1, p2, [[(0, 0), (0.42, 0)], [(0.42, -0.3), (0.42, 0.3)], [(0.58, -0.3), (0.58, 0.3)],
                           [(0.58, 0), (1, 0)]], c)
        self._label(p1, p2, label, c, side, lo, size)

    def diode(self, p1, p2, label="", c=K, side=1, lo=0.45, size=None):
        self._two(p1, p2, [[(0, 0), (0.3, 0)], [(0.3, -0.25), (0.3, 0.25), (0.7, 0), (0.3, -0.25)],
                           [(0.7, -0.25), (0.7, 0.25)], [(0.7, 0), (1, 0)]], c)
        self._label(p1, p2, label, c, side, lo, size)

    def _label(self, p1, p2, s, c, side, lo, size=None):
        if not s:
            return
        o, (ux, uy), (vx, vy), a, L_ = self._seg(p1, p2)
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        ha = "left" if vx * side > 0.1 else "right" if vx * side < -0.1 else "center"
        self.t(mx + vx * lo * side, my + vy * lo * side, s, c=c, ha=ha, size=size)

    def nmos(self, x, y, label="", mirror=False, c=K):
        g = -1 if not mirror else 1
        self.w((x, y + 0.5), (x, y - 0.5), c=c, lw=2.4)
        self.w((x + 0.22 * g, y + 0.4), (x + 0.22 * g, y - 0.4), c=c, lw=2.4)
        self.w((x + 0.22 * g, y), (x + 0.7 * g, y), c=c)
        self.w((x, y + 0.4), (x, y + 1), c=c)
        self.w((x, y - 0.4), (x, y - 1), c=c)
        self.ax.annotate("", xy=(x, y - 0.85), xytext=(x, y - 0.5), arrowprops=dict(arrowstyle="-|>", color=c, lw=1.2))
        if label:
            self.t(x - 0.15 * g, y + 0.55, label, c=c, ha="left" if not mirror else "right", size=10)
        return dict(d=(x, y + 1), s=(x, y - 1), g=(x + 0.7 * g, y))

    def gnd(self, x, y, c=K):
        self.w((x, y), (x, y - 0.25), c=c)
        for i, h in enumerate((0.3, 0.19, 0.08)):
            self.w((x - h, y - 0.25 - 0.1 * i), (x + h, y - 0.25 - 0.1 * i), c=c)

    def rail(self, x, y, s, c=K):
        self.w((x - 0.3, y), (x + 0.3, y), c=c, lw=2.2)
        self.t(x, y + 0.28, s, c=c)

    def inv(self, x, y, c=K):
        """Inverter, input at (x, y), output at (x + 1.5, y)."""
        self.w((x, y), (x + 0.1, y), c=c)
        self.ax.add_patch(patches.Polygon([(x + 0.1, y - 0.5), (x + 0.1, y + 0.5), (x + 1.1, y)], closed=True,
                                          ec=c, fc="white", lw=1.6))
        self.ax.add_patch(patches.Circle((x + 1.2, y), 0.1, ec=c, fc="white", lw=1.6))
        self.w((x + 1.3, y), (x + 1.5, y), c=c)
        return (x + 0.55, y)

    def arrow(self, p1, p2, c=K):
        self.ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="-|>", color=c, lw=1.6))


# ================================================================ 1. system block model =========
def fig_system():
    ax_ = plt.figure(figsize=(15.5, 8.6)).add_axes([0, 0, 1, 1])
    ax = ax_
    fig = ax.figure
    blank(ax, (0, 22.4), (0, 12.2))
    # --- legend / title
    T(ax, 0.3, 11.9, "RX-5G v3 接收機區塊模型（3.5 GHz 接收，LO 3.6 GHz，IF 100 MHz）", ha="left", size=14, weight="bold")
    # --- LO chain (top row)
    yl = 9.6
    B(ax, 11.0, yl, 2.0, 1.2, "VCO\n3.6 GHz\n(LT1/LT2 電感)", size=10.5)
    B(ax, 13.9, yl, 1.9, 1.2, "LO 緩衝器", size=10.5)
    B(ax, 16.4, yl, 1.9, 1.2, "LPF\n(諧波濾波)", size=10.5, ec=RED, fc=LRED, tc=RED)
    B(ax, 18.9, yl, 2.0, 1.2, "Wilkinson\n功率分配器", size=10.5, ec=RED, fc=LRED, tc=RED)
    B(ax, 21.3, yl, 1.5, 1.2, "lo1 / lo2\n焊墊", size=10.5, ec=RED, fc=LRED, tc=RED)
    for x1, x2 in ((12.0, 12.95), (14.85, 15.45), (17.35, 17.9), (19.9, 20.55)):
        A(ax, (x1, yl), (x2, yl))
    T(ax, 18.0, 8.55, "v3 佈局改動：LPF 放到緩衝器下方、\nWilkinson 改水平放右下、LO 焊墊 GSGSG 在下緣", c=RED, size=9.5)
    # --- RF chain (middle row)
    yr = 6.0
    B(ax, 1.3, yr, 1.7, 1.2, "RF 焊墊\n3.5 GHz\n(50 Ω)", size=10.5, fc=LGRAY)
    B(ax, 4.2, yr, 2.6, 1.2, "ESD\n二極體 + VDD18 箝位", size=10, ec=RED, fc=LRED, tc=RED)
    B(ax, 7.3, yr, 2.1, 1.2, "LNA\n疊接 + 螺旋電感\n(L_G, L_S, L_D)", size=10)
    B(ax, 11.0, yr, 2.2, 1.2, "Gilbert 混頻器\nR_DEG 200→180 Ω", size=10.5, ec=RED, fc=LRED, tc=RED)
    B(ax, 14.6, yr, 1.9, 1.2, "IF 焊墊\n100 MHz", size=10.5, fc=LGRAY, ec=RED, ls="--")
    for x1, x2 in ((2.15, 2.9), (5.5, 6.25), (8.35, 9.9), (12.1, 13.65)):
        A(ax, (x1, yr), (x2, yr))
    T(ax, 4.0, 6.95, "", size=9)
    A(ax, (11.0, yl - 0.6), (11.0, yr + 0.6), c=BLUE)
    T(ax, 11.25, 7.8, "LO±", c=BLUE, ha="left", size=10)
    T(ax, 15.8, 6.0, "IF 焊墊移到\n右邊緣", c=RED, ha="left", size=9.5)
    # --- bias
    B(ax, 6.6, yl, 4.4, 1.0, "偏壓電路（Bias）", size=10.5, fc=LGRAY)
    A(ax, (6.9, yl - 0.5), (6.9, yr + 0.6), c=GRAY, ls="--")
    L(ax, (8.5, yl - 0.5), (8.5, 8.0), (9.9, 8.0), c=GRAY, ls="--")
    A(ax, (9.9, 8.0), (9.9, yr + 0.6), c=GRAY, ls="--")
    T(ax, 5.0, 8.2, "I_bias → LNA、混頻器\n（虛線 = 偏壓）", c=GRAY, size=9.5)
    # --- info boxes under each RF block (G / NF / IIP3)
    yi = 3.35
    info = [
        (4.2, "ESD + 箝位", ["增益 ~ 0 dB", "焊墊多約 0.2 pF（C_EX 補償）", "v3 新增：VDD18 箝位", "IIP3、NF：不另外量"]),
        (7.3, "LNA", ["電壓增益 23.8 dB", "NF 2.80 dB（SP）", "鎖頻模擬：23.77 dB", "IIP3：未單獨量"]),
        (11.0, "混頻器（含 R_DEG）", ["轉換增益 +1.36 dB (typ)", "（v2：+0.97 dB）", "NF 項 F_m,eq = 2.20", "R_DEG 越小：增益↑ IIP3↓"]),
        (14.6, "整條 RF 鏈（IF 端）", ["CG 25.12 dB (typ)", "IIP3 -9.42 dBm (typ)", "SSB NF 6.85 dB（v2 模擬）", "手算 6.99 dB"]),
    ]
    for x, ttl, lines in info:
        hl = x in (4.2, 11.0)
        B(ax, x, yi, 2.9, 3.1, "", ec=RED if hl else K, fc="white", lw=1.3)
        T(ax, x, yi + 1.2, ttl, c=RED if hl else K, size=10.5, weight="bold")
        for i, s in enumerate(lines):
            T(ax, x, yi + 0.55 - i * 0.58, s, size=9.8, c=K)
        A(ax, (x, yr - 0.6), (x, yi + 1.5), c=GRAY, lw=1.2)
    # --- summary strip
    B(ax, 8.3, 0.75, 16.4, 1.1, "", ec=BLUE, fc=LBLUE, lw=1.6)
    T(ax, 8.3, 0.75,
      "系統（typ 27 °C）：CG 25.12 dB（v2 24.79，目標 >= 25）　IIP3 -9.42 dBm（規格 >= -11）　"
      "SSB NF ~ 6.9 dB　晶粒 2.19 mm²（v2 2.79）", size=10.8, c=K)
    # --- legend
    B(ax, 19.3, 3.6, 4.4, 3.3, "", ec=GRAY, fc="white", lw=1.0)
    T(ax, 19.3, 4.95, "圖例", size=10.5, weight="bold")
    ax.add_patch(patches.Rectangle((17.5, 4.2), 0.55, 0.4, ec=RED, fc=LRED, lw=1.6))
    T(ax, 18.2, 4.4, "v3 改動", ha="left", c=RED, size=10)
    ax.add_patch(patches.Rectangle((17.5, 3.5), 0.55, 0.4, ec=K, fc="white", lw=1.6))
    T(ax, 18.2, 3.7, "沿用 v2", ha="left", size=10)
    L(ax, (17.5, 2.95), (18.05, 2.95), c=GRAY, ls="--")
    T(ax, 18.2, 2.95, "偏壓", ha="left", c=GRAY, size=10)
    L(ax, (17.5, 2.4), (18.05, 2.4), c=BLUE)
    T(ax, 18.2, 2.4, "LO 訊號", ha="left", c=BLUE, size=10)
    save(fig, "b_system.png")


# ================================================================ 3. mixer with R_DEG ===========
def fig_mixer_rdeg():
    nf = json.loads((DATA / "nf_v2.json").read_text())
    gm = nf["inputs"]["gm_rf_S"]
    rows = jl(DATA / "rdeg_sweep.jsonl")
    pick = {(r["rdeg"], r["corner"]): r for r in rows}
    cg200, cg180 = pick[(200.0, "typical")]["cg"], pick[(180.0, "typical")]["cg"]
    ip200, ip180 = pick[(200.0, "typical")]["iip3"], pick[(180.0, "typical")]["iip3"]

    fig = plt.figure(figsize=(14.5, 7.8))
    ax = fig.add_axes([0.0, 0.0, 0.56, 1.0])
    s = Sch(ax)
    ax.set_title("v3 混頻器：尾電流拆成兩半，源極間串 R_DEG", fontsize=13)
    s.rail(2, 9.6, "VDD 3.3 V"), s.rail(4.6, 9.6, "VDD")
    s.res((2, 9.6), (2, 7), "R_L\nppolyf_u_1k", side=-1, lo=0.35)
    s.res((4.6, 9.6), (4.6, 6.5), "R_L", side=1, lo=0.35)
    m1 = s.nmos(1, 5), s.nmos(3, 5, mirror=True), s.nmos(5, 5), s.nmos(7, 5, mirror=True)
    s.w(m1[0]["d"], (1, 7), (7, 7), m1[3]["d"])
    s.w(m1[1]["d"], (3, 6.5), (5, 6.5), m1[2]["d"])
    s.dot(2, 7), s.dot(4.6, 6.5)
    s.t(7.3, 7, "IF+", ha="left"), s.t(5.2, 6.75, "IF-", ha="left", size=10)
    s.t(m1[0]["g"][0] - 0.1, 5, "LO+", ha="right", size=10)
    s.t(m1[1]["g"][0] + 0.05, 5.4, "LO-", ha="left", size=9)
    s.t(m1[2]["g"][0] - 0.05, 4.65, "LO+", ha="right", size=9)
    s.t(m1[3]["g"][0] + 0.1, 5, "LO-", ha="left", size=10)
    s.w(m1[0]["s"], (1, 4), (3, 4), m1[1]["s"]), s.w(m1[2]["s"], (5, 4), (7, 4), m1[3]["s"])
    s.dot(2, 4), s.dot(6, 4)
    s.t(4, 3.3, "LO 開關四顆（電流換向）", size=9, c=GRAY)
    r1 = s.nmos(2, 2, "M_RF1")
    r2 = s.nmos(6, 2, "M_RF2", mirror=True)
    s.w((2, 4), r1["d"]), s.w((6, 4), r2["d"])
    s.t(r1["g"][0] - 0.1, 2, "RF+\n(LNA)", ha="right", size=10)
    s.t(r2["g"][0] + 0.1, 2, "RF-\n(AC 接地)", ha="left", size=10)
    s.res(r1["s"], r2["s"], "", c=RED)
    s.t(4, 1.45, "R_DEG\n200 → 180 Ω", c=RED, size=11.5, weight="bold")
    ma = s.nmos(2, -0.6, "M_TMa", c=RED)
    mb = s.nmos(6, -0.6, "M_TMb", mirror=True, c=RED)
    s.w(r1["s"], ma["d"], c=RED), s.w(r2["s"], mb["d"], c=RED)
    s.gnd(2, ma["s"][1], c=RED), s.gnd(6, mb["s"][1], c=RED)
    s.t(ma["g"][0] - 0.1, -0.6, "V_BT", ha="right", size=10)
    s.t(mb["g"][0] + 0.1, -0.6, "V_BT", ha="left", size=10)
    # differential signal arrow through R_DEG
    ax.annotate("", xy=(4.6, 2.45), xytext=(3.4, 2.45), arrowprops=dict(arrowstyle="<|-|>", color=RED, lw=1.3))
    s.t(4, 2.85, "差動訊號電流", c=RED, size=9)
    s.t(4, -2.7, "直流各走各的尾電流，不經過 R_DEG（不吃電壓餘裕）；\n交流差動訊號流過 R_DEG 形成負回授", c=RED, size=10)
    ax.set_xlim(-1.4, 9.4), ax.set_ylim(-3.4, 10.4)

    # --- right column: text + small plot
    axt = fig.add_axes([0.58, 0.60, 0.41, 0.34])
    axt.axis("off")
    axt.add_patch(patches.FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0.0,rounding_size=0.03", ec=RED, fc=LRED,
                                         lw=1.6, transform=axt.transAxes))
    axt.text(0.04, 0.93, "有效轉導（源極退化）", fontsize=12.5, weight="bold", color=RED, va="top")
    axt.text(0.04, 0.74, r"$g_{m,eff}\ \approx\ \dfrac{g_m}{1+g_m R_{DEG}/2}$", fontsize=17, va="top")
    axt.text(0.04, 0.38,
             "兩顆 M_RF 的源極之間串 R_DEG，差動時每側看到 R_DEG/2。\n"
             f"R_DEG 變小 → g_m,eff 變大 → 增益上升，線性度下降。\n"
             f"板上量測（typ）：200→180 Ω，CG {cg200:.2f}→{cg180:.2f} dB（{cg180 - cg200:+.2f}），\n"
             f"IIP3 {ip200:.2f}→{ip180:.2f} dBm（{ip180 - ip200:+.2f}）。",
             fontsize=10.5, va="top", linespacing=1.5)
    axp = fig.add_axes([0.64, 0.10, 0.33, 0.37])
    r = np.linspace(0, 400, 200)
    axp.plot(r, 1 / (1 + gm * r / 2), color=BLUE, lw=2)
    for rv, c in ((200, GRAY), (180, RED)):
        y = 1 / (1 + gm * rv / 2)
        axp.plot([rv], [y], "o", color=c, ms=8)
    axp.annotate("v2：200 Ω", (200, 1 / (1 + gm * 100)), xytext=(235, 0.72), color=GRAY, fontsize=10,
                 arrowprops=dict(arrowstyle="-", color=GRAY))
    axp.annotate("v3：180 Ω", (180, 1 / (1 + gm * 90)), xytext=(235, 0.86), color=RED, fontsize=10,
                 arrowprops=dict(arrowstyle="-", color=RED))
    axp.set_xlabel("R_DEG (Ω)"), axp.set_ylabel("g_m,eff / g_m")
    axp.set_title(f"g_m = {gm * 1e3:.2f} mS（M_RF，typ）時的回授量", fontsize=10.5)
    axp.grid(alpha=0.3), axp.set_ylim(0, 1.02)
    save(fig, "s_mixer_rdeg.png")


# ================================================================ 4. Friis with image folding ===
def fig_nf_friis():
    nf = json.loads((DATA / "nf_v2.json").read_text())
    inp, it = nf["inputs"], nf["itemized_hand_calc"]
    r = inp["image_ratio_r"]
    FL = 10 ** (inp["lna_nf_sp_dB"] / 10)
    sp = it["mixer_split_F"]
    Fm = sp["pair"] + sp["load"] + sp["lo_quad_at_50pct"]
    Ftot = (1 + r) * FL + Fm
    fig = plt.figure(figsize=(14.5, 8.2))
    ax = fig.add_axes([0.0, 0.56, 1.0, 0.40])
    blank(ax, (0, 16), (0.2, 4.0))
    B(ax, 1.6, 2.5, 2.4, 1.4, "訊號源\n50 Ω, 290 K", fc=LGRAY)
    B(ax, 6.0, 2.5, 3.0, 1.6, f"LNA\nG_L（電壓增益 23.8 dB）\nF_L = {FL:.3f}（2.80 dB）", size=10.5)
    B(ax, 10.6, 2.5, 3.0, 1.6, f"混頻器\nLO 3.6 GHz\nF_m,eq = {Fm:.2f}", size=10.5, ec=RED, fc=LRED, tc=RED)
    B(ax, 14.6, 2.5, 2.0, 1.4, "IF\n100 MHz", fc=LGRAY)
    A(ax, (2.85, 2.5), (4.4, 2.5)), A(ax, (7.5, 2.5), (9.05, 2.5)), A(ax, (12.15, 2.5), (13.55, 2.5))
    T(ax, 3.6, 3.0, "RF 3.5 GHz\n+ 鏡像 3.7 GHz\n的雜訊", size=9.5, c=ORANGE)
    T(ax, 8.3, 3.1, "兩個頻帶\n都過 LNA", size=9.5)
    T(ax, 13.0, 3.15, "都變成\n100 MHz", size=9.5, c=RED)
    T(ax, 8.0, 0.55, "SSB 噪音指數：只有 3.5 GHz 是想收的訊號，3.7 GHz 的雜訊也會摺進 IF，算成額外的雜訊", size=11, c=K)
    # spectrum folding
    axs = fig.add_axes([0.04, 0.06, 0.44, 0.38])
    axs.bar([1], [1], width=0.5, color=BLUE)
    axs.bar([3], [r], width=0.5, color=ORANGE)
    axs.axvline(2, color=GRAY, ls="--")
    axs.text(2.08, 1.55, "LO 3.6 GHz", ha="left", fontsize=10, color=GRAY)
    axs.text(1, 1.04, "訊號 3.5 GHz\n增益 1", ha="center", fontsize=10, color=BLUE)
    axs.text(2.75, r / 2, f"鏡像 3.7 GHz\n增益比 r = {r:.3f}", ha="right", va="center", fontsize=10, color=ORANGE, bbox=dict(fc="white", ec="none", pad=1))
    axs.bar([5], [1], width=0.5, color=BLUE)
    axs.bar([5], [r], width=0.5, bottom=[1], color=ORANGE)
    axs.text(5, 1 + r + 0.04, f"IF 100 MHz\n總雜訊 正比於 1 + r = {1 + r:.3f}", ha="center", fontsize=10)
    axs.annotate("", xy=(4.65, 0.9), xytext=(1.3, 0.9), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.5, ls="--"))
    axs.annotate("", xy=(4.65, 1.25), xytext=(3.35, r * 0.9), arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=1.5, ls="--",
                                                                             connectionstyle="arc3,rad=-0.3"))
    axs.set_xlim(0.3, 5.9), axs.set_ylim(0, 1.95)
    axs.set_xticks([1, 2, 3, 5], ["3.5", "3.6", "3.7", "IF"]), axs.set_xlabel("頻率 (GHz)")
    axs.set_yticks([]), axs.set_title(f"摺疊：鏡像增益比 r = G_img / G_sig = {r:.3f}（{10 * np.log10(r):.2f} dB）", fontsize=11)
    for sp_ in ("top", "right", "left"):
        axs.spines[sp_].set_visible(False)
    # formula box
    axf = fig.add_axes([0.52, 0.04, 0.47, 0.42])
    axf.axis("off")
    axf.add_patch(patches.FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0.0,rounding_size=0.03", ec=BLUE, fc=LBLUE,
                                         lw=1.6, transform=axf.transAxes))
    axf.text(0.04, 0.95, "含鏡像摺疊的 Friis 串級", fontsize=12.5, weight="bold", color=BLUE, va="top")
    axf.text(0.04, 0.82, r"$F_{SSB}\ =\ (1+r)\,F_{LNA}\ +\ F_{m,eq}$", fontsize=18, va="top")
    axf.text(0.04, 0.58,
             f"F_LNA = {FL:.3f}（2.80 dB）\n"
             f"(1 + r)·F_LNA = {1 + r:.3f} × {FL:.3f} = {(1 + r) * FL:.2f}（{10 * np.log10((1 + r) * FL):.2f} dB）\n"
             f"F_m,eq = {sp['pair']:.2f}（RF 對）+ {sp['load']:.2f}（負載 R_L）+ {sp['lo_quad_at_50pct']:.2f}（LO 開關，50 %）= {Fm:.2f}\n"
             f"F_SSB = {Ftot:.2f}（{10 * np.log10(Ftot):.2f} dB），模擬 {nf['sim_nf_ssb_dB']:.2f} dB",
             fontsize=10.5, va="top", linespacing=1.6)
    axf.text(0.04, 0.17,
             "注意：LNA 輸出到混頻器不是 50 Ω 介面，混頻器項要用電壓增益\n"
             f"與等效雜訊折算。若誤用 S21 功率增益，會算出 {nf['simplified_variants_dB']['power_friis_with_S21_and_full_x2_image']:.1f} dB 的離譜值。",
             fontsize=10, va="top", color=RED, linespacing=1.5)
    save(fig, "b_nf_friis.png")


# ================================================================ 6. ESD current path ===========
def fig_esd_path():
    hbm = json.loads((DATA / "clamp_hbm.json").read_text())

    def get(loc, strap, w=2000):
        for d in hbm:
            if d["loc"] == loc and d["strap_w"] == strap and d["wbig"] == w:
                return d
    fig = plt.figure(figsize=(14.5, 8.8))
    ax = fig.add_axes([0.0, 0.38, 1.0, 0.60])
    blank(ax, (0, 16), (0.6, 6.6))
    T(ax, 0.2, 6.3, "HBM 2 kV 事件：電流從 RF 焊墊走到 GND 的完整路徑（正脈衝）", ha="left", size=13.5, weight="bold")
    B(ax, 1.3, 3.6, 1.8, 1.3, "RF 焊墊\n(正脈衝)", fc=LGRAY)
    B(ax, 4.2, 4.6, 2.0, 1.2, "pd2nw 二極體\n100 µm\n(焊墊 → VDD18)", size=10)
    B(ax, 7.4, 4.6, 2.4, 1.2, "Metal4 匯流排\nR_strap\n(寬 2.5 或 20 µm)", size=10, ec=RED, fc=LRED, tc=RED)
    B(ax, 10.9, 4.6, 2.2, 1.2, "VDD18 電源軌", size=10.5, fc=LGRAY)
    B(ax, 13.8, 4.6, 2.4, 1.2, "RC 觸發箝位\nBigFET\n(VDD18 → GND)", size=10, ec=GREEN, fc="#e7f5ec", tc=GREEN)
    B(ax, 13.8, 1.6, 1.6, 0.9, "GND", fc=LGRAY)
    B(ax, 4.2, 1.6, 2.0, 1.2, "nd2ps 二極體\n100 µm\n(GND → 焊墊)", size=10)
    A(ax, (2.2, 3.9), (3.2, 4.45), c=RED, lw=2.4)
    A(ax, (5.2, 4.6), (6.2, 4.6), c=RED, lw=2.4)
    A(ax, (8.6, 4.6), (9.8, 4.6), c=RED, lw=2.4)
    A(ax, (12.0, 4.6), (12.6, 4.6), c=RED, lw=2.4)
    A(ax, (13.8, 3.95), (13.8, 2.05), c=RED, lw=2.4)
    T(ax, 14.3, 3.0, "~1.3 A", c=RED, ha="left", size=11, weight="bold")
    A(ax, (2.2, 3.3), (3.2, 1.9), c=GRAY, lw=1.6, ls="--")
    A(ax, (13.0, 1.6), (5.2, 1.6), c=GRAY, lw=1.6, ls="--")
    T(ax, 9.2, 1.1, "負脈衝：GND → nd2ps → 焊墊（反向走）", c=GRAY, size=10)
    # near / far tap markers
    ax.plot([5.9], [4.6], "v", color=BLUE, ms=11)
    T(ax, 5.9, 5.55, "「近」接點\n箝位緊貼二極體", c=BLUE, size=10)
    ax.plot([12.4], [4.6], "v", color=ORANGE, ms=11)
    T(ax, 11.2, 5.75, "「遠」接點\n箝位在匯流排另一端", c=ORANGE, size=10)
    T(ax, 8.0, 3.2, "電流越大、匯流排 R 越大，二極體端的 VDD18\n電壓抬得越高（I × R_strap）", c=RED, size=10)
    # bottom: four mini cases (W = 2000 um)
    cases = [("遠接點，匯流排 2.5 µm", "far", 2.5), ("遠接點，匯流排 20 µm", "far", 20),
             ("近接點，匯流排 2.5 µm", "near", 2.5), ("近接點，匯流排 20 µm（選用）", "near", 20)]
    nc = [d for d in hbm if d["wbig"] == 0]
    for i, (ttl, loc, strap) in enumerate(cases):
        a = fig.add_axes([0.02 + i * 0.245, 0.01, 0.23, 0.34])
        blank(a, (0, 10), (0, 9))
        d = get(loc, strap)
        sel = loc == "near" and strap == 20
        a.add_patch(patches.FancyBboxPatch((0.1, 0.1), 9.8, 8.8, boxstyle="round,pad=0.0,rounding_size=0.2",
                                           ec=GREEN if sel else GRAY, fc="white", lw=2.2 if sel else 1.2))
        T(a, 5, 8.2, ttl, size=10.5, weight="bold", c=GREEN if sel else K)
        # diode + rail with strap length / width
        sx = 2.0
        ex = 8.2
        a.add_patch(patches.Rectangle((sx, 5.2), 1.4, 0.7, ec=K, fc="white", lw=1.5))
        T(a, sx + 0.7, 6.5, "二極體", size=9.5)
        lw_ = 1.0 if strap < 5 else 4.5
        tapx = sx + 1.4 + (0.6 if loc == "near" else 3.8)
        a.add_patch(patches.Rectangle((sx + 1.4, 5.55 - lw_ / 14), ex - sx - 1.4, lw_ / 7, ec="none", fc=RED if strap < 5 else BLUE))
        T(a, (sx + 1.4 + ex) / 2, 4.6, f"匯流排 {strap:g} µm", size=9.5, c=RED if strap < 5 else BLUE)
        a.add_patch(patches.Rectangle((tapx - 0.45, 3.0), 0.9, 1.0, ec=GREEN, fc="#e7f5ec", lw=1.5))
        T(a, tapx, 3.5, "箝位", size=9, c=GREEN)
        a.plot([tapx, tapx], [4.0, 5.55], color=GREEN, lw=1.6)
        T(a, 5, 2.0, f"二極體端 VDD18 峰值\n{d['vdiode_pk']:.2f} V", size=11.5, weight="bold",
          c=GREEN if d["vdiode_pk"] < 6.5 else RED)
        T(a, 5, 0.85, f"焊墊峰值 {d['vpad_pk']:.2f} V（未加箝位時 {nc[0]['vdiode_pk']:.1f} V）", size=9, c=GRAY)
    save(fig, "b_esd_path.png")


# ================================================================ 7. clamp schematic ============
def fig_clamp():
    fig, ax = plt.subplots(figsize=(13.5, 7.6))
    s = Sch(ax)
    y_rail, y_n, y_gnd = 6.6, 3.8, 1.0
    s.w((0.2, y_rail), (11.9, y_rail), lw=2.6)
    s.t(0.4, y_rail + 0.3, "VDD18", ha="left", weight="bold")
    s.w((0.2, y_gnd), (11.9, y_gnd), lw=2.6)
    s.t(0.4, y_gnd - 0.3, "GND", ha="left", weight="bold")
    # RC
    s.res((1.2, y_rail), (1.2, y_n), "R = 280 kΩ\n(高阻多晶矽)", side=-1, lo=0.3)
    s.dot(1.2, y_n)
    s.cap((1.2, y_n), (1.2, y_gnd), "C = 2.5 pF\n(MIM)", side=-1, lo=0.3)
    s.t(1.45, y_n + 0.3, "n1", ha="left", size=10, c=BLUE)
    # inverter chain
    s.w((1.2, y_n), (2.6, y_n))
    x = 2.6
    for k in range(3):
        s.inv(x, y_n)
        cx = x + 0.55
        s.w((cx, y_n + 0.5), (cx, y_rail), c=GRAY, lw=1.0), s.w((cx, y_n - 0.5), (cx, y_gnd), c=GRAY, lw=1.0)
        s.t(cx, y_n - 0.9, f"INV{k + 1}", size=9.5)
        if k < 2:
            s.w((x + 1.5, y_n), (x + 2.0, y_n))
            x += 2.0
    xo = x + 1.5
    s.w((xo, y_n), (xo + 1.1, y_n)), s.dot(xo + 1.1, y_n)
    s.t(xo + 1.1, y_n + 0.35, "g", size=10, c=BLUE)
    s.t(xo - 2.2, y_n + 1.05, "三級反相器（奇數級）", size=9.5, c=GRAY)
    # BigFET
    bx = xo + 2.3
    m = s.nmos(bx, y_n)
    s.w((xo + 1.1, y_n), m["g"])
    s.w(m["d"], (bx, y_rail)), s.dot(bx, y_rail)
    s.w(m["s"], (bx, y_gnd)), s.dot(bx, y_gnd)
    s.t(bx + 0.4, y_n + 0.95, "BigFET  nfet_03v3", ha="left", size=10.5, c=RED, weight="bold")
    s.t(bx + 0.4, y_n + 0.45, "W = 2000 µm（多指）", ha="left", size=10, c=RED)
    s.t(bx + 0.4, y_n - 0.05, "L = 0.28 µm", ha="left", size=10, c=RED)
    s.t(1.6, 5.35, "τ = R·C ~ 0.7 µs", c=BLUE, ha="left", size=10.5)
    # operation notes
    for x0, ttl, txt, c in ((0.2, "正常上電（斜坡 >= 10 µs）", "n1 跟得上 VDD18 → n1 為高\n→ 三級反相後閘極 g 為低\n→ BigFET 關，只剩 ~nA 漏電", GREEN),
                            (6.6, "ESD 事件（10 ns 快升）", "VDD18 瞬間升高，n1 被 C 拉住仍為低\n→ 三級反相後閘極 g 為高\n→ BigFET 導通，洩放約 1.3 A\n約 0.7 µs 後自動關斷", RED)):
        ax.add_patch(patches.FancyBboxPatch((x0, -2.6), 5.6, 2.4, boxstyle="round,pad=0.05", ec=c, fc="white", lw=1.6))
        s.t(x0 + 2.8, -0.55, ttl, c=c, weight="bold", size=11)
        s.t(x0 + 2.8, -1.55, txt, size=10, linespacing=1.5)
    ax.set_xlim(-1.8, 14.6), ax.set_ylim(-2.8, 7.4)
    save(fig, "s_clamp.png")


def main():
    fig_system()
    fig_mixer_rdeg()
    fig_nf_friis()
    fig_esd_path()
    fig_clamp()


if __name__ == "__main__":
    main()
