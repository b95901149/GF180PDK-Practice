#!/bin/bash
W=${RX5G_WORK:-/root/rx5g_ch6}/projects/rx5g_student
TUT=$(cd "$(dirname "$0")/.." && pwd)
export RDEG=${RDEG:-200}
cd $W
python3 $TUT/tools/nf_decomp.py ${1:-1.2e-6} > $TUT/logs/nf_decomp_v2.log 2>&1
