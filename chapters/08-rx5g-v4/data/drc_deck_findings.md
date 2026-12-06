# DRC deck check on rx5g_top_v31.gds (workstream 1d, topic E)

Installed: KLayout 0.30.0, GF180MCU gf180mcuD under /root/.ciel (PDK_ROOT), decks in libs.tech/klayout/tech/drc/{gf180mcu.drc, rule_decks/, filler_generation/, slot_generation/}.
Options used as in tools/chip_drc.sh: metal_level=5LM metal_top=11K mim_option=A.

| deck | runs here? | result on v3.1 |
|---|---|---|
| rule_decks/density.drc (global coverage only: DCF.1b/1d COMP 25-70 %, PL.8 poly 14 %, M1.4/M2.4/M3.4/M4.4/M5.4/MT.3 metal 30 %), 3 s | yes (logs/drc_density_v31.*) | 7 errors: COMP 0.41 %, Poly2 0.18 %, Metal2 12.6 %, Metal3 12.7 %, Metal4 17.7 %, Metal5 = MetalTop 16.3 %; Metal1 63.0 % passes |
| rule_decks/antenna.drc (ANT.1, ANT.8 + metal/via ANT.2-ANT.16 variants) | partly (logs/drc_antenna_v31.*) | ANT.1 and ANT.8 run: 0 violations (no thick gate in the design). The metal/via antenna rules abort: `undefined method evaluate_nets` (needs a KLayout newer than 0.30.0) -> not checked |
| filler_generation/fill_all.rb (COMP, Poly2, Metal1-5 dummy fill, datatype 4) | yes (tools/fill_v31.sh, logs/fill_v31.log) | adds COMP 27.8 %, M1 72.9, M2 22.2, M3 36.2, M4 41.0, M5 31.3 %; Poly2 stays 0.18 %, Metal2 22.2 % |
| slot_generation/slots.drc (Metal1-5 slots, 34/3 ... marks) | no (logs/slots_v31.log) | aborts: `undefined method margin for DRC::DRCFillCell` (newer KLayout needed) |

The PDK deck has NO windowed (local) density rules, only the global coverage numbers above.

## What the PDK fill does to this chip (data/drc_deck_v31.json, tools/drc_deck_analysis.py)
* Metal dummy fill ignores IND_MK (the generator only keeps 2 um from same-layer metal and 2 um from the metal above and below): 141k of the 186k um2 Metal1 dummy and 137k of 181k um2 Metal2 dummy land INSIDE the 357k um2 of spiral footprints. They have to be removed with a keep-out (tools/fill_variants.py, margin 20 um): then default fill gives M2 14.0 %, M3 30.2 %, M4 35.2 %, M5 = MT 27.9 % (M2, M5, MT fail).
* With the generator's "ignore adjacent metal" switch (Metal2..5_ignore_active) plus the 20 um IND_MK keep-out: M1 64.4, M2 33.3, M3 33.1, M4 36.3 pass, M5 = MT 28.7 % still < 30 % (a 10 um keep-out or a narrower one for MetalTop is needed). COMP 25.7 % passes with the keep-out.
* Poly2 14 % cannot be reached by dummy fill on this layout: the dummy poly has to stay 2 um away from Metal1 and Metal2 and 3 um from IND_MK, 19.7 um from RES_MK, 3.2 um from COMP, 6.7 um from pads and 26 um from the die edge. With the 63 % Metal1 ground plane the room left is 1.9 % of the die (max 0.9 % poly at the 49 % fill density); without the M1 constraint it would be 54 %. PL.8 therefore needs either the Metal1 plane as an open mesh (>= 30 % of the die free of M1/M2 with margin, strips < 30 um also solves MSLOT.1) or a waiver.

## MSLOT.1 sites of logs chip_drc_v31a_main.lyrdb (docs/rx5g_v7_tutorial/logs)
All 8 sites are Metal1 and net gnd (the chip-wide ground plane, rect/fill by Chip.ground_fill; 0 sites on Metal2-MetalTop). Areas in um2:
| # | bbox (um) | area | notes |
|---|---|---|---|
| 1 | 322.9-370.6 x 870.5-941.8 | 3348 | plane island next to the LNA |
| 2 | 667-699 x 1253-1365 | 3582 | plane strip between the vdd18 and gnd_t1 pads |
| 3 | 1132.9-1206.4 x 718-758.8 | 2998 | inside the LO buffer / Wilkinson region |
| 4 | 0-1460 x 0-1070.7 | 708851 | main ground plane (contains all labels of the lower chip; only gnd is on Metal1) |
| 5 | 0-127 x 1112-1365 | 25220 | plane left of the clamp |
| 6 | 781-953 x 1253-1365 | 19255 | between gnd_t1 and vddv pads |
| 7 | 1047-1109 x 1253-1365 | 6941 | between vddv and gnd_t2 pads |
| 8 | 394-1460 x 718-1365 | 321784 | upper-right plane (labels gnd, vddv@Metal4 above it) |
A fully clean main deck needs: (a) Metal1 plane slotted (slot 2 um x 10 um, spacing 10 um, >= 10 um from the metal edge, 0.2 um from vias, no slot under pad/MIM, per slots.drc; the PDK generator needs a newer KLayout, a 30-line own generator works the same way) or converted to a mesh with strips < 30 um; the slots are ground plane only, so inductors and RF leads are untouched; (b) dummy fill with the IND_MK keep-out (and MetalTop/M2 handling above); (c) poly coverage: mesh plane or waiver; (d) the antenna deck needs a newer KLayout to be run completely.
