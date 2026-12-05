#!/bin/bash
# GDS-import run: wait for the synthetic queue (one GPU), then both excitations and combine.
source ~/.openems_env
while [ ! -f /root/em_work/queue.done ]; do sleep 20; done
HERE=/mnt/d/cursor/openPDK/docs/vacask_rf_tutorial/tools/em; PY=/opt/openEMS/venv/bin/python
for E in 1 2; do $PY $HERE/gds_lg_openems.py run --name gds --exc $E > /root/em_work/gds_e$E.log 2>&1; done
$PY $HERE/gds_lg_openems.py combine --name gds > /root/em_work/go_gds.out 2>&1
echo GDSDONE > /root/em_work/gds.done
