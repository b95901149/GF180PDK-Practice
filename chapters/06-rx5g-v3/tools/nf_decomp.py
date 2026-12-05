#!/usr/bin/env python3
"""Topic B: split the simulated system SSB NF into 'source+LNA only' and 'everything'.

    cd /root/rx5g_ch6/projects/rx5g_student && RDEG=200 python3 <v3>/tools/nf_decomp.py [tstop]

Same circuit, same calibrated TRNOISE injection as nf_sys.py sys, but the mixer / IF-load noise sources
('In...' lines inside .subckt mixer and the two IF load sources) are dropped in the 'lna' run. Then
  F_lna_chain = S_lna / S_src      (source + LNA, folded through the mixer: LNA noise at RF and image)
  F_total     = S_all / S_src
  mixer term  = (S_all - S_lna) / S_src
The S_all and S_src numbers are taken from nf_sys_v2_long.json when present (same tstop), so only one new run is needed.
"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
import math  # noqa: E402

import nf_sys as N  # noqa: E402
import system as S  # noqa: E402
from pathlib import Path  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
tstop = float(sys.argv[1]) if len(sys.argv) > 1 else 1.2e-6
K = 40.0

lna = json.loads((N.DATA / "nf_lna.json").read_text())
vco = json.loads((N.DATA / "vco_pn.json").read_text())
apk = vco["amp"]["vpk"] / 2
cal = json.loads((N.DATA / "nf_cal.json").read_text())
c_scale = cal["C_low"]
routes = S.load_routes()
body = N.receiver(routes, apk, {}, c_scale, 0.0)
paths = {"m1": ("M1", "xlna.xm1", 3.5e9), "m2": ("M2", "xlna.xm2", 3.5e9),
         "mrf1": ("MRF", "xmix.xmrf1", 3.5e9), "mrf2": ("MRF", "xmix.xmrf2", 3.5e9),
         "mtma": ("MTMH", "xmix.xmtma", 1e8), "mtmb": ("MTMH", "xmix.xmtmb", 1e8),
         "mlo1": ("MLO", "xmix.xmlo1", 1e8), "mlo2": ("MLO", "xmix.xmlo2", 1e8),
         "mlo3": ("MLO", "xmix.xmlo3", 1e8), "mlo4": ("MLO", "xmix.xmlo4", 1e8)}
probes = " ".join(f"@m.{p}.m0[vgs] @m.{p}.m0[vds] @m.{p}.m0[vbs]" for _, p, _ in paths.values())
op = N._opmap(N.run("nfd_op", body, f"op\nprint {probes}\n", timeout=600))
sid = {}
for name, (key, path, fr) in paths.items():
    info = N.mos_sid(f"nfd_sid_{name}", N.D.FET[key], op[f"@m.{path}.m0[vgs]"], op[f"@m.{path}.m0[vds]"],
                     op[f"@m.{path}.m0[vbs]"], fr)
    sid[name] = info["sid"]          # beta = 1, as in nf_sys.py sys
    print(f"  {name:5} gm={info['gm']*1e3:.2f} mS gamma={info['gamma']:.2f} Sid={info['sid']:.3e}")
    paths[name] = (key, path, fr, info["gm"], info["gamma"], info["sid"])

text = N.receiver(routes, apk, sid, c_scale, K)
out, sub = [], None
for ln in text.splitlines():
    if ln.startswith(".subckt"):
        sub = ln.split()[1]
    elif ln.startswith(".ends"):
        sub = None
    if ln.startswith("In") and (sub == "mixer" or ln.startswith(("Inifpl", "Inifnl"))):
        continue
    out.append(ln)
n_in = sum(1 for ln in out if ln.startswith("In"))
print(f"lna-only netlist: {n_in} noise sources kept (full: {sum(1 for ln in text.splitlines() if ln.startswith('In'))})")
s_lna, e_lna, _ = N._tran_psd("nfd_lna", "\n".join(out), tstop, 8e7, 1.2e8, expr="diff")
ref = TUT / "data" / "nf_sys_v2_long.json"
res = dict(tstop=tstop, S_lna=s_lna, se_lna=e_lna / s_lna,
           gm={k: v[3] for k, v in paths.items()}, gamma={k: v[4] for k, v in paths.items()},
           sid={k: v[5] for k, v in paths.items()}, apk=apk)
if ref.exists():
    r = json.loads(ref.read_text())
    res.update(S_all=r["S_all"], S_source=r["S_source"], F_lna_chain=s_lna / r["S_source"],
               F_total=r["S_all"] / r["S_source"], mixer_term=(r["S_all"] - s_lna) / r["S_source"])
    print(f"F_lna_chain={res['F_lna_chain']:.3f} ({10*math.log10(res['F_lna_chain']):.2f} dB)  "
          f"F_total={res['F_total']:.3f}  mixer term={res['mixer_term']:.3f}")
(TUT / "data" / "nf_decomp_v2.json").write_text(json.dumps(res, indent=2))
