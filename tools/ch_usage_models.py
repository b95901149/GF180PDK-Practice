"""Token usage and API-equivalent cost of one chapter, per model, including subagents.
Usage: python3 tools/ch_usage_models.py <session.jsonl> <start_utc_iso> [end_utc_iso] [out.json]
Reads the main transcript and <session>/subagents/*.jsonl, counts each assistant message once (by id).
No conversation text is read out."""
import glob, json, os, sys, collections

# USD per million tokens (platform.claude.com pricing, checked 2026-12-05).
# Cache writes use the standard multipliers: 1 h = 2 x input, 5 min = 1.25 x input.
# Cache reads: Opus/Fable $0.20, Sonnet $0.10 (published); Haiku 0.1 x input (assumed).
PRICE = {
    "opus":   dict(inp=4.0,  out=20.0, cw=8.0,  cw5=5.0,   cr=0.20),
    "fable":  dict(inp=8.0,  out=40.0, cw=16.0, cw5=10.0,  cr=0.20),
    "sonnet": dict(inp=2.0,  out=10.0, cw=4.0,  cw5=2.5,   cr=0.10),
    "haiku":  dict(inp=0.10, out=0.50, cw=0.20, cw5=0.125, cr=0.01),
}

main, t0 = sys.argv[1], sys.argv[2]
t1 = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else "9999"
out = sys.argv[4] if len(sys.argv) > 4 else None
files = [main] + sorted(glob.glob(os.path.join(main[:-6], "subagents", "**", "*.jsonl"), recursive=True))
seen, S = set(), collections.defaultdict(lambda: collections.defaultdict(int))
for f in files:
    sub = f != main
    for line in open(f, encoding="utf-8", errors="ignore"):
        try:
            o = json.loads(line)
        except Exception:
            continue
        m = o.get("message") or {}
        u = m.get("usage")
        ts = o.get("timestamp", "")
        if o.get("type") != "assistant" or not u or not (t0 <= ts < t1):
            continue
        k = m.get("id") or o.get("uuid")
        if k in seen:
            continue
        seen.add(k)
        fam = next((p for p in PRICE if p in (m.get("model") or "")), None)
        if not fam:
            continue
        s = S[(fam, "subagent" if sub else "main")]
        s["calls"] += 1
        s["in"] += u.get("input_tokens", 0) or 0
        s["out"] += u.get("output_tokens", 0) or 0
        s["cache_write"] += u.get("cache_creation_input_tokens", 0) or 0
        s["cache_read"] += u.get("cache_read_input_tokens", 0) or 0
rows = []
for (fam, who), s in sorted(S.items()):
    p = PRICE[fam]
    usd = (s["in"] * p["inp"] + s["out"] * p["out"] + s["cache_write"] * p["cw"] + s["cache_read"] * p["cr"]) / 1e6
    rows.append(dict(model=fam, who=who, **s, usd=round(usd, 2)))
res = dict(start=t0, end=t1, rows=rows, total_usd=round(sum(r["usd"] for r in rows), 2), price=PRICE)
print(json.dumps(res, indent=1))
if out:
    json.dump(res, open(out, "w"), indent=1)
