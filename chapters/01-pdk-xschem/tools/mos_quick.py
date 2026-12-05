#!/usr/bin/env python3
"""快速查 GF180 MOSFET 的小訊號參數（用 ngspice + PDK 模型，不用畫電路圖）。

做兩件事：
  1. 工作點（op）：給定 W、L、nf、VGS、VDS，印出 Id、Vth、Vdsat、gm、gds、gm/Id、本質增益 gm/gds、Cgg、
     以及用 AC 模擬求出的 fT（短路電流增益 |h21| = 1 的頻率，和量測定義相同）。
  2. 掃描（--sweep）：VGS 從 0 掃到 VDD，畫出 Id–VGS、gm/Id、fT 三張圖，存成 PNG。

PMOS 一樣用正的 VGS、VDS 輸入（程式會自動把極性反過來），報表裡的數值都是「大小」。

用法：
  python3 mos_quick.py nfet_03v3 --w 10u --l 0.28u --vgs 0.9 --vds 1.65
  python3 mos_quick.py pfet_03v3 --w 20u --l 0.5u --vgs 1.2 --vds 1.65 --corner ss
  python3 mos_quick.py nfet_03v3 --w 10u --l 0.28u --vds 1.65 --sweep --png out.png
"""
from __future__ import annotations

import argparse
import math
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

PDK_ROOT = os.environ.get("PDK_ROOT", "/root/.ciel")
PDK = os.environ.get("PDK", "gf180mcuD")
MODELS = f"{PDK_ROOT}/{PDK}/libs.tech/ngspice"
VDD_OF = {"03v3": 3.3, "05v0": 5.0, "06v0": 6.0}
SI = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6, "g": 1e9}


def val(s: str) -> float:
    m = re.fullmatch(r"([-+0-9.eE]+)(meg|[fpnumkg])?", s.strip().lower())
    if not m:
        raise argparse.ArgumentTypeError(f"看不懂的數值：{s}")
    return float(m.group(1)) * SI.get(m.group(2) or "", 1)


def eng(x: float, unit: str) -> str:
    if x == 0 or not math.isfinite(x):
        return f"{x:g} {unit}"
    for p, s in ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p"), (1e-15, "f"), (1e-18, "a")):
        if abs(x) >= p:
            return f"{x / p:.4g} {s}{unit}"
    return f"{x:.3g} {unit}"


def dispw(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def header(dev: str, corner: str) -> str:
    return (f"* mos_quick {dev}\n.include {MODELS}/design.ngspice\n"
            f".lib {MODELS}/sm141064.ngspice {corner}\n")


def run(net: str) -> str:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "q.cir"
        p.write_text(net)
        r = subprocess.run(["ngspice", "-b", str(p)], capture_output=True, text=True, cwd=td)
        out = r.stdout + r.stderr
        if "error" in out.lower() and "RESULT" not in out:
            sys.exit("ngspice 執行失敗：\n" + out[-2000:])
        return out


def op_point(a) -> dict:
    s = -1 if a.dev.startswith("p") else 1
    inst = f"Xm1 d g 0 0 {a.dev} w={a.w} l={a.l} nf={a.nf} m={a.m}"
    m0 = "@m.xm1.m0"
    net = header(a.dev, a.corner) + f"""{inst}
vg g 0 dc {s * a.vgs} ac 1
vd d 0 dc {s * a.vds}
.control
op
echo RESULT id {m0}[id]
print {m0}[id] {m0}[vth] {m0}[vdsat] {m0}[gm] {m0}[gds] {m0}[gmbs] {m0}[cgg] {m0}[cgs] {m0}[cgd] {m0}[cgso] {m0}[cgdo]
ac dec 20 1e6 1e12
let h21 = mag(i(vd)/i(vg))
meas ac ft when h21=1
.endc
.end
"""
    out = run(net)
    res = {}
    for key in ("id", "vth", "vdsat", "gm", "gds", "gmbs", "cgg", "cgs", "cgd", "cgso", "cgdo"):
        m = re.search(rf"@m\.xm1\.m0\[{key}\]\s*=\s*([-+0-9.eE]+)", out)
        res[key] = abs(float(m.group(1))) if m else float("nan")
    m = re.search(r"^ft\s*=\s*([-+0-9.eE]+)", out, re.M)
    res["ft"] = float(m.group(1)) if m else float("nan")
    return res


def report(a, r):
    print(f"\n元件 {a.dev}   W={eng(a.w, 'm')}  L={eng(a.l, 'm')}  nf={a.nf}  m={a.m}   corner={a.corner}")
    print(f"偏壓 |VGS|={a.vgs:g} V  |VDS|={a.vds:g} V  （源極、基極接地）\n")
    vov = a.vgs - r["vth"]
    cgs, cgd = r["cgs"] + r["cgso"], r["cgd"] + r["cgdo"]
    cgt = r["cgg"] + r["cgso"] + r["cgdo"]
    region = "飽和區（VDS > Vdsat）" if a.vds > r["vdsat"] else "線性區（VDS < Vdsat），當放大器用要再加大 VDS"
    if vov < 0:
        region = "次臨界區（VGS < Vth），電流很小"
    rows = [
        ("汲極電流 Id", eng(r["id"], "A"), "直流偏壓電流"),
        ("臨界電壓 Vth", eng(r["vth"], "V"), "含基體效應與短通道效應"),
        ("過驅電壓 VGS−Vth", eng(vov, "V"), "類比電路常用 0.1–0.3 V"),
        ("飽和電壓 Vdsat", eng(r["vdsat"], "V"), region),
        ("轉導 gm", eng(r["gm"], "S"), "VGS 變 1 V 時 Id 變多少"),
        ("輸出電導 gds", eng(r["gds"], "S"), f"輸出電阻 ro = 1/gds = {eng(1 / r['gds'], 'Ω')}"),
        ("基體轉導 gmb", eng(r["gmbs"], "S"), "源極不接地時才重要"),
        ("gm/Id", f"{r['gm'] / r['id']:.2f} 1/V", "越大越省電；強反轉約 5–10、弱反轉可到 20+"),
        ("本質增益 gm/gds", f"{r['gm'] / r['gds']:.1f}（{20 * math.log10(r['gm'] / r['gds']):.1f} dB）", "單顆電晶體最多能放大幾倍"),
        ("Cgs（含 overlap）", eng(cgs, "F"), f"本質 {eng(r['cgs'], 'F')} + 重疊 {eng(r['cgso'], 'F')}"),
        ("Cgd（含 overlap）", eng(cgd, "F"), "米勒電容，影響增益頻寬與反向隔離"),
        ("閘極總電容 Cgg", eng(cgt, "F"), "本質 Cgg + 兩側重疊電容；決定輸入阻抗"),
        ("fT（估算 gm/2πCgg）", eng(r["gm"] / (2 * math.pi * cgt), "Hz"), "手算公式"),
        ("fT（AC 模擬 |h21|=1）", eng(r["ft"], "Hz"), "與量測定義相同；不含佈局寄生，實際會更低"),
    ]
    w = max(dispw(x[0]) for x in rows)
    for k, v, note in rows:
        print(f"  {k}{' ' * (w - dispw(k))}  {' ' * (16 - dispw(v))}{v}   {note}")


def sweep(a):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    s = -1 if a.dev.startswith("p") else 1
    vmax = a.vmax or next((v for k, v in VDD_OF.items() if k in a.dev), 3.3)
    m0 = "@m.xm1.m0"
    net = header(a.dev, a.corner) + f"""Xm1 d g 0 0 {a.dev} w={a.w} l={a.l} nf={a.nf} m={a.m}
vg g 0 0
vd d 0 {s * a.vds}
.control
save {m0}[id] {m0}[gm] {m0}[gds] {m0}[cgg] {m0}[cgso] {m0}[cgdo]
dc vg 0 {s * vmax} {s * 0.01}
let ctot = {m0}[cgg] + {m0}[cgso] + {m0}[cgdo]
wrdata sweep.txt {m0}[id] {m0}[gm] {m0}[gds] ctot
.endc
.end
"""
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "s.cir"
        p.write_text(net)
        subprocess.run(["ngspice", "-b", str(p)], capture_output=True, cwd=td)
        d = np.loadtxt(Path(td) / "sweep.txt")
    vg, idd, gm, gds, cgg = abs(d[:, 0]), abs(d[:, 1]), abs(d[:, 3]), abs(d[:, 5]), abs(d[:, 7])
    ft = gm / (2 * np.pi * cgg)
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.4))
    title = f"{a.dev}  W={eng(a.w, 'm')} L={eng(a.l, 'm')} nf={a.nf}  |VDS|={a.vds:g} V  ({a.corner})"
    ax[0].semilogy(vg, idd * 1e3, lw=2)
    ax[0].set(xlabel="|VGS| (V)", ylabel="|Id| (mA)", title="Id - VGS (log)")
    ax[1].plot(vg, gm / idd, lw=2, color="C1")
    ax[1].set(xlabel="|VGS| (V)", ylabel="gm/Id (1/V)", title="gm/Id", ylim=(0, None))
    ok = idd * 1e3 > 1e-3
    ax[2].plot(idd[ok] * 1e3, ft[ok] / 1e9, lw=2, color="C2")
    ax[2].set(xlabel="|Id| (mA)", ylabel="fT (GHz)", title="fT = gm / (2 pi Cgg,total) vs Id", xscale="log")
    for x in ax:
        x.grid(True, which="both", alpha=.35)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(a.png, dpi=110)
    k = int(np.argmax(ft))
    print(f"已存圖：{a.png}")
    print(f"峰值 fT ≈ {ft[k] / 1e9:.1f} GHz（|VGS|={vg[k]:.2f} V, Id={idd[k] * 1e3:.3f} mA）")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dev", help="元件名稱，例如 nfet_03v3、pfet_03v3、nfet_06v0（用 pdk_catalog.py find 查）")
    ap.add_argument("--w", type=val, default=val("10u"), help="總閘極寬度（預設 10u）")
    ap.add_argument("--l", type=val, default=val("0.28u"), help="閘極長度（預設 0.28u）")
    ap.add_argument("--nf", type=int, default=1, help="finger 數（W 會平均分給每根 finger）")
    ap.add_argument("--m", type=int, default=1, help="並聯顆數")
    ap.add_argument("--vgs", type=float, default=0.9, help="|VGS|（V）")
    ap.add_argument("--vds", type=float, default=1.65, help="|VDS|（V）")
    ap.add_argument("--corner", default="typical", choices=["typical", "ff", "ss", "fs", "sf"])
    ap.add_argument("--sweep", action="store_true", help="掃 VGS 並畫 Id、gm/Id、fT 圖")
    ap.add_argument("--vmax", type=float, default=0, help="掃描上限（預設依元件額定電壓）")
    ap.add_argument("--png", default="mos_sweep.png")
    a = ap.parse_args()
    if not re.match(r"^[np]fet_", a.dev):
        sys.exit("mos_quick.py 只支援 nfet_* / pfet_*；其他元件請用 Xschem 測試電路")
    if a.sweep:
        sweep(a)
    else:
        report(a, op_point(a))


if __name__ == "__main__":
    main()
