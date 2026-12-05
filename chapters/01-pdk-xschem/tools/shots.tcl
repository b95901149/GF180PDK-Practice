# Xschem screenshot driver (run by tools/shoot.sh inside Xvfb):
#   xschem --script tools/shots.tcl     (working dir = xschem/)
# Every step = one PNG in $env(SHOT_OUT). Modal dialogs are captured by an "after" callback
# that fires while the dialog waits, then closed with Escape.
set OUT $env(SHOT_OUT)
set PDKX $env(PDK_ROOT)/$env(PDK)/libs.tech/xschem
set TB [file normalize [pwd]/tb_nfet_char.sch]

proc wait {ms} { after $ms [list [info coroutine]]; yield }
proc snap {name} { update; exec import -window root $::OUT/$name.png; puts "shot $name" }
proc shot {name {ms 900}} { update; wait $ms; snap $name }
# capture a modal dialog `delay` ms after it opens, then press keys to close it
proc dialog_shot {name delay {keys Escape} {title {}} {geo {}}} {
  after $delay [list apply {{n k t g} {
    if {$t ne {}} {
      # move/resize the dialog so it is large and readable in the screenshot
      catch {exec xdotool search --name $t windowmove [lindex $g 0] [lindex $g 1] windowsize [lindex $g 2] [lindex $g 3]}
      update; after 700; update
    }
    snap $n
    foreach x $k { exec xdotool key $x; update; after 300 }
  }} $name $keys $title $geo]
}
proc win {} { wm geometry . 1580x960+0+0; update }

proc main {} {
  global PDKX TB INITIALINSTDIR terminal
  # bigger, readable terminal for the Simulate step (students just get the default xterm)
  set terminal {xterm -fa "DejaVu Sans Mono" -fd "Noto Sans Mono CJK TC" -fs 11 -bg rgb:1e/1f/22 -fg rgb:e8/e8/e8 -geometry 96x30+700+330}
  win
  wait 1500

  # ---- 1. PDK test-bench index: every device of the PDK on one page ----
  xschem load $PDKX/tests/0_top.sch
  xschem zoom_full
  shot x01_pdk_tests_index
  # descend into the nfet_03v3 test bench
  xschem select instance x1
  xschem descend
  xschem zoom_full
  shot x02_pdk_test_nfet
  xschem go_back

  # ---- 2. draw a schematic from scratch ----
  xschem clear force
  xschem zoom_box 0 -520 640 -60
  shot x03_new_empty 600
  set INITIALINSTDIR $PDKX/symbols
  dialog_shot x04_insert_symbol 2500 Escape {Choose symbol} {250 120 1100 760}
  catch {xschem place_symbol}
  catch {xschem abort_operation}
  wait 500

  set mprop "name=M1\nL=0.28u\nW=10u\nnf=1\nm=1\nad=\"'int((nf+1)/2) * W/nf * 0.18u'\"\npd=\"'2*int((nf+1)/2) * (W/nf + 0.18u)'\"\nas=\"'int((nf+2)/2) * W/nf * 0.18u'\"\nps=\"'2*int((nf+2)/2) * (W/nf + 0.18u)'\"\nnrd=\"'0.18u / W'\" nrs=\"'0.18u / W'\"\nsa=0 sb=0 sd=0\nmodel=nfet_03v3\nspiceprefix=X"
  xschem instance symbols/nfet_03v3.sym 300 -300 0 0 $mprop
  xschem zoom_box 0 -520 640 -60
  shot x05_place_nfet

  xschem select instance M1
  dialog_shot x06_edit_props 1500 Escape {Edit Properties} {700 300 820 520}
  catch {xschem edit_prop}
  xschem unselect_all
  wait 400

  xschem instance devices/vsource.sym 160 -240 0 0 {name=VG value=0.9 savecurrent=false}
  xschem instance devices/vsource.sym 460 -300 0 0 {name=VD value=1.65 savecurrent=false}
  xschem instance devices/gnd.sym 160 -210 0 0 {name=l1 lab=GND}
  xschem instance devices/gnd.sym 460 -270 0 0 {name=l2 lab=GND}
  xschem instance devices/gnd.sym 320 -220 0 0 {name=l3 lab=GND}
  xschem instance devices/gnd.sym 380 -220 0 0 {name=l4 lab=GND}
  xschem zoom_box 0 -520 640 -60
  shot x07_sources_gnd

  foreach w {{160 -300 280 -300} {160 -300 160 -270} {320 -380 320 -330} {320 -380 460 -380}
             {460 -380 460 -330} {320 -270 320 -220} {320 -300 380 -300} {380 -300 380 -220}} {
    xschem wire {*}$w
  }
  xschem instance devices/lab_pin.sym 160 -300 0 0 {name=p1 sig_type=std_logic lab=g}
  xschem instance devices/lab_pin.sym 320 -380 0 0 {name=p2 sig_type=std_logic lab=d}
  xschem unselect_all
  xschem zoom_box 0 -520 640 -60
  shot x08_wires_labels

  # ---- 3. the finished test bench (code blocks + graph), netlist, simulate ----
  xschem load $TB
  xschem zoom_full
  shot x09_tb_complete
  xschem netlist
  shot x10_netlist_done 600
  # Simulate button: Xschem opens an xterm running ngspice interactively
  xschem simulate
  wait 6000
  snap x11_simulate_xterm
  catch {exec pkill -f {xterm.*ngspice}}
  wait 800
  # the launcher (Ctrl+click) runs exactly this command
  xschem raw_read $::netlist_dir/tb_nfet_char.raw dc
  xschem redraw
  shot x12_waves 1500

  xschem set_modify 0
  exit
}
coroutine run main
