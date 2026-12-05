#!/bin/bash
# Terminal screenshots of chapter 4 inside a virtual X display (Xvfb). Short steps run live; the
# long ones (noise transient, DRC) are shown from the logs of tools/run_all.sh / tools/chip_drc.sh.
#   bash tools/shoot_ch4.sh
set -u
TUT=$(cd "$(dirname "$0")/.." && pwd)
IMG=$TUT/img
W=${RX5G_WORK:-/root/rx5g_work}/projects/rx5g_student
export DISPLAY=:97
pkill -f "Xvfb :97" 2>/dev/null; sleep 0.3
Xvfb :97 -screen 0 1700x1100x24 >/dev/null 2>&1 &
sleep 1
openbox >/dev/null 2>&1 &
sleep 1

term_shot() {   # term_shot NAME COLSxROWS DIR cmd...
  local name=$1 geo=$2 dir=$3; shift 3
  rm -f /tmp/ts97.done
  {
    echo "cd '$dir'; export PDK_ROOT=/root/.ciel PDK=gf180mcuD LANG=C.UTF-8 T='$TUT'"
    echo "P=\$'\\e[1;32mroot@wsl\\e[0m:\\e[1;34m'\"\$(basename \"\$PWD\")\"\$'\\e[0m# '"
    for c in "$@"; do
      printf 'printf "%%s%%s\\n" "$P" %q\n' "$c"
      printf 'eval %q\n' "$c"
    done
    echo 'printf "%s" "$P"; touch /tmp/ts97.done; sleep 600'
  } > /tmp/ts97.sh
  xterm -fa "DejaVu Sans Mono" -fd "Noto Sans Mono CJK TC" -fs 11 -bg "#1e1f22" -fg "#e8e8e8" -cr "#e8e8e8" \
        -geometry "$geo+0+0" -title "Terminal97" -e bash /tmp/ts97.sh &
  local pid=$!
  for _ in $(seq 1 900); do [ -f /tmp/ts97.done ] && break; sleep 0.5; done
  sleep 0.8
  local wid; wid=$(xdotool search --name "^Terminal97$" | head -1)
  import -window "$wid" "$IMG/$name.png"
  convert "$IMG/$name.png" -bordercolor "#1e1f22" -border 1 -fuzz 3% -trim +repage -bordercolor "#1e1f22" -border 14 "$IMG/$name.png"
  kill $pid 2>/dev/null
  echo "shot $name"
}

# (a separate demo location, so the screenshot does not reset the real working copy)
term_shot t01_setup 130x14 "$TUT" 'RX5G_WORK=/root/rx5g_demo bash tools/setup_workcopy.sh'
term_shot t02_budget 150x10 "$TUT" 'python3 tools/budget.py'
term_shot t03_blocks 175x14 "$W" 'python3 tb_lna.py' 'python3 tb_lna.py post' 'python3 tb_mixer.py | tail -1' 'python3 tb_vco.py'
term_shot t04_system 120x14 "$W" 'python3 system.py pads cd=0.29 vt=0.68' 'python3 system.py post vt=0.72'
term_shot t05_lvs_lite 110x10 "$TUT" 'klayout -b -r tools/klayout_run.py -rd script=lvs_lite.py'
term_shot t06_chip_drc 140x22 "$TUT" 'python3 ../layout_drc_tutorial/tools/drc_summary.py logs/chip_drc_main.lyrdb' \
  'python3 ../layout_drc_tutorial/tools/drc_summary.py logs/chip_drc_density.lyrdb'
term_shot t07_linearity 130x12 "$W" 'python3 $T/tools/linearity.py "v1.1 rerun, VT=0.72"'
term_shot t08_noise 110x12 "$TUT" 'tail -3 logs/14_nf_lna.log' 'tail -2 logs/15_nf_sys.log' 'cat logs/16_nf_band.log'
term_shot t09_summary 110x26 "$TUT" 'cat logs/summary.txt'

pkill -f "Xvfb :97"
echo done
