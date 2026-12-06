"""Chapter 8 workstream 1d: classify the MSLOT.1 sites of the v3.1 DRC run (layer, area, nets with labels inside),
and measure what the PDK fill generator did on the v3.1 GDS (dummy area per layer, dummy inside IND_MK, room left for poly fill).

    klayout -b -r tools/drc_deck_analysis.py -rd gds=... -rd filled=... -rd lyrdb=... -rd out=data/drc_deck_v31.json
"""
import json
import re
import klayout.db as kdb

um = 1000
gds, filled, lyrdb, out = globals()["gds"], globals()["filled"], globals()["lyrdb"], globals()["out"]
LAY = {"M1": (34, 0), "M2": (36, 0), "M3": (42, 0), "M4": (46, 0), "MT": (81, 0)}
LBL = {"M1": (34, 10), "M2": (36, 10), "M3": (42, 10), "M4": (46, 10), "MT": (81, 10)}


def region(ly, top, spec):
    li = ly.find_layer(*spec)
    return kdb.Region(top.begin_shapes_rec(li)).merged() if li is not None else kdb.Region()


ly = kdb.Layout(); ly.read(gds); top = ly.top_cell()
R = {k: region(ly, top, v) for k, v in LAY.items()}
labels = []
for k, v in LBL.items():
    li = ly.find_layer(*v)
    if li is None: continue
    it = top.begin_shapes_rec(li)
    while not it.at_end():
        s = it.shape()
        if s.is_text():
            t = s.text.transformed(it.trans())
            labels.append((t.string, k, t.x / um, t.y / um))
        it.next()
# lyrdb polygons
txt = open(lyrdb, encoding="utf-8").read()
sites = []
for item in re.findall(r"<item>(.*?)</item>", txt, re.S):
    if "MSLOT.1" not in item: continue
    v = re.search(r"<value>polygon: \((.*?)\)</value>", item, re.S).group(1)
    parts = [[tuple(float(c) for c in p.split(",")) for p in w.split(";")] for w in v.split("/")]
    mk = lambda pts: [kdb.Point(round(x * um), round(y * um)) for x, y in pts]
    poly = kdb.Polygon(mk(parts[0]))
    for h in parts[1:]:
        poly.insert_hole(mk(h))
    reg = kdb.Region(poly)
    bb = poly.bbox()
    rec = dict(bbox_um=[bb.left / um, bb.bottom / um, bb.right / um, bb.top / um], area_um2=poly.area() / um / um, layers={})
    for k, r in R.items():
        wide = r.sized(-15 * um).sized(15 * um)
        a = (reg & wide).area() / um / um
        if a > 1.0: rec["layers"][k] = round(a, 1)
    inside = sorted({(n, k) for n, k, x, y in labels if poly.inside(kdb.Point(round(x * um), round(y * um)))})
    rec["labels_inside"] = [f"{n}@{k}" for n, k in inside]
    sites.append(rec)
res = dict(mslot_sites=sites)
# fill analysis
ly2 = kdb.Layout(); ly2.read(filled); t2 = ly2.top_cell()
chip = t2.dbbox()
die = chip.width() * chip.height()
ind = region(ly2, t2, (151, 5))
res["die_um2"] = die
res["ind_mk_um2"] = ind.area() / um / um
fill = {}
for name, spec in dict(COMP=(22, 4), POLY=(30, 4), M1=(34, 4), M2=(36, 4), M3=(42, 4), M4=(46, 4), MT=(81, 4)).items():
    r = region(ly2, t2, spec)
    fill[name] = dict(area_um2=r.area() / um / um, pct_of_die=100 * r.area() / um / um / die,
                      inside_ind_um2=(r & ind.sized(0)).area() / um / um,
                      within_20um_of_ind_um2=(r & ind.sized(20 * um)).area() / um / um)
res["fill"] = fill
# room for poly fill (DPF rules of fill_poly2.rb): keep-outs of M1/M2 (2 um), COMP/Poly/pad/RES/IND, 26 um scribe ring
frame = kdb.Region(t2.bbox())
ring = frame - frame.sized(-26 * um)
def L(spec): return region(ly2, t2, spec)
comp, poly, res_mk, pad = L((22, 0)), L((30, 0)), L((110, 5)), L((37, 0))
m1, m2 = L((34, 0)), L((36, 0))
room = frame - ring - comp.sized(int(3.2 * um)) - poly.sized(5 * um) - res_mk.sized(int(19.7 * um)) - pad.sized(int(6.7 * um)) \
       - m1.sized(2 * um) - m2.sized(2 * um) - ind.sized(3 * um)
res["poly_fill_room_um2"] = room.area() / um / um
res["poly_fill_room_pct_of_die"] = 100 * room.area() / um / um / die
res["poly_fill_max_pct_at_49pct_density"] = 0.49 * res["poly_fill_room_pct_of_die"]
room_nom1 = frame - ring - comp.sized(int(3.2 * um)) - poly.sized(5 * um) - res_mk.sized(int(19.7 * um)) - pad.sized(int(6.7 * um)) \
       - m2.sized(2 * um) - ind.sized(3 * um)
res["poly_fill_room_if_M1_were_not_a_constraint_pct"] = 100 * room_nom1.area() / um / um / die
open(out, "w").write(json.dumps(res, indent=1))
for s in sites: print(s)
print(json.dumps({k: v for k, v in res.items() if k != "mslot_sites"}, indent=1))
