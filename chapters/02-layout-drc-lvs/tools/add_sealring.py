# Step 4: add the PDK seal ring around the die (runs inside WSL):
#   klayout -b -r tools/add_sealring.py -rd input=layout/chip_top_nofill.gds -rd output=layout/chip_top_seal.gds \
#           -rd w=600 -rd h=440
# Same as $PDK_ROOT/$PDK/libs.tech/klayout/tech/scripts/sealring.py, written without the `click` package so
# it runs with KLayout's built-in Python. The seal ring is a stack of every metal/via around the die edge
# that stops cracks and moisture from the saw lane; every tape-out needs one.
import os
import sys

import pya

sys.path.insert(1, os.path.join(os.environ.get("PDK_ROOT", "/root/.ciel"), os.environ.get("PDK", "gf180mcuD"),
                                "libs.tech", "klayout", "tech", "pymacros"))
from sealring_cells import gf180mcu_sealring  # noqa: E402

gf180mcu_sealring()                              # registers the PCell library "gf180mcu_sealring"

ly = pya.Layout()
ly.read(input)
top = ly.top_cell()
pc = ly.create_cell("sealring", "gf180mcu_sealring", {"w": float(w), "h": float(h)})
static = ly.cell(ly.convert_cell_to_static(pc.cell_index()))
ly.delete_cell(pc.cell_index())
ly.rename_cell(static.cell_index(), "sealring")
top.insert(pya.DCellInstArray(static.cell_index(), pya.DTrans(0, 0)))
opt = pya.SaveLayoutOptions()
opt.write_context_info = False
ly.write(output, opt)
print(f"wrote {output}: seal ring {float(w):.0f} x {float(h):.0f} um, bbox {static.dbbox()}")
