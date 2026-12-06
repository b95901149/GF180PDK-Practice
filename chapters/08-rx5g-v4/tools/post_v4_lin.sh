cd /root/rx5g_ch8/projects/rx5g_student
T=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
export TAG=post_v4
python3 $T/tools/iq_lin.py ff -40
python3 $T/tools/iq_lin.py typical 27
