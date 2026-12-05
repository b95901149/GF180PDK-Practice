#!/bin/bash
# Chapter 6 (v3) post-layout checks 2 and 3, same pattern as the chapter 5 v2_checks.sh.
#  2. LNA six corners (C_EX 0.27 pF, ESD already inside blocks.lna -> L = 0): worst S11 in 3.3-3.8 GHz, typical NF at 3.5 GHz.
#  3. Linearity bench (lin_tb.py) with R_DEG 180: typical 27C, ss 85C, ff -40C.
TUT=$(cd "$(dirname "$0")/.." && pwd)
cd ${RX5G_WORK:-/root/rx5g_ch7}/projects/rx5g_student
python3 $TUT/tools/esd_lna.py 0 cex=0.27 tag=_v31 > $TUT/logs/post_v31_lna.log 2>&1 &
( python3 $TUT/tools/lin_tb.py v31 rdeg=180
  python3 $TUT/tools/lin_tb.py v31ss85 rdeg=180 corner=ss temp=85
  python3 $TUT/tools/lin_tb.py v31ff-40 rdeg=180 corner=ff temp=-40 ) > $TUT/logs/post_v31_lin.log 2>&1
wait
cat $TUT/logs/post_v31_lna.log $TUT/logs/post_v31_lin.log
