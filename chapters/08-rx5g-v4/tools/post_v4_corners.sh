#!/bin/bash
# 15 corners, lock + IRR + IIP3 (full chain), v4 routes + v4 k matrix.   KEYS="typical:27" for a subset
P=/root/rx5g_ch8/projects/rx5g_student
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
cd $P
export ROUTES=$TUT/data/routes_v4.json TAG=post_v4 IQ=1 EXTRA=1
cat > /tmp/p4_start.txt <<'L'
typical 27 0.770
typical 85 0.830
typical -40 0.700
ff 27 0.600
ff 85 0.674
ff -40 0.540
ss 27 0.970
ss 85 1.019
ss -40 0.900
fs 27 0.800
fs 85 0.860
fs -40 0.739
sf 27 0.745
sf 85 0.805
sf -40 0.670
L
awk -v keys="${KEYS:-}" 'BEGIN{n=split(keys,K," ")} {k=$1":"$2; ok=(n==0); for(i=1;i<=n;i++) if(K[i]==k) ok=1; if(ok) printf "%s %s lock %.4f %.4f\n",$1,$2,$3,$3+0.012}' /tmp/p4_start.txt \
 | xargs -P "${J:-8}" -L1 python3 $TUT/tools/post_v4_corner.py 2>&1 | tee $TUT/logs/post_v4_corners.log | grep -E "DONE|Error|Trace" | cut -c1-200
