"""Summarise Claude Code token usage from local session transcripts (*.jsonl).
Usage: python tools/claude_usage.py <transcript_dir> [out.json]
Counts each assistant message once (by message id). No conversation text is read out."""
import json, sys, glob, os, collections
d = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else None
# optional 3rd arg: comma-separated UTC ISO boundaries; each assistant call is bucketed into chapter 1..N+1
B = sys.argv[3].split(",") if len(sys.argv) > 3 else []
import bisect
seen = set(); S = collections.defaultdict(lambda: collections.defaultdict(int)); first = {}; last = {}
for f in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
    sid = os.path.basename(f)[:8]
    for line in open(f, encoding="utf-8", errors="ignore"):
        try: o = json.loads(line)
        except Exception: continue
        m = o.get("message") or {}
        u = m.get("usage")
        if o.get("type") != "assistant" or not u: continue
        k = m.get("id") or o.get("uuid")
        if k in seen: continue
        seen.add(k)
        ch = bisect.bisect(B, o.get("timestamp", "")) + 1 if B else 0
        s = S[(sid, m.get("model", "?"), ch)]
        s["calls"] += 1
        for a, b in (("in", "input_tokens"), ("out", "output_tokens"),
                     ("cache_write", "cache_creation_input_tokens"), ("cache_read", "cache_read_input_tokens")):
            s[a] += u.get(b, 0) or 0
        t = o.get("timestamp", "")
        kk = (sid, ch); first[kk] = min(first.get(kk, t), t); last[kk] = max(last.get(kk, t), t)
rows = [dict(session=k[0], model=k[1], chapter=k[2], start=first[(k[0], k[2])], end=last[(k[0], k[2])], **v) for k, v in S.items()]
tot = collections.defaultdict(int)
for r in rows:
    for a in ("calls", "in", "out", "cache_write", "cache_read"): tot[a] += r[a]
res = dict(rows=rows, total=dict(tot))
if out: json.dump(res, open(out, "w"), indent=1)
print(json.dumps(res, indent=1))
