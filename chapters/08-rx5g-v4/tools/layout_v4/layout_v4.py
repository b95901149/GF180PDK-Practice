"""Chapter 8: top-level layout of RX-5G v4 (I/Q receiver), GF180MCU 5LM, MetalTop 11 kA, MIM-A.

Extends the v3.1 generator (layout_top_v31.py): unchanged block functions are reused through block groups
(lay_lib.group_begin / group_end: each block is drawn in its v3.1 coordinates and moved / mirrored / rotated
into the v4 floorplan; a rename map gives a copied block its own net names).
New in v4: quadrature LO chain (isobuf, RC-CR, I and Q buffers, biasq, vcmiq), second mixer (Q, mirrored,
labels q_*), ESD per data/esd_plan.md (RF diodes redrawn, local supply clamps, signal-pad diodes), one pad
ring with a 20 um pad keep-out, Metal1 ground mesh.

Run with the gLayout venv python (klayout.db) in the layout project directory:
    glayout-venv/python.exe layout_v4.py
Writes lay/rx5g_top.gds, lay/routes.json, lay/area.json, lay/terminals.json.
"""
from __future__ import annotations

import json

import klayout.db as kdb

import design as D
import layout_top_v31 as V
from lay_lib import CONT, ROOT, Chip, Route, dbox, tx

C = Chip("rx5g_top")
V.C = C                       # the reused v3.1 block functions draw into this chip
C.li["NWELL"] = C.layout.layer(21, 0)
C.li["DIODE_MK"] = C.layout.layer(115, 5)
SP = V.SP
R, mim, top_up, bot_up, res, block = V.R, V.mim, V.top_up, V.bot_up, V.res, V.block

# --------------------------------------------------------------------------- floorplan (um)
DIE_W, DIE_H = 1900.0, 1700.0
SEAL = 40.0                   # die edge -> pad metal (seal ring room)
PAD = 80.0
PKO = 16.0                    # pad metal -> other-net metal (= 20 um from the 72 um opening)
AX = 770.0                    # I/Q mirror axis (v4 y)
TM = kdb.DTrans(90.0, 300.0)                   # LNA, bias, mixer I, vdd18 supply, RF clamp 1 (v3.1 -> v4)
TQ = kdb.DTrans(0, True, 90.0, 1240.0)         # mixer Q: mirror of mixer I about v3.1 y = 470 (v4 y = AX)
TC2 = kdb.DTrans(0, True, 90.0, 1800.0)        # RF clamp 2: mirror of clamp 1 about the rfin pad (v4 y 1050)
TR = kdb.DTrans(460.0, 440.0)                  # VCO, LO buffer, LPF, Wilkinson
CXB = 1250.0                  # I / Q buffer centre line
TIB = kdb.DTrans(CXB, AX)                      # I buffer (local y = 0 on the axis)
TQB = kdb.DTrans(0, True, CXB, AX)             # Q buffer: mirror image of the I buffer
XVB = 28.0                    # vbq Metal2 column, buffer-local x (v4 1278)
XVC = 72.0                    # vcmiq Metal2 spine, buffer-local x (v4 1322)
XVD = -58.0                   # vdd33 Metal4 branch column, buffer-local x (v4 1192; phase 4a, was -75)
QREN = {n: "q_" + n for n in ("tail", "tailb", "rfn", "mx_n1", "mx_n2", "lopi", "loni", "ifp", "ifn")}
YBUS = (186.0, 226.0)         # vdd33 bus (Metal2-4), bottom band
pads = {}
CL_BIG = []                   # (BigFET dict) of every clamp, tied to ground with 4 wide bridges
ESD_BOX = []                  # diode blocks (also used by the pad keep-out check)


def pad(name, x, y, gnd=False):
    """Pad metal (80 um) centred at (x, y). Non-ground pads get a keep-out of PKO around the metal."""
    pads[name] = C.pad(x, y, "gnd" if gnd else name, PAD, gnd=gnd)
    if not gnd:
        h = PAD / 2 + PKO - 2.0          # ground_fill adds its own 2 um margin
        C.keepout.append((dbox(x - h, y - h, x + h, y + h), "pad"))
    return pads[name]


def place_pads():
    c = SEAL + PAD / 2                      # pad centre distance from the die edge (all four sides)
    for n, y, g in (("gnd_rf1", 950, True), ("rfin", 1050, False), ("gnd_rf2", 1150, True), ("vdd18", 1580, False)):
        pad(n, c, y, g)
    for n, x, g in (("gnd_b1", 200, True), ("ibias", 640, False), ("ifp", 760, False), ("ifn", 880, False),
                    ("q_ifp", 1000, False), ("q_ifn", 1120, False), ("vdd33", 1260, False),
                    ("gnd_lo_a", 1428, True), ("lo1", 1528, False), ("gnd_lo_b", 1628, True), ("lo2", 1728, False),
                    ("gnd_lo_c", 1828, True)):
        pad(n, x, c, g)
    for n, x, g in (("gnd_t1", 760, True), ("vddv", 1560, False), ("gnd_t2", 1680, True), ("vtune", 1800, False)):
        pad(n, x, DIE_H - c, g)


# --------------------------------------------------------------------------- ESD diode strips
def diode(kind, x0, y0, L, horiz=True, flip=False, j_top="MT", tie_w=0.0, tie_top=None, tie_ext=0.0, tie_ext_layer="M1"):
    """Diode strip as the PDK cells lay/fets/esd_*.gds, any length L.  Across the strip (u): tie 0-0.36,
    junction 0.84-1.84; kind n = nd2ps (N+ junction in LVPWELL, P+ tie = gnd), p = pd2nw (P+ junction in
    N-well, N+ tie = rail).  horiz: strip along +x from x0 (u along +y from y0, or along -y from y0 + 1.84 when
    flip); else along +y from y0 (u along +x).  tie_w widens the tie Metal1 away from the junction, tie_top
    stacks it up to that metal, tie_ext extends the tie metal (tie_ext_layer) beyond both strip ends."""
    def B(u1, u2, v1, v2):
        if flip:
            u1, u2 = 1.84 - u2, 1.84 - u1
        if horiz:
            return (x0 + v1, y0 + u1, x0 + v2, y0 + u2)
        return (x0 + u1, y0 + v1, x0 + u2, y0 + v2)
    for u1, u2 in ((0.0, 0.36), (0.84, 1.84)):
        C.rect("COMP", *B(u1, u2, 0, L))
        C.rect("M1", *B(u1, u2, 0, L))
        C.via_fill("CONT", *B(u1 - 0.002, u2 + 0.002, 0, L), rule=CONT)
    tie_imp, j_imp = ("PPLUS", "NPLUS") if kind == "n" else ("NPLUS", "PPLUS")
    C.rect(tie_imp, *B(-0.16, 0.52, -0.16, L + 0.16))
    C.rect(j_imp, *B(0.68, 2.0, -0.16, L + 0.16))
    if kind == "n":
        C.rect("DIODE_MK", *B(-0.16, 2.0, -0.16, L + 0.16))
        C.rect("LVPWELL", *B(-0.6, 2.44, -0.6, L + 0.6))
    else:
        C.rect("NWELL", *B(-0.12, 2.27, -0.43, L + 0.43))
        C.rect("DIODE_MK", *B(0.84, 1.84, 0, L))
    if j_top:
        C.stack(*B(0.84, 1.84, 0.5, L - 0.5), "M1", j_top)
    if tie_w:
        C.rect("M1", *B(-tie_w, 0.36, 0, L))
    if tie_top:
        C.stack(*B(-tie_w + 0.2, -0.3, 0.5, L - 0.5), "M1", tie_top)
    if tie_ext:
        if tie_ext_layer == "M1":
            C.rect("M1", *B(-tie_w, 0.36, -tie_ext, L + tie_ext))
        else:
            C.rect(tie_ext_layer, *B(-tie_w + 0.2, -0.3, -tie_ext, L + tie_ext))
    return B


def fingers(x1, y1, x2, y2, w=20.0, gap=6.0, layer="M4"):
    """Bus link of via-less metal as vertical fingers (w wide, gap apart): never 30 x 30 um solid (MSLOT.1)."""
    x = x1
    while x < x2 - 1.0:
        C.rect(layer, x, y1, min(x + w, x2), y2)
        x += w + gap


def esd_pad_block(px, rail="vdd33", L=100.0):
    """Two pd2nw (to the rail) + two nd2ps (to gnd) strips of L um across the lead of a bottom-edge pad, just
    above the pad keep-out; nd2ps ties to the ground plane through Metal1 at both strip ends, pd2nw ties to
    the vdd33 bus (Metal4, YBUS) over the strip and at both ends."""
    x0 = px - L / 2
    for y in (140.0, 146.0):
        diode("n", x0, y, L, tie_w=1.5, tie_ext=8.0)
    for y in (156.0, 163.0):
        diode("p", x0, y, L, flip=True, tie_w=2.5, tie_top="M4", tie_ext=6.0, tie_ext_layer="M4")
    for xa, xb in ((x0 - 10, x0 - 2), (x0 + L + 2, x0 + L + 10)):
        C.rect("M1", xa, 138.5, xb, 146.36)
        C.label("gnd", "M1", (xa + xb) / 2, 142.0, size=0.5)
    for xa, xb in ((x0 - 6, x0 - 2.3), (x0 + L + 2.3, x0 + L + 6)):
        C.rect("M4", xa, 157.6, xb, YBUS[0] + 1)
    C.rect("M4", x0, 164.6, x0 + L, YBUS[0] + 1)
    bb = dbox(x0 - 1, 138.0, x0 + L + 1, 168.0)
    C.keepout.append((bb, "esd"))
    ESD_BOX.append(bb)


# --------------------------------------------------------------------------- v3.1 blocks with v4 edits
def place_bias_v4():
    """v3.1 place_bias without the cross-chip routes (drawn in place_main) and with CCMR moved away from
    the lnaout trunk.  Coordinates: v3.1 frame (group TM)."""
    t = {}
    mr1 = C.fet("MR1", 200, 400)
    mc = C.fet("MC", 240, 400)
    mp1 = C.fet("MP1", 290, 400)
    mp2 = C.fet("MP2", 330, 400)
    mr2 = C.fet("MR2", 380, 400)
    R("ibias_g", "M3", 1.5, (300, 330), (300, 385))
    t["ibias"] = (300, 330)
    R("ibias_g", "M3", 1, (192, 385), (300, 385))
    g = C.tap(mr1, "gate", "ibias_g", at=0.5, span=0.5)
    R("ibias_g", "M3", 0.5, g, (g[0], 385))
    d = C.tap(mr1, "drain", "ibias_g", at=0.5, span=1.5)
    R("ibias_g", "M3", 0.5, d, (d[0], 412), (192, 412), (192, 385))
    C.src_to_tie(mr1, w=0.5, outside=True)
    g = C.tap(mc, "gate", "ibias_g", at=0.5, span=0.5)
    R("ibias_g", "M3", 0.5, g, (g[0], 385))
    C.src_to_tie(mc, w=0.5, outside=True)
    d = C.tap(mc, "drain", "pg", at=0.5, span=1.5)
    R("pg", "M3", 0.5, d, (d[0], 415), (290, 415))
    d = C.tap(mp1, "drain", "pg", at=0.5, span=2)
    R("pg", "M3", 0.5, d, (d[0], 415))
    g = C.tap(mp1, "gate", "pg", at=0.5, span=1)
    R("pg", "M3", 0.5, g, (g[0], 388), (282, 388), (282, 415), (d[0], 415))
    R("pg", "M3", 0.5, (g[0], 388), (330, 388))
    g = C.tap(mp2, "gate", "pg", at=0.5, span=1)
    R("pg", "M3", 0.5, g, (g[0], 388))
    for m in (mp1, mp2):
        s = C.tap(m, "source", "vdd33", at=0.5, span=2, up="M4")
        R("vdd33", "M4", 0.5, s, (s[0], 420), tag="vdd33_bias")
        tx_, ty_ = C.tie_tap(m, "vdd33", "N", span=1.5, dx=3.5)
        C.stack(tx_ - 0.75, ty_ - 0.25, tx_ + 0.75, ty_ + 0.25, "M3", "M4")
        R("vdd33", "M4", 0.5, (tx_, ty_), (tx_, 420), tag="vdd33_bias")
    R("vdd33", "M4", 3, (280, 420), (600, 420), tag="vdd33_bias")
    t["vdd33"] = (600, 420)
    d = C.tap(mp2, "drain", "vbt", at=0.5, span=2)
    R("vbt", "M3", 0.5, d, (d[0], 412), (395, 412))
    d = C.tap(mr2, "drain", "vbt", at=0.5, span=2)
    R("vbt", "M3", 0.5, d, (d[0], 412))
    g = C.tap(mr2, "gate", "vbt", at=0.5, span=1)
    R("vbt", "M3", 0.5, g, (g[0], 390), (395, 390), (395, 412))
    C.src_to_tie(mr2, w=0.5, outside=True)
    cvbt = mim(D.C["CDEC"], 400, 280)
    R("vbt", "M3", 1.5, cvbt["top"], (400, 390), (395, 390))
    t["vbt"] = (395, 412)
    rvb = res(2000.0, "hi", 270, 360, net=("ibias_g", "vb"))
    R("ibias_g", "M3", 1, rvb["a"], (300, rvb["a"][1]), s="M2")
    R("vb", "M4", 1.5, rvb["b"], (rvb["b"][0], 368), (510, 368), s="M2")
    cvb = mim(D.C["CDEC"], 510, 280)
    R("vb", "M4", 1.5, top_up(cvb, "M4", 6), (510, 368))
    R("vb", "M4", 1.5, (460, 368), (460, 410))
    R("vb", "M3", 1.5, (460, 410), (460, 430), s="M4", e="M4")
    t["vb"] = (460, 430)
    r1 = res(D.R["RDIV1"], "hi", 540, 430, net=("vdd33", "vcmlo"))
    r2 = res(D.R["RDIV2"], "hi", 555, 430, net=("vcmrf", "vcmlo"))
    r3 = res(D.R["RDIV3"], "hi", 575, 410, net=("gnd", "vcmrf"))
    R("vdd33", "M4", 1, r1["a"], (r1["a"][0], 420), s="M2", tag="vdd33_bias")
    R("vcmlo", "M2", 1, r1["b"], (r2["b"][0], r1["b"][1]), r2["b"])
    R("vcmlo", "M2", 1.5, r1["b"], (540, 495), (705, 495))
    t["vcmlo"] = (705, 495)
    R("vcmrf", "M2", 1, r2["a"], (565, r2["a"][1]), (565, r3["b"][1]), r3["b"])
    t["vcmrf"] = r3["b"]
    C.gnd_strap(*r3["a"], "M1", (0, -1), w=1.5)
    ccml = mim(D.C["CDEC"], 560, 610, side="N")
    R("vcmlo", "M3", 1.5, (560, 495), ccml["top"], s="M2")
    ccmr = mim(D.C["CDEC"], 180, 280)                     # v4: left of the bias FETs
    # Metal3 riser, MetalTop over the vbt Metal3 riser (x 395) and the vb Metal4 (x 460), Metal3 down to the cap
    R("vcmrf", "M3", 1.5, r3["b"], (575, 450), s="M2")
    R("vcmrf", "MT", 1.5, (575, 450), (180, 450), s="M3", e="M3")
    R("vcmrf", "M3", 1.5, (180, 450), ccmr["top"])
    C.mim_gnd(ccmr, (0, -1), w=4, vw=3)
    for c_ in (cvbt, cvb):
        C.mim_gnd(c_, (0, -1), w=4, vw=3)
    C.mim_gnd(ccml, (0, 1), w=4, vw=3)
    C.tie_fets += [mr1, mc, mr2]
    block("Bias", mr1["bbox"], mr2["bbox"], cvbt["bbox"], cvb["bbox"], ccml["bbox"], ccmr["bbox"], r3["bbox"])
    return t


def place_buffer_v4():
    """v3.1 LO buffer; the vbt / vcmrf feeds end at the block edge (terminals)."""
    t = {}
    mbn = C.fet("MB", 1100, 800)
    mbp = C.fet("MB", 1140, 800)
    mtb = C.fet("MTB", 1120, 755)
    cbin = mim(D.C["CBI"], 1075, 838)
    cbip = mim(D.C["CBI"], 1168, 770, side="N")
    t["tn"] = top_up(cbin, "MT")
    t["tp"] = top_up(cbip, "MT")
    gn = C.tap(mbn, "gate", "gn", at=0.5, span=2)
    gp = C.tap(mbp, "gate", "gp", at=0.5, span=2)
    R("gn", "M3", 1, cbin["bot"], (cbin["bot"][0], 785), (gn[0], 785), gn)
    R("gp", "M3", 1, cbip["bot"], (cbip["bot"][0], 785), (gp[0], 785), gp)
    rbbn = res(D.R["RBB"], "hi", 1086, 772, net=("vcmrf", "gn"))
    rbbp = res(D.R["RBB"], "hi", 1152, 772, net=("vcmrf", "gp"))
    R("gn", "M3", 1, rbbn["b"], (rbbn["b"][0], 785), s="M2")
    R("gp", "M3", 1, rbbp["b"], (rbbp["b"][0], 785), s="M2")
    R("vcmrf", "M2", 1, (1060, 735), (rbbp["a"][0], 735), rbbp["a"])
    R("vcmrf", "M2", 1, (rbbn["a"][0], 735), rbbn["a"])
    t["vcmrf"] = (1060, 735)
    sn = C.tap(mbn, "source", "bs", at=0.8, span=1)
    sp_ = C.tap(mbp, "source", "bs", at=0.2, span=1)
    R("bs", "M3", 1.5, sn, (sn[0], 775), (sp_[0], 775), sp_)
    bd = C.tap(mtb, "drain", "bs", at=0.5, span=2)
    R("bs", "M3", 2, (1120, 775), bd)
    C.src_to_tie(mtb, at=(0.1, 0.25, 0.75, 0.9))
    bg = C.tap(mtb, "gate", "vbt", at=0.5, span=3)
    R("vbt", "M3", 1, bg, (1120, 728), (1045, 728))
    t["vbt"] = (1045, 728)
    dn = C.tap(mbn, "drain", "dn", at=0.4, span=1.5, up="M4")
    dp = C.tap(mbp, "drain", "dp", at=0.6, span=1.5, up="M4")
    rdn = res(D.R["RDUM"], "hi", 1100, 835, vertical=False, net=("dn", "vddv"))
    rdp = res(D.R["RD"], "hi", 1140, 835, vertical=False, net=("dp", "vddv"))
    R("dn", "M4", 1.5, dn, (dn[0], 815), (rdn["a"][0], 815), rdn["a"], e="M2")
    R("dp", "M4", 1.5, dp, (dp[0], 815), (rdp["a"][0], 815), rdp["a"], e="M2")
    cbo = mim(D.C["CBO"], 1205, 830)
    R("dp", "M4", 2, (rdp["a"][0], 815), (cbo["top"][0], 815), top_up(cbo, "M4", 4))
    R("vddv", "M4", 3, rdn["b"], (rdn["b"][0], 848), (rdp["b"][0], 848), rdp["b"], s="M2", e="M2", tag="vddv_br")
    t["vddv"] = (1120, 848)
    t["bo"] = bot_up(cbo, "MT")
    C.tie_fets += [mbn, mbp, mtb]
    block("LO buffer", mtb["bbox"], cbin["bbox"], cbip["bbox"], cbo["bbox"], rdn["bbox"], mbp["bbox"])
    return t


def place_lpf_wilk_v4(bo):
    """v3.1 LPF + Wilkinson; CWA keeps 2 x 0.64 pF, CWB/CWC shrink by the lo1/lo2 pad diodes (esd_plan)."""
    t = {}
    lf = C.spiral(SP["LF"], 1225, 600, "LF", flip=True)
    cf1 = mim(D.C["CF1"], 1222, 760)
    R("bo", "MT", 8, bo, (1222, bo[1]), (1222, 725), (lf["out"][0], 725), lf["out"])
    top_up(cf1, "MT")
    C.mim_gnd(cf1, (-1, 0), w=3)
    cy, cxl, cxr = 310.0, 1036.0, 1300.0
    lwl = C.spiral(SP["LW"], cxl, cy, "LWB", rot=180, flip=True)
    lwr = C.spiral(SP["LW"], cxr, cy, "LWC")
    yt = 436.0
    R("fo", "MT", 8, lf["inn"], (lf["inn"][0], yt))
    R("fo", "MT", 8, lwl["inn"], (lwl["inn"][0], yt))
    R("fo", "MT", 8, lwr["inn"], (lwr["inn"][0], yt))
    R("fo", "MT", 8, (lwl["inn"][0], yt), (1385, yt))
    cf2 = mim(D.C["CF2"], 1385, yt)
    top_up(cf2, "MT")
    C.mim_gnd(cf2, (1, 0), w=3)
    cwa = mim(D.C["CWA"], 1168, 395, side="N")
    R("fo", "MT", 6, top_up(cwa, "MT"), (1168, yt))
    C.mim_gnd(cwa, (0, 1), w=3)
    bl, br = lwl["out"], lwr["out"]
    yo = bl[1]
    riso = res(D.R["RISO"], "hi", (bl[0] + br[0]) / 2, yo, vertical=False)
    C.keepout.append((riso["bbox"].enlarged(kdb.DVector(3, 3)), "res"))
    ha, hb = sorted((riso["a"], riso["b"]))
    C.label("lo1", "M2", *ha, size=0.5)
    C.label("lo2", "M2", *hb, size=0.5)
    xa, xb = ha[0] - 5.0, hb[0] + 5.0
    R("lo1", "MT", 6, bl, (xa, yo), e="M2")
    R("lo2", "MT", 6, br, (xb, yo), e="M2")
    C.rect("M2", xa - 3, yo - 3, ha[0] + 0.6, yo + 3)
    C.rect("M2", hb[0] - 0.6, yo - 3, xb + 3, yo + 3)
    cwb = mim(D.C["CW"], bl[0], 160)
    cwc = mim(D.C["CW"], br[0], 160)
    R("lo1", "MT", 8, bl, (bl[0], 125), (1068, 125))
    R("lo2", "MT", 8, br, (br[0], 125), (1268, 125))
    t["lo1"], t["lo2"] = (1068, 125), (1268, 125)
    top_up(cwb, "MT")
    top_up(cwc, "MT")
    C.mim_gnd(cwb, (0, -1), w=3)
    C.mim_gnd(cwc, (0, -1), w=3)
    block("LPF", lf["bbox"], cf1["bbox"], cf2["bbox"])
    block("Wilkinson", lwl["bbox"], lwr["bbox"], cwb["bbox"], cwc["bbox"], cwa["bbox"])
    return t


def place_vdd18_local(lna):
    """v3.1 vdd18 supply (decap bank, cascode / load branches), v3.1 frame; the pad is now at local (-10, 1280)."""
    caps = V.decap_bank("vdd18", [(180, 1290), (290, 1290), (400, 1290), (510, 1290)], 1290, 300)
    R("vdd18", "M4", 10, (-10, 1290), (180, 1290), tag="vdd18")
    R("vdd18", "M4", 6, (300, 1290), (300, 1218), (125, 1218), (125, 921), (290, 921), tag="vdd18_casc")
    R("vdd18", "M4", 6, (290, 921), (392, 921), tag="vdd18_cg")
    R("vdd18", "M4", 6, (180, 1290), (510, 1290), tag="vdd18_bus")
    R("vdd18", "M4", 8, (lna["vdd18_ld"][0], 1290), lna["vdd18_ld"], tag="vdd18_ld")
    cdl = mim(D.C["CDL"], 290, 921)
    top_up(cdl, "M4", 8)
    C.mim_gnd(cdl, (-1, 0), w=3, vw=3)
    block("vdd18 decap", *[c_["bbox"] for c_ in caps])
    block("LNA cascode decap", cdl["bbox"])


def clamp_group(T, pre, supply, name):
    """The ch7 RC clamp (2000 um BigFET, 3 inverters, 280 kohm / 2.5 pF) drawn by V.place_clamp in its v3.1
    frame, moved by T, nets renamed (vdd18 -> supply, cl_* -> pre_*)."""
    ren = {"vdd18": supply, "cl_a": pre + "_a", "cl_n1": pre + "_n1", "cl_n2": pre + "_n2", "cl_n3": pre + "_n3"}
    n0 = len(V.CL_BIG)
    C.group_begin(T, ren)
    V.place_clamp()
    # v3.1 joined the drain bus (y 916-1060) and the inverter / trigger strap (y 1125) through its vdd18
    # riser at x 125; the copies carry their own
    R("vdd18", "M4", 6, (125, 1040), (125, 1128), tag=pre + "_riser")
    C.group_end()
    CL_BIG.extend(tx(f, T) for f in V.CL_BIG[n0:])
    C.blocks[name] = C.blocks.pop("Clamp")


# --------------------------------------------------------------------------- main groups
def place_main():
    """Group TM (v3.1 frame): LNA, bias, mixer I and their routes, vdd18 supply, RF-end clamp 1."""
    C.group_begin(TM)
    lna = V.place_lna()
    bias = place_bias_v4()
    R("vb", "M4", 1.5, bias["vb"], lna["vb"], e="M2")
    mix = V.place_mixer()
    mix["vdd33"] = (725.0, 745.0)
    # vbt: bias -> both mixer tail-gate stubs (I stubs end at y 490, the mirrored Q stubs at y 450) -> east
    R("vbt", "M3", 1.5, bias["vbt"], (395, 470), (985, 470))
    for x in (820, 880):
        R("vbt", "M3", 1, (x, 490), (x, 450))
    # vcmrf: divider -> both mixers (I terminal (790, 480), Q (790, 460)) -> east
    R("vcmrf", "M2", 1.5, bias["vcmrf"], (bias["vcmrf"][0], 465), (985, 465))
    R("vcmrf", "M2", 1, (790, 480), (790, 460))
    # vcmlo on Metal4 (crosses vcmrf / vbt): I (705, 580), Q (705, 360)
    C.stack_at(705, 495, "M2", "M4", 1.5)
    R("vcmlo", "M4", 1.5, (705, 360), (705, 580), s="M2", e="M2")
    # lnaout: one MetalTop trunk, T at the mirror axis y = 470, equal branches to both RF gates
    R("lnaout", "MT", 6, lna["out"], (655, lna["out"][1]), (655, 470))
    R("lnaout", "MT", 6, (655, 470), (655, 545), mix["rf"], e="M3", tag="lnaout_i")
    R("lnaout", "MT", 6, (655, 470), (655, 395), (760, 395), e="M3", tag="lnaout_q")
    place_vdd18_local(lna)
    n0 = len(V.CL_BIG)
    V.place_clamp()                                   # RF-end clamp 1 (also the vdd18 pad's local clamp)
    T = C.group_end()
    CL_BIG.extend(tx(f, T) for f in V.CL_BIG[n0:])
    C.blocks["Clamp RF1"] = C.blocks.pop("Clamp")
    mix_box = C.blocks.pop("Mixer")
    C.blocks["Mixer I"] = mix_box
    return tx(lna, T), tx(bias, T), tx(mix, T), tx(dict(vbt=(985, 470), vcmrf=(985, 465)), T)


def place_mixer_q():
    C.group_begin(TQ, QREN)
    mq = V.place_mixer()
    mq["vdd33"] = (725.0, 745.0)
    T = C.group_end()
    C.blocks["Mixer Q"] = C.blocks.pop("Mixer")
    return tx(mq, T)


def place_right():
    C.group_begin(TR)
    vco = V.place_vco()
    buf = place_buffer_v4()
    lw = place_lpf_wilk_v4(buf["bo"])
    T = C.group_end()
    return tx(vco, T), tx(buf, T), tx(lw, T)


# --------------------------------------------------------------------------- RF pad ESD (esd_plan section 1)
def place_rf_esd():
    """nd2ps 100 um + pd2nw 3 x 100 um between the rfin pad and CIN (v4 frame).  Anode side: MetalTop plate over
    all junction stacks (fed along the whole finger); cathode side: Metal1-4 tie stacks joined by 9 um Metal4
    rails at both finger ends, into the 40 um vdd18 spine (x 178-218) that links both RF-end clamps."""
    y0, L = 1000.0, 100.0
    diode("n", 140.0, y0, L, horiz=False, tie_w=4.0)
    for x0 in (150.0, 158.0, 166.0):
        diode("p", x0, y0, L, horiz=False, tie_w=3.0, tie_top="M4", tie_ext=10.0, tie_ext_layer="M4")
    # nd2ps tie (gnd) -> Metal1 of both ground pads of the G-S-G
    C.rect("M1", 136.0, 985.0, 140.36, 1115.0)
    C.rect("M1", 112.0, 985.0, 140.36, 989.0)
    C.rect("M1", 112.0, 1111.0, 140.36, 1115.0)
    C.label("gnd", "M1", 138.0, 1050.0, size=0.5)
    # anode plate and lead (rfin): pad -> plate -> CIN (the LNA draws x 190 -> CIN)
    C.rect("MT", 136.0, 994.0, 176.0, 1106.0)
    C.rect("MT", 118.0, 1045.0, 192.0, 1055.0)
    # cathode rails (vdd18), 9 um, both ends, into the spine
    C.rect("M4", 145.0, 990.0, 218.0, 999.0)
    C.rect("M4", 145.0, 1101.0, 218.0, 1110.0)
    C.label("vdd18", "M4", 200.0, 994.5, size=0.5)
    bb = dbox(110.0, 984.0, 180.0, 1116.0)
    C.keepout.append((bb, "esd"))
    ESD_BOX.append(bb)
    block("RF ESD", bb)
    # vdd18 spine between the two clamp buses: 40 um of Metal4 (strap >= 30 um, clamp bus >= 40 um) drawn as two
    # 8 + 28 um straps with a 4 um slot (MSLOT.1: no via-less metal wider than 30 um); the 28 um strap lines up
    # with the two clamp buses (x 190-218)
    C.rect("M4", 178.0, 740.0, 186.0, 1360.0)
    C.rect("M4", 190.0, 740.0, 218.0, 1360.0)
    C.label("vdd18", "M4", 204.0, 1200.0, size=0.5)


def place_vdd18_pad():
    """vdd18 pad -> clamp-1 bus: Metal4 + MetalTop strap (28 um, under the MSLOT limit), MetalTop only where it
    crosses the clamp inverters, onto the bus top (x 190-218, y 1330-1360)."""
    C.stack(60.0, 1505.0, 218.0, 1533.0, "M4", "MT")
    # phase 4a: the strap now reaches the pad (pad metal y 1540-1620): via-less Metal4 + MetalTop joint, 11 um tall
    for lay_ in ("M4", "MT"):
        C.rect(lay_, 60.0, 1531.0, 120.0, 1542.0)
    C.rect("MT", 190.0, 1330.0, 218.0, 1533.0)
    C.stack(190.0, 1331.0, 218.0, 1358.0, "M4", "MT")
    C.wire("vdd18_pad", "MT", [(204.0, 1533.0), (204.0, 1345.0)], 28.0, track=True)


# --------------------------------------------------------------------------- quadrature LO chain
def diffstage(cx, cy, pk, tk, rd, gn, dn, bs, cn, ccap, caps_up=False, vcm="vcmiq", vb="vbq", vbx=None,
              vdd="vdd33"):
    """Differential pair (pk) with tail (tk), resistive loads rd to vdd, DC-blocking input caps (top = cn,
    bottom = gate) and RBB gate bias to vcm.  gn / dn / cn = (left, right) net names.  Pair at cy, tail below,
    loads above; caps below the pair (or above, caps_up).  Returns terminal points."""
    t = {}
    ml, mr = C.fet(pk, cx - 20, cy), C.fet(pk, cx + 20, cy)
    ty = cy - 12.0 - C.fet_ports[tk]["bbox"][3]
    mt = C.fet(tk, cx, ty)
    sl = C.tap(ml, "source", bs, at=0.92, span=1.0)
    sr = C.tap(mr, "source", bs, at=0.08, span=1.0)
    R(bs, "M3", 1.0, sl, (sl[0], cy - 10), (sr[0], cy - 10), sr)
    td = C.tap(mt, "drain", bs, at=0.5, span=2)
    R(bs, "M3", 2.0, (cx, cy - 10), td)
    C.src_to_tie(mt, at=(0.1, 0.25, 0.75, 0.9))
    tg = C.tap(mt, "gate", vb, at=0.5, span=3)
    R(vb, "M3", 1.0, tg, (vbx, tg[1]), e="M2")
    t["vb"] = (vbx, tg[1])
    dl = C.tap(ml, "drain", dn[0], at=0.4, span=1.5, up="M4")
    dr = C.tap(mr, "drain", dn[1], at=0.6, span=1.5, up="M4")
    rl = res(rd, "hi", cx - 20, cy + 35, vertical=False, net=(dn[0], vdd))
    rr = res(rd, "hi", cx + 20, cy + 35, vertical=False, net=(dn[1], vdd))
    R(dn[0], "M4", 1.5, dl, (dl[0], cy + 15), (rl["a"][0], cy + 15), rl["a"], e="M2")
    R(dn[1], "M4", 1.5, dr, (dr[0], cy + 15), (rr["a"][0], cy + 15), rr["a"], e="M2")
    for d_, r_ in ((dl, rl), (dr, rr)):               # near-collinear jog: fill it (no sub-0.28 um M4 notch)
        if abs(d_[0] - r_["a"][0]) < 1.5:
            C.rect("M4", min(d_[0], r_["a"][0]) - 0.75, cy + 14.25, max(d_[0], r_["a"][0]) + 0.75, r_["a"][1])
    # 1.5 um risers off the load ends (a 3 um stack sits 0.1 um from the drain end of a short load), 3 um rail
    for r_ in (rl, rr):
        R(vdd, "M4", 1.5, r_["b"], (r_["b"][0], cy + 44), s="M2", tag=vdd + "_iq")
    R(vdd, "M4", 3, (rl["b"][0], cy + 44), (rl["b"][0], cy + 48), (rr["b"][0], cy + 48), (rr["b"][0], cy + 44),
      tag=vdd + "_iq")
    t["vdd"] = (rl["b"][0], cy + 48)
    for k, p in (("dl", (dl[0], cy + 15)), ("dr", (dr[0], cy + 15))):
        C.stack_at(*p, "M4", "MT", 3.0)
        C.rect("M4", p[0] - 3.0, p[1] - 1.5, p[0] + 3.0, p[1] + 1.5)   # bridge to the drain jog (no 0.1 um gap)
        t[k] = p
    gl = C.tap(ml, "gate", gn[0], at=0.5, span=1.0)
    gr = C.tap(mr, "gate", gn[1], at=0.5, span=1.0)
    ycap = cy + 32 if caps_up else cy - 32
    caps = [mim(ccap, cx + s * 52, ycap, side="S" if caps_up else "N") for s in (-1, 1)]
    for cap, g, net in ((caps[0], gl, gn[0]), (caps[1], gr, gn[1])):
        b = cap["bot"]
        R(net, "M3", 1.0, b, (b[0], cy - 10), (g[0], cy - 10), g)
    vy = cy - 50
    for s, net in ((-1, gn[0]), (1, gn[1])):
        rb = res(D.R["RBB"], "hi", cx + s * 36, cy - 36, net=(vcm, net))
        R(net, "M3", 1.0, rb["b"], (rb["b"][0], cy - 10), s="M2")
        R(vcm, "M2", 1.0, rb["a"], (rb["a"][0], vy))
    R(vcm, "M4", 1.5, (cx - 36, vy), (cx + 36, vy), s="M2", e="M2")
    t["vcm"] = (cx + 36, vy)
    t["cap_l"], t["cap_r"] = caps[0]["top"], caps[1]["top"]
    t["caps"] = caps
    C.tie_fets += [ml, mr, mt]
    t["bbox"] = ml["bbox"] + mr["bbox"] + mt["bbox"] + caps[0]["bbox"] + caps[1]["bbox"] + rl["bbox"] + rr["bbox"]
    return t


def iq_buffer(T, pre, rdp, ren=None):
    """Two-stage I (or, mirrored with ren, Q) buffer in its own frame: axis at local y = 0, stage 1 (preamp)
    at y 110, stage 2 (output) at y 255.  Stage 1 left/right inputs = <pre>xp/<pre>xn."""
    C.group_begin(T, ren)
    p = pre
    s1 = diffstage(0.0, 110.0, "MQP", "MTQP", rdp, (p + "gp", p + "gn"), (p + "pn", p + "pp"), p + "ps",
                   (p + "xp", p + "xn"), D.C["CDC"], vbx=XVB)
    s2 = diffstage(0.0, 255.0, "MQ", "MTQ", D.R["RDQ"], (p + "mn", p + "mp"), (p + "on", p + "op"), p + "bs",
                   (p + "pn", p + "pp"), D.C["CDC"], vbx=XVB)
    # stage 1 drains -> stage 2 caps (left pn -> cd2n -> mn, right pp -> cd2p -> mp), MetalTop
    for k, ck, net in (("dl", "cap_l", p + "pn"), ("dr", "cap_r", p + "pp")):
        a, c_ = s1[k], s2[ck]
        R(net, "MT", 3, a, (c_[0], a[1]), c_, e="M3")
    for s in (s1, s2):
        R("vcmiq", "M4", 1.5, s["vcm"], (XVC, s["vcm"][1]), e="M2")
        R("vdd33", "M4", 3, s["vdd"], (XVD, s["vdd"][1]), tag="vdd33_iq")
    T = C.group_end()
    bb = (s1["bbox"] + s2["bbox"]).transformed(T)
    return dict(xp=tx(s1["cap_l"], T), xn=tx(s1["cap_r"], T), on=tx(s2["dl"], T), op=tx(s2["dr"], T),
                vb=[tx(s1["vb"], T), tx(s2["vb"], T)], bbox=bb)


def place_iq(vco):
    """isobuf under the tank, RC-CR on the axis right of the buffers, I / Q buffers, vcmiq divider."""
    # isolation buffer (v4 frame): caps above the pair, fed from the tank lines
    cx, cy = 1310.0, 1150.0
    iso = diffstage(cx, cy, "MBI", "MTBI", D.R["RDI"], ("iso_gp", "iso_gn"), ("iso_p", "iso_n"), "iso_bs",
                    ("tp", "tn"), D.C["CBI2"], caps_up=True, vbx=CXB + XVB)
    block("isobuf", iso["bbox"])
    ib = iq_buffer(TIB, "i_", D.R["RDQP"])
    qren = {"i_" + n: "q_" + n for n in ("gp", "gn", "pn", "pp", "ps", "mn", "mp", "on", "op", "bs")}
    qren.update({"i_xp": "q_yp", "i_xn": "q_yn"})
    qb = iq_buffer(TQB, "i_", D.R["RDQPQ"], qren)
    block("I buffer", ib["bbox"])
    block("Q buffer", qb["bbox"])
    # tank -> isobuf caps (tp from the y 1210 MetalTop line, tn through a Metal3 underpass)
    R("tp", "MT", 6, (iso["cap_l"][0], 1210.0), iso["cap_l"], e="M3", tag="tp_iso")
    R("tn", "MT", 6, (1362.0, vco["tn"][1]), (1362.0, 1232.0), tag="tn_iso")
    R("tn", "M3", 2, (1362.0, 1232.0), iso["cap_r"], s="MT", tag="tn_iso")
    # isobuf outputs -> RC-CR (MetalTop columns x 1345 = iso_p, 1375 = iso_n)
    XP, XN = 1345.0, 1375.0
    R("iso_p", "MT", 3, iso["dl"], (iso["dl"][0], 1040.0), (XP, 1040.0), (XP, AX - 35), e="M3")
    R("iso_n", "MT", 3, iso["dr"], (XN, iso["dr"][1]), (XN, AX - 35), e="M3")
    # RC-CR, I part (above the axis): series R from the input column, shunt C to gnd
    rip = res(D.R["RPHI"], "hi", 1335.0, AX + 105, net=("i_xp", "iso_p"))
    rin = res(D.R["RPHI"], "hi", 1365.0, AX + 105, net=("i_xn", "iso_n"))
    cip = mim(D.C["CPHI"], 1335.0, AX + 62)
    cin = mim(D.C["CPHI"], 1365.0, AX + 80)
    R("iso_p", "M3", 2, rip["b"], (XP, rip["b"][1]), s="M2", e="MT")
    R("iso_n", "M3", 2, rin["b"], (XN, rin["b"][1]), s="M2", e="MT")
    R("i_xp", "M3", 1.5, rip["a"], cip["top"], s="M2")
    R("i_xn", "M3", 1.5, rin["a"], cin["top"], s="M2")
    R("i_xp", "MT", 3, top_up(cip, "MT", 3), (1335.0, AX + 50), (ib["xp"][0], AX + 50), ib["xp"], e="M3")
    R("i_xn", "M4", 2, cin["top"], (ib["xn"][0], cin["top"][1]), ib["xn"], s="M3", e="M3")
    C.mim_gnd(cip, (-1, 0), w=2)
    C.mim_gnd(cin, (1, 0), w=2)
    # Q part (below the axis): series C from the input column (top plate = input), shunt R to vcmiq
    cqp = mim(D.C["CPHQ"], XP, AX - 35)
    cqn = mim(D.C["CPHQ"], XN, AX - 35)
    rqp = res(D.R["RPHQ"], "hi", 1335.0, AX - 70, net=("vcmiq", "q_yp"))
    rqn = res(D.R["RPHQ"], "hi", 1365.0, AX - 70, net=("vcmiq", "q_yn"))
    R("q_yp", "M3", 1.5, cqp["bot"], (XP, AX - 50), s=None, e="MT")
    R("q_yp", "MT", 3, (XP, AX - 50), (qb["xp"][0], AX - 50), qb["xp"], e="M3")
    R("q_yp", "M3", 1.0, rqp["b"], (rqp["b"][0], AX - 50), s="M2", e="MT")
    R("q_yn", "M3", 1.5, cqn["bot"], (XN, qb["xn"][1]), e="M4")
    R("q_yn", "M4", 2, (XN, qb["xn"][1]), qb["xn"], e="M3")
    R("q_yn", "M3", 1.0, rqn["b"], (XN, rqn["b"][1]), s="M2")
    yv = AX - 84
    R("vcmiq", "M2", 1.0, rqp["a"], (rqp["a"][0], yv))
    R("vcmiq", "M2", 1.0, rqn["a"], (rqn["a"][0], yv))
    R("vcmiq", "M2", 1.0, (CXB + XVC, yv), (rqn["a"][0], yv))
    block("RC-CR", rip["bbox"], rin["bbox"], cip["bbox"], cin["bbox"], cqp["bbox"], cqn["bbox"], rqp["bbox"], rqn["bbox"])
    # vcmiq: spine (Metal2, x 1322) from the Q stage-2 bias line to the isobuf line, divider + 20 pF east
    ys = [p[1] for p in (iso["vcm"],)]
    R("vcmiq", "M2", 1.5, (CXB + XVC, AX - 205), (CXB + XVC, iso["vcm"][1]), e="M4")
    R("vcmiq", "M4", 1.5, iso["vcm"], (1410.0, iso["vcm"][1]), (1480.0, iso["vcm"][1]))
    rv1 = res(D.R["RVQ1"], "hi", 1410.0, 1150.0, net=("vcmiq", "vdd33"))
    rv2 = res(D.R["RVQ2"], "hi", 1410.0, 1060.0, net=("gnd", "vcmiq"))
    R("vcmiq", "M2", 1.0, rv2["b"], rv1["a"])
    C.stack_at(1410.0, iso["vcm"][1], "M2", "M4", 1.5)
    C.gnd_strap(*rv2["a"], "M1", (0, -1), w=1.5)
    cvq2 = mim(D.C["CDEC"], 1480.0, 1005.0)
    R("vcmiq", "M4", 2, top_up(cvq2, "M4", 4), (1480.0, iso["vcm"][1]))
    C.mim_gnd(cvq2, (0, -1), w=4, vw=3)
    block("vcmiq divider", rv1["bbox"], rv2["bbox"], cvq2["bbox"])
    # vdd33 to the isobuf loads and the divider (Metal4 y = iso vdd line, from the x 1175 spine)
    yd = iso["vdd"][1]
    R("vdd33", "M4", 3, (CXB + XVD, yd), (1410.0, yd), tag="vdd33_iq")
    R("vdd33", "M4", 2, rv1["b"], (1410.0, yd), s="M2", tag="vdd33_iq")
    # vbq column (Metal2, x 1278): Q stage 2 .. isobuf
    return dict(iso=iso, ib=ib, qb=qb)


def place_lo_routes(mix, mq, ib, qb):
    """I / Q buffer outputs -> mixer LO caps (MetalTop 3 um, no crossings: on -> lon (near), op -> lop (far))."""
    for b, m, s, tg in ((ib, mix, 1, "i"), (qb, mq, -1, "q")):
        y0 = b["on"][1]
        R(tg + "_on", "MT", 3, b["on"], (b["on"][0], AX + s * 310), (m["lon"][0], AX + s * 310), m["lon"], tag=tg + "_on")
        R(tg + "_op", "MT", 3, b["op"], (b["op"][0], AX + s * 325), (m["lop"][0], AX + s * 325), m["lop"], tag=tg + "_op")


def place_tank_routes(vco, buf):
    tx_, ty_ = vco["tp"]
    nx, ny = vco["tn"]
    bpx, bpy = buf["tp"]
    bnx, bny = buf["tn"]
    R("tp", "MT", 6, (tx_, ty_), (tx_ - 70, ty_), (tx_ - 70, bpy), (bpx, bpy), tag="tp_buf")
    R("tn", "MT", 6, (nx, ny), (bnx, ny), (bnx, bny), tag="tn_buf")


def place_bias_riser(east, vco, buf):
    """vbt (Metal3 x 1155 -> Metal2 y 1213) and vcmrf (Metal2 x 1150 -> y 1206) to the VCO tail and LO buffer."""
    R("vbt", "M3", 1.5, east["vbt"], (1155.0, east["vbt"][1]), (1155.0, 1213.0), e="M2")
    R("vbt", "M2", 1.5, (1155.0, 1213.0), (1500.0, 1213.0))
    R("vbt", "M3", 1.0, (1500.0, 1213.0), (1500.0, buf["vbt"][1]), buf["vbt"], s="M2")
    R("vbt", "M3", 1.0, vco["vbt"], (vco["vbt"][0], 1213.0), e="M2")
    R("vcmrf", "M2", 1.5, east["vcmrf"], (1150.0, east["vcmrf"][1]), (1150.0, 1206.0), (1520.0, 1206.0),
      (1520.0, buf["vcmrf"][1]))


def place_if(mix, mq):
    """IF: Metal4 channel x 1118-1142 (Q jogs on Metal3), fan-out above the pads, MetalTop drops."""
    for net, t, xc, yf, xp, jog in (("ifp", mix["ifp"], 1118.0, 410.0, 760.0, False),
                                    ("ifn", mix["ifn"], 1126.0, 402.0, 880.0, False),
                                    ("q_ifp", mq["ifp"], 1134.0, 394.0, 1000.0, True),
                                    ("q_ifn", mq["ifn"], 1142.0, 386.0, 1120.0, True)):
        if jog:
            # the q_ifn terminal already carries a Metal3-4 stack (a second one offsets the Via3 grid)
            R(net, "M3", 2, t, (xc, t[1]), s=None if net == "q_ifn" else "M4", e="M4")
        else:
            R(net, "M4", 4, t, (xc, t[1]))
        R(net, "M4", 4, (xc, t[1]), (xc, yf), (xp, yf))
        R(net, "MT", 6, (xp, yf), (xp, SEAL + PAD / 2), s="M4")
        esd_pad_block(xp)


# --------------------------------------------------------------------------- bottom band: vdd33 bus, ESD, decaps, biasq
def place_bottom(bias, mix, mq, lw):
    # vdd33 bus (Metal2-4 stack, via filled: no MSLOT), pad lead
    C.stack(136.0, YBUS[0], 1860.0, YBUS[1], "M2", "M4")
    C.label("vdd33", "M4", 1000.0, 206.0, size=1.0)
    # pad lead: Metal4-MetalTop from the pad edge to the bus, Via4 only over the bus (one via grid per layer)
    C.stack(1225.0, 124.0, 1295.0, YBUS[1], "M4", "MT")
    for lay_ in ("M4", "MT"):                         # via-less joint to the pad stack (keeps the Via4 arrays apart)
        C.rect(lay_, 1225.0, 118.0, 1295.0, 126.0)
    C.wire("vdd33_pad", "M4", [(1260.0, 120.0), (1260.0, YBUS[0])], 70.0)
    # LO pads: lead from the Wilkinson outputs, diodes 2 x 100 um per type
    for n in ("lo1", "lo2"):
        x, y = lw[n]
        R(n, "MT", 8, (x, y), (x, SEAL + PAD / 2), tag=n + "_pad")
        esd_pad_block(x)
    # vdd33 clamps A, B (2 x 2000 um, rotated: bus side down onto the vdd33 bus)
    for k, dx in (("a", 288.0), ("b", 588.0)):
        clamp_group(kdb.DTrans(3, False, dx, 362.0), "c3" + k, "vdd33", "Clamp vdd33 " + k)
        fingers(916.0 + dx, YBUS[1] - 1, 1060.0 + dx, 236.0)
    # vdd33 decaps (4 x 20 pF)
    xs = [305.0, 415.0, 525.0, 635.0]
    caps = [mim(D.C["CDEC"], x, 290.0) for x in xs]
    for c_ in caps:
        C.stack_at(*c_["top"], "M3", "M4", 8)
        C.mim_gnd(c_, (0, -1), w=4, vw=3)
        R("vdd33", "M4", 8, c_["top"], (c_["top"][0], YBUS[1]), tag="vdd33_dec")
    R("vdd33", "M4", 6, (xs[0], 290.0), (xs[-1], 290.0), tag="vdd33_bus")
    block("vdd33 decap", *[c_["bbox"] for c_ in caps])
    # ibias: pad -> 100 um diodes -> Rs 500 ohm -> ibias_g (20 um secondary pair) -> bias and biasq
    x0 = 540.0
    diode("n", x0, 140.0, 100.0, tie_w=1.5, tie_ext=8.0)
    diode("p", x0, 156.0, 100.0, flip=True, tie_w=2.5, tie_top="M4", tie_ext=6.0, tie_ext_layer="M4")
    C.rect("M1", x0 - 8, 138.5, x0 - 3, 142.0)
    C.rect("M4", x0 - 6, 157.6, x0 - 2.3, YBUS[0] + 1)
    C.rect("M4", x0, 157.6, 630.0, YBUS[0] + 1)
    diode("n", 660.0, 140.0, 20.0, tie_w=1.5, tie_ext=8.0)
    diode("p", 660.0, 148.0, 20.0, flip=True, tie_w=2.5, tie_top="M4", tie_ext=6.0, tie_ext_layer="M4")
    C.rect("M1", 683.0, 138.5, 688.0, 142.0)
    C.rect("M4", 682.3, 149.6, 686.0, YBUS[0] + 1)
    R("ibias", "MT", 10, (640.0, SEAL + PAD / 2), (640.0, 173.0), tag="ibias_pad")
    rs = res(500.0, "hi", 652.0, 172.0, vertical=False, net=("ibias", "ibias_g"))
    R("ibias", "M2", 1.5, (640.0, 172.0), rs["a"], s="MT")
    R("ibias_g", "M2", 1.5, rs["b"], (670.0, 172.0), e="MT")
    R("ibias_g", "MT", 6, (670.0, 140.0), (670.0, 380.0), (390.0, 380.0), e="M4")
    R("ibias_g", "M4", 1.5, (390.0, 380.0), (390.0, 600.0), e="M3")
    R("ibias_g", "M3", 1.5, (390.0, 600.0), bias["ibias"])
    bb = dbox(539.0, 138.0, 681.0, 176.0)          # Metal1 tie columns outside: the ground mesh reaches them
    C.keepout.append((bb, "esd"))
    ESD_BOX.append(bb)
    block("ibias ESD", bb)
    # biasq (vbq mirror) + its 20 pF decap
    mc = C.fet("MC", 470, 430)
    mp1 = C.fet("MP1", 520, 430)
    mpq = C.fet("MPQ", 560, 430)
    mq1 = C.fet("MQR1", 610, 430)
    g = C.tap(mc, "gate", "ibias_g", at=0.5, span=0.5)
    R("ibias_g", "M3", 0.5, g, (g[0], 380.0), e="MT")
    C.src_to_tie(mc, w=0.5, outside=True)
    d = C.tap(mc, "drain", "pgq", at=0.5, span=1.5)
    R("pgq", "M3", 0.5, d, (d[0], 445), (520, 445))
    d = C.tap(mp1, "drain", "pgq", at=0.5, span=2)
    R("pgq", "M3", 0.5, d, (d[0], 445))
    g = C.tap(mp1, "gate", "pgq", at=0.5, span=1)
    R("pgq", "M3", 0.5, g, (g[0], 418), (512, 418), (512, 445), (d[0], 445))
    R("pgq", "M3", 0.5, (g[0], 418), (560, 418))
    g = C.tap(mpq, "gate", "pgq", at=0.5, span=1)
    R("pgq", "M3", 0.5, g, (g[0], 418))
    for m in (mp1, mpq):
        s = C.tap(m, "source", "vdd33", at=0.5, span=2, up="M4")
        R("vdd33", "M4", 0.5, s, (s[0], 452), tag="vdd33_biasq")
        tx_, ty_ = C.tie_tap(m, "vdd33", "N", span=1.5, dx=3.5)
        C.stack(tx_ - 0.75, ty_ - 0.25, tx_ + 0.75, ty_ + 0.25, "M3", "M4")
        R("vdd33", "M4", 0.5, (tx_, ty_), (tx_, 452), tag="vdd33_biasq")
    R("vdd33", "M4", 3, (505.0, 452.0), (585.0, 452.0), (585.0, 360.0), (525.0, 360.0), (525.0, 290.0), tag="vdd33_biasq")
    d = C.tap(mpq, "drain", "vbq", at=0.5, span=2)
    R("vbq", "M3", 0.5, d, (d[0], 442), (625, 442))
    d = C.tap(mq1, "drain", "vbq", at=0.5, span=2)
    R("vbq", "M3", 0.5, d, (d[0], 442))
    g = C.tap(mq1, "gate", "vbq", at=0.5, span=1)
    R("vbq", "M3", 0.5, g, (g[0], 420), (625, 420), (625, 442))
    C.src_to_tie(mq1, w=0.5, outside=True)
    C.tie_fets += [mc, mq1]
    cvq = mim(D.C["CDEC"], 190.0, 290.0)
    C.mim_gnd(cvq, (0, -1), w=4, vw=3)
    R("vbq", "M3", 1.5, (625.0, 442.0), (625.0, 470.0), (CXB + XVB, 470.0), e="M2")
    R("vbq", "M3", 1.5, (625.0, 470.0), (190.0, 470.0), cvq["top"])
    block("biasq", mc["bbox"], mq1["bbox"], cvq["bbox"])
    # vdd33 riser x 700: bias (the I/Q chain and both mixers: place_iq_supply)
    R("vdd33", "M4", 8, (700.0, YBUS[1]), (700.0, bias["vdd33"][1]), bias["vdd33"], tag="vdd33_br")


def place_iq_supply(mix, mq):
    """Phase 4a: vdd33 of the I/Q chain and both mixers from one T on the I/Q axis.
    Riser: two 15 um Metal4 straps (30 um, MSLOT-safe) from the bus to the axis; T: Metal4-MetalTop via-filled
    stack; from the T one 8 um Metal4 column (x 1192) up to the I stages + isobuf and down to the Q stages (mirror
    images); mixers on mirrored Metal3/Metal4 taps 275 um above / below the T; 3 pF MIM decaps mirrored at
    +-345 um."""
    xb = CXB + XVD                                       # 1192
    for xa, xc in ((1146.0, 1161.0), (1165.0, 1180.0)):
        C.rect("M4", xa, YBUS[1] - 1.0, xc, AX + 8.0)
    C.stack(1146.0, AX - 8.0, xb + 4.0, AX + 8.0, "M4", "MT")
    C.routes.append(Route("vdd33_iq_riser", "M4", AX - YBUS[1], 30.0))      # route record only (no metal)
    R("vdd33", "M4", 8, (xb, AX), (xb, 1198.0), tag="vdd33_iq_up")
    R("vdd33", "M4", 8, (xb, AX), (xb, AX - 370.0), tag="vdd33_iq_dn")
    # mixers: I on Metal3 to x 1146 then Metal4 (over the vbt Metal3 riser x 1155); Q on Metal3 to the column
    # (the Metal4 riser straps lie in between); both 377 um, 4 um, Metal3/4 0.09 ohm/sq
    R("vdd33", "M3", 4, mix["vdd33"], (1146.0, mix["vdd33"][1]), s="M4", e="M4", tag="vdd33_mix_i")
    R("vdd33", "M4", 4, (1146.0, mix["vdd33"][1]), (xb, mix["vdd33"][1]), tag="vdd33_mix_i")
    R("vdd33", "M3", 4, mq["vdd33"], (xb, mq["vdd33"][1]), s="M4", e="M4", tag="vdd33_mix_q")
    caps = []
    for s, dg in ((1, (0, 1)), (-1, (0, -1))):
        c_ = mim(3.0e-12, 1215.0, AX + s * 345.0, side="N" if s > 0 else "S")   # bottom strip away from the axis
        R("vdd33", "M4", 3, top_up(c_, "M4", 3), (xb, c_["top"][1]), tag="vdd33_iq_dec")
        C.mim_gnd(c_, dg, w=3, vw=3)
        caps.append(c_)
    block("I/Q vdd33 decap", *[c_["bbox"] for c_ in caps])


# --------------------------------------------------------------------------- top band: vddv, vtune
def place_top(vco, buf):
    yb = 1520.0
    # vddv bus and pad lead
    R("vddv", "M4", 8, (800.0, yb), (1850.0, yb), tag="vddv_bus")
    # phase 4a: 38 um Metal2-MetalTop via-filled bus from the clamp (x 1184) to x 1740 (above the vtune Metal3 at
    # y 1505), Metal4 only (26 um) on to the vtune diodes where the vtune MetalTop lead crosses
    C.stack(1180.0, 1508.0, 1740.0, 1546.0, "M2", "MT")
    C.rect("M4", 1740.0, 1508.0, 1850.0, 1534.0)
    C.stack(1530.0, 1552.0, 1590.0, 1576.0, "M4", "MT")
    for lay_ in ("M4", "MT"):                         # via-less joints: bus -> lead -> pad stack (Via4 grids apart)
        C.rect(lay_, 1530.0, 1544.0, 1590.0, 1554.0)
        C.rect(lay_, 1530.0, 1574.0, 1590.0, 1582.0)
    R("vddv", "M4", 6, (vco["vddv_l"][0], yb), vco["vddv_l"], tag="vddv_br")
    R("vddv", "M4", 6, (vco["vddv_r"][0], yb), vco["vddv_r"], tag="vddv_br")
    R("vddv", "M4", 4, (buf["vddv"][0], yb), buf["vddv"], tag="vddv_br")
    # vddv decaps in the LNA-VCO corridor
    pts = [(830.0, 1300.0), (940.0, 1300.0), (830.0, 1410.0), (940.0, 1410.0)]
    caps = [mim(D.C["CDEC"], x, y) for x, y in pts]
    for i, c_ in enumerate(caps):
        C.stack_at(*c_["top"], "M3", "M4", 8)
        C.mim_gnd(c_, (0, -1) if i < 2 else ((-1, 0) if i == 2 else (1, 0)), w=4, vw=3)
    for x in (830.0, 940.0):
        R("vddv", "M4", 8, (x, 1300.0), (x, yb), tag="vddv_dec")
    block("vddv decap", *[c_["bbox"] for c_ in caps])
    # vddv clamp (2000 um, rotated: bus side down onto the vddv bus)
    clamp_group(kdb.DTrans(3, False, 268.0, 1676.0), "c5", "vddv", "Clamp vddv")
    fingers(916.0 + 268.0, yb, 1060.0 + 268.0, 1550.0)
    # vtune: Metal3 from the varactors, up the corridor, along y 1505, MetalTop lead to the pad; diodes 100 um
    R("vtune", "M3", 2, vco["vtune"], (1090.0, vco["vtune"][1]), (1090.0, 1505.0), (1800.0, 1505.0), e="MT")
    R("vtune", "MT", 6, (1800.0, 1505.0), (1800.0, DIE_H - SEAL - PAD / 2), tag="vtune_pad")
    x0 = 1750.0
    diode("p", x0, 1536.0, 100.0, tie_w=2.5, tie_top="M4", tie_ext=6.0, tie_ext_layer="M4")
    C.rect("M4", x0, yb + 3, x0 + 100.0, 1534.0)
    diode("n", x0, 1544.0, 100.0, flip=True, tie_w=1.5, tie_ext=8.0)
    for xa, xb in ((x0 - 8, x0 - 3), (x0 + 103, x0 + 108)):
        C.rect("M1", xa, 1545.0, xb, 1549.4)
    bb = dbox(x0 - 1, 1532.0, x0 + 101, 1550.0)
    C.keepout.append((bb, "esd"))
    ESD_BOX.append(bb)
    block("vtune ESD", bb)


# --------------------------------------------------------------------------- ground
def ground_mesh(fill, pitch=28.0, hole=20.0):
    """Metal1 ground plane as a mesh: square holes (hole x hole, pitch) kept 2 um inside the plane fill and
    4 um away from every other Metal1 shape (bridges, straps, ties); strips between holes stay < 30 um."""
    dbu = C.layout.dbu
    li = C.li["M1"]
    other = kdb.Region()
    for sh in C.top.shapes(li).each():
        other.insert(sh.polygon)
    other = other - fill
    grid = kdb.Region()
    h = hole / 2
    nx, ny = int(DIE_W // pitch) + 1, int(DIE_H // pitch) + 1
    for i in range(nx):
        for j in range(ny):
            x, y = 14.0 + i * pitch, 14.0 + j * pitch
            grid.insert(dbox(x - h, y - h, x + h, y + h).to_itype(dbu))
    core = fill.sized(int(-2.0 / dbu))
    # keep solid Metal1 over every Via1 / contact (ground ties, MIM ground straps, ground pad stacks) and the pads
    keep = kdb.Region()
    for lay_ in ((35, 0), (33, 0)):
        keep += kdb.Region(C.top.begin_shapes_rec(C.layout.layer(*lay_)))
    for p_ in pads.values():
        keep.insert(p_["bbox"].to_itype(dbu))
    holes = (grid & core) - other.sized(int(4.0 / dbu)) - keep.merged().sized(int(3.0 / dbu))
    holes = holes.merged().sized(int(-1.0 / dbu)).sized(int(1.0 / dbu))      # drop slivers < 2 um
    mesh = (fill - holes).merged()
    C.top.shapes(li).clear()
    C.top.shapes(li).insert(other.merged() + mesh)
    return holes


def close_notches(layer="M4", gap=0.26):
    """Fill same-polygon notches narrower than gap (path jogs next to via stacks).  Gaps between different nets
    are >= the 0.28 um spacing rule, so a closing by gap / 2 < 0.14 um never merges two nets."""
    dbu = C.layout.dbu
    li = C.li[layer]
    r = kdb.Region(C.top.shapes(li)).merged()
    d = int(round(gap / 2 / dbu))
    added = (r.sized(d).sized(-d) - r).merged()
    keep = kdb.Region()
    for p in added.each():                 # keep a fill only where it touches a single polygon (a notch)
        if r.interacting(kdb.Region(p)).count() == 1:
            keep.insert(p)
    C.top.shapes(li).clear()
    C.top.shapes(li).insert((r + keep).merged())


def main(stop=None):
    C.tie_fets = []
    place_pads()
    lna, bias, mix, east = place_main()
    clamp_group(TC2, "c2", "vdd18", "Clamp RF2")
    place_rf_esd()
    place_vdd18_pad()
    mq = place_mixer_q()
    vco, buf, lw = place_right()
    place_tank_routes(vco, buf)
    iq = place_iq(vco)
    R("vbq", "M2", 1.5, (CXB + XVB, 470.0), (CXB + XVB, iq["iso"]["vb"][1]))
    place_lo_routes(mix, mq, iq["ib"], iq["qb"])
    place_bias_riser(east, vco, buf)
    place_if(mix, mq)
    place_bottom(bias, mix, mq, lw)
    place_iq_supply(mix, mq)
    place_top(vco, buf)
    die = dbox(0, 0, DIE_W, DIE_H)
    C.rect("BOUND", 0, 0, DIE_W, DIE_H)
    if stop != "nofill":
        fill = C.ground_fill(die, margin=2.0)
        for f in C.tie_fets:
            C.tie_to_ground(f)
        for f in CL_BIG:
            C.tie_to_ground(f, want=4, w=8.0)
        if stop != "nomesh":
            ground_mesh(fill)
    close_notches("M4")
    out =ROOT / "lay" / "rx5g_top.gds"
    C.write(out)
    (ROOT / "lay" / "routes.json").write_text(json.dumps(C.route_summary(), indent=1))
    area = {k: dict(w=b.width(), h=b.height(), area_um2=b.width() * b.height(),
                    box=[b.left, b.bottom, b.right, b.top]) for k, b in C.blocks.items()}
    area["die"] = dict(w=DIE_W, h=DIE_H, area_um2=DIE_W * DIE_H)
    (ROOT / "lay" / "area.json").write_text(json.dumps(area, indent=1))
    term = dict(lna=lna, bias=bias, mix=mix, mq=mq, vco=vco, buf=buf, lw=lw, east=east,
                esd=[[b.left, b.bottom, b.right, b.top] for b in ESD_BOX])
    (ROOT / "lay" / "terminals.json").write_text(json.dumps(term, indent=1, default=str))
    print("wrote", out)


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else None)
