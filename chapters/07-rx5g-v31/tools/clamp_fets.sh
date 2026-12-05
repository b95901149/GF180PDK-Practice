P=/root/rx5g_ch7L/projects/rx5g_student
[ -f $P/lay/fets/ports_v3.json ] || cp $P/lay/fets/ports.json $P/lay/fets/ports_v3.json
cp /mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/tools/clamp_fets.py $P/
cd $P && PYTHONWARNINGS=ignore /mnt/d/cursor/openPDK/tools/glayout-venv/python.exe clamp_fets.py . 2>&1 | grep -v Warning | tail -12
