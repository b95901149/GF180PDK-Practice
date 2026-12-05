#!/usr/bin/env python3
"""Chapter 5 design changes, applied to the WSL working copy of the RX-5G project.

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/patch_project.py

Topic 1 (corners): every low-value resistor (mixer IF load RL, LO-buffer loads RD/RDUM, Wilkinson
isolation RISO) used the silicided poly ppolyf_s. Its sheet resistance is 7.3 ohm/sq typical but
15 ohm/sq in the ss library and 1 ohm/sq in ff (tools/res_char.py): the 1 kohm mixer load becomes
2 kohm (ss) or 150 ohm (ff), which pushes the mixer into triode (ss) or removes its gain (ff).
Silicided poly is a wiring material, not a precision resistor. All of them become ppolyf_u_1k
(+-20 % over corners). A short ppolyf_u_1k (below the 2 um minimum length) is made wider instead:
R ~ (1028 * l + 173) / w  (fit of the PDK model, tools/res_char.py).

The project files have Windows line endings; they are kept.
"""
from pathlib import Path


def patch(fn, pairs):
    p = Path(fn)
    raw = p.read_bytes().decode()
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue                      # already applied
        assert old in s, f"{fn}: text not found:\n{old}"
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
    print("patched", fn)


patch("blocks.py", [
    ('    if kind == "hi":           # ppolyf_u_1k, 1 kohm/sq plus 2 x ~85 ohm heads\n'
     '        w = 1.0\n'
     '        return max((r - 170.0) / 1000.0 * w, 2.0), w\n',
     '    if kind == "hi":           # ppolyf_u_1k, 1 kohm/sq plus 2 x ~85 ohm heads\n'
     '        w = 1.0\n'
     '        if (r - 170.0) / 1000.0 * w >= 2.0:\n'
     '            return (r - 170.0) / 1000.0 * w, w\n'
     '        # ch5: too short for 2 um at w = 1 -> keep l = 2 um and widen (R ~ (1028 l + 173) / w)\n'
     '        return 2.0, round((1028.0 * 2.0 + 173.0) / r / 0.005) * 0.005\n'),
    ('res("rlp1", "vdd", "ifp", R["RL"], "lo", "gnd")', 'res("rlp1", "vdd", "ifp", R["RL"], "hi", "gnd")'),
    ('res("rln1", "vdd", "ifn", R["RL"], "lo", "gnd")', 'res("rln1", "vdd", "ifn", R["RL"], "hi", "gnd")'),
    ('res("rdp", "vdd", "dp", R["RD"], "lo", "gnd")', 'res("rdp", "vdd", "dp", R["RD"], "hi", "gnd")'),
    ('res("rdn", "vdd", "dn", R["RDUM"], "lo", "gnd")', 'res("rdn", "vdd", "dn", R["RDUM"], "hi", "gnd")'),
    ('res("riso", "b", "c", R["RISO"], "lo", "gnd")', 'res("riso", "b", "c", R["RISO"], "hi", "gnd")'),
])
patch("layout_top.py", [
    ('res(D.R["RL"], "lo", 760', 'res(D.R["RL"], "hi", 760'),
    ('res(D.R["RL"], "lo", 900', 'res(D.R["RL"], "hi", 900'),
    ('res(D.R["RDUM"], "lo", 1100', 'res(D.R["RDUM"], "hi", 1100'),
    ('res(D.R["RD"], "lo", 1140', 'res(D.R["RD"], "hi", 1140'),
    ('res(D.R["RISO"], "lo", b[0]', 'res(D.R["RISO"], "hi", b[0]'),
])
