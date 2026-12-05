#!/bin/bash
# Chapter 5 (v2): post-layout LNA (S11 / NF over six corners, ESD now inside blocks.lna) and the
# linearity bench (R_DEG now inside blocks.mixer) on the regenerated project.
TUT=$(cd "$(dirname "$0")/.." && pwd)
cd ${RX5G_WORK:-/root/rx5g_ch5}/projects/rx5g_student
python3 $TUT/tools/esd_lna.py 0 cex=0.27 tag=_v2 > $TUT/logs/lna_v2.log 2>&1 &
( python3 $TUT/tools/lin_tb.py v2
  python3 $TUT/tools/lin_tb.py v2ss85 corner=ss temp=85
  python3 $TUT/tools/lin_tb.py v2ff-40 corner=ff temp=-40 ) > $TUT/logs/lin_v2.log 2>&1
wait
cat $TUT/logs/lna_v2.log $TUT/logs/lin_v2.log
