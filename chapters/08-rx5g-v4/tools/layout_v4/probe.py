"""List shapes (layer, cell, bbox) touching a small window: probe.py gds x y [r]"""
import sys
import klayout.db as kdb
ly = kdb.Layout(); ly.read(sys.argv[1]); top = ly.top_cell()
x, y = float(sys.argv[2]), float(sys.argv[3]); r = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
x2 = float(sys.argv[5]) if len(sys.argv) > 5 else None
box = kdb.DBox(x - r, y - r, x + r, y + r) if x2 is None else kdb.DBox(x, y - r, x2, y + r)
for li in ly.layer_indexes():
    info = ly.get_info(li)
    it = top.begin_shapes_rec_touching(li, box)
    while not it.at_end():
        sh = it.shape()
        b = sh.dbbox().transformed(it.dtrans())
        t = (" '" + sh.text.string + "'") if sh.is_text() else ""
        print(f"{info.layer}/{info.datatype} {it.cell().name} {b}{t}")
        it.next()
