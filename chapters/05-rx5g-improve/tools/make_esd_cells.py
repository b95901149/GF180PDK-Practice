# ESD diode cells from the PDK's own drawing code (so DRC/LVS layers are exactly what the deck expects).
#   klayout -b -r tools/make_esd_cells.py -rd out=<dir>        -> <dir>/esd_n.gds, esd_p.gds, esd.json
# esd_n: diode_nd2ps_03v3 (N+ in P-sub: cathode = pad, anode = substrate/gnd)
# esd_p: diode_pd2nw_03v3 (P+ in N-well: anode = pad, cathode = N-well tie = vdd18)
# Each diode is one strip of L x W = 100 x 1 um (chapter 5 topic 5).
import json
import sys
sys.path.insert(0, "/root/.ciel/gf180mcuD/libs.tech/klayout/tech/pymacros/klayout_api_cells")
import pya
from draw_diode import draw_diode_nd2ps, draw_diode_pd2nw

L, W = 100.0, 1.0
info = {}
for key, fn in (("esd_n", draw_diode_nd2ps), ("esd_p", draw_diode_pd2nw)):
    ly = pya.Layout()
    ly.dbu = 0.001
    top = fn(ly, L, W, "3.3V", False, False)
    top.name = key
    ly.write(f"{out}/{key}.gds")
    m1 = top.shapes(ly.layer(34, 0))
    boxes = [s.dbbox() for s in m1.each()]
    layers = sorted({(ly.get_info(li).layer, ly.get_info(li).datatype) for li in ly.layer_indexes() if not top.shapes(li).is_empty()})
    info[key] = dict(bbox=[top.dbbox().left, top.dbbox().bottom, top.dbbox().right, top.dbbox().top],
                     m1=[[b.left, b.bottom, b.right, b.top] for b in boxes], layers=layers)
    print(key, info[key]["bbox"], len(boxes), "M1 shapes", layers)
open(f"{out}/esd.json", "w").write(json.dumps(info, indent=1))
