# Step 2 of the layout: assemble the cell `rf_cs_stage` in KLayout (runs inside WSL).
#   klayout -b -r tools/assemble.py
# Reads layout/m1_nfet.gds + layout/m1_ports.json (from tools/gen_fet.py), draws the two MIM
# capacitors, the routing and the pin labels, and writes layout/rf_cs_stage.gds.
#
#   rfin --||-- vg --[M1]-- vd --||-- rfout        source + body = gnd
#   Process option = PDK variant D: 5 metal layers, 11 kA top metal, MIM option B (Metal4 / Metal5).
#          C1     gate       drain    C2
#
# Every shape is written out explicitly so you can see which GDS layer does what.
import json
import os

import pya

TUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAY = os.path.join(TUT, "layout")
GRID = 0.005

# GF180MCU GDS layers (layer, datatype) used here
L = {
    "COMP": (22, 0), "NPLUS": (32, 0), "PPLUS": (31, 0),  # active area (diffusion) and its N+/P+ implants
    "CONT": (33, 0), "M1": (34, 0), "V1": (35, 0),        # contact, Metal1, Via1
    "DIODE_MK": (115, 5),                                 # diode marker (LVS: this diffusion is a diode)
    "LVPWELL": (204, 0),                                  # P-well around the diode (its anode terminal for LVS)
    "M2": (36, 0), "V2": (38, 0), "M3": (42, 0),          # Metal2, Via2, Metal3
    "V3": (40, 0), "M4": (46, 0), "V4": (41, 0),          # Via3, Metal4, Via4
    "M5": (81, 0),                                        # Metal5 = thick (11 kA) top metal of the 5-metal stack
    "FUSETOP": (75, 0),                                   # MIM top plate (option B: between Metal4 and Metal5)
    "CAP_MK": (117, 5),                                   # MIM marker: tells DRC/LVS "this is a capacitor"
    "MIM_L_MK": (117, 10),                                # 0.1 um strip on one top-plate edge: marks the "length" side
    "M2_LBL": (36, 10), "M3_LBL": (42, 10), "M5_LBL": (81, 10),   # text labels = pin / net names
    "PR_BND": (0, 0),                                     # cell outline (placement boundary)
}
VIA = dict(size=0.26, space=0.36, enc=0.12)               # Via2/3/4 0.26 x 0.26, space 0.36, metal enclosure 0.12


def snap(v):
    return round(round(v / GRID) * GRID, 4)


ly = pya.Layout()
ly.dbu = 0.001
LI = {k: ly.layer(*v) for k, v in L.items()}
top = ly.create_cell("rf_cs_stage")


def rect(layer, x1, y1, x2, y2):
    top.shapes(LI[layer]).insert(pya.DBox(snap(min(x1, x2)), snap(min(y1, y2)), snap(max(x1, x2)), snap(max(y1, y2))))


def via_fill(vlayer, x1, y1, x2, y2, space=None):
    """Array of vias (layer vlayer) inside the box, keeping the metal enclosure."""
    size, enc = VIA["size"], VIA["enc"]
    pitch = size + (space if space is not None else VIA["space"])
    nx = int((x2 - x1 - 2 * enc - size) // pitch) + 1
    ny = int((y2 - y1 - 2 * enc - size) // pitch) + 1
    assert nx >= 1 and ny >= 1, "box too small for a via"
    ox = x1 + (x2 - x1 - (nx - 1) * pitch) / 2
    oy = y1 + (y2 - y1 - (ny - 1) * pitch) / 2
    for i in range(nx):
        for j in range(ny):
            cx, cy = ox + i * pitch, oy + j * pitch
            rect(vlayer, cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2)


def via2_at(x, y):
    """One Via2 with Metal2 + Metal3 landing pads (0.5 x 0.5)."""
    rect("M2", x - 0.25, y - 0.25, x + 0.25, y + 0.25)
    rect("M3", x - 0.3, y - 0.3, x + 0.3, y + 0.3)
    rect("V2", x - 0.13, y - 0.13, x + 0.13, y + 0.13)


def label(net, layer, x, y):
    t = pya.DText(net, pya.DTrans(pya.DVector(snap(x), snap(y))))
    t.size = 0.5
    top.shapes(LI[layer + "_LBL"]).insert(t)


def mim(cx, cy, side, contact):
    """MIM capacitor, PDK option B (between Metal4 and Metal5), top plate side x side um at (cx, cy).

    FuseTop = top plate (2 fF/um^2), covered by Metal5 and lifted to it with a Via4 array.
    Metal4  = bottom plate, 0.6 um larger than the top plate; CAP_MK marks the capacitor and
    MIM_L_MK (a 0.1 um strip on one edge) tells LVS which side is the "length".
    The Metal4 bottom plate is extended by a 3 um strip on the `contact` side ('E' or 'W'); a Via3 array
    there brings the bottom plate down to Metal3 for routing. Returns the terminal boxes.
    """
    h, ov, ext = side / 2, 0.6, 3.0
    rect("FUSETOP", cx - h, cy - h, cx + h, cy + h)
    rect("MIM_L_MK", cx - h, cy - h, cx + h, cy - h + 0.1)
    rect("M5", cx - h, cy - h, cx + h, cy + h)
    via_fill("V4", cx - h + 0.4, cy - h + 0.4, cx + h - 0.4, cy + h - 0.4, space=0.55)
    rect("M4", cx - h - ov, cy - h - ov, cx + h + ov, cy + h + ov)
    rect("CAP_MK", cx - h - ov, cy - h - ov, cx + h + ov, cy + h + ov)
    if contact == "E":
        sx1, sx2 = cx + h + ov, cx + h + ov + ext
    else:
        sx1, sx2 = cx - h - ov - ext, cx - h - ov
    rect("M4", sx1, cy - h, sx2, cy + h)                 # bottom-plate contact strip (outside CAP_MK)
    tx1, tx2 = (sx1 + 0.6, sx2) if contact == "E" else (sx1, sx2 - 0.6)
    rect("M3", tx1, cy - h, tx2, cy + h)
    via_fill("V3", tx1, cy - h, tx2, cy + h)
    return dict(top=(cx - h, cy - h, cx + h, cy + h), bot=(tx1, cy - h, tx2, cy + h))


# ---------------------------------------------------------------- 1. transistor from gLayout
src = pya.Layout()
src.read(os.path.join(LAY, "m1_nfet.gds"))
fet = ly.create_cell("m1_nfet")
fet.copy_tree(src.top_cell())
top.insert(pya.DCellInstArray(fet.cell_index(), pya.DTrans(0, False, 0, 0)))     # M1 centred at (0, 0)
P = json.load(open(os.path.join(LAY, "m1_ports.json")))["ports"]
fx1, fy1, fx2, fy2 = json.load(open(os.path.join(LAY, "m1_ports.json")))["bbox"]


def port(name):
    return P[name]["c"]


gate_y = port("multiplier_0_gate_W")[1]          # gate rail (Metal2)
gate_x1, gate_x2 = port("multiplier_0_gate_W")[0], port("multiplier_0_gate_E")[0]
drain_y = port("multiplier_0_drain_E")[1]        # drain rail (Metal2)
drain_x2 = port("multiplier_0_drain_E")[0]
src_y = port("multiplier_0_source_W")[1]         # source rail (Metal2)
src_x1 = port("multiplier_0_source_W")[0]
tieN_y = (port("tie_N_top_met_N")[1] + port("tie_N_top_met_S")[1]) / 2   # top bar of the tie ring (Metal2)

# ---------------------------------------------------------------- 2. MIM capacitors (10 x 10 um = 200 fF)
SIDE, GAP = 10.0, 4.0
c1 = mim(fx1 - GAP - 3.0 - 0.6 - SIDE / 2, 0.0, SIDE, "E")    # left of M1, bottom-plate contact faces M1
c2 = mim(fx2 + GAP + 3.0 + 0.6 + SIDE / 2, 0.0, SIDE, "W")    # right of M1

# ---------------------------------------------------------------- 3. routing
# The tie ring around M1 is Metal1 + Metal2, so every wire that leaves M1 climbs to Metal3 first.
W3 = 0.6
# gate: Via2 on the gate rail, Metal3 to the bottom-plate terminal of C1
gx = gate_x1 + 0.25
via2_at(gx, gate_y)
rect("M3", c1["bot"][0] + 0.5, gate_y - W3 / 2, gx + 0.3, gate_y + W3 / 2)
# drain: Via2 on the drain rail, Metal3 to the bottom-plate terminal of C2
dx = drain_x2 - 0.35
via2_at(dx, drain_y)
rect("M3", dx - 0.3, drain_y - W3 / 2, c2["bot"][2] - 0.5, drain_y + W3 / 2)
# source -> tie ring (source tied to body = gnd): Metal3 jumper with a Via2 at each end
sx = src_x1 + 0.35
via2_at(sx, src_y)
via2_at(sx, tieN_y)
rect("M3", sx - 0.3, src_y - 0.3, sx + 0.3, tieN_y + 0.3)

# antenna protection diode on the gate net (diode_nd2ps_03v3: N+ diffusion in the P substrate, 1 x 2 um).
# In the finished chip the gate hangs on a long Metal5 line + pad; while Metal5 is being etched that metal
# collects charge that could break the 2.8 um^2 of thin gate oxide (DRC rule ANT.16_i_ANT.7, ratio <= 400).
# The diode gives the charge a path to the substrate. Drawn like the PDK reference cell.
ax1, ay1, ax2, ay2 = -10.1, -5.0, -9.1, -3.0               # N+ diffusion (cathode, net vg)
rect("COMP", ax1, ay1, ax2, ay2)
rect("NPLUS", ax1 - 0.16, ay1 - 0.16, ax2 + 0.16, ay2 + 0.16)
rect("COMP", ax1 - 0.84, ay1, ax1 - 0.48, ay2)            # P+ substrate tap (anode, = gnd through the substrate)
rect("PPLUS", ax1 - 1.0, ay1 - 0.16, ax1 - 0.32, ay2 + 0.16)
rect("DIODE_MK", ax1 - 1.0, ay1 - 0.16, ax2 + 0.16, ay2 + 0.16)
rect("LVPWELL", ax1 - 1.6, ay1 - 0.6, ax2 + 0.6, ay2 + 0.6)
for (x1, x2) in ((ax1, ax2), (ax1 - 0.84, ax1 - 0.48)):
    xc = (x1 + x2) / 2
    rect("M1", x1, ay1, x2, ay2)
    y = ay1 + 0.18
    while y + 0.18 <= ay2:
        rect("CONT", xc - 0.11, y - 0.11, xc + 0.11, y + 0.11)
        y += 0.5
# anode: Metal1 strap from the P+ tap to the tie ring of M1 (so the P-well is on gnd)
rect("M1", ax1 - 0.84, ay1 - 0.6, ax1 - 0.48, ay1)
rect("M1", ax1 - 0.84, ay1 - 0.6, -5.8, ay1 - 0.3)
rect("M1", -6.1, ay1 - 0.6, -5.8, -3.4)
# cathode Metal1 up to the gate Metal3 wire: Via1 + Metal2 + Via2
dxc = (ax1 + ax2) / 2
rect("M1", ax1, ay2, ax2, gate_y + 0.25)
rect("V1", dxc - 0.13, gate_y - 0.13, dxc + 0.13, gate_y + 0.13)
rect("M2", dxc - 0.3, gate_y - 0.25, dxc + 0.3, gate_y + 0.25)
rect("V2", dxc - 0.13, gate_y - 0.13, dxc + 0.13, gate_y + 0.13)

# ---------------------------------------------------------------- 4. pins (text labels on the metal)
label("rfin", "M5", (c1["top"][0] + c1["top"][2]) / 2, 0.0)
label("rfout", "M5", (c2["top"][0] + c2["top"][2]) / 2, 0.0)
label("vg", "M3", (c1["bot"][2] + fx1) / 2, gate_y)
label("vd", "M3", (c2["bot"][0] + fx2) / 2, drain_y)
label("gnd", "M2", 0.0, tieN_y)

# ---------------------------------------------------------------- 5. outline and write
bb = top.dbbox()
rect("PR_BND", bb.left - 1, bb.bottom - 1, bb.right + 1, bb.top + 1)
out = os.path.join(LAY, "rf_cs_stage.gds")
ly.write(out)
# connection points for the chip top level (tools/chip_top.py)
pins = dict(
    rfin=dict(layer="M5", box=c1["top"]), rfout=dict(layer="M5", box=c2["top"]),
    vg=dict(layer="M3", xy=[(c1["bot"][2] + fx1) / 2, gate_y]),       # on the gate Metal3 wire
    vd=dict(layer="M3", xy=[(c2["bot"][0] + fx2) / 2, drain_y]),      # on the drain Metal3 wire
    gnd=dict(layer="M2", xy=[3.0, (port("tie_S_top_met_N")[1] + port("tie_S_top_met_S")[1]) / 2]),  # tie ring, bottom bar
    bbox=[bb.left - 1, bb.bottom - 1, bb.right + 1, bb.top + 1])
json.dump(pins, open(os.path.join(LAY, "rf_cs_stage_pins.json"), "w"), indent=1)
print(f"wrote {out}: {bb.width():.2f} x {bb.height():.2f} um")
