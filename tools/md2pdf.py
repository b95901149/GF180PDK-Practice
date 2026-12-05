"""Minimal Markdown -> HTML -> PDF for the tutorial (no third-party packages).

Supports the subset used in GUIDE_*.md: #/##/### headings, paragraphs, - and 1. lists
(with indented continuation, images and code inside items), ``` code blocks, > quotes,
| tables |, images ![alt](src), **bold**, `code`, <links>, ---.
PDF is printed with headless Chrome/Edge. Works on Windows and in WSL
(in WSL it calls the Windows Edge/Chrome through /mnt/c and converts paths with wslpath).

usage: python md2pdf.py GUIDE.md [out.pdf]
       python md2pdf.py GUIDE.en.md     -> GUIDE.en.html / GUIDE.en.pdf (English: lang="en")
"""
from __future__ import annotations

import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
body { font-family: "Microsoft JhengHei", "Noto Sans CJK TC", sans-serif; font-size: 10.5pt; line-height: 1.6; color: #222; }
h1 { font-size: 19pt; border-bottom: 3px solid #1f5f99; padding-bottom: 4px; color: #1f5f99; }
h2 { font-size: 15pt; color: #1f5f99; border-bottom: 1px solid #ccd; padding-bottom: 2px; margin-top: 22px; page-break-after: avoid; }
h3 { font-size: 12pt; color: #333; margin-top: 14px; page-break-after: avoid; }
code { font-family: Consolas, "DejaVu Sans Mono", monospace; background: #f2f4f7; padding: 0 3px; border-radius: 3px; font-size: 9.5pt; }
pre { background: #f5f7fa; border: 1px solid #dde3ea; border-left: 4px solid #1f5f99; padding: 8px 10px; font-size: 9pt; line-height: 1.4; white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; margin: 8px 0; font-size: 9.5pt; page-break-inside: avoid; }
th, td { border: 1px solid #c8d0da; padding: 3px 8px; vertical-align: top; }
th { background: #e8eef5; }
img { max-width: 100%; max-height: 105mm; display: block; margin: 8px auto 2px auto; border: 1px solid #ccc; box-shadow: 0 1px 4px rgba(0,0,0,.15); }
.cap { text-align: center; font-size: 9pt; color: #555; margin-bottom: 10px; }
.fig { page-break-inside: avoid; }
blockquote { border-left: 4px solid #e0a800; background: #fff8e1; margin: 8px 0; padding: 6px 10px; }
hr { border: none; border-top: 1px solid #ccd; margin: 18px 0; }
"""


def inline(t: str) -> str:
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"&lt;(https?://[^&]+)&gt;", r'<a href="\1">\1</a>', t)
    return t


def image(line: str) -> str | None:
    m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", line.strip())
    if not m:
        return None
    return f'<div class="fig"><img src="{m.group(2)}"><div class="cap">{inline(m.group(1))}</div></div>'


def convert(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    para: list[str] = []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    def block(sub: list[str]) -> str:
        return convert("\n".join(sub))

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            flush()
            j = i + 1
            code = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                code.append(lines[j])
                j += 1
            ind = min((len(c) - len(c.lstrip()) for c in code if c.strip()), default=0)
            out.append("<pre><code>" + html.escape("\n".join(c[ind:] for c in code)) + "</code></pre>")
            i = j + 1
            continue
        if not s:
            flush()
            i += 1
            continue
        if s == "---":
            flush(); out.append("<hr>"); i += 1; continue
        m = re.match(r"^(#{1,3})\s+(.*)$", s)
        if m:
            flush()
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
            i += 1
            continue
        img = image(s)
        if img:
            flush(); out.append(img); i += 1; continue
        if s.startswith(">"):
            flush()
            q = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote>" + block(q) + "</blockquote>")
            continue
        if s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            h = "<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr>"
            for r in rows[2:]:
                h += "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>"
            out.append(h + "</table>")
            continue
        lm = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", ln)
        if lm:
            flush()
            ordered = lm.group(2)[0].isdigit()
            base = len(lm.group(1))
            items: list[list[str]] = []
            while i < len(lines):
                cur = lines[i]
                cm = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", cur)
                if cm and len(cm.group(1)) == base:
                    items.append([cm.group(3)])
                    i += 1
                    continue
                if cur.strip() == "":
                    # blank line: continue the list only if the next non-blank line is indented
                    k = i + 1
                    while k < len(lines) and not lines[k].strip():
                        k += 1
                    if k < len(lines) and (len(lines[k]) - len(lines[k].lstrip())) > base:
                        items[-1].append("")
                        i += 1
                        continue
                    nm = re.match(r"^(\s*)([-*]|\d+\.)\s+", lines[k]) if k < len(lines) else None
                    if nm and len(nm.group(1)) == base and nm.group(2)[0].isdigit() == ordered:
                        i = k
                        continue
                    break
                if (len(cur) - len(cur.lstrip())) > base:
                    items[-1].append(cur[base + 2:] if len(cur) > base + 2 else cur.strip())
                    i += 1
                    continue
                break
            tag = "ol" if ordered else "ul"
            def li(it):
                b = block(it)
                if b.startswith("<p>") and b.count("<p>") == 1 and b.endswith("</p>"):
                    b = b[3:-4]
                return f"<li>{b}</li>"
            out.append(f"<{tag}>" + "".join(li(it) for it in items) + f"</{tag}>")
            continue
        para.append(s)
        i += 1
    flush()
    res = "\n".join(out)
    # a single paragraph inside a list item does not need <p>
    return res


WSL = Path("/proc/sys/fs/binfmt_misc/WSLInterop").exists() or "microsoft" in Path("/proc/version").read_text().lower() if Path("/proc/version").exists() else False


def winpath(p: Path) -> str:
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip() if WSL else str(p)


def browser() -> str:
    for c in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if WSL:
            c = "/mnt/" + c[0].lower() + c[2:].replace("\\", "/")
        if Path(c).exists():
            return c
    found = shutil.which("chrome") or shutil.which("msedge")
    if not found:
        raise SystemExit("Chrome/Edge not found")
    return found


def main():
    md = Path(sys.argv[1]).resolve()
    pdf = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else md.with_suffix(".pdf")
    title = md.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
    body = convert(md.read_text(encoding="utf-8"))
    out = md.with_suffix(".html")
    en = md.stem.endswith(".en")          # GUIDE_x.en.md -> English page (lang="en", Latin font first)
    css = CSS.replace('font-family: "Microsoft JhengHei"', 'font-family: "Segoe UI", Arial, "Microsoft JhengHei"') if en else CSS
    out.write_text(f'<!DOCTYPE html><html lang="{"en" if en else "zh-Hant"}"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
                   f"<style>{css}</style></head><body>{body}</body></html>", encoding="utf-8")
    prof = md.parent / "tools" / "_chrome_profile"
    uri = "file:///" + winpath(out).replace("\\", "/") if WSL else out.as_uri()
    subprocess.run([browser(), "--headless=new", "--disable-gpu", f"--user-data-dir={winpath(prof)}",
                    "--no-pdf-header-footer", f"--print-to-pdf={winpath(pdf)}", uri], check=True, timeout=180)
    shutil.rmtree(prof, ignore_errors=True)
    print(pdf, pdf.stat().st_size)


if __name__ == "__main__":
    main()
