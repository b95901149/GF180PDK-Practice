#!/bin/bash
# Chapter 7 (v3.1) post-layout checks on the simulation copy /root/rx5g_ch7 (run by Haiku):
#   sync layout -> LNA six corners + linearity -> VCO tuning range -> 15-corner locked system run.
T=$(cd "$(dirname "$0")/.." && pwd)
bash $T/tools/sync_v3.sh
bash $T/tools/post_v3_lna_lin.sh
bash $T/tools/post_v3_vco.sh > $T/logs/post_v31_vco.log 2>&1; tail -12 $T/logs/post_v31_vco.log
bash $T/tools/post_v3_corners.sh > $T/logs/post_v31_corners.log 2>&1; tail -25 $T/logs/post_v31_corners.log
