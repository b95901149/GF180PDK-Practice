"""Where are the DRC markers of a rule: drc_where.py report.lyrdb RULE [grid_um=50] -> marker count per grid cell."""
import re, sys, collections
t = open(sys.argv[1], encoding="utf-8").read()
rule, g = sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 50.0
cnt = collections.Counter()
for item in re.findall(r"<item>(.*?)</item>", t, re.S):
    cat = re.search(r"<category>'?([^<']*)'?</category>", item).group(1)
    if cat.split(" ")[0] != rule:
        continue
    v = re.search(r"<values>(.*?)</values>", item, re.S).group(1)
    nums = [float(x) for x in re.findall(r"-?\d+\.?\d*", v)]
    xs, ys = nums[0::2], nums[1::2]
    cnt[(int(min(xs) // g * g), int(min(ys) // g * g))] += 1
for (x, y), n in sorted(cnt.items(), key=lambda e: -e[1])[:25]:
    print(f"{rule} x {x}-{x + g:g} y {y}-{y + g:g}: {n}")
