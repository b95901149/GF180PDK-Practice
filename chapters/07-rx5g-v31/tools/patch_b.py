"""Chapter 7 topic B: top pad row down 135 um (die 1460 x 1365), vdd18 / gnd_t1 pads moved right of the vdd18 decap."""
import sys, re
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
rep = [
    ("DIE_W, DIE_H = 1460.0, 1500.0", "DIE_W, DIE_H = 1460.0, 1365.0"),
    ('pad("vdd18", 300, 1440); pad("gnd_t1", 450, 1440, True)',
     '# ch7 (v3.1): top row 135 um lower; vdd18 / gnd_t1 right of the vdd18 decap (x 129-561)\n    pad("vdd18", 620, 1305); pad("gnd_t1", 740, 1305, True)'),
    ('pad("vddv", 1000, 1440); pad("gnd_t2", 1150, 1440, True); pad("vtune", 1300, 1440)',
     'pad("vddv", 1000, 1305); pad("gnd_t2", 1150, 1305, True); pad("vtune", 1300, 1305)'),
    ('R("vdd18", "M4", 6, (300, 1400), (300, 1290), tag="vdd18")',
     'R("vdd18", "M4", 6, (580, 1290), (510, 1290), tag="vdd18")'),
    ('R("vddv", "M4", 8, (1000, 1400), (1000, 1200), tag="vddv")',
     'R("vddv", "M4", 8, (1000, 1265), (1000, 1200), tag="vddv")'),
    ('(630, 850), (630, 1380), (1300, 1380), (1300, 1400), e="M4")',
     '(630, 850), (630, 1258), (1300, 1258), (1300, 1265), e="M4")'),
]
for a, b in rep:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched", p)
