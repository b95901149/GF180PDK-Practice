#!/usr/bin/env python3
"""LNA design lab: re-simulate the RX-5G LNA with one change at a time (ngspice, GF180 models).

The base netlist is docs/ngspice_tutorial/lna_2_sp.cir (the final, pre-layout LNA of
projects/rx5g_student). `sim(mods)` applies text substitutions to it and returns
S-parameters, input impedance, NF (from .noise) and the DC operating point of M1.

    python3 tools/lna_lab.py            # prints the baseline at 3.5 GHz
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

TUT = Path(__file__).resolve().parents[1]
REPO = TUT.parents[1]
BASE = (REPO / "docs" / "ngspice_tutorial" / "lna_2_sp.cir").read_text(encoding="utf-8")
PDKDIR = (REPO / "pdk" / "Chipathon2025" / "models_updated_2025.07.19" / "ngspice").as_posix()
# everything up to and including the bias subcircuit = models + spirals + lna + bias
HEAD = BASE[:BASE.index(".ends bias") + len(".ends bias")]
HEAD = HEAD.replace("../../pdk/Chipathon2025/models_updated_2025.07.19/ngspice", PDKDIR)
F0 = 3.5e9
K_B = 1.380649e-23


def build(mods=(), corner="typical", temp=27.0, ib=100e-6):
    """Netlist head with substitutions mods = [(regex, replacement), ...]."""
    h = HEAD
    for pat, rep in mods:
        h2, n = re.subn(pat, rep, h, flags=re.M)
        if n == 0:
            raise ValueError(f"pattern not found: {pat}")
        h = h2
    if corner != "typical":
        h = re.sub(r"(sm141064\.ngspice) typical", rf"\1 {corner}", h)
        if corner in ("ff", "ss"):
            h = h.replace("mimcap_typical", f"mimcap_{corner}").replace("res_typical", f"res_{corner}")
    supplies = f"Vdd vdd 0 1.8\nVdd33 vdd33 0 3.3\nIb vdd33 ibias {ib}\nXbias ibias vb vbt vcmlo vcmrf vdd33 0 bias\n"
    return h + "\n" + supplies + f".options temp={temp}\n"


def _run(net, outs):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "t.cir"
        p.write_text(net, encoding="utf-8")
        r = subprocess.run(["ngspice", "-b", str(p)], capture_output=True, text=True, cwd=td)
        res = {}
        for o in outs:
            f = Path(td) / o
            if not f.exists():
                raise RuntimeError("ngspice failed:\n" + (r.stdout + r.stderr)[-3000:])
            res[o] = np.loadtxt(f)
        res["log"] = r.stdout
        return res


def sim(mods=(), f1=2.5e9, f2=4.5e9, n=201, corner="typical", temp=27.0, ib=100e-6, noise=True, cascode=True):
    head = build(mods, corner, temp, ib)
    if not cascode:   # replace the cascode M2 by a short: drain tank sits directly on M1's drain
        head = re.sub(r"^Rm2g .*\n", "", head, flags=re.M)
        head = re.sub(r"^Xm2 d2 m2_gi d1 .*\n", "Vshort_m2 d2 d1 0\n", head, flags=re.M)
    sp = head + f"""
Xlna rfin out vdd vb 0 lna
V1 rfin 0 dc 0 ac 1 portnum 1 z0 50
V2 out 0 dc 0 ac 1 portnum 2 z0 50
.control
op
print @m.xlna.xm1.m0[id] @m.xlna.xm1.m0[gm] @m.xlna.xm1.m0[cgg] @m.xlna.xm1.m0[cgso] @m.xlna.xm1.m0[cgdo] @m.xlna.xm1.m0[vth] v(vb) v(xlna.s1)
sp lin {n} {f1} {f2}
let s11r=real(S_1_1)
let s11i=imag(S_1_1)
let s21r=real(S_2_1)
let s21i=imag(S_2_1)
let s12r=real(S_1_2)
let s12i=imag(S_1_2)
let s22r=real(S_2_2)
let s22i=imag(S_2_2)
set wr_singlescale
wrdata sp1.txt s11r s11i s21r s21i
wrdata sp2.txt s12r s12i s22r s22i
.endc
.end
"""
    r = _run(sp, ["sp1.txt", "sp2.txt"])
    d1, d2 = r["sp1.txt"], r["sp2.txt"]
    f = d1[:, 0]
    s11 = d1[:, 1] + 1j * d1[:, 2]
    s21 = d1[:, 3] + 1j * d1[:, 4]
    s12 = d2[:, 1] + 1j * d2[:, 2]
    s22 = d2[:, 3] + 1j * d2[:, 4]
    op = {}
    for key in ("id", "gm", "cgg", "cgso", "cgdo", "vth"):
        m = re.search(rf"@m\.xlna\.xm1\.m0\[{key}\] = ([-+0-9.eE]+)", r["log"])
        op[key] = abs(float(m.group(1))) if m else float("nan")
    for key, pat in (("vb", r"v\(vb\) = ([-+0-9.eE]+)"), ("vs1", r"v\(xlna\.s1\) = ([-+0-9.eE]+)")):
        m = re.search(pat, r["log"])
        op[key] = float(m.group(1)) if m else float("nan")
    out = dict(f=f, s11=s11, s21=s21, s12=s12, s22=s22, zin=50 * (1 + s11) / (1 - s11), op=op)
    delta = s11 * s22 - s12 * s21
    out["k"] = (1 - abs(s11) ** 2 - abs(s22) ** 2 + abs(delta) ** 2) / (2 * abs(s12 * s21))
    if noise:
        nz = head + f"""
Xlna rfin out vdd vb 0 lna
Vs src 0 dc 0 ac 1
Rs src rfin 50
RL out 0 50 noisy=0
.control
noise v(out) Vs lin {n} {f1} {f2}
setplot noise1
let nf = 10*log10(1 + (inoise_spectrum^2 - 4*{K_B}*{temp + 273.15}*50) / (4*{K_B}*290*50))
wrdata nf.txt nf
.endc
.end
"""
        out["nf"] = _run(nz, ["nf.txt"])["nf.txt"][:, 1]
    return out


def db(x):
    return 20 * np.log10(np.abs(x))


def at(r, key, f0=F0):
    v = r[key]
    if np.iscomplexobj(v):
        return np.interp(f0, r["f"], v.real) + 1j * np.interp(f0, r["f"], v.imag)
    return float(np.interp(f0, r["f"], v))


def summary(r, f0=F0):
    z = at(r, "zin", f0)
    s = (f"S11={db(at(r,'s11',f0)):6.2f} dB  S21={db(at(r,'s21',f0)):5.2f} dB  S22={db(at(r,'s22',f0)):6.2f} dB  "
         f"S12={db(at(r,'s12',f0)):6.1f} dB  Zin={z.real:5.1f}{z.imag:+6.1f}j ohm")
    if "nf" in r:
        s += f"  NF={at(r,'nf',f0):4.2f} dB"
    s += f"  Id={r['op']['id']*1e3:5.3f} mA  gm={r['op']['gm']*1e3:5.2f} mS"
    return s


if __name__ == "__main__":
    r = sim()
    print("baseline @3.5 GHz:", summary(r))
    i = int(np.argmin(db(r["s11"])))
    print(f"S11 minimum {db(r['s11'][i]):.2f} dB at {r['f'][i]/1e9:.3f} GHz;  Kmin(2.5-4.5G) = {r['k'].min():.1f}")
