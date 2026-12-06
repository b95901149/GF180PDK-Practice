import sys, collections
import os; sys.path.insert(0, os.getcwd())
import lvs_lite as L
import klayout.db as kdb
A, B = sys.argv[2], sys.argv[3]
ly = kdb.Layout(); ly.read(sys.argv[1]); top = ly.top_cell()
# reuse extraction

l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
lay = {n: l2n.make_layer(ly.layer(l, 0), n) for n, l in L.METAL}
cut = l2n.make_layer(ly.layer(151, 6), "cut"); ft = l2n.make_layer(ly.layer(75, 0), "ft")
m3 = lay["m3"] - cut; l2n.register(m3, "m3c"); lay["m3"] = m3
vias = {n: l2n.make_layer(ly.layer(l, 0), n) for n, l, a, b in L.VIAS}
v2m = vias["v2"] & ft; v2r = vias["v2"] - ft; l2n.register(v2m, "v2m"); l2n.register(v2r, "v2r")
for n in lay: l2n.connect(lay[n])
l2n.connect(ft)
for n, l, a, b in L.VIAS:
    v = v2r if n == "v2" else vias[n]; vias[n] = v
    l2n.connect(v); l2n.connect(lay[a], v); l2n.connect(v, lay[b])
l2n.connect(v2m); l2n.connect(v2m, ft); l2n.connect(v2m, lay["m3"])
l2n.extract_netlist()
labs = {}
for n, l in L.METAL:
    it = top.begin_shapes_rec(ly.layer(l, 10))
    while not it.at_end():
        sh = it.shape()
        if sh.is_text() and sh.text.string in (A, B):
            p = it.trans() * sh.text.trans.disp
            labs.setdefault(sh.text.string, []).append((n, kdb.Point(p.x, p.y)))
        it.next()
net = l2n.probe_net(lay[labs[A][0][0]], kdb.DPoint(labs[A][0][1].x*ly.dbu, labs[A][0][1].y*ly.dbu))
polys = []
names = list(lay) + list(vias)
regs = {**lay, **vias}
for n in names:
    r = l2n.shapes_of_net(net, regs[n], True).merged()
    for p in r.each():
        polys.append((n, p))
print("polys", len(polys))
idx = {}
adj = collections.defaultdict(list)
conn = [(a, v) for _, _, a, b in L.VIAS for v in [_]] 
pairs = []
for n, l, a, b in L.VIAS: pairs += [(n, a), (n, b)]
bylayer = collections.defaultdict(list)
for i, (n, p) in enumerate(polys): bylayer[n].append(i)
for v, m in pairs:
    for i in bylayer[v]:
        ri = kdb.Region(polys[i][1])
        for j in bylayer[m]:
            if polys[j][1].bbox().overlaps(polys[i][1].bbox()) and not (ri & kdb.Region(polys[j][1])).is_empty():
                adj[i].append(j); adj[j].append(i)
def find(lab):
    n, pt = lab
    for i in bylayer[n]:
        if polys[i][1].inside(pt) or kdb.Region(polys[i][1]).interacting(kdb.Region(kdb.Box(pt.x-1,pt.y-1,pt.x+1,pt.y+1))).count():
            return i
s = find(labs[A][0]); t = find(labs[B][0])
prev = {s: None}; q = collections.deque([s])
while q:
    u = q.popleft()
    if u == t: break
    for w in adj[u]:
        if w not in prev: prev[w] = u; q.append(w)
u = t; path = []
while u is not None: path.append(u); u = prev[u]
for i in reversed(path):
    n, p = polys[i]; b = p.bbox()
    print(n, round(b.left*ly.dbu,2), round(b.bottom*ly.dbu,2), round(b.right*ly.dbu,2), round(b.top*ly.dbu,2))
