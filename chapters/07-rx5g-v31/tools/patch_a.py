"""Chapter 7 topic A: RC-triggered VDD18 power clamp in the layout (left edge, above gnd_rf2) and in blocks.py.

    python3 patch_a.py <project dir>

Circuit (chapter 6 clamp_tb.py, Wbig = 2000 um): R 280 kohm (ppolyf_u_1k, 5 folded strips) vdd18 -> a,
MIM 2.5 pF a -> gnd, three inverters a -> n1 -> n2 -> n3, BigFET nfet_03v3 2000/0.28 vdd18-n3-gnd.
Layout (x 15-118, y 905-1205, between the gnd_rf2 pad and the LD spiral):
  BigFET = 5 gLayout blocks MCB (20 fingers x 20 um) stacked at x = 45; drains -> 5 um Metal4 straps to the
  vdd18 riser at x = 125; sources -> tie ring -> Metal1 ground plane; gates -> Metal3 bus at x = 25.
  Inverters in two rows (NMOS y = 1078, PMOS y = 1105): stage 3 at x = 45, stage 2 at x = 85, stage 1 at x = 103.
  Per inverter: input column (Metal3, gate N -> gate P), output column (Metal3, drain N -> drain P);
  stage links on Metal4 at y = 1089 / 1092 / 1093.5. PMOS sources and n-well ties -> Metal4 vdd18 strap at y = 1125.
  RC on top: MIM at (40, 1168), resistor strips from (70, 1165).
Also widens the RF ESD diode -> vdd18 Metal4 strap to 10 um above the diode (y > 803); the strip along the
diode keeps 2.5 um (it sits between the Metal1-MetalTop stacks of the two diodes).
"""
import sys
from pathlib import Path

P = Path(sys.argv[1])
lt = P / "layout_top.py"
s = lt.read_text(encoding="utf-8")

CLAMP = r'''
# =========================================================================== VDD18 power clamp (ch7)
CL_BIG = []      # BigFET blocks: 4 wide Metal1 bridges to the ground plane


def place_clamp():
    t = {}
    # BigFET: 5 blocks of 400 um
    ys = [925.0 + 30.0 * k for k in range(5)]
    for k, yc in enumerate(ys):
        mb = C.fet("MCB", 45, yc)
        # Fable layout review: source jumpers and drain taps spread along the 0.5 um Metal2 rails,
        # interleaved (both are Metal3), each drain tap stacked to Metal4
        C.src_to_tie(mb, at=(0.05, 0.31, 0.57, 0.83), w=1.5)
        for f in (0.18, 0.44, 0.70, 0.96):
            d = C.tap(mb, "drain", "vdd18", at=f, span=1.5, up="M4")
        # 22 um Metal4 drain strap over the block (30 um pitch leaves 8 um) to the vdd18 bus at x 100-128
        dy = C.rail(mb, "drain")[1]
        C.rect("M4", 32.0, dy - 1.0, 101.0, dy + 21.0)
        R("vdd18", "M4", 5, (60, dy + 10), (125, dy + 10), tag="vdd18_clamp")
        g = C.tap(mb, "gate", "cl_n3", at=0.0, span=2)
        R("cl_n3", "M3", 1, g, (25, g[1]))
        CL_BIG.append(mb)
    # vdd18 Metal4 bus between the drain straps and the riser (x 100-128 < 30 um, no MSLOT)
    C.rect("M4", 100.0, 916.0, 128.0, 1060.0)
    # inverters: (nfet key, pfet key, x, input column x, output column x)
    mn3, mp3 = C.fet("MCN3", 45, 1078), C.fet("MCP3", 45, 1108)
    mn2, mp2 = C.fet("MCN2", 85, 1078), C.fet("MCP2", 85, 1105)
    mn1, mp1 = C.fet("MCN1", 103, 1078), C.fet("MCP1", 103, 1105)
    C.tie_fets += [mn3, mn2, mn1]

    def frac(fet, term, x):
        x1, _, x2, _ = C.rail(fet, term)
        return (x - x1) / (x2 - x1)

    # stage 3: in n2 at x = 35, out n3 at x = 45
    C.src_to_tie(mn3, at=(0.8, 0.95))
    a_ = C.tap(mn3, "gate", "cl_n2", at=frac(mn3, "gate", 35.0), span=0.8)
    b_ = C.tap(mp3, "gate", "cl_n2", at=frac(mp3, "gate", 35.0), span=0.8)
    R("cl_n2", "M3", 0.6, a_, b_)
    a_ = C.tap(mn3, "drain", "cl_n3", at=0.5, span=3)
    b_ = C.tap(mp3, "drain", "cl_n3", at=0.5, span=3)
    R("cl_n3", "M3", 0.6, a_, b_)
    t["cl_n3"] = a_
    # stage 2: in n1 at x = 83.5, out n2 at x = 85
    C.src_to_tie(mn2, at=(0.95,))
    a_ = C.tap(mn2, "gate", "cl_n1", at=frac(mn2, "gate", 83.5), span=0.6)
    b_ = C.tap(mp2, "gate", "cl_n1", at=frac(mp2, "gate", 83.5), span=0.6)
    R("cl_n1", "M3", 0.6, a_, b_)
    a_ = C.tap(mn2, "drain", "cl_n2", at=0.5, span=1)
    b_ = C.tap(mp2, "drain", "cl_n2", at=frac(mp2, "drain", 85.0), span=1)
    R("cl_n2", "M3", 0.6, a_, b_)
    # stage 1: in a at x = 103 (gate rails), out n1 on Metal2 drain extensions at x = 100.4
    C.src_to_tie(mn1, w=0.5, outside=True)
    a_ = C.tap(mn1, "gate", "cl_a", at=0.5, span=0.5)
    b_ = C.tap(mp1, "gate", "cl_a", at=0.5, span=0.5)
    R("cl_a", "M3", 0.5, a_, b_)
    for m_ in (mn1, mp1):
        x1, y1, x2, y2 = C.rail(m_, "drain")
        C.rect("M2", 100.0, y1, x1 + 0.1, y2)
        C.rect("M3", 100.0, y1, 100.8, y2)
        C.via_fill("V2", 100.0, y1, 100.8, y2)
    y_n1a, y_n1b = C.rail(mn1, "drain")[1], C.rail(mp1, "drain")[3]
    R("cl_n1", "M3", 0.6, (100.4, y_n1a), (100.4, y_n1b))
    # stage links on Metal4
    R("cl_n1", "M4", 0.6, (100.4, 1092.0), (83.5, 1092.0), s="M3", e="M3")
    R("cl_n2", "M4", 0.6, (85.0, 1089.0), (35.0, 1089.0), s="M3", e="M3")
    R("cl_n3", "M4", 0.6, (45.0, 1093.5), (25.0, 1093.5), s="M3", e="M3")
    # BigFET gate bus
    R("cl_n3", "M3", 1.5, (25, ys[0] - 12.0), (25, 1093.5))
    # PMOS sources and n-well ties -> vdd18 strap (Metal4, y = 1125) -> riser at x = 125
    for m_, xs in ((mp3, 53.15), (mp2, 88.85), (mp1, 104.1)):
        sp = C.tap(m_, "source", "vdd18", at=frac(m_, "source", xs), span=0.8 if m_ is mp1 else 2, up="M4")
        R("vdd18", "M4", 0.6, sp, (sp[0], 1125), tag="vdd18_clamp")
        tx, ty = C.tie_tap(m_, "vdd18", "N", span=1.5, dx=-4.3 if m_ is mp1 else 3.5)
        C.stack(tx - 0.75, ty - 0.25, tx + 0.75, ty + 0.25, "M3", "M4")
        R("vdd18", "M4", 0.6, (tx, ty), (tx, 1125), tag="vdd18_clamp")
    R("vdd18", "M4", 2, (48.0, 1125), (125, 1125), tag="vdd18_clamp")
    # RC trigger: MIM a -> gnd, resistor vdd18 -> a
    cap = mim(2.5e-12, 40, 1168)
    C.mim_gnd(cap, (-1, 0), w=3, vw=3)
    top_up(cap, "M4", 4)
    r = res(280e3, "hi", 70, 1165, vertical=True, net=("vdd18", "cl_a"))
    ra, rb = r["a"], r["b"]
    R("vdd18", "M4", 1, (ra[0], 1125), ra, e="M2", tag="vdd18_clamp")
    R("cl_a", "M4", 1, cap["top"], (cap["top"][0], 1200), (rb[0], 1200), rb, e="M2")
    R("cl_a", "M4", 1, (rb[0], 1200), (112, 1200))
    R("cl_a", "M3", 0.6, (112, 1200), (112, b_[1]), b_, s="M4")
    bb = cap["bbox"] + r["bbox"]
    for m_ in (mn3, mp3, mn2, mp2, mn1, mp1):
        bb = bb + m_["bbox"]
    block("Clamp", bb, dbox(29.0, 912.0, 61.0, 1058.0))
    return t

'''
if "def place_clamp" not in s:
    s = s.replace("\ndef main():", CLAMP + "\ndef main():", 1)
    s = s.replace("    place_esd()\n", "    place_esd()\n    place_clamp()\n", 1)
    old_t = "        C.tie_to_ground(f)\n"
    assert old_t in s
    s = s.replace(old_t, old_t + "    for f in CL_BIG:\n        C.tie_to_ground(f, want=4, w=8.0)\n", 1)
    old = '    R("vdd18", "M4", 2.5, (125, 921), (xp - 1.55, 921), (xp - 1.55, y1 - 0.5), tag="vdd18_esd")\n'
    assert old in s
    s = s.replace(old, old + '    # ch7: 10 um wide from y = 800.1 (Fable review: no 2.5 um neck) and along y = 921 to the riser\n'
                  '    C.rect("M4", xp - 6.55, y1 + 0.1, xp + 3.45, 926.0)\n'
                  '    C.rect("M4", xp - 5.7, y1 - 0.5, xp + 0.4, y1 + 0.1)   # neck between the two rfin stacks\n'
                  '    C.rect("M4", xp - 6.55, 916.0, 128.0, 926.0)\n', 1)
    lt.write_text(s, encoding="utf-8")
    print("patched", lt)

# res_value must hand back its ends (check)
ll = (P / "lay_lib.py").read_text(encoding="utf-8")
assert "return dict(a=a, b=b" in ll or "return dict(" in ll.split("def res_value")[1].split("def ")[0], "res_value return?"

b = (P / "blocks.py").read_text(encoding="utf-8")
CL = '''

def clamp(p) -> str:
    """ch7: RC-triggered VDD18 power clamp (layout_top.place_clamp)."""
    return "\\n".join([".subckt clamp vdd gnd",
        res("r", "vdd", "a", 280e3, "hi", sub="gnd"),
        mim("c", "a", "gnd", 2.5e-12, sub="gnd"),
        "Xp1 n1 a vdd vdd pfet_03v3 w=11.2u l=0.28u m=1", "Xn1 n1 a gnd gnd nfet_03v3 w=5.6u l=0.28u m=1",
        "Xp2 n2 n1 vdd vdd pfet_03v3 w=67.2u l=0.28u m=1", "Xn2 n2 n1 gnd gnd nfet_03v3 w=33.6u l=0.28u m=1",
        "Xp3 n3 n2 vdd vdd pfet_03v3 w=400u l=0.28u m=1", "Xn3 n3 n2 gnd gnd nfet_03v3 w=200u l=0.28u m=1",
        "Xbig vdd n3 gnd gnd nfet_03v3 w=2000u l=0.28u m=1", ".ends clamp"])
'''
if "def clamp(p)" not in b:
    b = b.replace("\nALL = [lna, mixer, vco, lobuf, lpf, wilkinson, bias]", CL + "\n\nALL = [lna, mixer, vco, lobuf, lpf, wilkinson, bias, clamp]", 1)
    assert "def clamp(p)" in b
    (P / "blocks.py").write_text(b, encoding="utf-8")
    print("patched blocks.py")
