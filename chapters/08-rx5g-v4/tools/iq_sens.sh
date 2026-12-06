#!/bin/bash
# Systematic-IRR sensitivity at the typical corner (fixed V_TUNE = typical lock): R +-1/2 %, C +-1 %, 10 mV Vth offset.
#   bash iq_sens.sh VT
set -u
VT=$1
P=${RX5G_WORK:-/root/rx5g_ch8}/projects/rx5g_student
TUT=$(cd "$(dirname "$0")/.." && pwd)
cd "$P"
export IQ=1 EXTRA=img
run() { TAG="sens_$1" PATCH="$2" python3 "$TUT/tools/iq_corner.py" typical 27 "$VT" 2>&1 | grep -E "DONE|Error|Trace" | cut -c1-250; }
run nom ""
run Ri_p1_Rq_m1 "rs.RPHI=1.01;rs.RPHQ=0.99" &
run Ri_m1_Rq_p1 "rs.RPHI=0.99;rs.RPHQ=1.01" &
run Ri_p2_Rq_m2 "rs.RPHI=1.02;rs.RPHQ=0.98" &
run Ri_m2_Rq_p2 "rs.RPHI=0.98;rs.RPHQ=1.02" &
run Rall_p2 "rs.RPHI=1.02;rs.RPHQ=1.02" &
run Rall_m2 "rs.RPHI=0.98;rs.RPHQ=0.98" &
run Ci_p1_Cq_m1 "rs.CPHI=1.01;rs.CPHQ=0.99" &
run Ci_m1_Cq_p1 "rs.CPHI=0.99;rs.CPHQ=1.01" &
run Call_p1 "rs.CPHI=1.01;rs.CPHQ=1.01" &
run Vos_I_p10mV "V.VOS_I=0.01" &
run Vos_Q_p10mV "V.VOS_Q=0.01" &
wait
