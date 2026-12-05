#!/bin/bash
# Topic 1 driver: lock the LO to 3.600 GHz in every corner/temperature (secant on V_TUNE, like a PLL),
# then record conversion gain, its LNA/mixer split, LO amplitude and supply currents.
#   bash tools/run_corners.sh            TAG=v11 (original design)   CEX=0.21 TAG=fix ... (after topic 2)
set -u
TUT=$(cd "$(dirname "$0")/.." && pwd)
P=${RX5G_WORK:-/root/rx5g_ch7}/projects/rx5g_student
cd "$P"
J=${J:-15}
TAG=${TAG:-v11}; export TAG
# start points from the coarse pass (tools/run_corners.sh of the first try): two V_TUNE around the lock
cat <<'L' | xargs -P "$J" -L1 python3 "$TUT/tools/corner_sys.py" 2>&1 | tee "$TUT/logs/corners_$TAG.log"
typical 27 lock 0.70 0.80
typical 85 lock 0.75 0.85
typical -40 lock 0.60 0.73
ff 27 lock 0.45 0.54
ff 85 lock 0.50 0.57
ff -40 lock 0.40 0.48
ss 27 lock 1.10 1.18
ss 85 lock 1.20 1.30
ss -40 lock 1.00 1.10
fs 27 lock 0.65 0.78
fs 85 lock 0.70 0.82
fs -40 lock 0.60 0.72
sf 27 lock 0.70 0.85
sf 85 lock 0.75 0.89
sf -40 lock 0.65 0.76
L
grep "^LOCK" "$TUT/logs/corners_$TAG.log" | sort
