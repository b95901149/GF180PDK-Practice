#!/usr/bin/env python3
"""Summarise a KLayout DRC report (.lyrdb): violations per rule, with the rule description.

usage: python3 drc_summary.py drc/rf_cs_stage_main.lyrdb
"""
import sys
import xml.etree.ElementTree as ET
from collections import Counter


def main(path):
    root = ET.parse(path).getroot()
    desc = {}
    for c in root.iter("category"):
        desc[(c.findtext("name") or "").strip("'")] = c.findtext("description") or ""
    cnt = Counter((it.findtext("category") or "").strip("'") for it in root.iter("item"))
    if desc:
        print(f"檢查了 {len(desc)} 條規則，違規 {sum(cnt.values())} 處")
    else:
        print(f"違規 {sum(cnt.values())} 處（這份規則檔只有在違規時才會在報告裡建立規則項目）")
    if not cnt:
        print("DRC CLEAN：沒有任何違規 ✔")
        return 0
    print(f"{'規則':<14}{'次數':>6}  說明")
    for rule, n in cnt.most_common():
        d = " ".join(desc.get(rule, "").split())
        print(f"{rule:<14}{n:>6}  {d[:95]}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
