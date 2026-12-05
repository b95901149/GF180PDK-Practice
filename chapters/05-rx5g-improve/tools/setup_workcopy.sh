#!/bin/bash
# Make your own working copy of the RX-5G project inside WSL (fast Linux file system), so that
# running the scripts never overwrites projects/rx5g_student/data or reference/ in the repo.
#   bash tools/setup_workcopy.sh            -> /root/rx5g_work/projects/rx5g_student
# The only change to the project is one line in sim.py: use the Linux ngspice instead of the
# Windows ngspice_con.exe.
set -eu
REPO=${REPO:-/mnt/d/cursor/openPDK}
WORK=${RX5G_WORK:-/root/rx5g_work}
# note: this re-creates the working copy from the repo; results of earlier runs there are lost
# (tools/run_all.sh keeps a copy of them in results/ of this folder)
mkdir -p "$WORK/projects"
rm -rf "$WORK/projects/rx5g_student"
cp -r "$REPO/projects/rx5g_student" "$WORK/projects/rx5g_student"
ln -sfn "$REPO/pdk" "$WORK/pdk"                       # sim.py finds the models at <repo>/pdk/...
P=$WORK/projects/rx5g_student
rm -rf "$P/run" "$P/__pycache__"
mkdir -p "$P/run"
sed -i 's|^NGSPICE = str(REPO / "tools" / "Spice64" / "bin" / "ngspice_con.exe")|import os, shutil\nNGSPICE = os.environ.get("NGSPICE") or shutil.which("ngspice") or str(REPO / "tools" / "Spice64" / "bin" / "ngspice_con.exe")|' "$P/sim.py"
grep -n "^NGSPICE" "$P/sim.py"
echo "working copy: $P"
echo "ngspice: $(ngspice -v | grep -o 'ngspice-[0-9.]*' | head -1)"
# ngspice opens one OpenMP thread per core by default. The project runs several ngspice in parallel
# (sys_meas.py, nf_sys.py, block_data.py), which then fight for the CPU and run 10-20x slower.
grep -q "num_threads" /root/.spiceinit 2>/dev/null || echo "set num_threads=1" >> /root/.spiceinit
echo "~/.spiceinit: $(cat /root/.spiceinit)"
