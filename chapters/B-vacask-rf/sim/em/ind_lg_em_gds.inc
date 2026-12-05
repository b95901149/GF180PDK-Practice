// EM-fitted pi model of inductor LG (openEMS FDTD on GPU, source run gds = data/em/lg_gds.s2p, GDS import of the drawn LG, PDK stack; fitted 2.5-4.5 GHz by tools/em/fit_pi.py)
// replaces the analytic ind_lg of lna_body.inc; ports p1=outer end, p2=inner end (underpass), sub=substrate/ground ring
subckt ind_lg_em_gds(p1 p2 sub)
//* geometry as drawn in rx5g_top_v31.gds: n=4.5 w=12u s=2u dout=209u (chapter 5 optimised LG)
//* L=3.457n Rs=6.65 Q(3.5G)=4.41 SRF(EM run)=9.53G, fit valid 2.5-4.5 GHz only
ls (p1 m) defmod_l l=3.45741e-09
rs (m p2) defmod_r  r=6.6532
cs (p1 p2) defmod_c c=7.0725e-15
cox1 (p1 x1) defmod_c c=1.7058e-13
cox2 (p2 x2) defmod_c c=3.2459e-13
rsi1 (x1 sub) defmod_r  r=2.2555e+02
csi1 (x1 sub) defmod_c c=7.4897e-14
rsi2 (x2 sub) defmod_r  r=2.2873e+02
csi2 (x2 sub) defmod_c c=9.3733e-14
ends
