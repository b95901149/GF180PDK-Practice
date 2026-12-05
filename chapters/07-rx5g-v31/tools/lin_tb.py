#!/usr/bin/env python3
"""Topic 7: fast linearity test bench - LNA + mixer + bias with an ideal differential LO.

    cd /root/rx5g_ch7/projects/rx5g_student
    python3 <tutorial>/tools/lin_tb.py NAME [rdeg=OHM] [rsh=OHM] [lo=VPK] [corner=typical] [temp=27]

  rdeg  mixer RF-pair source degeneration: the tail source is split into two halves (one per side,
        same total current, no DC drop) and a resistor rdeg connects the two sources. Differential
        gm becomes gm / (1 + gm * rdeg / 2).
  rsh   resistor from lnaout to the mixer RF common-mode node (AC ground): lowers the LNA gain.

No VCO / buffer / routes: the full chain is far slower, and this bench is for comparing options.
One tone at -40 dBm gives the conversion gain; two tones (3.500 / 3.540 GHz) at three input powers
give IM3. The IIP3 uses only the lower IM3 product and the slope is printed: it must be close to 3
(chapter 4, step 11.1). Appends one JSON line to <tutorial>/data/lin_tb.jsonl.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, os.getcwd())
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import design as D  # noqa: E402
import dsp  # noqa: E402
import sim  # noqa: E402
import system as S  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
F1, F2 = 3.500e9, 3.540e9
NAME = sys.argv[1]
OPT = dict(a.split("=") for a in sys.argv[2:])
RDEG = float(OPT.get("rdeg", 0))
RSH = float(OPT.get("rsh", 0))
LOPK = float(OPT.get("lo", 0.55))
CORNER = OPT.get("corner", "typical")
TEMP = float(OPT.get("temp", 27))


def mixer_text(p):
    if RDEG > 0:
        p["R"]["RDEG"] = RDEG      # v3: blocks.mixer already has the split tail + rdeg
    return B.mixer(p)


def _mixer_text_ch4(p):
    s = B.mixer(p)
    if RDEG <= 0:
        return s
    out = []
    for ln in s.splitlines():
        t = ln.split()
        if t and t[0] == "Xmrf1":
            t[3] = "s1"
        elif t and t[0] == "Xmrf2":
            t[3] = "s2"
        elif t and t[0] == "Xmtm":
            half = [x.replace("w=80u", "w=40u").replace("nf=8", "nf=4") for x in t]
            ad = [x for x in half if x.startswith(("ad=", "as=", "pd=", "ps="))]
            assert "w=40u" in half, "MTM width changed: update lin_tb.py"
            base = [x for x in half if x not in ad]
            for k, node in (("a", "s1"), ("b", "s2")):
                out.append(" ".join(["Xmtm" + k, node] + base[2:]))
            out.append(f"Rdeg s1 s2 {RDEG}")
            continue
        out.append(" ".join(t))
    return "\n".join(out)


def bench(p, tones, name):
    body = [B.lna(p), mixer_text(p), B.bias(p),
            f"Vdd18 vdd18 0 {D.VDD_LNA}", f"Vdd33 vdd33 0 {D.VDD_MIX}", f"Ib vdd33 ibias {D.IBIAS}",
            "Xb ibias vb vbt vcmlo vcmrf vdd33 0 bias",
            "Xl rfin lnaout vdd18 vb 0 lna",
            "Xm lnaout lop lon ifp ifn vdd33 vbt vcmrf vcmlo 0 mixer",
            f"Vlop lop 0 dc 0 sin(0 {LOPK} {D.F_LO})", f"Vlon lon 0 dc 0 sin(0 {-LOPK} {D.F_LO})",
            f"Crfpad rfin 0 {S.PAD_C}", f"Cifp ifp 0 {1e-12 + S.PAD_C}", f"Cifn ifn 0 {1e-12 + S.PAD_C}",
            "Rifpl ifp 0 10k", "Rifnl ifn 0 10k"]
    if RSH > 0:
        body.append(f"Rsh lnaout vcmrf {RSH}")
    for i, (f, pdbm) in enumerate(tones):
        body.append(f"Vrf{i} s{i} s{i+1} dc 0 sin(0 {2 * dsp.vpk_from_dbm(pdbm):.6e} {f})")
    body += [f"Vrfg s{len(tones)} 0 0", "Rs s0 rfin 50"]
    B.write_lib(p["SP"])
    ctl = f"tran 2p 230n 0 2p\nwrdata {sim.wr(name)} v(ifp) v(ifn)"
    sim.run(name, "\n".join(body), ctl, corner=CORNER, temp=TEMP)
    d = sim.load(name)
    f, a = dsp.spectrum(d["time"], d["v(ifp)"] - d["v(ifn)"], 30e-9, 230e-9, window="bh")
    return f, a


def job(arg):
    kind, pin = arg
    p = B.params()
    tag = f"c6_lin_{NAME}_{CORNER}_{TEMP:g}_{RDEG:g}_{kind}_{pin:+.0f}".replace("+", "p").replace("-", "m")
    if kind == "cg":
        f, a = bench(p, [(D.F_RF, pin)], tag)
        return kind, pin, float(dsp.tone(f, a, D.F_LO - D.F_RF))
    f, a = bench(p, [(F1, pin), (F2, pin)], tag)
    fa, fb = D.F_LO - F1, D.F_LO - F2           # 100 and 60 MHz
    return kind, pin, (float(dsp.tone(f, a, fa)), float(dsp.tone(f, a, 2 * fa - fb)))   # fund, IM3 at 140 MHz


if __name__ == "__main__":
    pins = [-45.0, -40.0, -35.0]
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(job, [("cg", -40.0)] + [("tt", x) for x in pins]))
    cg = 20 * np.log10(res[0][2] / dsp.vpk_from_dbm(-40.0))
    fund = np.array([dsp.dbm(r[2][0]) for r in res[1:]])
    im3 = np.array([dsp.dbm(r[2][1]) for r in res[1:]])
    s_f = np.polyfit(pins, fund, 1)[0]
    s_3 = np.polyfit(pins, im3, 1)[0]
    # IIP3 from the -40 dBm point with ideal slopes 1 / 3 (output-referred difference / 2)
    k = 1
    iip3 = pins[k] + (fund[k] - im3[k]) / 2
    row = dict(name=NAME, rdeg=RDEG, rsh=RSH, lo=LOPK, corner=CORNER, temp=TEMP, cg=float(cg),
               fund=fund.tolist(), im3=im3.tolist(), slope_fund=float(s_f), slope_im3=float(s_3), iip3=float(iip3))
    print(f"{NAME:10s} rdeg={RDEG:5.0f} rsh={RSH:5.0f} {CORNER} {TEMP:g}C  CG={cg:6.2f} dB  "
          f"IM3 slope={s_3:4.2f} (fund {s_f:4.2f})  IIP3={iip3:6.2f} dBm", flush=True)
    (TUT / "data").mkdir(exist_ok=True)
    with open(TUT / "data" / "lin_tb.jsonl", "a") as fh:
        fh.write(json.dumps(row) + "\n")
