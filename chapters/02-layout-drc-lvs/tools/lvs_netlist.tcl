# Xschem batch script: write an LVS netlist (same as Simulation > "LVS netlist: Top level is a .subckt")
#   xschem -q -x --script tools/lvs_netlist.tcl xschem/rf_cs_stage.sch    (env LVS_OUT = output folder)
set lvs_netlist 1
set top_is_subckt 1
set spiceprefix 0
xschem set format lvs_format
set netlist_dir $env(LVS_OUT)
xschem set netlist_name [file rootname [file tail [xschem get schname]]].spice
xschem netlist
exit
