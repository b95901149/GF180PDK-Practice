"""Copy of ch7 tools/layout_png.py that also shows datatype 4 (dummy fill) when hide= is given.

    klayout -b -r tools/layout_png.py -rd inp=a.gds -rd out=img/x.png [-rd box=x1,y1,x2,y2] [-rd w=1600]
"""
import pya

lyp = "/root/.ciel/gf180mcuD/libs.tech/klayout/tech/gf180mcu.lyp"
v = pya.LayoutView()
v.load_layout(inp, True)
try:
    v.load_layer_props(lyp)
except Exception:
    pass
v.set_config("background-color", "#ffffff")
v.set_config("grid-visible", "false")
v.set_config("text-visible", "false")
v.max_hier()
hide = [h for h in globals().get("hide", "").split(",") if h]
it = v.begin_layers()
while not it.at_end():
    lp = it.current()
    if f"{lp.source_layer}/{lp.source_datatype}" in hide or (hide and lp.source_datatype not in (0, 4)):
        lp.visible = False
        v.set_layer_properties(it, lp)
    it.next()
W = int(globals().get("w", "1600"))
if "box" in globals():
    x1, y1, x2, y2 = [float(a) for a in box.split(",")]
    b = pya.DBox(x1, y1, x2, y2)
    v.zoom_box(b)
else:
    v.zoom_fit()
    b = v.box()
H = int(W * b.height() / b.width())
v.save_image(out, W, H)
print("wrote", out)
