v {xschem version=3.4.4 file_version=1.2
}
G {}
K {}
V {}
S {}
E {}
T {rf_cs_stage : NMOS with input / output DC-block MIM capacitors (LVS reference)} 40 -560 0 0 0.5 0.5 {}
T {MIM option B (Metal4-Metal5, PDK variant D), 2 fF/um2, 10 um x 10 um = 200 fF} 40 -510 0 0 0.3 0.3 {}
T {M1: W = 10 um total = 4 fingers x 2.5 um, L = 0.28 um} 40 -480 0 0 0.3 0.3 {}
T {Mdum: dummy fingers drawn by gLayout on both sides of M1 (all terminals on gnd)} 260 -215 0 0 0.25 0.25 {}
T {D1: antenna diode on the gate net (N+ / P-sub, 1 um x 2 um)} 260 -192 0 0 0.25 0.25 {}
N 420 -270 420 -250 {lab=gnd}
N 420 -250 420 -230 {lab=gnd}
N 420 -300 450 -300 {lab=gnd}
N 450 -300 450 -250 {lab=gnd}
N 450 -250 420 -250 {lab=gnd}
N 420 -90 420 -70 {lab=gnd}
N 420 -70 420 -50 {lab=gnd}
N 420 -120 450 -120 {lab=gnd}
N 450 -120 450 -70 {lab=gnd}
N 450 -70 420 -70 {lab=gnd}
C {symbols/cap_mim_2f0fF.sym} 200 -300 0 0 {name=C1
W=10e-6
L=10e-6
model=cap_mim_2f0_m4m5_noshield
spiceprefix=X
m=1}
C {symbols/nfet_03v3.sym} 400 -300 0 0 {name=M1
L=0.28u
W=10u
nf=4
m=1
ad="'int((nf+1)/2) * W/nf * 0.18u'"
pd="'2*int((nf+1)/2) * (W/nf + 0.18u)'"
as="'int((nf+2)/2) * W/nf * 0.18u'"
ps="'2*int((nf+2)/2) * (W/nf + 0.18u)'"
nrd="'0.18u / W'" nrs="'0.18u / W'"
sa=0 sb=0 sd=0
model=nfet_03v3
spiceprefix=X
}
C {symbols/cap_mim_2f0fF.sym} 600 -300 0 0 {name=C2
W=10e-6
L=10e-6
model=cap_mim_2f0_m4m5_noshield
spiceprefix=X
m=1}
C {symbols/nfet_03v3.sym} 400 -120 0 0 {name=Mdum
L=0.28u
W=2.5u
nf=1
m=2
ad="'int((nf+1)/2) * W/nf * 0.18u'"
pd="'2*int((nf+1)/2) * (W/nf + 0.18u)'"
as="'int((nf+2)/2) * W/nf * 0.18u'"
ps="'2*int((nf+2)/2) * (W/nf + 0.18u)'"
nrd="'0.18u / W'" nrs="'0.18u / W'"
sa=0 sb=0 sd=0
model=nfet_03v3
spiceprefix=X
}
C {symbols/diode_nd2ps_03v3.sym} 600 -120 0 0 {name=D1
model=diode_nd2ps_03v3
r_w=1u
r_l=2u
m=1}
C {devices/lab_pin.sym} 200 -330 0 0 {name=l1 sig_type=std_logic lab=rfin}
C {devices/lab_pin.sym} 200 -270 0 0 {name=l2 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 380 -300 0 0 {name=l3 sig_type=std_logic lab=vg}
C {devices/lab_pin.sym} 420 -330 0 1 {name=l4 sig_type=std_logic lab=vd}
C {devices/lab_pin.sym} 420 -230 0 1 {name=l5 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 600 -330 0 1 {name=l7 sig_type=std_logic lab=rfout}
C {devices/lab_pin.sym} 600 -270 0 1 {name=l8 sig_type=std_logic lab=vd}
C {devices/lab_pin.sym} 380 -120 0 0 {name=l9 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 420 -150 0 1 {name=l10 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 420 -50 0 1 {name=l11 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 600 -150 0 1 {name=l13 sig_type=std_logic lab=gnd}
C {devices/lab_pin.sym} 600 -90 0 1 {name=l14 sig_type=std_logic lab=vg}
C {devices/iopin.sym} 80 -200 0 1 {name=p1 lab=rfin}
C {devices/iopin.sym} 80 -170 0 1 {name=p2 lab=vg}
C {devices/iopin.sym} 80 -140 0 1 {name=p3 lab=vd}
C {devices/iopin.sym} 80 -110 0 1 {name=p4 lab=rfout}
C {devices/iopin.sym} 80 -80 0 1 {name=p5 lab=gnd}
