# Print the LVS cross-reference (layout vs schematic) from a KLayout .lvsdb file in plain text.
#   klayout -b -r tools/lvs_report.py -rd db=lvs/rf_cs_stage.lvsdb
# Shows every net / device / pin pair and whether it matched, so you can see *what* does not match.
import pya

X = pya.NetlistCrossReference
STATUS = {X.Match: "相符", X.MatchWithWarning: "相符(警告)", X.Mismatch: "不符", X.NoMatch: "找不到對應",
          X.Skipped: "略過"}

lvs = pya.LayoutVsSchematic()
lvs.read(db)
xref = lvs.xref()
for cp in xref.each_circuit_pair():
    a, b = cp.first(), cp.second()
    print(f"== 電路 layout:{a.name if a else '-'}  <->  schematic:{b.name if b else '-'}  [{STATUS.get(cp.status(), cp.status())}]")
    for dp in xref.each_device_pair(cp):
        la, sb = dp.first(), dp.second()
        def desc(d):
            if d is None:
                return "（無）"
            ps = " ".join(f"{p.name}={d.parameter(p.name):.4g}" for p in d.device_class().parameter_definitions()
                          if p.name in ("W", "L", "C", "A", "R"))
            return f"{d.expanded_name()} {d.device_class().name} {ps}"
        print(f"  元件 [{STATUS.get(dp.status(), dp.status())}]  layout: {desc(la):55s} schematic: {desc(sb)}")
    for np_ in xref.each_net_pair(cp):
        na, nb = np_.first(), np_.second()
        if np_.status() != pya.NetlistCrossReference.Match:
            print(f"  網路 [{STATUS.get(np_.status(), np_.status())}]  layout: {na.expanded_name() if na else '（無）'}  schematic: {nb.expanded_name() if nb else '（無）'}")
    for pp in xref.each_pin_pair(cp):
        if pp.status() != pya.NetlistCrossReference.Match:
            pa, pb = pp.first(), pp.second()
            print(f"  接腳 [{STATUS.get(pp.status(), pp.status())}]  layout: {pa.expanded_name() if pa else '（無）'}  schematic: {pb.expanded_name() if pb else '（無）'}")
