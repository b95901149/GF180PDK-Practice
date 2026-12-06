cd /root/rx5g_ch8/projects/rx5g_student
T=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
python3 $T/tools/post_v4_lna.py k
python3 $T/tools/post_v4_lo.py --scale 1 --out $T/data/post_v4_lo.json
