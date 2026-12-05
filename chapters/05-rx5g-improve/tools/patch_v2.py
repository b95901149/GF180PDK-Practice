#!/usr/bin/env python3
"""Chapter 5, stage 2: put every improvement into the project itself (after patch_project.py).

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/patch_v2.py

design.py  : optimized spirals (tools/spiral_opt.py), C_EX for the ESD capacitance (topic 5),
             split mixer tail MTMH + R_DEG (topic 7), ESD diode size
blocks.py  : ESD diodes at the LNA input, split tail + degeneration resistor in the mixer
sim.py     : load the PDK diode models (corner follows the FET corner for ff/ss)
lay_lib.py : MIM_L_MK (117/10) under every MIM (topic 3: the LVS deck needs it)
C_D and C_T are reduced by the extra parasitic capacitance of the new spirals (first-order re-tune).
Idempotent; Windows line endings are kept.
"""
import json
from pathlib import Path

TUT = Path(__file__).resolve().parents[1]


def patch(fn, pairs):
    p = Path(fn)
    raw = p.read_bytes().decode("utf-8-sig") if p.read_bytes()[:3] == b"\xef\xbb\xbf" else p.read_bytes().decode()
    bom = p.read_bytes()[:3] == b"\xef\xbb\xbf"
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert old in s, f"{fn}: text not found:\n{old}"
        s = s.replace(old, new, 1)
    out = (s.replace("\n", "\r\n") if crlf else s).encode()
    p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + out)
    print("patched", fn)


opt = json.loads((TUT / "data" / "spiral_opt.json").read_text())
sp_old = {"LG": '"LG":   Spiral("ind_lg", 3.5, 10, 2, 223.5)', "LS": '"LS":   Spiral("ind_ls", 1.5, 10, 2, 132.5)',
          "LD": '"LD":   Spiral("ind_ld", 3.5, 10, 2, 207.0)', "LT": '"LT":   Spiral("ind_lt", 2.5, 10, 2, 140.0)',
          "LF": '"LF":   Spiral("ind_lf", 3.5, 10, 2, 170.0)', "LW": '"LW":   Spiral("ind_lw", 3.5, 10, 2, 180.0)'}
pairs = []
for k, old in sp_old.items():
    n = opt[k]["new"]
    pairs.append((old, f'"{k}":   Spiral("ind_{k.lower()}", {n["n"]:g}, {n["w"]:g}, {n["s"]:g}, {n["dout"]:g})'))
pairs += [
    ('    "MTM":  dict(w=80, nf=8, m=1, l=1.0),        # mixer tail, 20 x MR2\n',
     '    "MTM":  dict(w=80, nf=8, m=1, l=1.0),        # mixer tail, 20 x MR2 (v1.1; ch5 uses MTMH)\n'
     '    "MTMH": dict(w=40, nf=4, m=1, l=1.0),        # ch5: half tail, one per RF transistor\n'),
    ('    "CEX": 0.13e-12,     # extra gate-source capacitance',
     '    "CEX": 0.27e-12,     # extra gate-source capacitance (ch5: 0.13 -> 0.21 ff band, -> 0.27 with ESD)'),
    ('    "RBM": 10e3,         # mixer RF gate bias\n',
     '    "RBM": 10e3,         # mixer RF gate bias\n    "RDEG": 200.0,       # ch5: mixer RF source degeneration (IIP3)\n'),
    # the spirals' parasitic C grew (spiral_opt.py "extra Cp"): take it out of the tank tuning caps
    ('    "CD": 0.21e-12,      # LNA drain tank trim, retuned post-layout (0.29 pF pre-layout)',
     '    "CD": 0.17e-12,      # LNA drain tank trim (ch5: 0.21 - 44 fF extra C of the new LD)'),
    ('    "CT": 0.38e-12,      # VCO fixed tank cap (differential)',
     '    "CT": 0.37e-12,      # VCO fixed tank cap (differential; ch5: -11 fF for the new LT)'),
    ("IBIAS = 100e-6\n", "IBIAS = 100e-6\n# ch5: RF input ESD, one strip of ESD_L x 1 um per diode (pd2nw to VDD18, nd2ps to GND)\nESD_L = 100.0\nESD_N = 1\n"),
]
patch("design.py", pairs)

patch("blocks.py", [
    # DRC HRES.4: the strip is drawn +-w/2 around its centre, so w must be a multiple of 10 nm
    ("/ r / 0.005) * 0.005", "/ r / 0.01) * 0.01"),
    ('        ".subckt lna rfin out vdd vb gnd",\n',
     '        ".subckt lna rfin out vdd vb gnd",\n'
     '        f"Desdp rfin vdd diode_pd2nw_03v3 area={D.ESD_N * D.ESD_L:g}p pj={D.ESD_N * (2 * D.ESD_L + 2):g}u",\n'
     '        f"Desdn gnd rfin diode_nd2ps_03v3 area={D.ESD_N * D.ESD_L:g}p pj={D.ESD_N * (2 * D.ESD_L + 2):g}u",\n'),
    ('        fet("mrf1", "n1", "rf", "tail", "gnd", F["MRF"]),\n'
     '        fet("mrf2", "n2", "rfn", "tail", "gnd", F["MRF"]),\n'
     '        fet("mtm", "tail", "vbt", "gnd", "gnd", F["MTM"], rg=False),\n',
     '        fet("mrf1", "n1", "rf", "tail", "gnd", F["MRF"]),\n'
     '        fet("mrf2", "n2", "rfn", "tailb", "gnd", F["MRF"]),\n'
     '        # ch5: split tail (no DC drop across R_DEG) + source degeneration between the two sources\n'
     '        fet("mtma", "tail", "vbt", "gnd", "gnd", F["MTMH"], rg=False),\n'
     '        fet("mtmb", "tailb", "vbt", "gnd", "gnd", F["MTMH"], rg=False),\n'
     '        res("rdeg", "tail", "tailb", R["RDEG"], "hi", "gnd"),\n'),
])

patch("sim.py", [
    (".lib {MODELS}/sm141064.ngspice res_typical\n",
     ".lib {MODELS}/sm141064.ngspice res_typical\n.lib {MODELS}/sm141064.ngspice diode_typical\n"),
    ('header = header.replace("mimcap_typical", f"mimcap_{corner}").replace("res_typical", f"res_{corner}")',
     'header = header.replace("mimcap_typical", f"mimcap_{corner}").replace("res_typical", f"res_{corner}")'
     '.replace("diode_typical", f"diode_{corner}")'),
])

patch("lay_lib.py", [
    ('"CAP_MK": (117, 5),', '"CAP_MK": (117, 5), "MIM_L_MK": (117, 10),'),
    ('"MIM_L_MK": (117, 10),', '"MIM_L_MK": (117, 10), "LVPWELL": (204, 0),'),
    ('        self.rect("FUSETOP", x - h, y - h, x + h, y + h)\n',
     '        self.rect("FUSETOP", x - h, y - h, x + h, y + h)\n'
     '        self.rect("MIM_L_MK", x - h, y - h, x + h, y - h + 0.1)      # ch5: LVS needs the length marker\n'),
])

# ----------------------------------------------------------------------------- layout
ESD_FN = '''

# =========================================================================== RF input ESD (ch5)
def esd_cell(key, x, y):
    """PDK diode strip (tools/make_esd_cells.py -> lay/fets/esd_*.gds) with its lower-left corner at (x, y)."""
    if key not in C._fets:
        tmp = kdb.Layout()
        tmp.read(str(ROOT / "lay" / "fets" / f"{key}.gds"))
        dst = C.layout.create_cell(key)
        dst.copy_tree(tmp.top_cell())
        C._fets[key] = dst
    C.top.insert(kdb.DCellInstArray(C._fets[key].cell_index(), kdb.DTrans(kdb.DVector(x, y))))


def place_esd():
    """Dual-diode ESD next to the RF pad: nd2ps (pad -> gnd) and pd2nw (pad -> vdd18), 100 x 1 um each.
    Strip layout of each cell (x from its origin): 0-0.36 tie (P+ for nd2ps, N-well tap for pd2nw),
    0.84-1.84 the diode junction (N+ for nd2ps, P+ for pd2nw), 0-100 in y."""
    y0, y1 = 700.0, 800.0
    xn, xp = 108.0, 116.0
    esd_cell("esd_n", xn, y0)
    esd_cell("esd_p", xp, y0)
    # the LVS deck takes the P side of nd2ps from LVPWELL (tied to gnd through the P+ strip): draw it
    C.rect("LVPWELL", xn - 0.6, y0 - 0.6, xn + 2.44, y1 + 0.6)
    # pad side: full-height stacks Metal1 -> MetalTop on both junction strips, joining the rfin wire
    for x in (xn, xp):
        C.stack(x + 0.84, y0 + 0.5, x + 1.84, y1 - 0.5, "M1", "MT")
    # nd2ps substrate tie -> Metal1 of the ground pad below (gnd_rf1, Metal1 plate up to y = 690)
    C.rect("M1", xn - 4.0, y0 - 14.0, xn + 0.36, y1)
    C.rect("M1", 96.0, y0 - 14.0, xn + 0.36, y0 - 10.0)
    C.label("gnd", "M1", xn - 2.0, y0 + 50.0, size=0.5)
    # pd2nw N-well tap -> vdd18 (Metal4 branch from the vdd18 riser at (125, 921), see place_supplies)
    C.rect("M1", xp - 3.0, y0, xp + 0.36, y1)
    C.stack(xp - 2.8, y0 + 0.5, xp - 0.3, y1 - 0.5, "M1", "M4")
    R("vdd18", "M4", 2.5, (125, 921), (xp - 1.55, 921), (xp - 1.55, y1 - 0.5), tag="vdd18_esd")
    bb = dbox(xn - 4.5, y0 - 14.5, xp + 2.8, y1 + 0.5)
    C.keepout.append((bb, "esd"))
    block("RF ESD", bb)
'''
# re-runnable: drop an ESD block inserted by an earlier run, the current one is inserted below
lt = Path("layout_top.py")
_b = lt.read_bytes()
_t = _b.decode("utf-8-sig")
_nl = "\r\n" if "\r\n" in _t else "\n"
_i = _t.find(_nl * 2 + "# =========================================================================== RF input ESD (ch5)")
_j = _t.find(_nl * 2 + "def main():")
if 0 <= _i < _j:
    _t = _t[:_i] + _t[_j:]
    lt.write_bytes((b"\xef\xbb\xbf" if _b[:3] == b"\xef\xbb\xbf" else b"") + _t.encode())
patch("layout_top.py", [
    ('    mtm = C.fet("MTM", 850, 520)\n',
     '    mtma = C.fet("MTMH", 820, 520)        # ch5: split tail, one half under each RF transistor\n'
     '    mtmb = C.fet("MTMH", 880, 520)\n'),
    ('    td = C.tap(mtm, "drain", "tail", at=0.5, span=3)\n'
     '    C.src_to_tie(mtm, at=(0.12, 0.3, 0.7, 0.88))\n'
     '    tg = C.tap(mtm, "gate", "vbt", at=0.5, span=3)\n'
     '    R("vbt", "M3", 1, tg, (tg[0], 490))\n'
     '    s1 = C.tap(mrf1, "source", "tail", at=0.8, span=1.5)\n'
     '    s2 = C.tap(mrf2, "source", "tail", at=0.2, span=1.5)\n'
     '    R("tail", "M3", 1.5, s1, (s1[0], 535), (s2[0], 535), s2)\n'
     '    R("tail", "M3", 2, (td[0], 535), td)\n',
     '    tda = C.tap(mtma, "drain", "tail", at=0.5, span=3)\n'
     '    tdb = C.tap(mtmb, "drain", "tailb", at=0.5, span=3)\n'
     '    for m_ in (mtma, mtmb):\n'
     '        C.src_to_tie(m_, at=(0.15, 0.85))\n'
     '        tg = C.tap(m_, "gate", "vbt", at=0.5, span=3)\n'
     '        R("vbt", "M3", 1, tg, (tg[0], 490))\n'
     '    s1 = C.tap(mrf1, "source", "tail", at=0.8, span=1.5)\n'
     '    s2 = C.tap(mrf2, "source", "tailb", at=0.2, span=1.5)\n'
     '    # ch5: source degeneration between the two halves (no DC current through it)\n'
     '    rdeg = res(D.R["RDEG"], "hi", 850, 535, vertical=False, net=("tail", "tailb"))\n'
     '    R("tail", "M3", 1.5, s1, (s1[0], 535), rdeg["a"], e="M2")\n'
     '    R("tail", "M3", 2, tda, (tda[0], 535), (s1[0], 535))\n'
     '    R("tailb", "M3", 1.5, s2, (s2[0], 535), rdeg["b"], e="M2")\n'
     '    R("tailb", "M3", 2, tdb, (tdb[0], 535), (s2[0], 535))\n'),
    ('    rdn = res(D.R["RDUM"], "hi", 1100, 830, net=("dn", "vddv"))\n'
     '    rdp = res(D.R["RD"], "hi", 1140, 830, net=("dp", "vddv"))\n',
     '    # ch5: ppolyf_u_1k 50 ohm = 2 um long, 44.6 um wide: lying (heads left/right) so both fit\n'
     '    rdn = res(D.R["RDUM"], "hi", 1100, 835, vertical=False, net=("dn", "vddv"))\n'
     '    rdp = res(D.R["RD"], "hi", 1140, 835, vertical=False, net=("dp", "vddv"))\n'),
    ('    C.tie_fets += [mtm, mrf1, mrf2] + mlo\n    block("Mixer", mtm["bbox"],',
     '    C.tie_fets += [mtma, mtmb, mrf1, mrf2] + mlo\n    block("Mixer", mtma["bbox"], mtmb["bbox"], rdeg["bbox"],'),
    ("    place_supplies(lna, vco, buf)\n", "    place_supplies(lna, vco, buf)\n    place_esd()\n"),
    # ---- floorplan fixes for the new spiral sizes (found from the LVS shorts and DRC, tools/spiral_bisect.sh)
    # LS: keep its lead (and the s1 MetalTop route) at y = 881.25; lower, the route touches the LG exit stack (g1)
    ('    ls = C.spiral(SP["LS"], 560, 800, "LS", rot=270)',
     '    ls = C.spiral(SP["LS"], 560, 861.25 - (SP["LS"].dout - SP["LS"].w) / 2, "LS", rot=270)'),
    # LG moved M1/M2 left of x = 392: the cascode-gate Metal3 jog would cross d1 -> straight down to Metal4
    ('    R("vdd18", "M3", 1, gt, (gt[0], 921.0), (392.0, 921.0), e="M4", tag="vdd18_cg")\n',
     '    R("vdd18", "M3", 1, gt, (gt[0], 921.0), e="M4", tag="vdd18_cg")\n'),
    # LD: lead under the M2 drain for any size (was the fixed 98.5 = (207 - 10) / 2), bottom above the d2 strap
    ('    ld = C.spiral(SP["LD"], dd[0] - 98.5, 1080, "LD", rot=90)',
     '    ld = C.spiral(SP["LD"], dd[0] - (SP["LD"].dout - SP["LD"].w) / 2, 1090, "LD", rot=90)'),
    # vdd18 riser moved out of the larger LD (x 170 -> 125, y 1200 -> 1218)
    ('(300, 1290), (300, 1200), (170, 1200), (170, 921), (290, 921)',
     '(300, 1290), (300, 1218), (125, 1218), (125, 921), (290, 921)'),
    # vtune riser: the larger LT1 puts its inner-exit stack on x = 650; jog left below LT1 (y = 850) and rise
    # at x = 630, clear of LT1 and of the LS ground stack (x <= 637.75, y < 803)
    ('vco["vtune"], (650, 1380), (1300, 1380)', 'vco["vtune"], (650, 850), (630, 850), (630, 1380), (1300, 1380)'),
    # LT: the tank routes end at the old lead points (vx -+ 35, vy + 20): place the larger spirals so their
    # leads stay there (centre = lead + a, a = (dout - w) / 2); otherwise one tank side is open (LVS)
    ('    lt1 = C.spiral(SP["LT"], vx - 100, vy + 105, "LT1", rot=90)\n'
     '    lt2 = C.spiral(SP["LT"], vx + 100, vy + 105, "LT2", rot=90, flip=True)\n',
     '    aT = (SP["LT"].dout - SP["LT"].w) / 2\n'
     '    lt1 = C.spiral(SP["LT"], vx - 35 - aT, vy + 40 + aT, "LT1", rot=90)\n'
     '    lt2 = C.spiral(SP["LT"], vx + 35 + aT, vy + 40 + aT, "LT2", rot=90, flip=True)\n'),
    # R_ISO (100 ohm ppolyf_u_1k) is only 2 um long: two 6 um stacks on its heads overlap (lo1-lo2 short,
    # DRC V2.1 ...): land them 5 um away and reach the heads with Metal2 straps
    ('    R("lo1", "MT", 6, b, (b[0], riso["b"][1]), e="M2")\n    R("lo2", "MT", 6, c, (c[0], riso["a"][1]), e="M2")\n',
     '    yb, ya = riso["b"][1] + 5.0, riso["a"][1] - 5.0\n'
     '    R("lo1", "MT", 6, b, (b[0], yb), e="M2")\n'
     '    R("lo2", "MT", 6, c, (c[0], ya), e="M2")\n'
     '    C.rect("M2", b[0] - 3, riso["b"][1] - 0.6, b[0] + 3, yb + 3)\n'
     '    C.rect("M2", c[0] - 3, ya - 3, c[0] + 3, riso["a"][1] + 0.6)\n'),
    ("\n\ndef main():\n", ESD_FN + "\n\ndef main():\n"),
])
