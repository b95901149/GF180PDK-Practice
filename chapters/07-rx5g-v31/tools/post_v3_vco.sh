#!/bin/bash
# Chapter 6 (v3) post-layout check 4: VCO tuning range (f_LO at V_TUNE 0 and 1.8 V), typical / ss / ff at 27C.
TUT=$(cd "$(dirname "$0")/.." && pwd)
cd ${RX5G_WORK:-/root/rx5g_ch7}/projects/rx5g_student
python3 $TUT/tools/vco_v3.py
