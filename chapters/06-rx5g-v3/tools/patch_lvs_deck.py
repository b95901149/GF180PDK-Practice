#!/usr/bin/env python3
"""Make a local copy of the GF180MCU KLayout LVS deck that can check the RX-5G chip.

    python3 tools/patch_lvs_deck.py <pdk lvs dir> <copy dir>

In this deck version (ciel gf180mcuD), with mim_option=A (MIM between Metal2 and Metal3):
  1. the bottom plate is connected to the raw layer "metal2", but the routing uses "metal2_con";
  2. the top plate reaches Via2 (via2_cap) but via2_cap is not connected to Metal3;
  3. Via3/Via4 that lie above a FuseTop plate are split off as via3_cap/via4_cap (meant for MIM
     option B, where the capacitor sits higher in the stack) and are not connected at all.
  Result: every MIM terminal floats and LVS cannot match any capacitor.
  4. Device parameters are compared exactly. Extraction measures a poly resistor between its contact
     heads (273.9 um instead of the drawn 274 um) and MIM plates on the 0.005 um grid, so equal devices
     differ by ~0.05 % (in C, A and also the perimeter P, which the deck compares as well).
     Sign-off decks use a tolerance; 1 % is added here.
The PDK installation itself is not changed.
"""
import shutil
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(src, dst)

f = dst / "rule_decks" / "mimcap_connections.lvs"
s = f.read_text()
OLD_A = "  connect(metal2, mim_virtual)\n  connect(fuse_cap, via2_cap)\n"
NEW_A = ("  connect(metal2_con, mim_virtual)\n"
         "  connect(fuse_cap, via2_cap)\n"
         "  # added for option A: plates to the routing layers, vias above the plate are ordinary vias\n"
         "  connect(via2_cap, metal3_con)\n"
         "  connect(metal3_con, via3_cap)\n"
         "  connect(via3_cap, metal4_con)\n"
         "  connect(metal4_con, via4_cap)\n"
         "  connect(via4_cap, metal5_con)\n")
assert OLD_A in s, "deck text changed: check mimcap_connections.lvs by hand"
f.write_text(s.replace(OLD_A, NEW_A))
print("patched", f)

TOL = [("cap_mim_2f0_m2m3_noshield", "C"), ("cap_mim_2f0_m2m3_noshield", "A"), ("cap_mim_2f0_m2m3_noshield", "P"),
       ("ppolyf_s", "R"), ("ppolyf_s", "L"), ("ppolyf_u_1k", "R"), ("ppolyf_u_1k", "L"),
       ("nfet_03v3", "W"), ("pfet_03v3", "W")]
main = dst / "gf180mcu.lvs"
m = main.read_text()
block = "#=== PARAMETER TOLERANCES (added for the RX-5G tutorial) ===\n"
block += "".join(f'tolerance("{d}", "{p}", :relative => 0.01)\n' for d, p in TOL)
marker = "\ncompare\n"
assert marker in m, "no compare statement found"
main.write_text(m.replace(marker, "\n" + block + "\ncompare\n", 1))
print("patched", main)
