v {xschem version=3.4.4 file_version=1.2
}
G {}
K {}
V {}
S {}
E {}
B 2 640 -720 1280 -160 {flags=graph
y1=0
y2=0.0022
ypos1=0
ypos2=2
divy=7
subdivy=1
unity=m
x1=0
x2=3.3
divx=11
subdivx=1
xlabmag=1.0
ylabmag=1.0
node="i(id)"
color=4
dataset=-1
unitx=1
logx=0
logy=0
}
T {nfet_03v3 I-V characterization (Id - VDS, VGS = 0.6 ... 1.8 V)} 40 -840 0 0 0.6 0.6 {}
T {Ctrl + left click the green arrow to load the waveform after simulation} 800 -775 0 0 0.3 0.3 {}
N 160 -300 280 -300 {lab=g}
N 160 -300 160 -270 {lab=g}
N 320 -380 320 -330 {lab=d}
N 320 -380 460 -380 {lab=d}
N 460 -380 460 -330 {lab=d}
N 320 -270 320 -220 {lab=GND}
N 320 -300 380 -300 {lab=GND}
N 380 -300 380 -220 {lab=GND}
C {symbols/nfet_03v3.sym} 300 -300 0 0 {name=M1
L=0.28u
W=10u
nf=1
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
C {devices/vsource.sym} 160 -240 0 0 {name=VG value=0.9 savecurrent=false}
C {devices/vsource.sym} 460 -300 0 0 {name=VD value=1.65 savecurrent=false}
C {devices/gnd.sym} 160 -210 0 0 {name=l1 lab=GND}
C {devices/gnd.sym} 460 -270 0 0 {name=l2 lab=GND}
C {devices/gnd.sym} 320 -220 0 0 {name=l3 lab=GND}
C {devices/gnd.sym} 380 -220 0 0 {name=l4 lab=GND}
C {devices/lab_pin.sym} 160 -300 0 0 {name=p1 sig_type=std_logic lab=g}
C {devices/lab_pin.sym} 320 -380 0 0 {name=p2 sig_type=std_logic lab=d}
C {devices/code_shown.sym} 40 -170 0 0 {name=MODELS only_toplevel=true
format="tcleval( @value )"
value="
.include $::180MCU_MODELS/design.ngspice
.lib $::180MCU_MODELS/sm141064.ngspice typical
"}
C {devices/code_shown.sym} 40 -760 0 0 {name=NGSPICE only_toplevel=true
value="
.control
save all
op
echo ===== M1 @ VGS=0.9 V, VDS=1.65 V =====
print @m.xm1.m0[id] @m.xm1.m0[vth] @m.xm1.m0[gm] @m.xm1.m0[gds]
dc VD 0 3.3 0.02 VG 0.6 1.8 0.3
let id = -i(VD)
write tb_nfet_char.raw id
.endc
"}
C {devices/launcher.sym} 660 -770 0 0 {name=h1
descr="Load waves"
tclcommand="xschem raw_read $netlist_dir/tb_nfet_char.raw dc"
}
