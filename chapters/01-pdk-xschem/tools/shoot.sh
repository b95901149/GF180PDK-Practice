#!/bin/bash
# Re-shoot every screenshot of the tutorial inside a virtual X display (Xvfb), so the result
# does not depend on the WSLg window layout and nothing private shows up on screen.
#   cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial && bash tools/shoot.sh
# needs: xvfb openbox xterm xdotool imagemagick (apt install xvfb openbox xterm xdotool imagemagick)
set -u
TUT=$(cd "$(dirname "$0")/.." && pwd)
IMG=$TUT/img
mkdir -p "$IMG"
export PDK_ROOT=${PDK_ROOT:-/root/.ciel} PDK=${PDK:-gf180mcuD}
export DISPLAY=:99
pkill -f "Xvfb :99" 2>/dev/null; sleep 0.3
Xvfb :99 -screen 0 1600x1000x24 >/dev/null 2>&1 &
sleep 1
xrdb -nocpp -merge <<'EOF'
XTerm*renderFont: true
XTerm*faceName: DejaVu Sans Mono
XTerm*faceNameDoublesize: Noto Sans Mono CJK TC
XTerm*faceSize: 11
XTerm*background: #1e1f22
XTerm*foreground: #e8e8e8
XTerm*cursorColor: #e8e8e8
XTerm*geometry: 110x34+620+150
XTerm*scrollBar: false
XTerm*utf8: 1
XTerm*locale: true
EOF
openbox >/dev/null 2>&1 &
sleep 1

# ---------- terminal screenshots ----------
# term_shot NAME COLSxROWS "cmd1" "cmd2" ... ; a command starting with '#type ' is only shown, not run
term_shot() {
  local name=$1 geo=$2; shift 2
  rm -f /tmp/ts.done
  {
    echo "cd '$TUT'; export PDK_ROOT=$PDK_ROOT PDK=$PDK LANG=C.UTF-8"
    echo "P=\$'\\e[1;32mroot@wsl\\e[0m:\\e[1;34m'\"\$(basename \"\$PWD\")\"\$'\\e[0m# '"
    for c in "$@"; do
      if [[ $c == "#type "* ]]; then
        printf 'printf "%%s%%s" "$P" %q\n' "${c#\#type }"
      else
        printf 'printf "%%s%%s\\n" "$P" %q\n' "$c"
        printf 'eval %q\n' "$c"
      fi
    done
    echo 'touch /tmp/ts.done; sleep 120'
  } > /tmp/ts.sh
  xterm -fa "DejaVu Sans Mono" -fd "Noto Sans Mono CJK TC" -fs 11 -bg "#1e1f22" -fg "#e8e8e8" -cr "#e8e8e8" -geometry "$geo+0+0" -title "Terminal - WSL Ubuntu" -e bash /tmp/ts.sh &
  local pid=$!
  for _ in $(seq 1 120); do [ -f /tmp/ts.done ] && break; sleep 0.5; done
  sleep 0.8
  local wid
  wid=$(xdotool search --name "^Terminal - WSL Ubuntu$" | head -1)
  import -window "$wid" "$IMG/$name.png"
  # trim the empty part of the terminal, keep a small margin
  convert "$IMG/$name.png" -bordercolor "#1e1f22" -border 1 -fuzz 3% -trim +repage -bordercolor "#1e1f22" -border 14 "$IMG/$name.png"
  kill $pid 2>/dev/null
  echo "shot $name"
}

term_shot t01_env_check 110x16 \
  'echo $PDK_ROOT $PDK' \
  'which xschem ngspice klayout magic' \
  'ngspice -v | grep ngspice-' \
  'xschem --version | head -1'

term_shot t02_pdk_tree 150x30 \
  'ls $PDK_ROOT/$PDK/libs.tech' \
  'ls $PDK_ROOT/$PDK/libs.tech/xschem/symbols | column -c 150' \
  'ls $PDK_ROOT/$PDK/libs.tech/ngspice'

term_shot t03_catalog_summary 150x14 \
  'python3 tools/pdk_catalog.py | tail -3' \
  'head -3 pdk_catalog.csv | cut -c1-140'

term_shot t04_catalog_find 150x24 \
  'python3 tools/pdk_catalog.py find nmos 3.3v' \
  'python3 tools/pdk_catalog.py find 電阻 poly'

term_shot t05_catalog_show 110x40 \
  'python3 tools/pdk_catalog.py show nfet_03v3'

term_shot t06_mos_quick_op 120x24 \
  'python3 tools/mos_quick.py nfet_03v3 --w 10u --l 0.28u --vgs 0.9 --vds 1.65'

term_shot t07_mos_quick_sweep 120x10 \
  'python3 tools/mos_quick.py nfet_03v3 --w 10u --l 0.28u --vds 1.65 --sweep --png img/mos_sweep_nfet_03v3.png'

term_shot t08_xschem_launch 110x24 \
  'cd xschem' \
  'ls' \
  'grep -v "^#" xschemrc | grep -v "^$"' \
  '#type xschem &'

# ---------- Xschem screenshots ----------
cd "$TUT/xschem"
rm -f simulations/tb_nfet_char.raw
SHOT_OUT=$IMG timeout 180 xschem --script ../tools/shots.tcl 2>&1 | grep "^shot"

# netlist produced by the Netlist button (needs x10 done first)
cd "$TUT"
term_shot t09_netlist 130x30 'cat xschem/simulations/tb_nfet_char.spice'

# the RX-5G LNA from the ngspice tutorial, opened from its own folder (its own xschemrc)
LNA=$TUT/../../projects/rx5g_student/xschem
if [ -f "$LNA/lna.sch" ] && [ -f "$LNA/xschemrc" ]; then
  cat > /tmp/lna_shot.tcl <<EOF
after 2000 {
  wm geometry . 1580x960+0+0; update
  xschem zoom_full; update; after 800; update
  exec import -window root $IMG/x13_lna_sch.png
  puts "shot x13_lna_sch"
  exit
}
EOF
  (cd "$LNA" && timeout 40 xschem --script /tmp/lna_shot.tcl lna.sch 2>&1 | grep "^shot")
fi

pkill -f "Xvfb :99"
echo "done: $(ls "$IMG" | wc -l) files in $IMG"
