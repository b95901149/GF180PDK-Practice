#!/bin/bash
# usage: run_em.sh <name> <mesh> <si_thick_um> <bottom pec|pml> <engine gpu|cpu> [extra spiral_openems.py args]
# Runs the two port excitations one after the other on the engine (the GPU has 10 GB), then combines.
source ~/.openems_env
NAME=$1; MESH=$2; SI=$3; BOT=$4; ENG=$5; shift 5
HERE=/mnt/d/cursor/openPDK/docs/vacask_rf_tutorial/tools/em
WORK=/root/em_work; mkdir -p $WORK
PY=/opt/openEMS/venv/bin/python
for E in 1 2; do
  $PY $HERE/spiral_openems.py run --name $NAME --mesh $MESH --si-thick $SI --bottom $BOT --engine $ENG --exc $E "$@" > $WORK/${NAME}_e$E.log 2>&1
done
$PY $HERE/spiral_openems.py combine --name $NAME --mesh $MESH --si-thick $SI --bottom $BOT --threads 0
