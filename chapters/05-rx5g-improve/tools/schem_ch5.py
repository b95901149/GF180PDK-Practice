#!/usr/bin/env python3
"""Circuit schematics and principle diagrams of chapter 5 (matplotlib only, no schemdraw needed).

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/schem_ch5.py

Writes img/s_*.png: the mixer before/after (topics 1 and 7), the LNA input with ESD and C_EX (topics 2
and 5), the poly resistor cross-section (topic 1), the I/Q receiver (topic 6) and the spiral
geometry / Q trade-off (inductor optimization). Run from the project folder: the spiral figure uses
the project's spiral model and data/spiral_opt.json.
"""
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager, patches  # noqa: E402
import numpy as np  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
IMG = TUT / "img"
for f in ("/mnt/c/Windows/Fonts/msjh.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
    if Path(f).exists():
        font_manager.fontManager.addfont(f)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
        break
plt.rcParams.update({"axes.unicode_minus": False, "font.size": 11})
BLUE, ORANGE, GRAY, RED, K = "#2a6fdb", "#e8833a", "#8a8f98", "#c43c39", "#222222"


# ---------------------------------------------------------------- symbol primitives -------------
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

    def _seg(self, p1, p2, body):
        """Straight lead p1 -> body -> p2; body(u, v) draws in local coords (u along, v across, length 1)."""
        (x1, y1), (x2, y2) = p1, p2
        L = np.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        a = (L - 1.0) / 2
        return (x1, y1), (ux, uy), (-uy, ux), a, L

    def _two(self, p1, p2, pts_local, c, extra=None):
        o, (ux, uy), (vx, vy), a, L = self._seg(p1, p2, None)
        self.w(p1, (o[0] + ux * a, o[1] + uy * a), c=c)
        self.w((o[0] + ux * (a + 1), o[1] + uy * (a + 1)), p2, c=c)
        for line in pts_local:
            self.w(*[(o[0] + ux * (a + u) + vx * v, o[1] + uy * (a + u) + vy * v) for u, v in line], c=c)

    def res(self, p1, p2, label="", c=K, side=1, lo=0.45):
        z = [(0, 0)] + [((i + 0.5) / 6, 0.18 * (1 if i % 2 == 0 else -1)) for i in range(6)] + [(1, 0)]
        self._two(p1, p2, [z], c)
        self._label(p1, p2, label, c, side, lo)

    def cap(self, p1, p2, label="", c=K, side=1, lo=0.45):
        self._two(p1, p2, [[(0, 0), (0.42, 0)], [(0.42, -0.3), (0.42, 0.3)], [(0.58, -0.3), (0.58, 0.3)],
                           [(0.58, 0), (1, 0)]], c)
        self._label(p1, p2, label, c, side, lo)

    def ind(self, p1, p2, label="", c=K, side=1, lo=0.45):
        th = np.linspace(np.pi, 0, 20)
        arcs = []
        for i in range(4):
            arcs.append([(0.125 + 0.25 * i + 0.125 * np.cos(q), 0.16 * np.sin(q)) for q in th])
        self._two(p1, p2, arcs, c)
        self._label(p1, p2, label, c, side, lo)

    def diode(self, p1, p2, label="", c=K, side=1, lo=0.45):
        """Anode p1, cathode p2."""
        self._two(p1, p2, [[(0, 0), (0.3, 0)], [(0.3, -0.25), (0.3, 0.25), (0.7, 0), (0.3, -0.25)],
                           [(0.7, -0.25), (0.7, 0.25)], [(0.7, 0), (1, 0)]], c)
        self._label(p1, p2, label, c, side, lo)

    def _label(self, p1, p2, s, c, side, lo):
        if not s:
            return
        o, (ux, uy), (vx, vy), a, L = self._seg(p1, p2, None)
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        ha = "left" if vx * side > 0.1 else "right" if vx * side < -0.1 else "center"
        self.t(mx + vx * lo * side, my + vy * lo * side, s, c=c, ha=ha)

    def nmos(self, x, y, label="", mirror=False, c=K):
        """Channel at x; drain (x, y+1), source (x, y-1), gate lead end (x -/+ 0.7, y)."""
        g = -1 if not mirror else 1
        self.w((x, y + 0.5), (x, y - 0.5), c=c, lw=2.4)
        self.w((x + 0.22 * g, y + 0.4), (x + 0.22 * g, y - 0.4), c=c, lw=2.4)
        self.w((x + 0.22 * g, y), (x + 0.7 * g, y), c=c)
        self.w((x, y + 0.4), (x, y + 1), c=c)
        self.w((x, y - 0.4), (x, y - 1), c=c)
        self.ax.annotate("", xy=(x, y - 0.85), xytext=(x, y - 0.5),
                         arrowprops=dict(arrowstyle="-|>", color=c, lw=1.2))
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

    def box(self, x, y, wd, ht, s, c=K, fc="white", size=None):
        self.ax.add_patch(patches.FancyBboxPatch((x - wd / 2, y - ht / 2), wd, ht, boxstyle="round,pad=0.05",
                                                 ec=c, fc=fc, lw=1.6))
        self.t(x, y, s, c=c, size=size)

    def arrow(self, p1, p2, c=K):
        self.ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="-|>", color=c, lw=1.6))


def save(fig, name):
    fig.savefig(IMG / name, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


# ---------------------------------------------------------------- Gilbert mixer before / after --
def mixer(ax, after):
    s = Sch(ax)
    hl = RED if after else K
    ax.set_title("改善後（v2）" if after else "第四章原始設計", fontsize=13)
    # loads
    s.rail(2, 9.6, "VDD 3.3 V")
    s.rail(4.6, 9.6, "VDD")
    s.res((2, 9.6), (2, 7), "R_L\n" + ("ppolyf_u_1k" if after else "ppolyf_s"), c=hl, side=-1, lo=0.35)
    s.res((4.6, 9.6), (4.6, 6.5), "R_L", c=hl, side=1, lo=0.35)
    # LO quad
    m1 = s.nmos(1, 5, "")
    m2 = s.nmos(3, 5, "", mirror=True)
    m3 = s.nmos(5, 5, "")
    m4 = s.nmos(7, 5, "", mirror=True)
    s.w(m1["d"], (1, 7), (7, 7), m4["d"])
    s.w(m2["d"], (3, 6.5), (5, 6.5), m3["d"])
    s.dot(2, 7), s.dot(4.6, 6.5)
    s.t(7.3, 7, "IF+", ha="left"), s.t(5.2, 6.75, "IF-", ha="left", size=10)
    s.t(m1["g"][0] - 0.1, 5, "LO+", ha="right", size=10)
    s.t(m2["g"][0] + 0.05, 5.4, "LO-", ha="left", size=9)
    s.t(m3["g"][0] - 0.05, 4.65, "LO+", ha="right", size=9)
    s.t(m4["g"][0] + 0.1, 5, "LO-", ha="left", size=10)
    s.w(m1["s"], (1, 4), (3, 4), m2["s"])
    s.w(m3["s"], (5, 4), (7, 4), m4["s"])
    s.dot(2, 4), s.dot(6, 4)
    s.t(4, 3.3, "LO 開關四顆", size=9, c=GRAY)
    # RF pair
    r1 = s.nmos(2, 2, "M_RF1")
    r2 = s.nmos(6, 2, "M_RF2", mirror=True)
    s.w((2, 4), r1["d"]), s.w((6, 4), r2["d"])
    s.t(r1["g"][0] - 0.1, 2, "RF\n(LNA)", ha="right", size=10)
    s.t(r2["g"][0] + 0.1, 2, "AC 接地", ha="left", size=10)
    if not after:
        s.w(r1["s"], (2, 0.6), (6, 0.6), r2["s"])
        s.dot(4, 0.6)
        mt = s.nmos(4, -0.6, "M_TM")
        s.w((4, 0.6), mt["d"])
        s.t(mt["g"][0] - 0.1, -0.6, "V_BT", ha="right", size=10)
        s.gnd(4, mt["s"][1])
        s.t(4, -2.6, "兩個源極直接相接：gm 全部用上，線性度受限", size=10)
    else:
        s.res(r1["s"], r2["s"], "", c=RED)
        s.t(4, 1.45, "R_DEG 200 Ω", c=RED, size=10)
        ma = s.nmos(2, -0.6, "M_TMa", c=RED)
        mb = s.nmos(6, -0.6, "M_TMb", mirror=True, c=RED)
        s.w(r1["s"], ma["d"], c=RED), s.w(r2["s"], mb["d"], c=RED)
        s.gnd(2, ma["s"][1], c=RED), s.gnd(6, mb["s"][1], c=RED)
        s.t(ma["g"][0] - 0.1, -0.6, "V_BT", ha="right", size=10)
        s.t(mb["g"][0] + 0.1, -0.6, "V_BT", ha="left", size=10)
        s.t(4, -2.6, "尾電流拆兩半、源極間串 R_DEG：差動訊號經過 R_DEG，\n直流不經過（不吃電壓餘裕）", c=RED, size=10)
    ax.set_xlim(-1.2, 9.2), ax.set_ylim(-3.2, 10.3)


fig, axs = plt.subplots(1, 2, figsize=(12, 7.6))
mixer(axs[0], False)
mixer(axs[1], True)
save(fig, "s_mixer.png")


# ---------------------------------------------------------------- LNA input with ESD and C_EX ---
fig, ax = plt.subplots(figsize=(11, 6.2))
s = Sch(ax)
ax.add_patch(patches.Rectangle((-2.2, 2.6), 0.8, 0.8, ec=K, fc="#d9d9d9", lw=1.6))
s.t(-1.8, 2.2, "RF 焊墊", size=10)
s.w((-1.4, 3), (1.2, 3)), s.dot(1.2, 3)
s.diode((1.2, 3), (1.2, 5), "D_ESDP\npd2nw\n100×1 µm", c=RED, side=1)
s.rail(1.2, 5, "VDD18")
s.diode((1.2, 1), (1.2, 3), "D_ESDN\nnd2ps\n100×1 µm", c=RED, side=1)
s.gnd(1.2, 1)
s.cap((1.2, 3), (2.8, 3), "C_IN", side=1, lo=0.5)
s.ind((2.8, 3), (5.0, 3), "L_G（螺旋）", c=BLUE, side=1, lo=0.45)
s.dot(5.0, 3)
m1 = s.nmos(6.0, 3, "M1")
s.w((5.0, 3), m1["g"])
s.w((5.0, 3), (5.0, 2.4))
s.cap((5.0, 2.4), (5.0, 1.2), "C_EX", c=RED, side=-1, lo=0.4)
s.w((5.0, 1.2), (6.0, 1.2)), s.w(m1["s"], (6.0, 1.2)), s.dot(6.0, 1.2)
s.ind((6.0, 1.2), (6.0, -0.6), "L_S（螺旋）", c=BLUE, side=1, lo=0.4)
s.gnd(6.0, -0.6)
m2 = s.nmos(6.0, 5, "M2（疊接）")
s.w(m1["d"], m2["d"] if False else (6.0, 4))
s.w(m2["g"], (5.0, 5)), s.t(4.95, 5, "VDD18", ha="right", size=10)
s.dot(6.0, 6)
s.ind((6.0, 8.2), (6.0, 6), "L_D（螺旋）", c=BLUE, side=-1, lo=0.4)
s.rail(6.0, 8.2, "VDD18")
s.w((6.0, 6), (7.4, 6)), s.dot(7.4, 6)
s.cap((7.4, 6), (7.4, 4.4), "C_D", side=1, lo=0.4)
s.gnd(7.4, 4.4)
s.cap((7.4, 6), (9.2, 6), "C_C", side=1, lo=0.5)
s.t(9.35, 6, "到混頻器", ha="left", size=10)
s.t(0.4, -0.6, "正 ESD 脈衝：經 D_ESDP 洩到 VDD18\n負 ESD 脈衝：經 D_ESDN 從 GND 拉上來", c=RED, size=10)
s.t(3.5, -1.9, "紅色：第五章新增 / 修改   藍色：最佳化過的螺旋電感", size=10)
s.t(2.0, 6.4, "二極體電容約 0.2 pF 掛在焊墊上，\n匹配往高頻移 → 加大 C_EX 拉回", c=RED, size=10)
ax.set_xlim(-2.6, 11), ax.set_ylim(-2.4, 9)
save(fig, "s_lna_esd.png")


# ---------------------------------------------------------------- poly resistor cross-section ---
fig, axs = plt.subplots(1, 2, figsize=(12, 3.0))
for ax, sil in zip(axs, (True, False)):
    ax.set_aspect("equal"), ax.axis("off")
    ax.add_patch(patches.Rectangle((0, 0), 10, 1.0, fc="#cfd8e3", ec="none"))          # field oxide
    ax.text(9.8, 0.5, "場氧化層 (STI)", ha="right", va="center", fontsize=9)
    ax.add_patch(patches.Rectangle((1, 1.0), 8, 0.8, fc="#f2c18d", ec=K))               # poly
    ax.text(5, 1.4, "P+ 多晶矽（約 1 kΩ/sq）", ha="center", va="center", fontsize=10)
    if sil:
        ax.add_patch(patches.Rectangle((1, 1.8), 8, 0.25, fc="#555555", ec=K))
        ax.annotate("", xy=(8.2, 1.93), xytext=(1.8, 1.93), arrowprops=dict(arrowstyle="-|>", color=RED, lw=2))
        ax.text(5, 3.2, "整條都是矽化物（CoSi2 / TiSi2）→ 電流走矽化物", ha="center", fontsize=10, color=RED)
        ax.set_title("ppolyf_s：矽化多晶矽，7.3 Ω/sq（ss 15 / ff 1 Ω/sq）", fontsize=12)
    else:
        for x0 in (1, 8.0):
            ax.add_patch(patches.Rectangle((x0, 1.8), 1.0, 0.25, fc="#555555", ec=K))
        ax.add_patch(patches.Rectangle((2.0, 1.8), 6.0, 0.35, fc="#9ccf9c", ec=K))
        ax.text(5, 1.97, "SAB 矽化阻擋層", ha="center", va="center", fontsize=9)
        ax.annotate("", xy=(7.6, 1.25), xytext=(2.4, 1.25), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=2))
        ax.text(5, 3.2, "只有接觸窗下有矽化物 → 電流走多晶矽本體", ha="center", fontsize=10, color=BLUE)
        ax.set_title("ppolyf_u_1k：非矽化高阻多晶矽，1000 Ω/sq（±20%）", fontsize=12)
    for x0 in (1.3, 8.3):
        ax.add_patch(patches.Rectangle((x0, 2.05 if sil else 2.05), 0.4, 0.9, fc="#a0a0a0", ec=K))
    ax.set_xlim(-0.2, 10.2), ax.set_ylim(-0.2, 3.6)
fig.text(0.5, 0.02, "矽化物的片電阻小、對製程變異非常敏感（2 倍以上）；非矽化高阻多晶矽變異只有 ±20%，"
         "適合需要準確阻值的負載電阻", ha="center", fontsize=10)
save(fig, "s_poly.png")


# ---------------------------------------------------------------- I/Q receiver -----------------
fig = plt.figure(figsize=(12, 4.8))
ax = fig.add_axes([0.0, 0.0, 0.62, 1.0])
s = Sch(ax)
s.box(0.5, 2, 1.0, 0.8, "LNA")
s.arrow((-0.6, 2), (0.0, 2)), s.t(-0.65, 2, "RF", ha="right")
s.w((1.0, 2), (1.6, 2)), s.dot(1.6, 2)
s.w((1.6, 2), (1.6, 3.4)), s.w((1.6, 2), (1.6, 0.6))
for y, nm, lo in ((3.4, "混頻器 I", "LO: cos ωt"), (0.6, "混頻器 Q", "LO: sin ωt")):
    s.arrow((1.6, y), (2.3, y))
    ax.add_patch(patches.Circle((2.75, y), 0.45, ec=K, fc="white", lw=1.6))
    s.t(2.75, y, "×", size=16)
    s.t(2.75, y + (0.75 if y > 2 else -0.75), nm, size=10)
    s.arrow((2.75, 2.3 if y > 2 else 1.7), (2.75, y - 0.45 if y > 2 else y + 0.45))
    s.arrow((3.2, y), (4.2, y))
    s.t(3.7, y + 0.25, "I(t)" if y > 2 else "Q(t)", size=10)
s.box(2.75, 2.0, 1.3, 0.55, "VCO 0°/90°", size=10)
s.box(5.2, 2.0, 1.9, 3.4, "IF 合成\nz = I + jQ\n（多相濾波器\n或數位 Hilbert）", size=10)
s.arrow((6.15, 2), (6.9, 2)), s.t(6.95, 2, "IF", ha="left")
ax.set_xlim(-1.3, 7.6), ax.set_ylim(-0.6, 4.6)
ax2 = fig.add_axes([0.68, 0.18, 0.3, 0.68])
for f, h, c, nm in ((1, 1.0, BLUE, "想要的訊號"), (-1, 0.05, RED, "鏡像（被抑制）")):
    ax2.annotate("", xy=(f, h), xytext=(f, 0), arrowprops=dict(arrowstyle="-|>", color=c, lw=2.5))
    ax2.text(f, h + 0.06, nm, ha="center", color=c, fontsize=10)
ax2.annotate("", xy=(1.18, 0.9), xytext=(1.18, 0), arrowprops=dict(arrowstyle="-|>", color=RED, lw=1, ls="--", alpha=0.4))
ax2.text(1.25, 0.45, "單一混頻器：\n鏡像疊在\n同一頻率", color=RED, fontsize=9, alpha=0.7)
ax2.axhline(0, color=K, lw=1)
ax2.set_xlim(-2, 2), ax2.set_ylim(0, 1.3)
ax2.set_xticks([-1, 0, 1], ["-f_IF", "0", "+f_IF"]), ax2.set_yticks([])
for sp in ("top", "right", "left"):
    ax2.spines[sp].set_visible(False)
ax2.set_title("複數 IF 頻譜：兩者落在正負兩邊", fontsize=11)
save(fig, "s_iq.png")


# ---------------------------------------------------------------- spiral geometry / Q trade-off -
def spiral_path(n, w, s, dout):
    """Centre line of a square spiral, outside in, quarter turns of decreasing length."""
    p = w + s
    pts = [(-dout / 2 + w / 2, -dout / 2 + w / 2)]
    x, y = pts[0]
    L = dout - w
    dirs = [(0, 1), (1, 0), (0, -1), (-1, 0)]
    for k in range(int(round(n * 4))):
        dx, dy = dirs[k % 4]
        seg = L if k == 0 else L - p * ((k - 1) // 2)
        x, y = x + dx * seg, y + dy * seg
        pts.append((x, y))
    return pts


rows = json.loads((TUT / "data" / "spiral_opt.json").read_text())
fig = plt.figure(figsize=(13, 5.2))
for i, (tag, g) in enumerate((("原本", rows["LS"]["old"]), ("最佳化後", rows["LS"]["new"]))):
    ax = fig.add_axes([0.02 + i * 0.25, 0.08, 0.23, 0.8])
    ax.set_aspect("equal"), ax.axis("off")
    pts = spiral_path(g["n"], g["w"], g["s"], g["dout"])
    x, y = zip(*pts)
    ax.plot(x, y, color=ORANGE if i else GRAY, lw=g["w"] * 0.55, solid_capstyle="butt", solid_joinstyle="miter")
    lim = 0.62 * 140
    ax.set_xlim(-lim, lim), ax.set_ylim(-lim, lim)
    ax.set_title(f"L_S {tag}\nn={g['n']} w={g['w']} µm s={g['s']} µm\ndout={g['dout']:.1f} µm  Q={g['q']:.2f}",
                 fontsize=11)
ax = fig.add_axes([0.56, 0.14, 0.42, 0.72])
try:
    sys.path.insert(0, os.getcwd())
    from spiral import solve_dout  # noqa: E402
    L0 = rows["LS"]["L_nH"]
    for n, c in ((1.5, GRAY), (2.5, ORANGE)):
        ws, qs = [], []
        for w in range(6, 22, 2):
            try:
                sp = solve_dout("ls", L0, n, w, 2, 3.5e9)
            except Exception:
                continue
            if sp.data["din"] < 0.3 * sp.dout:
                continue
            ws.append(w), qs.append(sp.q(3.5e9))
        ax.plot(ws, qs, "o-", color=c, label=f"n = {n} 圈")
    ax.plot([rows["LS"]["old"]["w"]], [rows["LS"]["old"]["q"]], "s", color=K, ms=9, mfc="none", label="原本")
    ax.plot([rows["LS"]["new"]["w"]], [rows["LS"]["new"]["q"]], "*", color=RED, ms=14, label="選定")
    ax.set_xlabel("線寬 w (µm)，L 固定（dout 自動求解）")
    ax.set_ylabel("Q @ 3.5 GHz")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower right")
    ax.set_title(f"L_S = {L0:.2f} nH：加寬降低串聯電阻，但面積/電容變大", fontsize=11)
except ImportError:
    ax.text(0.5, 0.5, "run from the project folder", ha="center")
save(fig, "s_spiral.png")
