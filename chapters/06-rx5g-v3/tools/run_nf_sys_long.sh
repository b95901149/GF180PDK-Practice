#!/bin/bash
# longer noise record (default 1.2 us) to cut the estimator scatter of nf_sys.py sys (360 ns gave +-30 % in each PSD)
W=${RX5G_WORK:-/root/rx5g_ch6}/projects/rx5g_student
TUT=$(cd "$(dirname "$0")/.." && pwd)
T=${1:-1.2e-6}
export RDEG=${RDEG:-200}   # v2 baseline
cd $W
python3 nf_sys.py sys $T > $TUT/logs/nf_sys_v2_long.log 2>&1
cp data/nf_sys.json $TUT/data/nf_sys_v2_long.json
