#!/usr/bin/env python3
"""Topic 3: schematic (reference) netlist of the whole chip for a device-level LVS.

Built from the same blocks.py subcircuits the simulations use, so LVS checks the layout against
exactly what was simulated. Conversions for the KLayout GF180MCU LVS deck:
  * nfet/pfet  -> M lines, W = w * m (KLayout combines the parallel fingers/units of the layout)
  * MIM        -> C lines "C bottom top" (the deck's terminal A is the Metal2 bottom plate), with c and
                  w/l; the side follows the layout generator (square, at most 99.5 um)
  * poly R     -> R lines with the bulk terminal, l/w per segment
  * spiral L   -> the two terminals are merged: a spiral is one continuous metal wire, so the
                  extraction sees a single net there. LVS cannot check inductors (see the guide).
  * lumped gate resistors (simulation only) are shorted; bottom-plate parasitic C are dropped.
  * ESD diodes (chapter 5 design) -> D lines with area A and perimeter P.

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/lvs_netlist.py out.cdl [cex=0.21]
"""
import os
import re
import sys

sys.path.insert(0, os.getcwd())
import blocks as B  # noqa: E402
import design as D  # noqa: E402

GRID = 0.005
# Internal nets get the same names as the text labels in the layout (layout_top.py / lvs_lite.py).
# LVS does not need names, but with the spirals shorted the differential halves (lopi/loni, gp/gn, ...)
# are structurally identical, and KLayout uses equal names to resolve that ambiguity.
LABELS = {("mixer", "n1"): "mx_n1", ("mixer", "n2"): "mx_n2", ("mixer", "tail"): "tail", ("mixer", "tailb"): "tailb", ("mixer", "rfn"): "rfn",
          ("mixer", "lopi"): "lopi", ("mixer", "loni"): "loni", ("lobuf", "bs"): "bs", ("lobuf", "dp"): "dp",
          ("lobuf", "dn"): "dn", ("lobuf", "gp"): "gp", ("lobuf", "gn"): "gn", ("vco", "tail"): "vtail",
          ("lna", "d1"): "d1", ("lna", "n1"): "n1", ("lna", "g1l"): "g1", ("lna", "d2"): "d2", ("bias", "pg"): "pg"}
PINS = ["rfin", "ifp", "ifn", "lo1", "lo2", "vdd18", "vddv", "vdd33", "vtune", "ibias", "gnd"]


def mim_side_layout(c):
    s = round(min((c / 2.0e-15) ** 0.5, 99.5) / GRID) * GRID
    return max(s, 5.0)


class UF:
    def __init__(self):
        self.p = {}

    def f(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def u(self, a, b):
        a, b = self.f(a), self.f(b)
        if a == b:
            return
        keep = sorted((a, b), key=lambda n: (n not in PINS, "_" in n, len(n)))[0]   # keep pad / short names
        other = b if keep == a else a
        self.p[other] = keep


def subckts(p):
    out = {}
    for f in B.ALL:
        lines = f(p).splitlines()
        name, *ports = lines[0].split()[1:]
        out[name] = (ports, lines[1:-1])
    return out


def main():
    p = B.params()
    p["PAR"] = {}
    for a in sys.argv[2:]:
        if a.startswith("cex="):
            p["C"]["CEX"] = float(a[4:]) * 1e-12
    subs = subckts(p)
    top = [("bias", "ibias vb vbt vcmlo vcmrf vdd33 gnd"), ("lna", "rfin lnaout vdd18 vb gnd"),
           ("mixer", "lnaout tp tn ifp ifn vdd33 vbt vcmrf vcmlo gnd"),
           ("vco", "tp tn vddv vtune vbt gnd"), ("lobuf", "tp tn bo vddv vcmrf vbt gnd"),
           ("lpf", "bo fo gnd"), ("wilk", "fo lo1 lo2 gnd")]
    if "clamp" in subs:                       # ch7: VDD18 power clamp (layout_top.place_clamp)
        top.append(("clamp", "vdd18 gnd"))
    uf = UF()
    dev = []
    num = r"([0-9.eE+-]+)"
    for inst, conn in top:
        ports, body = subs[inst]
        pmap = dict(zip(ports, conn.split()))

        def n(x):
            if x in ("0", "gnd"):
                return "gnd"
            if x in pmap:
                return pmap[x]
            return LABELS.get((inst, x), f"{inst}_{x}")
        for ln in body:
            t = ln.split()
            if not t:
                continue
            nm = t[0]
            if " nfet_03v3 " in ln or " pfet_03v3 " in ln:
                w = float(re.search(r"\bw=" + num + "u", ln).group(1))
                l = float(re.search(r"\bl=" + num + "u", ln).group(1))
                m = int(re.search(r"\bm=(\d+)", ln).group(1))
                dev.append(["M" + inst + "_" + nm[1:], [n(x) for x in t[1:5]], f"{t[5]} W={w*m:g}u L={l:g}u"])
            elif "cap_mim_" in ln:
                side = float(re.search(r"c_width=" + num + "u", ln).group(1))
                s = mim_side_layout(side * side * 2.0e-15)
                # bottom plate first (= extracted terminal A)
                dev.append(["C" + inst + "_" + nm[1:], [n(t[2]), n(t[1])], f"{t[3]} c={s * s * 2.0e-15:.5e} w={s:.3f}u l={s:.3f}u"])
            elif "ppolyf_" in ln:
                l = float(re.search(r"r_length=" + num + "u", ln).group(1))
                w = float(re.search(r"r_width=" + num + "u", ln).group(1))
                dev.append(["R" + inst + "_" + nm[1:], [n(t[1]), n(t[2]), n(t[3])], f"{t[4]} r={(1000.0 if t[4] == 'ppolyf_u_1k' else 7.3) * l / w:.4g} l={l:.3f}u w={w:.3f}u"])
            elif nm.startswith("D") and "diode_" in ln:        # ch5 ESD diodes: anode cathode model
                area = float(re.search(r"area=" + num + "p", ln).group(1))
                pj = float(re.search(r"pj=" + num + "u", ln).group(1))
                dev.append(["D" + inst + "_" + nm[1:], [n(t[1]), n(t[2])], f"{t[3]} A={area:g}p P={pj:g}u"])
            elif nm.startswith("X") and t[-1].startswith("ind_"):
                uf.u(n(t[1]), n(t[2]))
            elif nm.startswith("R") and nm.endswith("g"):          # lumped gate resistance
                uf.u(n(t[1]), n(t[2]))
            elif nm.startswith("C") and nm.endswith("bp"):         # MIM bottom-plate parasitic
                continue
            else:
                raise SystemExit(f"unhandled line in {inst}: {ln}")
    # on-chip supply decoupling: four CDEC MIMs per supply (layout_top.decap_bank)
    for net in ("vdd18", "vddv", "vdd33"):
        s = mim_side_layout(D.C["CDEC"])
        for i in range(4):
            dev.append([f"Cdec_{net}{i}", ["gnd", net], f"cap_mim_2f0_m2m3_noshield c={s * s * 2.0e-15:.5e} w={s:.3f}u l={s:.3f}u"])
    # gLayout puts dummy fingers at both ends of every transistor array, all terminals tied to the
    # bulk (gnd for nfet, vdd33 for pfet). They are real devices, so the schematic must list them.
    # KLayout combines parallel dummies into one device per L (counted from the extracted netlist).
    # ch5 v2: the mixer tail is two arrays (MTMH) instead of one -> one more pair of L = 1 um dummies (2 x 10 um)
    n1w = 128 + (20 if "MTMH" in D.FET else 0)
    # ch7 clamp: gLayout dummies of MCB x5 (2 x 20 um each), MCN3 (2 x 10), MCN2 (2 x 8.4), MCN1 (2 x 5.6) on gnd,
    # and of the PMOS MCP3 (2 x 20), MCP2 (2 x 8.4), MCP1 (2 x 5.6) on their n-well = vdd18
    cl = "clamp" in subs
    dums = [("dum_n028", "nfet_03v3", 0.28, 240 + (248 if cl else 0), "gnd"), ("dum_n05", "nfet_03v3", 0.5, 120, "gnd"),
            ("dum_n1", "nfet_03v3", 1.0, n1w, "gnd"), ("dum_p1", "pfet_03v3", 1.0, 40, "vdd33")]
    if cl:
        dums.append(("dum_p028", "pfet_03v3", 0.28, 68, "vdd18"))
    for nm, model, l, w, net in dums:
        dev.append(["M" + nm, [net] * 4, f"{model} W={w:g}u L={l:g}u"])
    # pins that a spiral merged into one net (e.g. lo1/lo2 through the Wilkinson arms) appear once,
    # like in the layout, where both pad labels sit on the same extracted net
    pins = list(dict.fromkeys(uf.f(x) for x in PINS))
    lines = [f".SUBCKT rx5g_top {' '.join(pins)}"]
    for nm, nodes, rest in dev:
        lines.append(f"{nm} {' '.join(uf.f(x) for x in nodes)} {rest}")
    lines += [".ENDS", ""]
    open(sys.argv[1], "w").write("\n".join(lines))
    kinds = {}
    for nm, _, rest in dev:
        kinds[rest.split()[0]] = kinds.get(rest.split()[0], 0) + 1
    print(f"wrote {sys.argv[1]}: {len(dev)} devices", kinds)


if __name__ == "__main__":
    main()
