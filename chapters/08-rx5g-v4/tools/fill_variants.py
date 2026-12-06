"""Remove dummy shapes (datatype 4 layers) within IND_MK + margin from a PDK-filled GDS (the PDK fill generator ignores IND_MK on metal).
    klayout -b -r tools/fill_variants.py -rd src=filled.gds -rd dst=out.gds -rd margin=20
"""
import klayout.db as kdb
src, dst, margin = globals()["src"], globals()["dst"], float(globals()["margin"])
ly = kdb.Layout(); ly.read(src); top = ly.top_cell()
ly.flatten if False else None
top.flatten(True)
ind = kdb.Region(top.begin_shapes_rec(ly.find_layer(151, 5))).merged().sized(int(margin * 1000))
for spec in [(34, 4), (36, 4), (42, 4), (46, 4), (81, 4)]:
    li = ly.find_layer(*spec)
    if li is None: continue
    r = kdb.Region(top.begin_shapes_rec(li))
    n0 = r.area()
    new = (r - ind).merged()
    top.shapes(li).clear()
    top.shapes(li).insert(new)
    print(spec, "area before/after um2", n0 / 1e6, new.area() / 1e6)
ly.write(dst)
