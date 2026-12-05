# Prepare the GDS for device-level LVS (writes a copy, the original GDS is not changed):
#  1. add the MIM length marker MIM_L_MK (117/10) that the PDK LVS deck needs to recognise a MIM
#     capacitor: a 0.1 um strip along the bottom edge of every FuseTop (75/0) plate, as the PDK cell
#     draw_cap_mim.py does. (The project's layout generator does not draw it.)
#  2. drop labels of nodes that a spiral merges with another named net (LVS treats a spiral as a wire),
#     e.g. "s1" (M1 source, grounded through L_S), "tp"/"tn" (tank, joined to vddv through L_T), "lo2".
#     (source of M1, grounded through L_S). Otherwise the ground net carries two names "gnd,s1" and the
#     deck's connect_implicit cannot join it to the substrate net "gnd".
#   klayout -b -r tools/add_mim_mark.py -rd inp=in.gds -rd out=out.gds
import pya

DROP = {"s1", "d2", "tp", "tn", "bo", "fo", "lo2", "g1"}
ly = pya.Layout()
ly.read(inp)
top = ly.top_cell()
ft = ly.layer(75, 0)
mk = ly.layer(117, 10)
n = 0
for sh in top.shapes(ft).each():
    b = sh.dbbox()
    top.shapes(mk).insert(pya.DBox(b.left, b.bottom, b.right, b.bottom + 0.1))
    n += 1
dropped = 0
for li in ly.layer_indexes():
    for sh in list(top.shapes(li).each()):
        if sh.is_text() and sh.text_string in DROP:
            top.shapes(li).erase(sh)
            dropped += 1
ly.write(out)
print(f"MIM_L_MK added to {n} FuseTop plates, {dropped} labels dropped -> {out}")
