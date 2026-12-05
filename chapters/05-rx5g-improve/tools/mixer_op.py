#!/usr/bin/env python3
"""Topic 1: DC operating point of the mixer + its bias block at every corner / temperature.

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/mixer_op.py [RL=...] [VCMRF=...]

Prints the bias node voltages and the voltage left across each device of the 3.3 V stack
(RL | LO switch | RF pair | tail source), which shows which device runs out of headroom.
"""
import os
import re
import sys

sys.path.insert(0, os.getcwd())
import blocks as B  # noqa: E402
import design as D  # noqa: E402
import sim  # noqa: E402

CORNERS = [("typical", 27), ("typical", 85), ("typical", -40), ("ff", 27), ("ff", -40), ("ff", 85),
           ("ss", 27), ("ss", 85), ("ss", -40), ("fs", 27), ("sf", 27)]


def op(p, corner, temp, tag=""):
    body = "\n".join([B.mixer(p), B.bias(p),
                      f"Vdd vdd33 0 {D.V['VDD33'] if 'VDD33' in D.V else 3.3}",
                      f"Ib vdd33 ibias {D.IBIAS}",
                      "Xb ibias vb vbt vcmlo vcmrf vdd33 0 bias",
                      "Vrf rfin 0 0", "Crf rfin rf 10p", "Rrf rf vcmrf 1e9",
                      "Xm rf lop lon ifp ifn vdd33 vbt vcmrf vcmlo 0 mixer",
                      "Vlop lop 0 0", "Vlon lon 0 0"])
    nodes = ["vcmrf", "vcmlo", "vbt", "xm.tail", "xm.n1", "xm.lopi", "ifp", "ifn"]
    ctl = "op\nprint " + " ".join(f"v({n})" for n in nodes) + " i(vdd)"
    log = sim.run(f"c5_mxop_{tag}{corner}_{temp}", body, ctl, corner=corner, temp=temp)
    v = {k: float(x) for k, x in re.findall(r"^\s*v\(([\w.]+)\)\s*=\s*(\S+)", log, re.M)}
    i = float(re.search(r"i\(vdd\)\s*=\s*(\S+)", log).group(1))
    return v, -i


p = B.params()
for a in sys.argv[1:]:
    k, x = a.split("=")
    (p["R"] if k in p["R"] else p["V"])[k] = float(x)
print(f"{'corner':8s} {'T':>4s}  vcmrf  vcmlo   vbt   tail    n1    ifp | Vds: tail   RF   LO   RL(drop) | I_RL(mA) I_vdd33(mA)")
for c, t in CORNERS:
    v, itot = op(p, c, t)
    vdd = 3.3
    itail = 2 * (vdd - v["ifp"]) / p["R"]["RL"]
    print(f"{c:8s} {t:4d}  {v['vcmrf']:.3f}  {v['vcmlo']:.3f}  {v['vbt']:.3f}  {v['xm.tail']:.3f}  {v['xm.n1']:.3f}  {v['ifp']:.3f} |"
          f"      {v['xm.tail']:.3f} {v['xm.n1']-v['xm.tail']:.3f} {v['ifp']-v['xm.n1']:.3f} {vdd-v['ifp']:.3f}    | {itail*1e3:.2f}  {itot*1e3:.2f}",
          flush=True)
