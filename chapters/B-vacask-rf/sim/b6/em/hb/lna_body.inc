// LG replaced by the openEMS-fitted pi model (appendix B, B6)
include "ind_lg_em.inc"

// Converted by ng2vc converter

//* chapter 0 LNA + bias (t4_lna.cir): circuit only, no models, no sources
subckt ind_lg(p1 p2 sub)
//* n=3.5 w=10u s=2u dout=223.5u din=143.5u
//* L=4.133n Rac(f0)=9.53 Q(f0)=7.76 SRF=8.6G
ls (p1 m) defmod_l l=4.13262e-09
rs (m p2) defmod_r  r=9.5307
cs (p1 p2) defmod_c c=7.7472e-15
cox1 (p1 x1) defmod_c c=8.7484e-14
cox2 (p2 x2) defmod_c c=8.7484e-14
rsi1 (x1 sub) defmod_r  r=7.7851e+02
csi1 (x1 sub) defmod_c c=5.1380e-13
rsi2 (x2 sub) defmod_r  r=7.7851e+02
csi2 (x2 sub) defmod_c c=5.1380e-13
ends

subckt ind_ls(p1 p2 sub)
//* n=1.5 w=10u s=2u dout=132.5u din=100.5u
//* L=0.559n Rac(f0)=2.59 Q(f0)=4.71 SRF=43.7G
ls (p1 m) defmod_l l=5.59481e-10
rs (m p2) defmod_r  r=2.5932
cs (p1 p2) defmod_c c=3.3202e-15
cox1 (p1 x1) defmod_c c=2.3804e-14
cox2 (p2 x2) defmod_c c=2.3804e-14
rsi1 (x1 sub) defmod_r  r=2.8612e+03
csi1 (x1 sub) defmod_c c=1.3980e-13
rsi2 (x2 sub) defmod_r  r=2.8612e+03
csi2 (x2 sub) defmod_c c=1.3980e-13
ends

subckt ind_ld(p1 p2 sub)
//* n=3.5 w=10u s=2u dout=207.0u din=127.0u
//* L=3.627n Rac(f0)=8.67 Q(f0)=7.81 SRF=9.6G
ls (p1 m) defmod_l l=3.62673e-09
rs (m p2) defmod_r  r=8.6737
cs (p1 p2) defmod_c c=7.7472e-15
cox1 (p1 x1) defmod_c c=7.9618e-14
cox2 (p2 x2) defmod_c c=7.9618e-14
rsi1 (x1 sub) defmod_r  r=8.5543e+02
csi1 (x1 sub) defmod_c c=4.6760e-13
rsi2 (x2 sub) defmod_r  r=8.5543e+02
csi2 (x2 sub) defmod_c c=4.6760e-13
ends

subckt ind_lt(p1 p2 sub)
//* n=2.5 w=10u s=2u dout=140.0u din=84.0u
//* L=1.220n Rac(f0)=4.16 Q(f0)=6.29 SRF=23.3G
ls (p1 m) defmod_l l=1.21978e-09
rs (m p2) defmod_r  r=4.1551
cs (p1 p2) defmod_c c=5.5337e-15
cox1 (p1 x1) defmod_c c=3.8140e-14
cox2 (p2 x2) defmod_c c=3.8140e-14
rsi1 (x1 sub) defmod_r  r=1.7857e+03
csi1 (x1 sub) defmod_c c=2.2400e-13
rsi2 (x2 sub) defmod_r  r=1.7857e+03
csi2 (x2 sub) defmod_c c=2.2400e-13
ends

subckt ind_lf(p1 p2 sub)
//* n=3.5 w=10u s=2u dout=170.0u din=90.0u
//* L=2.537n Rac(f0)=6.75 Q(f0)=7.57 SRF=12.8G
ls (p1 m) defmod_l l=2.53651e-09
rs (m p2) defmod_r  r=6.7520
cs (p1 p2) defmod_c c=7.7472e-15
cox1 (p1 x1) defmod_c c=6.1978e-14
cox2 (p2 x2) defmod_c c=6.1978e-14
rsi1 (x1 sub) defmod_r  r=1.0989e+03
csi1 (x1 sub) defmod_c c=3.6400e-13
rsi2 (x2 sub) defmod_r  r=1.0989e+03
csi2 (x2 sub) defmod_c c=3.6400e-13
ends

subckt ind_lw(p1 p2 sub)
//* n=3.5 w=10u s=2u dout=180.0u din=100.0u
//* L=2.824n Rac(f0)=7.27 Q(f0)=7.69 SRF=11.8G
ls (p1 m) defmod_l l=2.82409e-09
rs (m p2) defmod_r  r=7.2714
cs (p1 p2) defmod_c c=7.7472e-15
cox1 (p1 x1) defmod_c c=6.6746e-14
cox2 (p2 x2) defmod_c c=6.6746e-14
rsi1 (x1 sub) defmod_r  r=1.0204e+03
csi1 (x1 sub) defmod_c c=3.9200e-13
rsi2 (x2 sub) defmod_r  r=1.0204e+03
csi2 (x2 sub) defmod_c c=3.9200e-13
ends



subckt lna(rfin out vdd vb gnd)
xcin (rfin n1) cap_mim_2f0_m2m3_noshield  c_width=38.730u c_length=38.730u
ccinbp (n1 gnd) defmod_c c=2.5500e-14
xlg (n1 g1l gnd) ind_lg_em 
xrbg (vb g1l gnd) ppolyf_u_1k  r_length=9.830u r_width=1.000u
xcex (g1l s1) cap_mim_2f0_m2m3_noshield  c_width=8.062u c_length=8.062u
ccexbp (s1 gnd) defmod_c c=1.1050e-15
rm1g (g1l m1_gi) defmod_r  r=4.345
xm1 (d1 m1_gi s1 gnd) nfet_03v3 (
  w=100u l=0.28u nf=10 m=2 ad=31.000p as=37.200p pd=106.200u ps=127.440u
)
xls (s1 gnd gnd) ind_ls 
xcdl (vdd gnd) cap_mim_2f0_m2m3_noshield  c_width=59.161u c_length=59.161u
ccdlbp (gnd gnd) defmod_c c=5.9500e-14
rm2g (vdd m2_gi) defmod_r  r=8.690
xm2 (d2 m2_gi d1 gnd) nfet_03v3 (
  w=100u l=0.28u nf=10 m=1 ad=31.000p as=37.200p pd=106.200u ps=127.440u
)
xld (vdd d2 gnd) ind_ld 
xcd (d2 gnd) cap_mim_2f0_m2m3_noshield  c_width=10.247u c_length=10.247u
ccdbp (gnd gnd) defmod_c c=1.7850e-15
xcc (d2 out) cap_mim_2f0_m2m3_noshield  c_width=18.708u c_length=18.708u
cccbp (out gnd) defmod_c c=5.9500e-15
ends
subckt bias(ibias vb vbt vcmlo vcmrf vdd33 gnd)
xrdiv1 (vdd33 vcmlo gnd) ppolyf_u_1k  r_length=27.830u r_width=1.000u
xrdiv2 (vcmlo vcmrf gnd) ppolyf_u_1k  r_length=19.430u r_width=1.000u
xrdiv3 (vcmrf gnd gnd) ppolyf_u_1k  r_length=44.630u r_width=1.000u
xccml (vcmlo gnd) cap_mim_2f0_m2m3_noshield  c_width=100.000u c_length=100.000u
cccmlbp (gnd gnd) defmod_c c=1.7000e-13
xccmr (vcmrf gnd) cap_mim_2f0_m2m3_noshield  c_width=100.000u c_length=100.000u
cccmrbp (gnd gnd) defmod_c c=1.7000e-13
xmr1 (ibias ibias gnd gnd) nfet_03v3 (
  w=5u l=0.28u nf=1 m=1 ad=3.100p as=3.100p pd=11.240u ps=11.240u
)
xrvb (ibias vb gnd) ppolyf_u_1k  r_length=2.000u r_width=1.000u
xcvb (vb gnd) cap_mim_2f0_m2m3_noshield  c_width=100.000u c_length=100.000u
ccvbbp (gnd gnd) defmod_c c=1.7000e-13
xmc (pg ibias gnd gnd) nfet_03v3 (
  w=5u l=0.28u nf=1 m=1 ad=3.100p as=3.100p pd=11.240u ps=11.240u
)
xmp1 (pg pg vdd33 vdd33) pfet_03v3 (
  w=10u l=1.0u nf=1 m=1 ad=6.200p as=6.200p pd=21.240u ps=21.240u
)
xmp2 (vbt pg vdd33 vdd33) pfet_03v3 (
  w=10u l=1.0u nf=1 m=1 ad=6.200p as=6.200p pd=21.240u ps=21.240u
)
xmr2 (vbt vbt gnd gnd) nfet_03v3 (
  w=4u l=1.0u nf=1 m=1 ad=2.480p as=2.480p pd=9.240u ps=9.240u
)
xcvbt (vbt gnd) cap_mim_2f0_m2m3_noshield  c_width=100.000u c_length=100.000u
ccvbtbp (gnd gnd) defmod_c c=1.7000e-13
ends
