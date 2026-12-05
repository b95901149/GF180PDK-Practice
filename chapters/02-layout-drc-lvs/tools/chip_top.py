# Step 3: chip top level for tape-out (runs inside WSL):
#   klayout -b -r tools/chip_top.py
# Puts the rf_cs_stage cell in the middle of a 600 um x 440 um die and adds what is needed to
# probe it on a wafer prober:
#   * left  GSG pads (Ground-Signal-Ground, 100 um pitch): rfin    -> RF probe from the VNA port 1
#   * right GSG pads: rfout                                         -> RF probe to the VNA port 2
#   * DC pads vg (gate bias) and vd (drain bias)                    -> DC needles / bias tees
#   * Metal5 ground ring joining every G pad with the cell ground
# Output: layout/chip_top_nofill.gds  (seal ring and fill are added by the next steps)
import json
import os

import pya

TUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAY = os.path.join(TUT, "layout")
DIE_W, DIE_H = 600.0, 440.0
PAD, PITCH = 60.0, 100.0           # pad size and GSG pitch (um)
GRID = 0.005

L = {"M2": (36, 0), "V2": (38, 0), "M3": (42, 0), "V3": (40, 0), "M4": (46, 0), "V4": (41, 0), "M5": (81, 0),
     "PAD": (37, 0), "M5_LBL": (81, 10)}
METALS = ["M2", "M3", "M4", "M5"]
VIA_UP = {"M2": "V2", "M3": "V3", "M4": "V4"}


def snap(v):
    return round(round(v / GRID) * GRID, 4)


ly = pya.Layout()
ly.dbu = 0.001
LI = {k: ly.layer(*v) for k, v in L.items()}
top = ly.create_cell("chip_top")


def rect(layer, x1, y1, x2, y2):
    top.shapes(LI[layer]).insert(pya.DBox(snap(min(x1, x2)), snap(min(y1, y2)), snap(max(x1, x2)), snap(max(y1, y2))))


def via_fill(vlayer, x1, y1, x2, y2, size=0.26, space=0.36, enc=0.12):
    pitch = size + space
    nx = max(1, int((x2 - x1 - 2 * enc - size) // pitch) + 1)
    ny = max(1, int((y2 - y1 - 2 * enc - size) // pitch) + 1)
    ox = x1 + (x2 - x1 - (nx - 1) * pitch) / 2
    oy = y1 + (y2 - y1 - (ny - 1) * pitch) / 2
    for i in range(nx):
        for j in range(ny):
            cx, cy = ox + i * pitch, oy + j * pitch
            rect(vlayer, cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2)


def stack(x, y, lo, hi, w=0.6):
    """Via stack from metal `lo` up to metal `hi` at (x, y): a w x w plate on each metal, vias between."""
    i0, i1 = METALS.index(lo), METALS.index(hi)
    for k in range(i0, i1 + 1):
        ww = max(w, 1.0) if METALS[k] == "M5" else w      # thick top metal: keep plates >= 1 um
        rect(METALS[k], x - ww / 2, y - ww / 2, x + ww / 2, y + ww / 2)
    for k in range(i0, i1):
        via_fill(VIA_UP[METALS[k]], x - w / 2, y - w / 2, x + w / 2, y + w / 2)


def wire(layer, pts, w):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        rect(layer, min(x1, x2) - w / 2, min(y1, y2) - w / 2, max(x1, x2) + w / 2, max(y1, y2) + w / 2)


def pad(cx, cy, name):
    """Probe pad: Metal5 square + PAD layer (passivation opening, 4 um inside the metal) + net label."""
    h = PAD / 2
    rect("M5", cx - h, cy - h, cx + h, cy + h)
    rect("PAD", cx - h + 4, cy - h + 4, cx + h - 4, cy + h - 4)
    t = pya.DText(name, pya.DTrans(pya.DVector(snap(cx), snap(cy))))
    t.size = 5.0
    top.shapes(LI["M5_LBL"]).insert(t)


# ---------------------------------------------------------------- core cell in the middle
src = pya.Layout()
src.read(os.path.join(LAY, "rf_cs_stage.gds"))
core = ly.create_cell("rf_cs_stage")
core.copy_tree(src.top_cell())
CX, CY = DIE_W / 2, DIE_H / 2
top.insert(pya.DCellInstArray(core.cell_index(), pya.DTrans(0, False, CX, CY)))
pins = json.load(open(os.path.join(LAY, "rf_cs_stage_pins.json")))


def at(xy):
    return CX + xy[0], CY + xy[1]


# ---------------------------------------------------------------- pads
XL, XR = 90.0, DIE_W - 90.0                 # GSG columns
for x, sig in ((XL, "rfin"), (XR, "rfout")):
    pad(x, CY + PITCH, "gnd")
    pad(x, CY, sig)
    pad(x, CY - PITCH, "gnd")
VG = (CX - 90.0, CY + 120.0)
VD = (CX + 90.0, CY - 120.0)
pad(*VG, "vg")
pad(*VD, "vd")

# ---------------------------------------------------------------- Metal5 ground ring (10 um wide)
R = 10.0
rx1, ry1, rx2, ry2 = 30.0, 30.0, DIE_W - 30.0, DIE_H - 30.0
rect("M5", rx1, ry1, rx2, ry1 + R); rect("M5", rx1, ry2 - R, rx2, ry2)
rect("M5", rx1, ry1, rx1 + R, ry2); rect("M5", rx2 - R, ry1, rx2, ry2)
for x in (XL, XR):                          # G pads touch the ring
    for y in (CY + PITCH, CY - PITCH):
        side = rx1 if x == XL else rx2
        rect("M5", min(side, x), y - 15, max(side, x), y + 15)

# ---------------------------------------------------------------- RF lines (Metal5, 10 um wide)
for name, xpad in (("rfin", XL), ("rfout", XR)):
    b = pins[name]["box"]
    edge = CX + (b[0] if name == "rfin" else b[2])
    rect("M5", min(xpad, edge), CY - 5, max(xpad, edge), CY + 5)

# ---------------------------------------------------------------- DC bias lines (Metal5, 3 um wide)
gx, gy = at(pins["vg"]["xy"])
stack(gx, gy, "M3", "M5")
wire("M5", [(gx, gy), (gx, VG[1]), (VG[0], VG[1])], 3.0)
dx, dy = at(pins["vd"]["xy"])
stack(dx, dy, "M3", "M5")
wire("M5", [(dx, dy), (dx, VD[1]), (VD[0], VD[1])], 3.0)

# ---------------------------------------------------------------- cell ground -> ring (Metal4 down, then Metal5)
nx, ny = at(pins["gnd"]["xy"])
stack(nx, ny, "M2", "M4")
wire("M4", [(nx, ny), (nx, ry1 + R / 2)], 2.0)
rect("M4", nx - 2.5, ry1, nx + 2.5, ry1 + R)
via_fill("V4", nx - 2.5, ry1, nx + 2.5, ry1 + R)

out = os.path.join(LAY, "chip_top_nofill.gds")
ly.write(out)
print(f"wrote {out}: die {DIE_W:.0f} x {DIE_H:.0f} um")
