"""Chapter 6 (v3), topic D: rewrite the right-hand side of layout_top.py for the compact floorplan.

    python3 patch_v3_floorplan.py <work>/projects/rx5g_student/layout_top.py [die_w]

Changes (Fable-reviewed floorplan, see PLAN_v3.md topic D):
  * LPF moved under the LO buffer (LF mirrored: lead up to the buffer, inner exit down).
  * Wilkinson turned horizontal at the bottom right: two arms side by side, outputs meet in the
    middle (R_ISO between them) and drop straight to a G-S-G-S-G LO pad row on the bottom edge.
  * IF outputs moved to the right edge (G, ifp, ifn pads at x = 1400).
  * Pads: top/bottom LO GSG pairs and bottom IF pads removed; 21 -> 19 pads.
  * DIE_W optional (default: keep 1860 so each step can be LVS-checked before the shrink).
"""
import re
import sys

p = sys.argv[1]
die_w = sys.argv[2] if len(sys.argv) > 2 else None
s = open(p, encoding="utf-8").read()
orig = s


def sub(a, b):
    global s
    assert s.count(a) == 1, f"not unique/not found: {a[:60]!r}"
    s = s.replace(a, b)


# ---------------------------------------------------------------- pads
sub('''    pad("gnd_lo1a", 1520, 1440, True); pad("lo1", 1620, 1440); pad("gnd_lo1b", 1720, 1440, True)
    pad("gnd_lo2a", 1520, 60, True); pad("lo2", 1620, 60); pad("gnd_lo2b", 1720, 60, True)''',
    '''    # ch6 (v3): LO outputs as one G-S-G-S-G row (dual-signal probe, or terminate the other port in 50 ohm) on the bottom edge under the Wilkinson
    pad("gnd_lo_a", 968, 60, True); pad("lo1", 1068, 60); pad("gnd_lo_b", 1168, 60, True)
    pad("lo2", 1268, 60); pad("gnd_lo_c", 1368, 60, True)
    # ch6 (v3): IF outputs on the right edge
    pad("ifp", 1400, 560); pad("ifn", 1400, 660); pad("gnd_r1", 1400, 760, True)''')
sub('''    # LO outputs moved off the right edge so the die can shrink.
    # lo1 GSG on the top edge, lo2 GSG on the bottom edge, 100 um pitch.
''', "")
sub('''    # bottom edge: bias current, mixer supply, IF outputs''', "    # bottom edge: bias current, mixer supply (ch6: IF moved to the right edge)")
sub('''    pad("ibias", 300, 60); pad("gnd_b1", 450, 60, True); pad("vdd33", 600, 60)
    pad("gnd_b2", 900, 60, True); pad("ifp", 1000, 60); pad("ifn", 1100, 60); pad("gnd_b3", 1200, 60, True)''',
    '''    pad("ibias", 300, 60); pad("gnd_b1", 450, 60, True); pad("vdd33", 600, 60)''')

# ---------------------------------------------------------------- LPF + Wilkinson
a = s.index("def place_lpf_wilk(bo):")
b = s.index("# =========================================================================== bias")
NEW = '''def place_lpf_wilk(bo):
    """ch6 (v3): LPF under the LO buffer, horizontal Wilkinson at the bottom right."""
    t = {}
    # pi lowpass: CF1 - LF - CF2. LF mirrored so the outer lead points up-left towards the buffer.
    lf = C.spiral(SP["LF"], 1225, 600, "LF", flip=True)           # lead (1119, 686), inner exit (1269, 493)
    cf1 = mim(D.C["CF1"], 1222, 760)
    R("bo", "MT", 8, bo, (1222, bo[1]), (1222, 725), (lf["out"][0], 725), lf["out"])
    top_up(cf1, "MT")
    C.mim_gnd(cf1, (-1, 0), w=3)

    # Wilkinson arms side by side; outer leads (outputs) meet in the middle at y = cy - 91
    cy, cxl, cxr = 310.0, 1036.0, 1300.0
    lwl = C.spiral(SP["LW"], cxl, cy, "LWB", rot=180, flip=True)  # mirrored: lead points right
    lwr = C.spiral(SP["LW"], cxr, cy, "LWC")                       # lead points left
    yt = 436.0                                                     # fo trunk; 24-34 um below the IF lines (Fable review)
    R("fo", "MT", 8, lf["inn"], (lf["inn"][0], yt))
    R("fo", "MT", 8, lwl["inn"], (lwl["inn"][0], yt))
    R("fo", "MT", 8, lwr["inn"], (lwr["inn"][0], yt))
    R("fo", "MT", 8, (lwl["inn"][0], yt), (1385, yt))
    cf2 = mim(D.C["CF2"], 1385, yt)
    top_up(cf2, "MT")
    C.mim_gnd(cf2, (1, 0), w=3)
    cwa = mim(2 * D.C["CW"], 1168, 395, side="N")                  # in the gap between the arms
    R("fo", "MT", 6, top_up(cwa, "MT"), (1168, yt))
    C.mim_gnd(cwa, (0, 1), w=3)

    bl, br = lwl["out"], lwr["out"]
    yo = bl[1]
    riso = res(D.R["RISO"], "hi", (bl[0] + br[0]) / 2, yo, vertical=False)
    C.keepout.append((riso["bbox"].enlarged(kdb.DVector(3, 3)), "res"))   # no ground-fill sliver (M1.1)
    ha, hb = sorted((riso["a"], riso["b"]))                        # left / right head
    C.label("lo1", "M2", *ha, size=0.5)
    C.label("lo2", "M2", *hb, size=0.5)
    xa, xb = ha[0] - 5.0, hb[0] + 5.0
    R("lo1", "MT", 6, bl, (xa, yo), e="M2")
    R("lo2", "MT", 6, br, (xb, yo), e="M2")
    C.rect("M2", xa - 3, yo - 3, ha[0] + 0.6, yo + 3)
    C.rect("M2", hb[0] - 0.6, yo - 3, xb + 3, yo + 3)
    cwb = mim(D.C["CW"], bl[0], 160)
    cwc = mim(D.C["CW"], br[0], 160)
    R("lo1", "MT", 8, bl, (bl[0], 125), (1068, 125), (1068, 100))
    R("lo2", "MT", 8, br, (br[0], 125), (1268, 125), (1268, 100))
    top_up(cwb, "MT")
    top_up(cwc, "MT")
    C.mim_gnd(cwb, (0, -1), w=3)
    C.mim_gnd(cwc, (0, -1), w=3)
    block("LPF", lf["bbox"], cf1["bbox"], cf2["bbox"])
    block("Wilkinson", lwl["bbox"], lwr["bbox"], cwb["bbox"], cwc["bbox"], cwa["bbox"])
    return t


'''
s = s[:a] + NEW + s[b:]

# ---------------------------------------------------------------- IF routes to the right edge
sub('''    R("ifp", "M4", 4, mix["ifp"], (990, 100), (1000, 100))
    R("ifn", "M4", 4, mix["ifn"], (1015, 130), (1100, 130), (1100, 100))''',
    '''    # ch6 (v3): IF to the right-edge pads, in the channel between the Wilkinson and the LPF
    R("ifp", "M4", 4, mix["ifp"], (990, 465), (1345, 465), (1345, 560), (1360, 560))
    R("ifn", "M4", 4, mix["ifn"], (1015, 475), (1335, 475), (1335, 660), (1360, 660))''')

if die_w:
    s = re.sub(r"DIE_W, DIE_H = [0-9.]+, ([0-9.]+)", rf"DIE_W, DIE_H = {float(die_w)}, \1", s)
assert s != orig
open(p, "w", encoding="utf-8").write(s)
print("patched", p, "die_w", die_w or "unchanged")
