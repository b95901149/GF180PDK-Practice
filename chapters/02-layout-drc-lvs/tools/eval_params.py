#!/usr/bin/env python3
"""Replace quoted SPICE expressions like area='1u * 2u ' with their numeric value (for the LVS reader).

Xschem symbols such as diode_nd2ps_03v3 write area / pj as expressions; KLayout's LVS netlist reader
does not evaluate them, so they would read as 0.   usage: python3 eval_params.py netlist.spice
"""
import re
import sys

SUF = {"f": "e-15", "p": "e-12", "n": "e-9", "u": "e-6", "m": "e-3", "k": "e3", "meg": "e6", "g": "e9"}


def num(expr):
    e = re.sub(r"(\d+(?:\.\d+)?)(meg|[fpnumkg])\b", lambda m: m.group(1) + SUF[m.group(2)], expr.lower())
    return f"{eval(e, {'__builtins__': {}}):.6g}"


p = sys.argv[1]
t = open(p).read()
t = re.sub(r"(\b\w+)='([^']*)'", lambda m: f"{m.group(1)}={num(m.group(2))}"
           if re.fullmatch(r"[\d.\s*+/()-]*(?:[fpnumkg]|meg)?[\d.\s*+/()fpnumkgeg-]*", m.group(2).lower()) else m.group(0), t)
open(p, "w").write(t)
