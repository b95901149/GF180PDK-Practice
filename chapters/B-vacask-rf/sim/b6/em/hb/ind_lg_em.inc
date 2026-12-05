// EM-fitted pi model of inductor LG (openEMS FDTD, run 'pdk_fine', fitted 2.5-4.5 GHz, tools/em/fit_pi.py)
// replaces the analytic ind_lg of lna_body.inc; ports p1=outer end, p2=inner end (underpass), sub=substrate/ground ring
subckt ind_lg_em(p1 p2 sub)
//* n=3.5 w=10u s=2u dout=223.5u din=143.5u
//* L=3.636n Rs=7.27 Q(3.5G)=4.47 SRF(EM)=9.3G
ls (p1 m) defmod_l l=3.63613e-09
rs (m p2) defmod_r  r=7.2742
cs (p1 p2) defmod_c c=4.3286e-15
cox1 (p1 x1) defmod_c c=1.5499e-13
cox2 (p2 x2) defmod_c c=1.3815e-13
rsi1 (x1 sub) defmod_r  r=1.9609e+02
csi1 (x1 sub) defmod_c c=8.0227e-14
rsi2 (x2 sub) defmod_r  r=2.7198e+02
csi2 (x2 sub) defmod_c c=4.0695e-14
ends
