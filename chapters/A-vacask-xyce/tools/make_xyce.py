"""Xyce netlists for appendix A (run inside WSL, needs the ciel gf180mcuD PDK).

  python3 make_xyce.py          device + LNA comparison netlists  -> sim/xyce/
  python3 make_xyce.py bench    benchmark netlists                 -> sim/xyce/bench_*.cir

Model cards: the PDK's own Xyce translation ($XYCE_PDK, default
/root/.ciel/gf180mcuD/libs.tech/xyce). Its nfet_03v3/pfet_03v3 subcircuits do not pass NF to the
transistor, so a copy with "NF={nf}" added is written to sim/xyce/pdk_nf/ and used by default.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import make_sims as ms

H = Path(__file__).resolve().parent.parent
XY = H / "sim" / "xyce"
CIEL = Path(os.environ.get("XYCE_PDK", "/root/.ciel/gf180mcuD/libs.tech/xyce"))
DV = ms.DV


def patch_cards():
    """Copy the Xyce cards and pass NF from the subcircuit to the BSIM4 instance."""
    out = XY / "pdk_nf"
    out.mkdir(parents=True, exist_ok=True)
    for f in CIEL.glob("*.xyce"):
        t = f.read_text(encoding="latin1")
        if f.name == "sm141064.xyce":
            # M0 d g s b <model>\n+ AD={ad} ... M={m}   ->  ... M={m} NF={nf}
            t, n = re.subn(r"(\n\+ AD=\{ad\} AS=\{as\} L=\{l\}[^\n]*M=\{m\})", r"\1 NF={nf}", t)
            print(f"  NF added to {n} MOSFET instances in {f.name}")
            # poly resistors' substrate cap: the Xyce card leaves fox_sub without a
            # value (0 F); the ngspice card has cox=8.85e-5 F/m2 -> Xyce's CJ
            t, n = re.subn(r"(\.MODEL fox_sub C LEVEL=1)[ \t]*(?=\r?\n)", r"\1 CJ=8.85e-5", t)
            print(f"  fox_sub CJ added to {n} poly-resistor models in {f.name}")
        (out / f.name).write_text(t, encoding="latin1")


def libs(variant: str) -> str:
    p = CIEL if variant == "ciel" else XY / "pdk_nf"
    return (f".INCLUDE {p}/design.xyce\n"
            f".LIB {p}/sm141064.xyce typical\n"
            f".LIB {p}/sm141064.xyce mimcap_typical\n"
            f".LIB {p}/sm141064.xyce res_typical\n")


def xparams(line: str) -> str:
    """ngspice X line 'Xa n1 n2 sub k=v ...' -> Xyce 'Xa n1 n2 sub PARAMS: k=v ...'."""
    if not line[:1].upper() == "X" or "=" not in line:
        return line
    toks = line.split()
    k = next(i for i, t in enumerate(toks) if "=" in t)
    return " ".join(toks[:k] + ["PARAMS:"] + toks[k:])


def body() -> str:
    return "\n".join(xparams(l) for l in ms.lna_body().splitlines()) + "\n"


def device(name: str, b: dict, variant: str, kind: str) -> str:
    inst = f"Xm d g s 0 nfet_03v3 PARAMS: {ms.GEOM} m={b['m']}"
    head = f"* {name} ({variant} cards): {kind}\n{libs(variant)}\n"
    bias = f"Vg vg 0 {b['g']}\nVd vd 0 {b['d']}\nVs vs 0 {b['s']}\n"
    if kind == "sp":
        return head + bias + f"""Lg vg g 1
Ld vd d 1
Ls vs s 1
Cg pg g 1
Cd pd d 1
Cs ps s 1
P1 pg 0 port=1 z0=50
P2 pd 0 port=2 z0=50
P3 ps 0 port=3 z0=50
{inst}
.AC LIN 991 1e8 1e10
.LIN sparcalc=1 format=touchstone2
.END
"""
    src, v0 = ("VG", b["g"]) if kind == "gm" else ("VD", b["d"])
    return head + bias.replace(f"V{src[1].lower()} v{src[1].lower()} 0", f"V{src[1].lower()} v{src[1].lower()} 0") + f"""{inst.replace('Xm d g s', 'Xm vd vg vs')}
.DC {src} LIST {v0 - DV:.7f} {v0:.7f} {v0 + DV:.7f}
.PRINT DC V(vg) V(vd) I(Vd)
.END
"""


LNA_TAIL = {
    "sp": """P1 rfin 0 port=1 z0=50
P2 out 0 port=2 z0=50
.AC LIN 201 2.5e9 4.5e9
.LIN sparcalc=1 format=touchstone2
""",
    "noise": """Vs src 0 DC 0 AC 1
Rs src rfin 50
* noiseless 50-ohm load: a VCCS of 1/50 S from out to ground
GRL out 0 out 0 0.02
.NOISE V(out) Vs LIN 201 2.5e9 4.5e9
.PRINT NOISE INOISE ONOISE
""",
}

BENCH_TAIL = {
    "sp": LNA_TAIL["sp"],
    "noise": LNA_TAIL["noise"],
    "tran": """Vs src 0 SIN(0 0.01 3.5e9)
Rs src rfin 50
RL out 0 50
.TRAN 1p 20n 0 1p
.PRINT TRAN V(out)
""",
    "sweep": """P1 rfin 0 port=1 z0=50
P2 out 0 port=2 z0=50
.STEP Vdd 1.5 2.1 0.01
.AC LIN 201 2.5e9 4.5e9
.LIN sparcalc=1 format=touchstone2
""",
}
BENCH_TAIL["tran200"] = BENCH_TAIL["tran"].replace(".TRAN 1p 20n", ".TRAN 1p 200n")


def main():
    XY.mkdir(parents=True, exist_ok=True)
    patch_cards()
    if len(sys.argv) > 1 and sys.argv[1] == "bench":
        for k, tail in BENCH_TAIL.items():
            (XY / f"bench_{k}.cir").write_text(f"* benchmark {k}: chapter 0 LNA\n{libs('nf')}\n{body()}\n{tail}.END\n")
        print("Xyce benchmark netlists written")
        return
    for name, b in ms.DEV.items():
        for kind in ("sp", "gm", "gds"):
            sfx = "" if kind == "sp" else f"_{kind}"
            (XY / f"dev_{name}{sfx}.cir").write_text(device(name, b, "nf", kind))
        (XY / f"dev_{name}_ciel.cir").write_text(device(name, b, "ciel", "sp"))
    for k, tail in LNA_TAIL.items():
        (XY / f"lna_{k}.cir").write_text(f"* chapter 0 LNA ({k})\n{libs('nf')}\n{body()}\n{tail}.END\n")
    print("Xyce netlists written under", XY)


if __name__ == "__main__":
    main()
