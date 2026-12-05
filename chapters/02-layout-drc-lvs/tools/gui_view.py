# Open a layout in the KLayout GUI with the PDK layer colours, optionally with a DRC report (marker
# browser) or an LVS database (netlist browser). Used by tools/shoot_layout.sh for screenshots, but you
# can use it yourself too:
#   GDS=layout/rf_cs_stage_bad.gds RDB=drc/rf_cs_stage_bad_main.lyrdb klayout -rm tools/gui_view.py
#   GDS=layout/rf_cs_stage.gds LVSDB=lvs/rf_cs_stage.lvsdb klayout -rm tools/gui_view.py
import os

import pya

LYP = os.path.join(os.environ.get("PDK_ROOT", "/root/.ciel"), os.environ.get("PDK", "gf180mcuD"),
                   "libs.tech", "klayout", "tech", "gf180mcu.lyp")
mw = pya.Application.instance().main_window()
mw.load_layout(os.environ["GDS"], 0)
lv = mw.current_view()
lv.load_layer_props(LYP)
lv.max_hier()
lv.zoom_fit()
if os.environ.get("RDB"):
    rdb = pya.ReportDatabase("drc")
    rdb.load(os.environ["RDB"])
    lv.add_rdb(rdb)
    mw.menu().action("tools_menu.browse_markers").trigger()
if os.environ.get("LVSDB"):
    db = pya.LayoutVsSchematic()
    db.read(os.environ["LVSDB"])
    lv.add_lvsdb(db)
    mw.menu().action("tools_menu.browse_netlists").trigger()
