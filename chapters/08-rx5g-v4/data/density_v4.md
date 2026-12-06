# RX-5G v4: density before and after fill (PDK density deck)

Deck: gf180mcuD rule_decks/density.drc metal_level=5LM metal_top=11K. Logs: `logs/density_v4_nofill.log`, `logs/density_v4_fill.log`. Fill: PDK filler_generation/fill_all.rb (Metal2-5 ignore_active) + tools/layout_v4/fill_post.py; floating (not connected).

| Layer | Rule | Min % | Before fill % | After fill % | Status |
|---|---|---|---|---|---|
| COMP | DCF.1b | 25 (max 70) | 1.06 | 19.04 | waiver |
| Poly2 | PL.8 | 14 | 0.35 | 3.07 | waiver |
| Metal1 | M1.4 | 30 | 37.90 | 42.68 | pass |
| Metal2 | M2.4 | 30 | 12.30 | 32.41 | pass |
| Metal3 | M3.4 | 30 | 12.10 | 32.25 | pass |
| Metal4 | M4.4 | 30 | 18.11 | 36.38 | pass |
| Metal5 | M5.4 | 30 | 12.71 | 26.25 | waiver |
| MetalTop | MT.3 | 30 | 12.71 | 26.25 | waiver |

Fill squares per container cell (fill_post.py, `logs/fill_v4_post.json`):

| Cell | Squares (PDK filler) | Squares kept | I/Q mirror pairs | Instances / arrays |
|---|---|---|---|---|
| COMP_FILL | 39688 | 25252 | 0 | 4582 |
| POLY2_FILL | 4335 | 3033 | 0 | 1392 |
| METAL1_FILL | 99986 | 39238 | 2441 | 20655 |
| METAL2_FILL | 254884 | 168269 | 11098 | 56619 |
| METAL3_FILL | 253081 | 168682 | 11002 | 56513 |
| METAL4_FILL | 205441 | 152821 | 9734 | 57180 |
| METAL5_FILL | 143666 | 112245 | 7718 | 23342 |
