"""Run inside `klayout -b -r`: re-run layout_top.py (v3.1) with Chip.wire/rect recorded; write segments.json.
   klayout -b -r dump_segments.py -rd proj=/root/ch8_esd/L/rx5g_student -rd out=/path/segments.json
"""
import json, sys, os
proj = globals().get("proj"); out = globals().get("out")
os.chdir(proj); sys.path.insert(0, proj)
import lay_lib
segs, rects, pads = [], [], []
_wire, _rect, _pad = lay_lib.Chip.wire, lay_lib.Chip.rect, lay_lib.Chip.pad
def wire(self, net, layer, pts, w, track=True):
    segs.append(dict(net=net, layer=layer, w=w, pts=[list(p) for p in pts], track=track))
    return _wire(self, net, layer, pts, w, track)
def rect(self, layer, x1, y1, x2, y2, cell=None):
    if cell is None: rects.append(dict(layer=layer, box=[min(x1,x2), min(y1,y2), max(x1,x2), max(y1,y2)]))
    return _rect(self, layer, x1, y1, x2, y2, cell)
lay_lib.Chip.wire, lay_lib.Chip.rect = wire, rect
import layout_top as T
T.ROOT = lay_lib.ROOT
T.main()
labels = [(n, l, x, y) for n, l, x, y in T.C.labels]
json.dump(dict(segs=segs, rects=rects, labels=labels, pads={k: None for k in T.pads}), open(out, "w"))
print("segments", len(segs), "rects", len(rects))
