mkdir -p /root/rx5g_ch8L/before && cd /root/rx5g_ch8L/before
cp /mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial/gds/rx5g_top_v4.gds before.gds
/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe 'D:/cursor/openPDK/docs/rx5g_v8_tutorial/tools/layout_v4/rcheck.py' before.gds /root/rx5g_ch8L/projects/rx5g_student/lay/rchecks.json 'D:/cursor/openPDK/docs/rx5g_v8_tutorial/logs/rcheck_v4_phase2.json' 2>&1 | grep -v Warning > /mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial/logs/rcheck_v4_phase2.txt
bash /mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial/tools/layout_v4/verify_v4.sh 2>&1 | grep -v Warning
