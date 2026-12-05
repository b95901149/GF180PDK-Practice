"""Benchmark netlists: the same four LNA jobs for VACASK, ngspice (and Xyce, see make_xyce.py).

B1 sp     : S-parameters, 2.5-4.5 GHz, 201 points
B2 noise  : noise, 2.5-4.5 GHz, 201 points
B3 tran   : 3.5 GHz, 10 mV sine from 50 ohm, 0-20 ns, max step 1 ps (about 20 000 steps)
B4 sweep  : VDD 1.5-2.1 V in 61 steps, S-parameters (201 points) at every step
"""
from pathlib import Path

import make_sims as ms

H = Path(__file__).resolve().parent.parent
LNA, NG = H / "sim" / "lna", H / "sim" / "ngspice"

VAC_HEAD = 'include "lna_common.inc"\n'
VAC = {
    "sp": """vp1 (a1 0) v dc=0
rp1 (a1 rfin) defmod_r r=50
vp2 (a2 0) v dc=0
rp2 (a2 out) defmod_r r=50
control
  options temp=27
  analysis b acsp ports=["vp1","rp1","vp2","rp2"] from=2.5e9 to=4.5e9 mode="lin" points=200
endc
""",
    "noise": """vs (src 0) v dc=0 mag=1
rs (src rfin) defmod_r r=50
rl (out 0) defmod_r r=50 noisy=0
control
  options temp=27
  analysis b noise out="out" in="vs" from=2.5e9 to=4.5e9 mode="lin" points=200
endc
""",
    "tran": """vs (src 0) v type="sine" sinedc=0 ampl=0.01 freq=3.5e9
rs (src rfin) defmod_r r=50
rl (out 0) defmod_r r=50
control
  options temp=27
  save v(out) v(rfin)
  analysis b tran step=1e-12 stop=20e-9 maxstep=1e-12
endc
""",
    "sweep": """vp1 (a1 0) v dc=0
rp1 (a1 rfin) defmod_r r=50
vp2 (a2 0) v dc=0
rp2 (a2 out) defmod_r r=50
control
  options temp=27
  sweep vddsw instance="vdd" parameter="dc" from=1.5 to=2.1 step=0.01
    analysis b acsp ports=["vp1","rp1","vp2","rp2"] from=2.5e9 to=4.5e9 mode="lin" points=200
endc
""",
}

NG_TAIL = {
    "sp": """V1 rfin 0 dc 0 ac 1 portnum 1 z0 50
V2 out 0 dc 0 ac 1 portnum 2 z0 50
.control
sp lin 201 2.5e9 4.5e9 0
.endc
""",
    "noise": """Vs src 0 dc 0 ac 1
Rs src rfin 50
RL out 0 50 noisy=0
.control
noise v(out) Vs lin 201 2.5e9 4.5e9
.endc
""",
    "tran": """Vs src 0 dc 0 sin(0 0.01 3.5e9)
Rs src rfin 50
RL out 0 50
.control
save v(out) v(rfin)
tran 1p 20n 0 1p
wrdata bench_tran_out v(out)
.endc
""",
    "sweep": """V1 rfin 0 dc 0 ac 1 portnum 1 z0 50
V2 out 0 dc 0 ac 1 portnum 2 z0 50
.control
let v = 1.5
while v < 2.1005
  alter vdd dc = $&v
  sp lin 201 2.5e9 4.5e9 0
  destroy all
  let v = v + 0.01
end
.endc
""",
}

# the same transient, 10x longer (200 ns, 200k steps): shows how the gap scales
VAC["tran200"] = VAC["tran"].replace("stop=20e-9", "stop=200e-9")
NG_TAIL["tran200"] = NG_TAIL["tran"].replace("1p 20n", "1p 200n").replace("bench_tran_out", "bench_tran200_out")


def main():
    for k, body in VAC.items():
        (LNA / f"bench_{k}.sim").write_text(f"Benchmark {k}: chapter 0 LNA\n\n{VAC_HEAD}\n{body}")
        (NG / f"bench_{k}.cir").write_text(
            f"* benchmark {k}: chapter 0 LNA\n{ms.lib_lines('v45')}\n{ms.lna_body()}\n{NG_TAIL[k]}.end\n")
    print("benchmark netlists written")


if __name__ == "__main__":
    main()
