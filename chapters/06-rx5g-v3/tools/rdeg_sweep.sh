#!/bin/bash
# Topic A: R_DEG sweep with the two-tone bench (typical 27C, ss 85C, ff -40C). rdeg=200 is a tool sanity check vs v2.
TUT=$(cd "$(dirname "$0")/.." && pwd)
cd ${RX5G_WORK:-/root/rx5g_ch6}/projects/rx5g_student
for r in 150 160 170 180 190 200; do
  echo "r$r typical 27 rdeg=$r"; echo "r${r}ss85 ss 85 rdeg=$r"; echo "r${r}ff-40 ff -40 rdeg=$r"
done | xargs -P 3 -L1 bash -c 'python3 '$TUT'/tools/lin_tb.py $0 corner=$([ $1 = typical ] && echo typical || echo $1) temp=$2 $3' 2>&1 | tee $TUT/logs/rdeg_sweep.log
cp $TUT/data/lin_tb.jsonl $TUT/data/rdeg_sweep.jsonl
