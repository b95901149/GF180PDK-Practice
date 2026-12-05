// Chapter 0 LNA (pre-layout) for VACASK: PDK models + converted circuit body
include "gf180_vacask_common.lib"
include "design.lib"
include "mos_tt.lib"
include "mimcap_tt.lib"
include "res_tt.lib"

load "spice/inductor.osdi"
model defmod_r sp_resistor
model defmod_c sp_capacitor
model defmod_l sp_inductor
model v vsource
model i isource

include "lna_body.inc"

vdd (vdd 0) v dc=1.8
vdd33 (vdd33 0) v dc=3.3
ib (vdd33 ibias) i dc=0.0001
xbias (ibias vb vbt vcmlo vcmrf vdd33 0) bias
xlna (rfin out vdd vb 0) lna
