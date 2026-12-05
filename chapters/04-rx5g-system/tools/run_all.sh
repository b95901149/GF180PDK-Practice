#!/bin/bash
# Re-run the whole RX-5G project in the WSL working copy, in the order of the project README.
#   bash tools/run_all.sh [quick|full]      (quick skips the ~10 min noise transient and IIP3)
# Every step's console output goes to logs/<step>.log in this tutorial folder; a summary with
# the run time of each step is printed at the end.
set -u
# ngspice is built with OpenMP and by default opens one thread per core. sys_meas.py / nf_sys.py /
# block_data.py run several ngspice in parallel: 4 jobs x 12 threads on 12 cores made every run
# 10-20x slower. setup_workcopy.sh therefore writes "set num_threads=1" to ~/.spiceinit.
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
FROM=${FROM:-00}
MODE=${1:-full}
TUT=$(cd "$(dirname "$0")/.." && pwd)
P=${RX5G_WORK:-/root/rx5g_work}/projects/rx5g_student
[ -d "$P" ] || bash "$TUT/tools/setup_workcopy.sh"
mkdir -p "$TUT/logs"
cd "$P"
SUMMARY=$TUT/logs/summary.txt
[ "$FROM" = 00 ] && : > "$SUMMARY"
step() {   # step NAME command...   (steps numbered below $FROM are skipped)
  local name=$1; shift
  [[ "$name" < "$FROM" ]] && return 0
  local t0=$(date +%s)
  echo "== $name: $*"
  "$@" > "$TUT/logs/$name.log" 2>&1
  local rc=$? t=$(( $(date +%s) - t0 ))
  printf '%-14s rc=%d %5ds  %s\n' "$name" "$rc" "$t" "$*" | tee -a "$SUMMARY"
}
step 01_lna_pre     python3 tb_lna.py
step 02_lna_post    python3 tb_lna.py post
step 03_lna_corner  python3 corners_lna.py
step 04_mixer       python3 tb_mixer.py
step 05_vco         python3 tb_vco.py
step 06_vco_tune    python3 sweep_vco.py
step 07_blocks      python3 block_data.py
step 08_sys_pre     python3 system.py pads
step 08b_sys_pre   python3 system.py pads cd=0.29 vt=0.68
step 09_sys_post    python3 system.py post vt=0.72
step 10_pn_vco      python3 pn_vco.py
step 11_p1db        python3 sys_meas.py
if [ "$MODE" = full ]; then
  step 12_iip3      python3 sys_meas.py 4 iip3
  step 13_nf_cal    python3 nf_sys.py cal
  step 14_nf_lna    python3 nf_sys.py lna
  step 15_nf_sys    python3 nf_sys.py sys 1.2e-6
  step 16_nf_band   python3 nf_band.py
fi
# v1.1 re-tune: sys_meas.py hard-codes VT_POST = 0.705 (the v1.0 layout). The v1.1 GDS locks the LO at
# 3.6 GHz with V_TUNE = 0.72 V, so make a copy with that value and measure again.
if [ "$MODE" = full ]; then
  # the project files have Windows line endings (CRLF), so do not anchor the pattern on end-of-line
  sed 's/^VT_POST = 0\.705/VT_POST = 0.72/' sys_meas.py > sys_meas_v11.py
  grep -q '^VT_POST = 0.72' sys_meas_v11.py || { echo "VT_POST patch failed"; exit 1; }
  step 17_p1db_v11  python3 sys_meas_v11.py
  step 18_iip3_v11  python3 sys_meas_v11.py 4 iip3
fi
# keep every result file next to the logs, so re-creating the working copy cannot lose them
mkdir -p "$TUT/results" && cp "$P"/data/*.json "$TUT/results/" 2>/dev/null
echo "done -> $SUMMARY"
