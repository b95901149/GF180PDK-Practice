#!/bin/bash
# Topic B: system NF baseline on v2 (work copy /root/rx5g_ch6). lna step refreshes beta, sys step measures SSB NF.
W=${RX5G_WORK:-/root/rx5g_ch6}/projects/rx5g_student
TUT=$(cd "$(dirname "$0")/.." && pwd)
cd $W
mkdir -p $TUT/data/ch6_nf_orig; cp -n data/nf_*.json $TUT/data/ch6_nf_orig/
python3 nf_sys.py lna > $TUT/logs/nf_lna_v2.log 2>&1
python3 nf_sys.py sys > $TUT/logs/nf_sys_v2.log 2>&1
cp data/nf_lna.json $TUT/data/nf_lna_v2.json; cp data/nf_sys.json $TUT/data/nf_sys_v2.json
