#!/bin/bash
# 15-corner run of the I/Q receiver (lock to 3.600 GHz, per-path CG, LO gates, IRR, IIP3, currents).
#   bash iq_corners.sh [iq|base]     (iq: new chain, base: v3.1 baseline)   KEYS="typical:27 ss:85 ff:-40" for a subset
set -u
MODE=${1:-iq}
P=${RX5G_WORK:-/root/rx5g_ch8}/projects/rx5g_student
TUT=$(cd "$(dirname "$0")/.." && pwd)
cd "$P"
export TAG=$MODE; [ "$MODE" = base ] && export IQ=0 || export IQ=1
export EXTRA=${EXTRA:-1}
# V_TUNE start points: the v3.1 locks (iq: the typical lock found for the new chain is added by the caller via VT_SHIFT)
S=${VT_SHIFT:-0}
cat <<'L' > /tmp/iq_start_$$.txt
typical 27 0.715
typical 85 0.775
typical -40 0.645
ff 27 0.545
ff 85 0.615
ff -40 0.465
ss 27 0.915
ss 85 0.980
ss -40 0.845
fs 27 0.745
fs 85 0.805
fs -40 0.680
sf 27 0.690
sf 85 0.750
sf -40 0.615
L
awk -v s="$S" -v keys="${KEYS:-}" 'BEGIN{n=split(keys,K," ")} {k=$1":"$2; ok=(n==0); for(i=1;i<=n;i++) if(K[i]==k) ok=1; if(ok) printf "%s %s lock %.4f %.4f\n",$1,$2,$3+s,$3+s+0.012}' /tmp/iq_start_$$.txt \
  | xargs -P "${J:-12}" -L1 python3 "$TUT/tools/iq_corner.py" 2>&1 | tee "$TUT/logs/iq_corners_$MODE.log" | grep -E "DONE|Error|Trace" | cut -c1-300
rm -f /tmp/iq_start_$$.txt
