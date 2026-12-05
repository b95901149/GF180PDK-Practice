#!/bin/bash
# Appendix A: run every simulation (VACASK + ngspice) and build the comparison.
#   bash docs/vacask_tutorial/tools/run_all.sh        (inside WSL, after setup_vacask_wsl.sh)
set -e
. ~/.vacask_env
H=$(cd "$(dirname "$0")/.." && pwd)
python3 "$H/tools/make_sims.py"

echo "== convert the LNA netlist with ng2vc (+ fix for bare C/L values)"
cd "$H/sim/lna"
python3 -m ng2vc -dr 0 lna_body.cir lna_body.inc > /dev/null
# ng2vc 0.3.4 writes "defmod_c 2.55e-14=1" for an unnamed C/L value: make it c=/l=
sed -i -E 's/(defmod_c) +([0-9.eE+-]+)=1/\1 c=\2/; s/(defmod_l) +([0-9.eE+-]+)=1/\1 l=\2/' lna_body.inc

run_vacask () { ( cd "$1" && shift && for s in "$@"; do echo "  vacask $s"; vacask -qp "$s" > "${s%.sim}.log" 2>&1 || { cat "${s%.sim}.log"; exit 1; }; done ) }
echo "== VACASK"
run_vacask "$H/sim/device" dev_M1.sim
mkdir -p "$H/sim/device/M1" "$H/sim/device/M2"
mv "$H"/sim/device/{op1,gmop,gdsop,sp1}.raw "$H/sim/device/M1/"
run_vacask "$H/sim/device" dev_M2.sim
mv "$H"/sim/device/{op1,gmop,gdsop,sp1}.raw "$H/sim/device/M2/"
run_vacask "$H/sim/lna" lna_sp.sim lna_noise.sim lna_nzc.sim

echo "== ngspice $(ngspice -v | grep -o 'ngspice-[0-9.]*')"
cd "$H/sim/ngspice"
for f in dev_M1_v45 dev_M1_v48 dev_M2_v45 dev_M2_v48 lna_sp_v45 lna_sp_v48 lna_noise_v45 lna_noise_v48 lna_nzc_v45 lna_nzc_v48; do
  echo "  ngspice $f"; ngspice -b $f.cir > $f.log 2>&1
done

if [ -x /opt/xyce/bin/Xyce ]; then
  echo "== Xyce $(/opt/xyce/bin/Xyce -v 2>&1 | tail -1)"
  python3 "$H/tools/make_xyce.py"
  cd "$H/sim/xyce"
  for f in dev_M1 dev_M1_gm dev_M1_gds dev_M1_ciel dev_M2 dev_M2_gm dev_M2_gds dev_M2_ciel lna_sp lna_noise; do
    echo "  Xyce $f"; /opt/xyce/bin/Xyce $f.cir > $f.log 2>&1 || { tail -20 $f.log; exit 1; }
  done
fi

echo "== compare"
python3 "$H/tools/compare.py"
