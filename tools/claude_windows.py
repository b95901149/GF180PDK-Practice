"""Group assistant calls from Claude Code transcripts into 5-hour usage windows and price them (Opus 5.5 list price).
Usage: python3 tools/claude_windows.py <transcript_dir> [model_substring=opus]"""
import json, sys, glob, os, datetime as dt
P = dict(inp=4.0, out=20.0, cw=8.0, cr=0.20)          # USD / M tokens (1h cache write)
d = sys.argv[1]; want = sys.argv[2] if len(sys.argv) > 2 else "opus"
seen, ev = set(), []
for f in glob.glob(os.path.join(d, "*.jsonl")):
    for line in open(f, encoding="utf-8", errors="ignore"):
        try: o = json.loads(line)
        except Exception: continue
        m = o.get("message") or {}; u = m.get("usage")
        if o.get("type") != "assistant" or not u or want not in m.get("model", ""): continue
        k = m.get("id") or o.get("uuid")
        if k in seen: continue
        seen.add(k)
        c = (u.get("input_tokens",0)*P["inp"] + u.get("output_tokens",0)*P["out"] + u.get("cache_creation_input_tokens",0)*P["cw"] + u.get("cache_read_input_tokens",0)*P["cr"]) / 1e6
        ev.append((dt.datetime.fromisoformat(o["timestamp"].replace("Z", "+00:00")), c))
ev.sort(); W = []
for t, c in ev:
    if not W or t >= W[-1]["start"] + dt.timedelta(hours=5): W.append(dict(start=t, end=t, calls=0, cost=0.0))
    w = W[-1]; w["end"] = t; w["calls"] += 1; w["cost"] += c
tz = dt.timezone(dt.timedelta(hours=8))
for i, w in enumerate(W, 1):
    print(f"window {i}: {w['start'].astimezone(tz):%m-%d %H:%M} -> {w['end'].astimezone(tz):%H:%M} (UTC+8)  calls={w['calls']}  api_equiv=${w['cost']:.2f}")
print(f"windows={len(W)}  total=${sum(w['cost'] for w in W):.2f}")
