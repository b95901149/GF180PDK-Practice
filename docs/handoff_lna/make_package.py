"""Build the portable LNA hand-off zip (repo-relative paths) with a SHA-256 manifest.

usage: python docs/handoff_lna/make_package.py [out.zip]
Default output: <ROOT>/openPDK_LNA_handoff_<date>.zip
"""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INCLUDE = [
    "docs/handoff_lna",
    "docs/ngspice_tutorial",
    "projects/rx5g_student/export/ads_lna",
    "projects/rx5g_student/xschem",
    "tools/ads_mcp/workspaces/lna_rx5g_labeled_wrk",
    "tools/ads_mcp/workspaces/lna_rx5g_bsim4_wrk",
]
EXCLUDE = [
    r"/img/raw/",            # unblurred screenshots (personal folder names)
    r"/video/_work/",        # frames / wav / segments
    r"/_chrome_profile/",
    r"/__pycache__/", r"\.pyc$", r"\.zip$", r"MANIFEST\.txt$",
    r"\.lck$", r"/\.ads_log", r"\.log$",
]
# strings that must not leave this machine
PRIVATE = [r"192\.168\.\d+\.\d+",                               # LAN addresses
           "\u5be6\u9a57\u5ba4",                                 # lab share name
           r"""(?:^|[\s"'(=])(?:\\\\){1,2}[A-Za-z0-9_.-]+\\"""]   # UNC paths \\host\ (plain or JSON-escaped)
TEXT = {".md", ".py", ".ps1", ".cir", ".sp", ".net", ".tex", ".txt", ".json", ".srt", ".html", ".sch", ".sym", ".cfg", ".lib"}


def files():
    for inc in INCLUDE:
        base = ROOT / inc
        if not base.exists():
            print("missing:", inc)
            continue
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(ROOT).as_posix()
            if p.is_file() and not any(re.search(x, "/" + rel) for x in EXCLUDE):
                yield p, rel


def main():
    stamp = dt.date.today().strftime("%Y%m%d")
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / f"openPDK_LNA_handoff_{stamp}.zip"
    items = list(files())
    warn = []
    lines = [f"# openPDK LNA hand-off  {dt.datetime.now():%Y-%m-%d %H:%M}", "# size  sha256  path"]
    for p, rel in items:
        data = p.read_bytes()
        lines.append(f"{len(data):>10}  {hashlib.sha256(data).hexdigest()}  {rel}")
        if p.suffix.lower() in TEXT and p != Path(__file__).resolve():
            txt = data.decode("utf-8", "ignore")
            for pat in PRIVATE:
                if re.search(pat, txt):
                    warn.append(f"{rel}: matches {pat}")
    manifest = "\n".join(lines) + "\n"
    (ROOT / "docs/handoff_lna/MANIFEST.txt").write_text(manifest, encoding="utf-8")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p, rel in items:
            z.write(p, rel)
        z.writestr("docs/handoff_lna/MANIFEST.txt", manifest)
    total = sum(p.stat().st_size for p, _ in items)
    print(f"{out}  files={len(items) + 1}  raw={total / 1e6:.1f} MB  zip={out.stat().st_size / 1e6:.1f} MB")
    for w in warn:
        print("PRIVACY CHECK:", w)


if __name__ == "__main__":
    main()
