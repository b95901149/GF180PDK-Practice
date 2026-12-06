#!/usr/bin/env python3
"""Chapter 8: schematic (reference) netlist of the RX-5G v4 chip for a device-level LVS.

Same conversions as the ch7 tools/lvs_netlist.py (M lines W = w*m, MIM as C bottom-top with the layout side,
poly R per segment, spirals shorted, lumped gate R shorted, diodes with A/P), with the v4 top level:
two mixers (I, Q), isobuf / RC-CR / I and Q buffers / biasq, vcmiq divider, five RC clamps, ESD per esd_plan
(the lna subckt's own 100 um diodes are replaced by the redrawn RF pair), ibias series R with its secondary pair.

    cd <layout project> && python3 lvs_netlist_v4.py out.cdl [dummies.json]
"""
import json
import os
import re
import sys

sys.path.insert(0, os.getcwd())
import blocks as B  # noqa: E402
import design as D  # noqa: E402

GRID = 0.005
LABELS = {("mixer", "n1"): "mx_n1", ("mixer", "n2"): "mx_n2", ("mixer", "tail"): "tail", ("mixer", "tailb"): "tailb",
          ("mixer", "rfn"): "rfn", ("mixer", "lopi"): "lopi", ("mixer", "loni"): "loni",
          ("lobuf", "bs"): "bs", ("lobuf", "dp"): "dp", ("lobuf", "dn"): "dn", ("lobuf", "gp"): "gp", ("lobuf", "gn"): "gn",
          ("vco", "tail"): "vtail", ("lna", "d1"): "d1", ("lna", "n1"): "n1", ("lna", "g1l"): "g1", ("lna", "d2"): "d2",
          ("bias", "pg"): "pg", ("bq", "pg"): "pgq"}
for (blk, n), v in list(LABELS.items()):
    if blk == "mixer":
        LABELS[("qmix", n)] = "q_" + v
PINS = ["rfin", "ifp", "ifn", "q_ifp", "q_ifn", "lo1", "lo2", "vdd18", "vddv", "vdd33", "vtune", "ibias", "gnd"]
TOP = [("bias", "bias", "ibias_g vb vbt vcmlo vcmrf vdd33 gnd"),
       ("lna", "lna", "rfin lnaout vdd18 vb gnd"),
       ("mixer", "mixer", "lnaout i_op i_on ifp ifn vdd33 vbt vcmrf vcmlo gnd"),
       ("qmix", "mixer", "lnaout q_op q_on q_ifp q_ifn vdd33 vbt vcmrf vcmlo gnd"),
       ("vco", "vco", "tp tn vddv vtune vbt gnd"),
       ("lobuf", "lobuf", "tp tn bo vddv vcmrf vbt gnd"),
       ("lpf", "lpf", "bo fo gnd"), ("wilk", "wilk", "fo lo1 lo2 gnd"),
       ("iso", "isobuf", "tp tn iso_p iso_n vdd33 vcmiq vbq gnd"),
       ("iqn", "iqnet", "iso_p iso_n i_xp i_xn q_yp q_yn vcmiq gnd"),
       ("i", "iqbuf", "i_xp i_xn i_op i_on vdd33 vcmiq vbq gnd"),
       ("q", "q_iqbuf", "q_yp q_yn q_op q_on vdd33 vcmiq vbq gnd"),
       ("bq", "biasq", "ibias_g vbq vdd33 gnd"),
       ("cl1", "clamp", "vdd18 gnd"), ("cl2", "clamp", "vdd18 gnd"), ("cl3a", "clamp", "vdd33 gnd"),
       ("cl3b", "clamp", "vdd33 gnd"), ("cl5", "clamp", "vddv gnd")]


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
        keep = sorted((a, b), key=lambda n: (n not in PINS, "_" in n, len(n)))[0]
        other = b if keep == a else a
        self.p[other] = keep


def subckts(p):
    out = {}
    for f in B.ALL:
        lines = f(p).splitlines()
        name, *ports = lines[0].split()[1:]
        out[name] = (ports, lines[1:-1])
    return out


def esd_lines():
    """ESD per data/esd_plan.md section 4 as drawn by layout_v4.py (strips of 1 um x L: A = L, P = 2L + 2)."""
    d = []

    def pair(tag, pad, rail, L, n):
        a, pj = n * L, n * (2 * L + 2)
        d.append(f"D{tag}p {pad} {rail} diode_pd2nw_03v3 area={a:g}p pj={pj:g}u")
        d.append(f"D{tag}n gnd {pad} diode_nd2ps_03v3 area={a:g}p pj={pj:g}u")
    d.append("Drfp rfin vdd18 diode_pd2nw_03v3 area=300p pj=606u")
    d.append("Drfn gnd rfin diode_nd2ps_03v3 area=100p pj=202u")
    for pad in ("ifp", "ifn", "q_ifp", "q_ifn", "lo1", "lo2"):
        pair(pad, pad, "vdd33", 100.0, 2)
    pair("ib", "ibias", "vdd33", 100.0, 1)
    pair("ibg", "ibias_g", "vdd33", 20.0, 1)
    pair("vt", "vtune", "vddv", 100.0, 1)
    return d


def main():
    p = B.params()
    p["PAR"] = {}
    subs = subckts(p)
    extra = [B.res("rs", "ibias", "ibias_g", 500.0, "hi", "gnd"),
             B.res("rvq1", "vdd33", "vcmiq", D.R["RVQ1"], "hi", "gnd"),
             B.res("rvq2", "vcmiq", "gnd", D.R["RVQ2"], "hi", "gnd"),
             B.mim("cvq2", "vcmiq", "gnd", D.C["CDEC"], "gnd"),
             B.mim("cdiq1", "vdd33", "gnd", 3.0e-12, "gnd"), B.mim("cdiq2", "vdd33", "gnd", 3.0e-12, "gnd")] + esd_lines()
    subs["top"] = ([], "\n".join(extra).splitlines())
    uf = UF()
    dev = []
    num = r"([0-9.eE+-]+)"
    for inst, sub, conn in TOP + [("top", "top", "")]:
        ports, body = subs[sub]
        pmap = dict(zip(ports, conn.split()))

        def n(x):
            if x in ("0", "gnd"):
                return "gnd"
            if inst == "top":
                return x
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
                dev.append(["C" + inst + "_" + nm[1:], [n(t[2]), n(t[1])], f"{t[3]} c={s * s * 2.0e-15:.5e} w={s:.3f}u l={s:.3f}u"])
            elif "ppolyf_" in ln:
                l = float(re.search(r"r_length=" + num + "u", ln).group(1))
                w = float(re.search(r"r_width=" + num + "u", ln).group(1))
                dev.append(["R" + inst + "_" + nm[1:], [n(t[1]), n(t[2]), n(t[3])],
                            f"{t[4]} r={(1000.0 if t[4] == 'ppolyf_u_1k' else 7.3) * l / w:.4g} l={l:.3f}u w={w:.3f}u"])
            elif nm.startswith("D") and "diode_" in ln:
                if inst == "lna":                 # v4: the RF pad diodes are drawn at top level (esd_lines)
                    continue
                area = float(re.search(r"area=" + num + "p", ln).group(1))
                pj = float(re.search(r"pj=" + num + "u", ln).group(1))
                dev.append(["D" + inst + "_" + nm[1:], [n(t[1]), n(t[2])], f"{t[3]} A={area:g}p P={pj:g}u"])
            elif nm.startswith("X") and t[-1].startswith("ind_"):
                uf.u(n(t[1]), n(t[2]))
            elif nm.startswith("R") and nm.endswith("g"):
                uf.u(n(t[1]), n(t[2]))
            elif nm.startswith("C") and nm.endswith("bp"):
                continue
            else:
                raise SystemExit(f"unhandled line in {inst}: {ln}")
    for net in ("vdd18", "vddv", "vdd33"):
        s = mim_side_layout(D.C["CDEC"])
        for i in range(4):
            dev.append([f"Cdec_{net}{i}", ["gnd", net], f"cap_mim_2f0_m2m3_noshield c={s * s * 2.0e-15:.5e} w={s:.3f}u l={s:.3f}u"])
    # gLayout dummy fingers (all terminals on the bulk): totals per (model, L, bulk) counted from the
    # extracted layout netlist (tools/layout_v4/count_dummies.py -> dummies.json)
    if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
        for i, (model, l, net, w) in enumerate(json.load(open(sys.argv[2]))):
            dev.append([f"Mdum{i}", [net] * 4, f"{model} W={w:g}u L={l:g}u"])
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
