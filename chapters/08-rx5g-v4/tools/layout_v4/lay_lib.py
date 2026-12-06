"""Layout primitives for GF180MCU 5LM (MetalTop 11 kA, MIM option A) on klayout.db.

All dimensions in um; snapped to the 5 nm manufacturing grid.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import klayout.db as kdb

ROOT = Path(__file__).parent
GRID = 0.005

L = {
    "COMP": (22, 0), "POLY": (30, 0), "NPLUS": (32, 0), "PPLUS": (31, 0), "CONT": (33, 0),
    "M1": (34, 0), "V1": (35, 0), "M2": (36, 0), "V2": (38, 0), "M3": (42, 0), "V3": (40, 0),
    # 5LM stack: Metal5 (81/0) is the thick (11 kA) top metal; MetalTop 53/0 exists only in 6LM
    "M4": (46, 0), "V4": (41, 0), "MT": (81, 0), "PAD": (37, 0), "FUSETOP": (75, 0),
    "CAP_MK": (117, 5), "MIM_L_MK": (117, 10), "LVPWELL": (204, 0), "RES_MK": (110, 5), "SAB": (49, 0), "RESISTOR": (62, 0), "IND_MK": (151, 5),
    "IND_CUT": (151, 6),
    "M1_LBL": (34, 10), "M2_LBL": (36, 10), "M3_LBL": (42, 10), "M4_LBL": (46, 10), "MT_LBL": (81, 10),
    "BOUND": (0, 0),
}
METALS = ["M1", "M2", "M3", "M4", "MT"]
VIA_BETWEEN = {("M1", "M2"): "V1", ("M2", "M3"): "V2", ("M3", "M4"): "V3", ("M4", "MT"): "V4"}
VIA = dict(size=0.26, space=0.36, enc=0.12)
CONT = dict(size=0.22, space=0.28, enc=0.07)
RSH = {"M1": 0.090, "M2": 0.090, "M3": 0.090, "M4": 0.090, "MT": 0.040}
# area (aF/um^2) and fringe (aF/um) capacitance to substrate, single-layer estimates
CAREA = {"M1": 39.0, "M2": 18.0, "M3": 12.0, "M4": 9.0, "MT": 6.5}
CFRINGE = {"M1": 40.0, "M2": 35.0, "M3": 32.0, "M4": 30.0, "MT": 30.0}


def snap(v: float) -> float:
    return round(v / GRID) * GRID


def dbox(x1, y1, x2, y2) -> kdb.DBox:
    return kdb.DBox(snap(min(x1, x2)), snap(min(y1, y2)), snap(max(x1, x2)), snap(max(y1, y2)))


def tx(o, T):
    """Transform points (x, y), DBoxes and nested dicts/lists returned by block functions."""
    if isinstance(o, tuple) and len(o) == 2 and all(isinstance(v, (int, float)) for v in o):
        p = T * kdb.DPoint(*o)
        return (snap(p.x), snap(p.y))
    if isinstance(o, kdb.DBox):
        return o.transformed(T)
    if isinstance(o, dict):
        return {k: tx(v, T) for k, v in o.items()}
    if isinstance(o, list):
        return [tx(v, T) for v in o]
    return o


@dataclass
class Route:
    net: str
    layer: str
    length: float
    width: float

    @property
    def r(self):
        return RSH[self.layer] * self.length / self.width

    @property
    def c(self):
        return (CAREA[self.layer] * self.length * self.width + CFRINGE[self.layer] * 2 * self.length) * 1e-18

    @property
    def l(self):
        """Partial self-inductance of a straight strip (Grover), H."""
        from math import log
        lmm = self.length * 1e-3
        if lmm <= 0:
            return 0.0
        wt = (self.width + 1.0) * 1e-3
        return 0.2e-9 * lmm * (log(2 * lmm / wt) + 0.5 + wt / (3 * lmm))


@dataclass
class Chip:
    name: str
    layout: kdb.Layout = field(default_factory=kdb.Layout)
    routes: list = field(default_factory=list)
    keepout: list = field(default_factory=list)     # (DBox, reason) where no M1 ground fill
    gnd_bridges: list = field(default_factory=list)
    labels: list = field(default_factory=list)      # (net, layer, x, y)
    blocks: dict = field(default_factory=dict)      # name -> DBox for the area report
    rename: dict = field(default_factory=dict)      # ch8: net -> net applied to labels and route tags (block copies)
    tie_fets: list = field(default_factory=list)

    def __post_init__(self):
        self.layout.dbu = 0.001
        self.top = self.layout.create_cell(self.name)
        self.li = {k: self.layout.layer(*v) for k, v in L.items()}
        self._via_cells = {}
        self._fets = {}
        self.fet_ports = json.loads((ROOT / "lay" / "fets" / "ports.json").read_text())

    # ------------------------------------------------------------------ basic shapes
    def rect(self, layer, x1, y1, x2, y2, cell=None):
        (cell or self.top).shapes(self.li[layer]).insert(dbox(x1, y1, x2, y2))

    def poly(self, layer, pts, cell=None):
        (cell or self.top).shapes(self.li[layer]).insert(kdb.DPolygon([kdb.DPoint(snap(x), snap(y)) for x, y in pts]))

    def label(self, net, layer, x, y, size=2.0):
        net = self.rename.get(net, net)
        t = kdb.DText(net, kdb.DTrans(kdb.DVector(snap(x), snap(y))))
        t.size = size
        self.top.shapes(self.li[layer + "_LBL"]).insert(t)
        self.labels.append((net, layer, x, y))

    def wire(self, net, layer, pts, w, track=True):
        """Manhattan wire through pts (list of (x, y)); square ends extended by w/2."""
        pts = [(snap(x), snap(y)) for x, y in pts]
        path = kdb.DPath([kdb.DPoint(x, y) for x, y in pts], w, w / 2, w / 2)
        self.top.shapes(self.li[layer]).insert(path.polygon())
        if track:
            length = sum(abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))
            self.routes.append(Route(self.rename.get(net, net), layer, length, w))

    # ------------------------------------------------------------------ vias
    def _via_cell(self, vlayer, size):
        key = (vlayer, size)
        if key not in self._via_cells:
            c = self.layout.create_cell(f"via_{vlayer.lower()}_{int(size*1000)}")
            h = size / 2
            c.shapes(self.li[vlayer]).insert(dbox(-h, -h, h, h))
            self._via_cells[key] = c
        return self._via_cells[key]

    def via_fill(self, vlayer, x1, y1, x2, y2, cell=None, rule=VIA, space=None):
        """Regular array of vias inside the box, honouring the metal enclosure."""
        size, enc = rule["size"], rule["enc"]
        sp = space if space is not None else rule["space"]
        pitch = size + sp
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        wx, wy = x2 - x1 - 2 * enc, y2 - y1 - 2 * enc
        nx, ny = int((wx - size) // pitch) + 1, int((wy - size) // pitch) + 1
        if nx < 1 or ny < 1:
            raise ValueError(f"box too small for {vlayer}: {x2-x1:.2f} x {y2-y1:.2f}")
        ox = snap(x1 + (x2 - x1 - (nx - 1) * pitch) / 2)
        oy = snap(y1 + (y2 - y1 - (ny - 1) * pitch) / 2)
        vc = self._via_cell(vlayer, size)
        arr = kdb.DCellInstArray(vc.cell_index(), kdb.DTrans(kdb.DVector(ox, oy)),
                                 kdb.DVector(snap(pitch), 0), kdb.DVector(0, snap(pitch)), nx, ny)
        (cell or self.top).insert(arr)
        return nx * ny

    def stack(self, x1, y1, x2, y2, lo, hi, cell=None):
        """Metal plates on every layer from lo to hi with via arrays between them."""
        i0, i1 = METALS.index(lo), METALS.index(hi)
        for k in range(i0, i1 + 1):
            self.rect(METALS[k], x1, y1, x2, y2, cell)
        for k in range(i0, i1):
            self.via_fill(VIA_BETWEEN[(METALS[k], METALS[k + 1])], x1, y1, x2, y2, cell)

    def stack_at(self, x, y, lo, hi, w=2.0, h=None):
        h = w if h is None else h
        if METALS.index(lo) > METALS.index(hi):
            lo, hi = hi, lo
        if lo != hi:
            self.stack(x - w / 2, y - h / 2, x + w / 2, y + h / 2, lo, hi)

    def conn(self, net, pts, layer, w, start=None, end=None, vw=None, lbl=True, tag=None):
        """Wire on `layer` through pts; via stacks at the ends from the terminal layers.

        `tag` names the parasitic branch the wire is booked to (defaults to the net name)."""
        vw = vw or max(w, 1.0)
        if start:
            self.stack_at(*pts[0], start, layer, vw)
        if end:
            self.stack_at(*pts[-1], end, layer, vw)
        self.wire(tag or net, layer, pts, w)
        if lbl:
            self.label(net, layer, *pts[0], size=1.0)

    # ------------------------------------------------------------------ transistor terminals
    @staticmethod
    def rail(fet, term):
        pts = [fet["ports"][f"{term}_{s}"] for s in "NSEW"]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def tap(self, fet, term, net, at=0.5, span=3.0, up="M3"):
        """Via2 row on a Metal2 rail of a transistor; returns the Metal3 (or higher) point."""
        x1, y1, x2, y2 = self.rail(fet, term)
        horiz = (x2 - x1) >= (y2 - y1)
        if horiz:
            xc = x1 + at * (x2 - x1)
            xa, xb = max(x1, xc - span / 2), min(x2, xc + span / 2)
            self.rect("M3", xa, y1, xb, y2)
            self.via_fill("V2", xa, y1, xb, y2)
            pt = ((xa + xb) / 2, (y1 + y2) / 2)
        else:
            yc = y1 + at * (y2 - y1)
            ya, yb = max(y1, yc - span / 2), min(y2, yc + span / 2)
            self.rect("M3", x1, ya, x2, yb)
            self.via_fill("V2", x1, ya, x2, yb)
            pt = ((x1 + x2) / 2, (ya + yb) / 2)
        self.label(net, "M3", *pt, size=0.5)
        if up != "M3":
            if horiz:
                self.stack(xa, y1, xb, y2, "M3", up)
            else:
                self.stack(x1, ya, x2, yb, "M3", up)
        return pt

    def tap_both(self, fet, net, at=0.5, span=2.0, up="M3"):
        """One Metal3 patch over the adjacent source and drain rails (shorted terminals)."""
        b = [self.rail(fet, t) for t in ("source", "drain")]
        x1, x2 = max(b[0][0], b[1][0]), min(b[0][2], b[1][2])
        xc = x1 + at * (x2 - x1)
        xa, xb = xc - span / 2, xc + span / 2
        ya, yb = min(b[0][1], b[1][1]), max(b[0][3], b[1][3])
        self.rect("M3", xa, ya, xb, yb)
        for r in b:
            self.via_fill("V2", xa, r[1], xb, r[3])
        if up != "M3":
            self.stack(xa, ya, xb, yb, "M3", up)
        self.label(net, "M3", xc, (ya + yb) / 2, size=0.5)
        return (xc, (ya + yb) / 2)

    def src_to_tie(self, fet, at=(0.15, 0.85), side="N", w=0.6, outside=False):
        """Metal3 jumpers from the source rail to the tie ring (source tied to body).

        outside=True extends the source rail sideways (Metal2) beyond the drain rail's end and
        jumps there, for single-finger devices whose rails are too short to share.
        """
        P = fet["ports"]
        sx1, sy1, sx2, sy2 = self.rail(fet, "source")
        ys = [P[f"tie_{side}_top_met_{s}"][1] for s in "NSEW"]
        ty1, ty2 = min(ys), max(ys)
        if outside:
            bb = fet["bbox"]
            xo = bb.right - 1.6
            self.rect("M2", sx2 - 0.1, sy1, xo + w / 2, sy2)
            at = ((xo - sx1) / (sx2 - sx1),)
        for a in at:
            xc = sx1 + a * (sx2 - sx1)
            self.rect("M3", xc - w / 2, min(sy1, ty1), xc + w / 2, max(sy2, ty2))
            self.via_fill("V2", xc - w / 2, sy1, xc + w / 2, sy2)
            self.via_fill("V2", xc - w / 2, ty1, xc + w / 2, ty2)

    # ------------------------------------------------------------------ transistors
    def fet(self, key, x, y, rot=0, mirror=False):
        """Place a gLayout transistor; return dict of absolute port centres."""
        if key not in self._fets:
            tmp = kdb.Layout()
            tmp.read(str(ROOT / "lay" / "fets" / f"{key}.gds"))
            src = tmp.top_cell()
            dst = self.layout.create_cell(src.name)
            dst.copy_tree(src)
            self._fets[key] = dst
        cell = self._fets[key]
        t = kdb.DTrans(rot // 90, mirror, kdb.DVector(snap(x), snap(y)))
        self.top.insert(kdb.DCellInstArray(cell.cell_index(), t))
        info = self.fet_ports[key]
        bb = kdb.DBox(*info["bbox"]).transformed(t)
        ports = {n: t * kdb.DPoint(*p["c"]) for n, p in info["ports"].items()}
        ports = {n: (pt.x, pt.y) for n, pt in ports.items()}
        return dict(bbox=bb, ports=ports, trans=t, key=key)

    # ------------------------------------------------------------------ passives
    def mim(self, c_farad, x, y, density=2.0e-15, bot_side="S"):
        """MIM option A centred at (x, y): Metal2 bottom, FuseTop top, Via2 to Metal3.

        Returns dict(top=(x,y) of the M3 top-plate terminal, bot=(x,y) of the M3 bottom terminal, bbox).
        """
        s = snap(min((c_farad / density) ** 0.5, 99.5))
        s = max(s, 5.0)
        h = s / 2
        ov = 1.0                     # bottom plate beyond top plate
        ext = 3.0                    # bottom plate contact strip
        self.rect("FUSETOP", x - h, y - h, x + h, y + h)
        self.rect("MIM_L_MK", x - h, y - h, x + h, y - h + 0.1)      # ch5: LVS needs the length marker
        self.rect("M3", x - h, y - h, x + h, y + h)
        self.via_fill("V2", x - h + 0.4, y - h + 0.4, x + h - 0.4, y + h - 0.4, space=0.5)
        if bot_side == "S":
            bx1, by1, bx2, by2 = x - h - ov, y - h - ov - ext, x + h + ov, y + h + ov
            sx1, sy1, sx2, sy2 = x - h, y - h - ov - ext, x + h, y - h - ov - 0.6
        else:
            bx1, by1, bx2, by2 = x - h - ov, y - h - ov, x + h + ov, y + h + ov + ext
            sx1, sy1, sx2, sy2 = x - h, y + h + ov + 0.6, x + h, y + h + ov + ext
        self.rect("M2", bx1, by1, bx2, by2)
        self.rect("CAP_MK", bx1 - 0.3, by1 - 0.3, bx2 + 0.3, by2 + 0.3)
        self.rect("M3", sx1, sy1, sx2, sy2)
        self.via_fill("V2", sx1, sy1, sx2, sy2)
        bb = dbox(bx1 - 0.3, by1 - 0.3, bx2 + 0.3, by2 + 0.3)
        self.keepout.append((bb, "mim"))
        return dict(top=(x, y), bot=((sx1 + sx2) / 2, (sy1 + sy2) / 2), bbox=bb, side=s,
                    top_box=dbox(x - h, y - h, x + h, y + h), bot_box=dbox(sx1, sy1, sx2, sy2))

    def resistor(self, length, width, x, y, kind="lo", vertical=False):
        """Poly2 resistor of body length `length` centred at (x, y); returns the Metal2 heads.

        lo = ppolyf_s: Pplus over the whole strip, RES_MK on the body.
        hi = ppolyf_u_1k (HRES rules): Pplus only on the heads (body length = Pplus space),
        SAB over the body overlapping Pplus by 0.1, RES_MK = body, RESISTOR encloses Poly2 by 0.4,
        head contacts at least 0.22 from SAB.
        """
        head = 1.45 if kind == "hi" else 1.2
        hl = length / 2
        hw = width / 2
        mw = max(hw, 0.5)

        def R(x1, y1, x2, y2):
            return (x + y1, y + x1, x + y2, y + x2) if vertical else (x + x1, y + y1, x + x2, y + y2)

        self.rect("POLY", *R(-hl - head, -hw, hl + head, hw))
        self.rect("RES_MK", *R(-hl, -hw - 0.3, hl, hw + 0.3))
        if kind == "hi":
            for sgn in (-1, 1):
                a, b = sorted((sgn * hl, sgn * (hl + head + 0.3)))
                self.rect("PPLUS", *R(a, -hw - 0.3, b, hw + 0.3))
            self.rect("SAB", *R(-hl - 0.1, -hw - 0.3, hl + 0.1, hw + 0.3))
            self.rect("RESISTOR", *R(-hl - head - 0.4, -hw - 0.4, hl + head + 0.4, hw + 0.4))
            c_in = 0.1 + 0.22            # contact keep-away from the body edge (SAB + HRES.8)
        else:
            self.rect("PPLUS", *R(-hl - head - 0.3, -hw - 0.3, hl + head + 0.3, hw + 0.3))
            c_in = 0.05
        terms = []
        for sgn in (-1, 1):
            a, b = sorted((sgn * (hl + c_in - 0.07), sgn * (hl + head)))
            self.via_fill("CONT", *R(a, -hw, b, hw), rule=CONT)
            ma, mb = sorted((sgn * (hl + c_in - 0.07), sgn * (hl + head)))
            vb = R(ma, -mw, mb, mw)
            self.rect("M1", *vb)
            self.rect("M2", *vb)
            self.via_fill("V1", *vb)
            terms.append(((vb[0] + vb[2]) / 2, (vb[1] + vb[3]) / 2))
        bb = dbox(*R(-hl - head - 0.5, -hw - 0.5, hl + head + 0.5, hw + 0.5))
        self.keepout.append((bb, "res"))
        return dict(a=terms[0], b=terms[1], bbox=bb)

    def res_value(self, r, kind, x, y, vertical=True, net=None):
        """Resistor of value r drawn as in blocks.res(): folded into series strips when long.

        Strips run vertically (or horizontally) side by side starting at (x, y) = centre of the first
        strip; heads of neighbouring strips are joined with Metal2 straps.
        """
        import blocks as B
        n, l, w = B.res_segments(r, kind)
        pitch = w + 2.4
        segs = []
        for i in range(n):
            ox, oy = (i * pitch, 0.0) if vertical else (0.0, -i * pitch)
            segs.append(self.resistor(l, w, x + ox, y + oy, kind, vertical=vertical))
        for i in range(n - 1):
            k = "b" if i % 2 == 0 else "a"
            (x1, y1), (x2, y2) = segs[i][k], segs[i + 1][k]
            hw = 0.6
            self.rect("M2", min(x1, x2) - hw, min(y1, y2) - hw, max(x1, x2) + hw, max(y1, y2) + hw)
        a = segs[0]["a"]
        b = segs[-1]["b" if n % 2 == 1 else "a"]
        bb = segs[0]["bbox"]
        for s in segs[1:]:
            bb = bb + s["bbox"]
        if net:
            self.label(net[0], "M2", *a, size=0.5)
            self.label(net[1], "M2", *b, size=0.5)
        return dict(a=a, b=b, bbox=bb, n=n)

    def tie_tap(self, fet, net, side="N", span=4.0, dx=0.0):
        """Via2 row on the Metal2 part of the tie ring (for n-well ties of PMOS)."""
        P = fet["ports"]
        xs = [P[f"tie_{side}_top_met_{s}"][0] for s in "NSEW"]
        ys = [P[f"tie_{side}_top_met_{s}"][1] for s in "NSEW"]
        x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
        xc = (x1 + x2) / 2 + dx
        xa, xb = xc - span / 2, xc + span / 2
        self.rect("M3", xa, y1, xb, y2)
        self.via_fill("V2", xa, y1, xb, y2)
        self.label(net, "M3", xc, (y1 + y2) / 2, size=0.5)
        return (xc, (y1 + y2) / 2)

    def spiral(self, sp, x, y, name, exit_lead=20.0, rot=0, flip=False):
        """Square spiral centred at (x, y) from a spiral.Spiral; MetalTop strapped with Metal4.

        In the unrotated frame the outer lead leaves to the left at the bottom turn and the
        inner end leaves upward through a Metal3 underpass. rot (deg, CCW) and flip (KLayout
        convention: mirror at the x axis, applied before the rotation) orient the whole cell.
        """
        w, s, n, dout = sp.w, sp.s, sp.n, sp.dout
        p = w + s
        a = dout / 2 - w / 2
        pts = [(-a - exit_lead, -a), (-a, -a)]
        nseg = int(round(4 * n))
        for i in range(nseg):
            k, side = divmod(i, 4)
            off = k * p
            cx, cy = pts[-1]
            if side == 0:
                pts.append((cx, a - off))
            elif side == 1:
                pts.append((a - off, cy))
            elif side == 2:
                pts.append((cx, -a + off + p))
            else:
                pts.append((-a + off + p, cy))
        ex, ey = pts[-1]
        y_out = dout / 2 + 15.0
        t = kdb.DCplxTrans(1.0, rot, flip, kdb.DVector(x, y))

        def T(px, py):
            q = t * kdb.DPoint(px, py)
            return (snap(q.x), snap(q.y))

        def TB(x1, y1, x2, y2):
            b = kdb.DBox(x1, y1, x2, y2).transformed(t)
            return (b.left, b.bottom, b.right, b.top)

        gpts = [T(px, py) for px, py in pts]
        path = kdb.DPath([kdb.DPoint(px, py) for px, py in gpts], w, w / 2, w / 2)
        poly = path.polygon()
        self.top.shapes(self.li["MT"]).insert(poly)
        self.top.shapes(self.li["M4"]).insert(poly)
        # Via4 strap: one array per corner square and one per straight run, separated so that
        # neighbouring arrays keep the 4x4-array spacing (V4.2b, 0.36 um)
        gap = 0.15
        for i in range(1, len(pts) - 1):          # the inner end is covered by the exit stack
            cx, cy = pts[i]
            self.via_fill("V4", *TB(cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2))
        for i in range(0, len(pts) - 1):
            (x1, y1), (x2, y2) = pts[i], pts[i + 1]
            e1 = 0.0 if i == 0 else w / 2 + gap
            e2 = w / 2 + gap
            if abs(x1 - x2) < 1e-6:
                s_ = 1 if y2 > y1 else -1
                ya, yb = sorted((y1 + s_ * e1, y2 - s_ * e2))
                if yb - ya > 1.0:
                    self.via_fill("V4", *TB(x1 - w / 2, ya, x1 + w / 2, yb))
            else:
                s_ = 1 if x2 > x1 else -1
                xa, xb = sorted((x1 + s_ * e1, x2 - s_ * e2))
                if xb - xa > 1.0:
                    self.via_fill("V4", *TB(xa, y1 - w / 2, xb, y1 + w / 2))
        uw = w
        self.stack(*TB(ex - uw / 2, ey - uw / 2, ex + uw / 2, ey + uw / 2), "M3", "MT")
        self.wire(f"{name}_under", "M3", [T(ex, ey), T(ex, y_out)], uw, track=False)
        # connectivity-check cut: separates the two inductor terminals (not a mask layer)
        self.rect("IND_CUT", *TB(ex - uw / 2 - 0.5, ey + uw / 2 + 1.0, ex + uw / 2 + 0.5, y_out - uw / 2 - 1.0))
        self.stack(*TB(ex - uw / 2, y_out - uw / 2, ex + uw / 2, y_out + uw / 2), "M3", "MT")
        half = dout / 2
        ind_box = dbox(*TB(-half - exit_lead, -half - 16, half + 2, half + 16))
        self.rect("IND_MK", ind_box.left, ind_box.bottom, ind_box.right, ind_box.top)
        self.keepout.append((ind_box.enlarged(kdb.DVector(8, 8)), "ind"))
        self.blocks[name] = ind_box
        return dict(out=gpts[0], inn=T(ex, y_out), bbox=ind_box, w=w)

    def pad(self, x, y, net, size=80.0, gnd=False):
        h = size / 2
        self.stack(x - h, y - h, x + h, y + h, "M1" if gnd else "M4", "MT")
        self.rect("PAD", x - h + 4, y - h + 4, x + h - 4, y + h - 4)
        self.label(net, "MT", x, y, size=8.0)
        if not gnd:
            self.keepout.append((dbox(x - h - 5, y - h - 5, x + h + 5, y + h + 5), "pad"))
        return dict(c=(x, y), bbox=dbox(x - h, y - h, x + h, y + h))

    # ------------------------------------------------------------------ ground plane
    def _holes(self, margin=2.0):
        g = getattr(self, "_grp", None)
        inv = g["T"].inverted() if g else None
        boxes = []
        for i, (bb, _) in enumerate(self.keepout):
            b = bb.transformed(inv) if (g and i < g["nk"]) else bb
            boxes.append(b.enlarged(kdb.DVector(margin, margin)))
        for inst in self.top.each_inst():
            if self.layout.cell(inst.cell_index).name.startswith("fet_"):
                boxes.append(inst.dbbox().enlarged(kdb.DVector(margin, margin)))
        if g:
            for inst in g["top"].each_inst():
                if self.layout.cell(inst.cell_index).name.startswith("fet_"):
                    boxes.append(inst.dbbox().transformed(inv).enlarged(kdb.DVector(margin, margin)))
        return boxes

    # ------------------------------------------------------------------ ch8 (v4): block groups
    def group_begin(self, T, rename=None):
        """Draw the next block in local coordinates; group_end() moves it by the DTrans T (any rotation /
        mirror) into the top cell.  rename: net-name map for a copy of a block (e.g. the Q mixer)."""
        tmp = self.layout.create_cell("grp_tmp")
        self._grp = dict(top=self.top, T=T, nk=len(self.keepout), nb=dict(self.blocks), nt=len(self.tie_fets),
                         ren=self.rename)
        self.rename = dict(rename or {})
        self.top = tmp

    def group_end(self):
        g = self._grp
        T, tmp = g["T"], self.top
        inst = g["top"].insert(kdb.DCellInstArray(tmp.cell_index(), T))
        inst.flatten(1)
        self.layout.delete_cell(tmp.cell_index())
        self.top = g["top"]
        self._grp = None
        self.rename = g["ren"]
        self.keepout[g["nk"]:] = [(bb.transformed(T), r) for bb, r in self.keepout[g["nk"]:]]
        for k, v in list(self.blocks.items()):
            if g["nb"].get(k) is not v:          # new or redrawn inside the group
                self.blocks[k] = v.transformed(T)
        self.tie_fets[g["nt"]:] = [tx(f, T) for f in self.tie_fets[g["nt"]:]]
        return T

    def gnd_strap(self, x, y, frm="M3", direction=(1, 0), w=3.0, vw=2.0, overlap=3.0):
        """Ground connection: via stack to Metal1 at (x, y), then a Metal1 strap along `direction`
        until it reaches open ground plane (outside every keep-out)."""
        holes = self._holes(margin=2.0)
        dx, dy = direction
        px, py = x, y
        for _ in range(2000):
            probe = dbox(px - w / 2 - 1, py - w / 2 - 1, px + w / 2 + 1, py + w / 2 + 1)
            if not any(h.overlaps(probe) for h in holes):
                break
            px, py = px + dx, py + dy
        else:
            raise RuntimeError(f"no ground plane reachable from ({x}, {y})")
        px, py = px + dx * overlap, py + dy * overlap
        if METALS.index(frm) > 0:
            self.stack_at(x, y, "M1", frm, vw)
        self.wire("gnd", "M1", [(x, y), (px, py)], w, track=False)
        self.label("gnd", "M1", px, py, size=0.5)
        return (px, py)

    def mim_gnd(self, cap, direction=(0, -1), w=3.0, vw=2.0):
        """Ground a MIM bottom plate: Metal3 out of the capacitor (no Via1 may touch the
        bottom plate, rule MIM.10), then a via stack and Metal1 strap to the plane."""
        x, y = cap["bot"]
        bb = cap["bbox"]
        dx, dy = direction
        d = 3.0 + vw / 2
        if dx:
            xe, ye = (bb.right + d if dx > 0 else bb.left - d), y
        else:
            xe, ye = x, (bb.top + d if dy > 0 else bb.bottom - d)
        self.wire("gnd", "M3", [(x, y), (xe, ye)], 2.0, track=False)
        return self.gnd_strap(xe, ye, "M3", direction, w=w, vw=vw)

    def ground_fill(self, die: kdb.DBox, margin=2.0, extra_keepout=()):
        dbu = self.layout.dbu
        plane = kdb.Region(die.to_itype(dbu))
        holes = kdb.Region()
        for bb, _ in self.keepout:
            holes.insert(bb.enlarged(kdb.DVector(margin, margin)).to_itype(dbu))
        for bb in extra_keepout:
            holes.insert(bb.to_itype(dbu))
        for inst in self.top.each_inst():
            cell = self.layout.cell(inst.cell_index)
            if cell.name.startswith("fet_"):
                holes.insert(inst.dbbox().enlarged(kdb.DVector(margin, margin)).to_itype(dbu))
        # Metal1 outside keep-outs is ground by construction (ground pads, ground stacks)
        fill = (plane - holes).merged()
        self.top.shapes(self.li["M1"]).insert(fill)
        return fill

    def tie_to_ground(self, fet, sides=("W", "E", "S", "N"), want=2, w=3.0):
        """Metal1 bridges from the tie ring to open ground plane.

        Each bridge leaves the ring at the middle of a side and grows outward until it overlaps
        the fill; bridges that would touch another transistor or a resistor are rejected.
        """
        bb = fet["bbox"]
        holes = self._holes(margin=2.0)
        hard = [b.enlarged(kdb.DVector(0.5, 0.5)) for b, r in self.keepout if r == "res"]
        for inst in self.top.each_inst():
            if self.layout.cell(inst.cell_index).name.startswith("fet_"):
                ib = inst.dbbox()
                if not ib.overlaps(bb.enlarged(kdb.DVector(-0.1, -0.1))):
                    hard.append(ib.enlarged(kdb.DVector(0.5, 0.5)))
        cy = (bb.bottom + bb.top) / 2
        cx = (bb.left + bb.right) / 2
        start = {"E": (bb.right - 0.35, cy, 1, 0), "W": (bb.left + 0.35, cy, -1, 0),
                 "N": (cx, bb.top - 0.25, 0, 1), "S": (cx, bb.bottom + 0.25, 0, -1)}
        done = 0
        for s in sides:
            x0, y0, dx, dy = start[s]
            ok = False
            for k in range(1, 300):
                x1, y1 = x0 + dx * k, y0 + dy * k
                tip = dbox(x1 - w / 2 - 1, y1 - w / 2 - 1, x1 + w / 2 + 1, y1 + w / 2 + 1)
                if not any(h.overlaps(tip) for h in holes):
                    ok = True
                    break
            if not ok:
                continue
            x1, y1 = x1 + dx * 2, y1 + dy * 2
            if dx:
                strap = dbox(x0 - dx * 0.35, y0 - w / 2, x1, y0 + w / 2)
            else:
                strap = dbox(x0 - w / 2, y0 - dy * 0.25, x0 + w / 2, y1)
            if any(h.overlaps(strap) for h in hard):
                continue
            self.rect("M1", strap.left, strap.bottom, strap.right, strap.top)
            self.label("gnd", "M1", x0, y0, size=0.5)
            done += 1
            if done >= want:
                break
        if done == 0:
            raise RuntimeError(f"tie ring of {fet['key']} at {bb} cannot reach the ground plane")

    # ------------------------------------------------------------------ output
    def route_summary(self):
        out = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
        for r in self.routes:
            o = out[r.net]
            o[0] += r.r
            o[1] += r.c
            o[2] += r.length
            o[3] += r.l
        return {k: dict(R=v[0], C=v[1], length=v[2], L=v[3]) for k, v in out.items()}

    def write(self, path):
        self.layout.write(str(path))
