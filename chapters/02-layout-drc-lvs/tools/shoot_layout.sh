#!/bin/bash
# Re-shoot every screenshot of the layout / DRC tutorial inside a virtual X display (Xvfb).
#   cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial && bash tools/shoot_layout.sh
# Needs the layout files from tools/flow.sh. Uses xvfb openbox xterm xdotool imagemagick.
# SKIP_TERM=1 bash tools/shoot_layout.sh   -> only the KLayout / Xschem GUI screenshots
set -u
TUT=$(cd "$(dirname "$0")/.." && pwd)
IMG=$TUT/img
mkdir -p "$IMG"
export PDK_ROOT=${PDK_ROOT:-/root/.ciel} PDK=${PDK:-gf180mcuD}
export DISPLAY=:98
pkill -f "Xvfb :98" 2>/dev/null; sleep 0.3
Xvfb :98 -screen 0 1600x1000x24 >/dev/null 2>&1 &
sleep 1
openbox >/dev/null 2>&1 &
sleep 1
cd "$TUT"

# ---------- terminal screenshots (commands really run) ----------
term_shot() {
  local name=$1 geo=$2; shift 2
  rm -f /tmp/ts98.done
  {
    echo "cd '$TUT'; export PDK_ROOT=$PDK_ROOT PDK=$PDK LANG=C.UTF-8"
    echo "P=\$'\\e[1;32mroot@wsl\\e[0m:\\e[1;34m'\"\$(basename \"\$PWD\")\"\$'\\e[0m# '"
    for c in "$@"; do
      printf 'printf "%%s%%s\\n" "$P" %q\n' "$c"
      printf 'eval %q\n' "$c"
    done
    echo 'printf "%s" "$P"; touch /tmp/ts98.done; sleep 300'
  } > /tmp/ts98.sh
  xterm -fa "DejaVu Sans Mono" -fd "Noto Sans Mono CJK TC" -fs 11 -bg "#1e1f22" -fg "#e8e8e8" -cr "#e8e8e8" \
        -geometry "$geo+0+0" -title "Terminal98" -e bash /tmp/ts98.sh &
  local pid=$!
  for _ in $(seq 1 600); do [ -f /tmp/ts98.done ] && break; sleep 0.5; done
  sleep 0.8
  local wid; wid=$(xdotool search --name "^Terminal98$" | head -1)
  import -window "$wid" "$IMG/$name.png"
  convert "$IMG/$name.png" -bordercolor "#1e1f22" -border 1 -fuzz 3% -trim +repage -bordercolor "#1e1f22" -border 14 "$IMG/$name.png"
  kill $pid 2>/dev/null
  echo "shot $name"
}

if [ -z "${SKIP_TERM:-}" ]; then
GPY=/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe
term_shot t01_gen_fet 120x22 \
  "cd tools && PYTHONWARNINGS=ignore $GPY gen_fet.py 2>/dev/null; cd .."
term_shot t02_assemble_drc 120x16 \
  'klayout -b -r tools/assemble.py' \
  'bash tools/run_drc.sh layout/rf_cs_stage.gds main'
term_shot t03_drc_bad 120x16 \
  'klayout -b -r tools/make_bad.py -rd src=layout/rf_cs_stage.gds -rd dst=layout/rf_cs_stage_bad.gds' \
  'bash tools/run_drc.sh layout/rf_cs_stage_bad.gds main'
term_shot t04_lvs 120x30 \
  'bash tools/run_lvs.sh' \
  'grep -v "^\*\|^$" lvs/rf_cs_stage.spice' \
  'grep -v "^\*\|^$" lvs/rf_cs_stage_extracted.cir'
term_shot t05_lvs_report 150x14 \
  'klayout -b -r tools/lvs_report.py -rd db=lvs/rf_cs_stage.lvsdb'
term_shot t06_chip_density 120x30 \
  'klayout -b -r tools/chip_top.py' \
  'klayout -b -r tools/add_sealring.py -rd input=layout/chip_top_nofill.gds -rd output=layout/chip_top_seal.gds -rd w=600 -rd h=440' \
  'bash tools/run_drc.sh layout/chip_top_seal.gds density'
term_shot t07_fill_signoff 120x34 \
  'klayout -b -r $PDK_ROOT/$PDK/libs.tech/klayout/tech/drc/filler_generation/fill_all.rb -rd input=layout/chip_top_seal.gds -rd output=layout/chip_top.gds | tail -1' \
  'bash tools/run_drc.sh layout/chip_top.gds main' \
  'bash tools/run_drc.sh layout/chip_top.gds density' \
  'bash tools/run_drc.sh layout/chip_top.gds antenna' \
  'sha256sum layout/chip_top.gds'

fi   # SKIP_TERM

# ---------- KLayout GUI ----------
gui_shot() {   # gui_shot NAME  (env GDS / RDB / LVSDB as for tools/gui_view.py)
  local name=$1
  klayout -e -rm "$TUT/tools/gui_view.py" >/dev/null 2>&1 &
  local pid=$!
  sleep 6
  for w in $(xdotool search --onlyvisible --name "^Tip$"); do xdotool windowclose "$w" 2>/dev/null; done
  local main="" browser=""
  for w in $(xdotool search --onlyvisible --class "klayout"); do
    title=$(xdotool getwindowname "$w")
    case "$title" in
      *Marker*|*Netlist*) xdotool windowmove "$w" 700 300 windowsize "$w" 890 680; browser=$w ;;
      *KLayout*) xdotool windowmove "$w" 0 0 windowsize "$w" 1600 1000; main=$w ;;
    esac
  done
  sleep 1
  if [ -n "$main" ]; then           # zoom fit (F2) in the main window after the resize
    xdotool windowactivate --sync "$main" 2>/dev/null; xdotool mousemove 400 500 key F2
  fi
  if [ -n "$browser" ]; then        # bring the browser back on top, select the first entry
    sleep 1; xdotool windowactivate --sync "$browser" 2>/dev/null
    xdotool mousemove 870 520 click 1 key Down 2>/dev/null
  fi
  sleep 2
  import -window root "$IMG/$name.png"
  kill $pid 2>/dev/null; sleep 1
  echo "shot $name"
}
GDS=$TUT/layout/rf_cs_stage.gds gui_shot g01_klayout_main
GDS=$TUT/layout/rf_cs_stage_bad.gds RDB=$TUT/drc/rf_cs_stage_bad_main.lyrdb gui_shot g02_marker_browser
GDS=$TUT/layout/rf_cs_stage.gds LVSDB=$TUT/lvs/rf_cs_stage.lvsdb gui_shot g03_netlist_browser
GDS=$TUT/layout/chip_top.gds gui_shot g04_chip_top

# ---------- Xschem: the LVS reference schematic ----------
cat > /tmp/xs98.tcl <<EOF
after 2000 {
  wm geometry . 1580x960+0+0; update
  xschem zoom_full; update; after 800; update
  exec import -window root $IMG/x01_rf_cs_stage_sch.png
  puts "shot x01_rf_cs_stage_sch"
  exit
}
EOF
(cd "$TUT/xschem" && timeout 40 xschem --script /tmp/xs98.tcl rf_cs_stage.sch 2>&1 | grep "^shot")

pkill -f "Xvfb :98"
echo "done"
