import re
p = "/root/rx5g_ch6/projects/rx5g_student/nf_sys.py"
s = open(p).read()
if "RDEG" not in s:
    s = s.replace("import design as D\n", 'import design as D\nimport os\nif os.environ.get("RDEG"):\n    D.R["RDEG"] = float(os.environ["RDEG"])   # v3: pin R_DEG (v2 baseline = 200) regardless of design.py\n', 1)
    open(p, "w").write(s)
