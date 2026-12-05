#!/bin/bash
# step 2 of topic B (after nf_sys.py lna): needs the nf_sys.py patch xmtm -> xmtma/xmtmb (v2 splits the tail)
W=${RX5G_WORK:-/root/rx5g_ch6}/projects/rx5g_student
TUT=$(cd "$(dirname "$0")/.." && pwd)
cd $W
python3 nf_sys.py sys > $TUT/logs/nf_sys_v2.log 2>&1
cp data/nf_sys.json $TUT/data/nf_sys_v2.json
