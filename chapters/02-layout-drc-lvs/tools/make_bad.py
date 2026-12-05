# klayout -b -r tools/make_bad.py -rd src=layout/rf_cs_stage.gds -rd dst=layout/rf_cs_stage_bad.gds
# Copy the cell and add two deliberate DRC errors (for the tutorial): a too-narrow Metal1 line
# and two Metal2 shapes that are too close to each other.
import pya
ly = pya.Layout(); ly.read(src)
top = ly.top_cell()
bb = top.dbbox()
m1 = ly.layer(34, 0); m2 = ly.layer(36, 0)
x, y = bb.left, bb.top + 3.0
top.shapes(m1).insert(pya.DBox(x, y, x + 8.0, y + 0.10))                 # width 0.10 um  (rule M1.1: >= 0.23 um)
top.shapes(m2).insert(pya.DBox(x + 12.0, y, x + 15.0, y + 1.0))
top.shapes(m2).insert(pya.DBox(x + 15.15, y, x + 18.0, y + 1.0))         # space 0.15 um  (rule M2.2a: >= 0.28 um)
ly.write(dst)
print("wrote", dst)
