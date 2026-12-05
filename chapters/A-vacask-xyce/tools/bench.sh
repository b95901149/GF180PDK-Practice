#!/bin/bash
# Appendix A: wall-clock benchmark (one CPU each, median of N runs, WSL Ubuntu).
#   N=5 bash tools/bench.sh
# Netlists are generated in the repo, then copied (with the ngspice cards) to the
# Linux filesystem: reading the 40k-line model cards over /mnt/d (9p) would
# otherwise slow ngspice and Xyce but not VACASK, whose converted PDK is in /root.
. ~/.vacask_env
export PATH=/opt/xyce/bin:$PATH
H=$(cd "$(dirname "$0")/.." && pwd)           # .../docs/vacask_tutorial
REPO=$(cd "$H/../.." && pwd)
N=${N:-5}
cd "$H/tools" && python3 make_bench.py
[ -x /opt/xyce/bin/Xyce ] && python3 make_xyce.py bench

W=/root/bench_work                            # mirrors the repo layout
rm -rf $W; mkdir -p $W/docs $W/pdk/Chipathon2025/models_updated_2025.07.19
cp -r "$REPO/pdk/Chipathon2025/models_updated_2025.07.19/ngspice" $W/pdk/Chipathon2025/models_updated_2025.07.19/
mkdir -p $W/docs/vacask_tutorial && cp -r "$H/sim" $W/docs/vacask_tutorial/
B=$W/docs/vacask_tutorial
sed -i "s#$H#$B#g" $B/sim/xyce/bench_*.cir      # Xyce netlists use absolute card paths

OUT=$H/data/bench_raw.txt; : > $OUT
t () { local s=$(date +%s.%N); "$@" > /dev/null 2>&1; local e=$(date +%s.%N); echo "$e - $s" | bc; }
for job in sp noise sweep tran tran200; do
  for k in $(seq $N); do
    cd "$B/sim/lna";     echo "vacask  $job $(t vacask -qp bench_$job.sim)" >> $OUT
    cd "$B/sim/ngspice"; echo "ngspice $job $(t ngspice -b bench_$job.cir)" >> $OUT
    if [ -f "$B/sim/xyce/bench_$job.cir" ]; then
      cd "$B/sim/xyce";  echo "xyce    $job $(t Xyce bench_$job.cir)" >> $OUT
    fi
  done
done
# VACASK first run includes compiling the PDK's behavioral resistors with OpenVAF
cd "$B/sim/lna"; rm -f bench_sp.sim__behavioral.*; echo "vacask_cold sp $(t vacask -qp bench_sp.sim)" >> $OUT
cat $OUT
python3 "$(dirname "$0")/bench_plot.py"
