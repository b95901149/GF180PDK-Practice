# Render layout pictures for the tutorial with KLayout in batch mode (PDK layer colours).
#   klayout -z -r tools/render.py
# Writes img/l*.png. DRC markers from a .lyrdb can be drawn on top as thick yellow boxes.
import os
import xml.etree.ElementTree as ET

import pya

TUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAY, IMG = os.path.join(TUT, "layout"), os.path.join(TUT, "img")
LYP = os.path.join(os.environ.get("PDK_ROOT", "/root/.ciel"), os.environ.get("PDK", "gf180mcuD"),
                   "libs.tech", "klayout", "tech", "gf180mcu.lyp")
os.makedirs(IMG, exist_ok=True)


def markers(lyrdb):
    """Bounding boxes (um) of all DRC violations in a report."""
    boxes = []
    for v in ET.parse(lyrdb).getroot().iter("value"):
        t = (v.text or "")
        for kind in ("polygon: ", "edge-pair: ", "box: ", "edge: "):
            if t.startswith(kind):
                nums = [float(x) for x in t[len(kind):].replace("(", "").replace(")", "").replace("|", ";")
                        .replace("/", ";").replace(";", ",").split(",") if x.strip()]
                xs, ys = nums[0::2], nums[1::2]
                boxes.append(pya.DBox(min(xs), min(ys), max(xs), max(ys)))
    return boxes


def render(gds, png, box=None, w=1600, h=1000, only=None, hide=((0, 0),), mark=None, mark_grow=0.6, labels=True):
    lv = pya.LayoutView()
    lv.set_config("background-color", "#000000")
    lv.set_config("grid-visible", "false")
    lv.set_config("text-visible", "true" if labels else "false")
    lv.set_config("text-font", "1")
    lv.set_config("default-text-size", "0.5")
    ci = lv.load_layout(gds, False)
    lv.load_layer_props(LYP)
    lv.max_hier()
    if only or hide:
        it = lv.begin_layers()
        while not it.at_end():
            p = it.current()
            key = (p.source_layer, p.source_datatype)
            if (only and key not in only) or key in hide:
                p.visible = False
                lv.set_layer_properties(it, p)
            it.next()
    if mark:
        ly = lv.cellview(ci).layout()
        top = lv.cellview(ci).cell
        li = ly.layer(250, 0)
        for b in markers(mark):
            top.shapes(li).insert(b.enlarged(mark_grow, mark_grow))
        lp = pya.LayerPropertiesNode()
        lp.source = "250/0"
        lp.frame_color = lp.fill_color = 0xffd000
        lp.width = 4
        lp.dither_pattern = 1
        lv.insert_layer(lv.end_layers(), lp)
    if box:
        lv.zoom_box(pya.DBox(*box))
    else:
        lv.zoom_fit()
    lv.save_image(os.path.join(IMG, png), w, h)
    print("render", png)


g = lambda n: os.path.join(LAY, n)   # noqa: E731
render(g("m1_nfet.gds"), "l01_m1_nfet.png", box=(-7.5, -4.6, 7.5, 4.6))
render(g("rf_cs_stage.gds"), "l02_rf_cs_stage.png", w=1800, h=600)
render(g("rf_cs_stage.gds"), "l03_mim_layers.png", box=(-26.0, -6.5, -9.0, 6.5),
       only={(75, 0), (117, 5), (117, 10), (46, 0), (41, 0), (81, 0), (40, 0), (42, 0), (81, 10)})
render(g("rf_cs_stage.gds"), "l04_antenna_diode.png", box=(-12.5, -6.2, -4.5, -1.6))
render(g("rf_cs_stage_bad.gds"), "l05_drc_markers.png", mark=os.path.join(TUT, "drc", "rf_cs_stage_bad_main.lyrdb"),
       w=1800, h=700)
render(g("chip_top_nofill.gds"), "l06_chip_nofill.png", labels=True)
render(g("chip_top_seal.gds"), "l07_sealring_corner.png", box=(0, 0, 60, 37.5))
render(g("chip_top.gds"), "l08_chip_filled.png", labels=False)
render(g("chip_top.gds"), "l09_fill_zoom.png", box=(240, 180, 360, 255), labels=False)
