#!/usr/bin/env python3
"""GF180MCU PDK 元件目錄：列出 Xschem 符號庫裡的所有元件，並可用關鍵字快速搜尋。

資料來源（全部從本機 PDK 讀，不寫死）：
  * $PDK_ROOT/$PDK/libs.tech/xschem/symbols/*.sym  → 元件名稱、接腳、預設 W/L、spice 前綴
  * $PDK_ROOT/$PDK/libs.tech/ngspice/sm141064*.ngspice → 每個 MOSFET 的 bin 範圍（W、L 最小/最大）
分類與中文說明則依元件命名規則判斷（見 classify()）。

用法：
  python3 pdk_catalog.py                    # 列出全部，並寫出 pdk_catalog.csv / pdk_catalog.md
  python3 pdk_catalog.py find nmos 3.3      # 關鍵字搜尋（全部關鍵字都要符合，不分大小寫）
  python3 pdk_catalog.py find 電阻 poly
  python3 pdk_catalog.py show nfet_03v3     # 單一元件的詳細資料（含符號接腳與預設參數）
"""
from __future__ import annotations

import csv
import os
import re
import sys
from pathlib import Path

PDK_ROOT = Path(os.environ.get("PDK_ROOT", "/root/.ciel"))
PDK = os.environ.get("PDK", "gf180mcuD")
TECH = PDK_ROOT / PDK / "libs.tech"
SYM_DIR = TECH / "xschem" / "symbols"
MODEL_FILES = [TECH / "ngspice" / "sm141064.ngspice", TECH / "ngspice" / "sm141064_mim.ngspice"]
OUT_DIR = Path(__file__).resolve().parents[1]

VOLT = {"03v3": "3.3 V", "05v0": "5 V", "06v0": "6 V", "10v0": "10 V"}


def classify(name: str) -> tuple[str, str, str, str]:
    """回傳 (大類, 小類, 中文說明, 模擬時要載入的 .lib 段落)。"""
    v = next((VOLT[k] for k in VOLT if k in name), "")
    if re.match(r"^[np]fet_", name):
        pol = "NMOS" if name.startswith("n") else "PMOS"
        note = f"{v} {pol} 電晶體"
        if name.endswith("_dss"):
            note += "，汲/源極加 salicide block（耐 ESD，I/O 用）"
        elif name.endswith("_nvt"):
            note += "，native（原生）低臨界電壓"
        elif name.endswith("_asym"):
            note += "，非對稱 LDMOS（高壓開關用）"
        else:
            note += "，一般類比/數位電路首選" if name.endswith("03v3") else ""
        return "MOSFET", pol, note, "typical"
    if name.startswith("cap_mim"):
        m = re.search(r"(\d)[fp](\d)fF", name)
        dens = f" {m.group(1)}.{m.group(2)} fF/µm²" if m else ""
        old = "（已淘汰的舊名，等同 cap_mim_2f0fF）" if name == "cap_mim_2p0fF" else ""
        return "電容", "MIM 電容", f"金屬-絕緣層-金屬電容{dens}，線性好，RF 匹配首選{old}", "mimcap_typical"
    if name.startswith("cap_"):
        pol = "NMOS" if "nmos" in name else "PMOS"
        well = "，在獨立井中（_b）" if name.endswith("_b") else ""
        return "電容", "MOS 電容", f"{v} {pol} 閘極電容（可當變容器 varactor）{well}", "moscap_typical"
    if name.startswith("diode_") or name == "sc_diode":
        d = {"nd2ps": "N+ 擴散 / P 基板", "pd2nw": "P+ 擴散 / N 井", "nw2ps": "N 井 / P 基板",
             "pw2dw": "P 井 / 深 N 井", "dw2ps": "深 N 井 / P 基板"}
        key = next((k for k in d if k in name), "")
        note = "蕭特基二極體" if name == "sc_diode" else f"PN 接面二極體（{d.get(key, '')}）{(' ' + v) if v else ''}"
        return "二極體", "二極體", note, "diode_typical"
    if name.startswith(("npn_", "pnp_")):
        m = re.search(r"(\d+)p(\d+)x(\d+)p(\d+)", name)
        size = f"射極 {int(m.group(1))}.{m.group(2)} × {int(m.group(3))}.{m.group(4)} µm" if m else ""
        return "BJT", name[:3].upper(), f"寄生垂直型 {name[:3].upper()} 雙極電晶體，{size}（能隙參考、溫度感測）", "bjt_typical"
    if re.match(r"^(n|p)(plus|polyf)_|^ppolyf_|^nwell$|^rm\d|^tm", name):
        if name.startswith("rm"):
            return "電阻", "金屬電阻", f"Metal{name[2:]} 金屬線電阻（很小，用來量測/拆分網路）", "res_typical"
        if name == "nwell":
            return "電阻", "井電阻", "N 井電阻（片電阻大、溫度/電壓係數大）", "res_typical"
        base = "多晶矽" if "poly" in name else "擴散"
        typ = "N+" if name.startswith("n") else "P+"
        sal = "無 salicide（_u，阻值較高、較準）" if "_u" in name else "有 salicide（_s，阻值很低）"
        m = re.search(r"_(\d)k", name)
        hi = f"，高阻 ≈{m.group(1)} kΩ/□" if m else ""
        hv = "，6 V 版本" if name.endswith("6p0") else ""
        return "電阻", f"{base}電阻", f"{typ} {base}電阻，{sal}{hi}{hv}", "res_typical"
    return "其他", "", "", ""


def parse_sym(p: Path) -> dict:
    t = p.read_text(errors="ignore")
    k = re.search(r"^K \{(.*?)^\}", t, re.S | re.M)
    kblk = k.group(1) if k else ""
    typ = re.search(r"type=(\S+)", kblk)
    tmpl = re.search(r'template="(.*?)"\s*$', kblk, re.S | re.M)
    params = {}
    if tmpl:
        for m in re.finditer(r'(\w+)=("(?:\\.|[^"])*"|\\\\"[^\n]*?\\\\"|\S+)', tmpl.group(1)):
            params[m.group(1)] = m.group(2).strip('"')
    pins = re.findall(r"^B 5 [^{]*\{name=(\w+)", t, re.M)
    return {"type": typ.group(1) if typ else "", "params": params, "pins": pins}


def parse_models() -> tuple[dict[str, dict], set[str], dict[str, str]]:
    """讀 ngspice 模型檔，回傳：
    rng   每個 BSIM4 模型 xxx.N 的 lmin/lmax/wmin/wmax 合併範圍（只取第一個 corner 段落）
    names 檔案裡定義過的所有 .subckt / .model 名稱（用來判斷元件能不能用 ngspice 模擬）
    inner subckt 名稱 → 裡面真正電晶體 m0 用的模型（例如 nfet_03v3_dss → nfet_03v3）
    """
    rng: dict[str, dict] = {}
    names: set[str] = set()
    inner: dict[str, str] = {}
    seen_corner: dict[str, str] = {}
    for f in MODEL_FILES:
        if not f.exists():
            continue
        lib, cur, sub = "", None, None
        for line in f.read_text(errors="ignore").splitlines():
            low = line.strip().lower()
            m = re.match(r"^\.lib\s+(\S+)\s*$", line, re.I)
            if m and not low.startswith(".lib '"):
                lib = m.group(1)
            m = re.match(r"^\.subckt\s+(\S+)", line, re.I)
            if m:
                sub = m.group(1).lower()
                names.add(sub)
            elif low.startswith(".ends"):
                sub = None
            elif sub and re.match(r"^m\w*\s", low) and sub not in inner:
                inner[sub] = re.sub(r"\.\d+$", "", low.split()[5])
            m = re.match(r"^\.model\s+(\S+)", line, re.I)
            if m:
                full = m.group(1).lower()
                names.add(full)
                dev = re.sub(r"\.\d+$", "", full)
                names.add(dev)
                if dev == full or seen_corner.setdefault(dev, lib) != lib:
                    cur = None
                else:
                    cur = rng.setdefault(dev, {"bins": 0})
                    cur["bins"] += 1
            elif line.startswith(".") and not low.startswith(".model"):
                cur = None
            if cur is not None:
                for key, val in re.findall(r"\b(lmin|lmax|wmin|wmax)\s*=\s*([-+0-9.eE]+)", line, re.I):
                    key, val = key.lower(), float(val)
                    cur[key] = min(cur.get(key, 1e9), val) if key.endswith("min") else max(cur.get(key, 0), val)
    return rng, names, inner


def um(x):
    return "" if x is None else f"{x * 1e6:g}"


def build() -> list[dict]:
    if not SYM_DIR.is_dir():
        sys.exit(f"找不到符號庫 {SYM_DIR}；請先 export PDK_ROOT=/root/.ciel PDK=gf180mcuD")
    bins, names, inner = parse_models()
    rows = []
    for p in sorted(SYM_DIR.glob("*.sym")):
        name = p.stem
        s = parse_sym(p)
        cat, sub, note, lib = classify(name)
        model = s["params"].get("model", name)
        has = model.lower() in names
        b = bins.get(inner.get(model.lower(), model.lower()), {})
        if not has:
            note += "（注意：ngspice 模型檔裡沒有這個元件，無法模擬）"
        rows.append({
            "name": name, "category": cat, "sub": sub, "voltage": next((VOLT[k] for k in VOLT if k in name), ""),
            "note": note, "lib": lib if has else "—", "model": model, "ngspice": "有" if has else "無",
            "pins": " ".join(s["pins"]),
            "W_default": s["params"].get("W", s["params"].get("w", "")),
            "L_default": s["params"].get("L", s["params"].get("l", "")),
            "Lmin_um": um(b.get("lmin")), "Lmax_um": um(b.get("lmax")),
            "Wmin_um": um(b.get("wmin")), "Wmax_um": um(b.get("wmax")), "bins": b.get("bins", ""),
            "symbol": f"symbols/{p.name}",
        })
    return rows


COLS = ["name", "category", "sub", "voltage", "Lmin_um", "Wmin_um", "lib", "note"]
HEAD = {"name": "元件", "category": "大類", "sub": "小類", "voltage": "電壓", "Lmin_um": "Lmin(µm)",
        "Wmin_um": "Wmin(µm)", "lib": ".lib 段落", "note": "說明"}


def dispw(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def table(rows: list[dict]) -> str:
    w = {c: max(dispw(HEAD[c]), *(dispw(str(r[c])) for r in rows)) for c in COLS[:-1]}
    def line(vals):
        return "  ".join(str(v) + " " * (w[c] - dispw(str(v))) for c, v in zip(COLS[:-1], vals[:-1])) + "  " + vals[-1]
    out = [line([HEAD[c] for c in COLS]), line(["-" * w[c] for c in COLS[:-1]] + ["-" * 4])]
    out += [line([r[c] for c in COLS]) for r in rows]
    return "\n".join(out)


def main(argv):
    rows = build()
    if len(argv) > 1 and argv[1] == "find":
        keys = [k.lower().replace("v", "") if re.fullmatch(r"\d+(\.\d+)?v", k.lower()) else k.lower() for k in argv[2:]]
        hit = [r for r in rows if all(k in " ".join(str(v) for v in r.values()).lower() for k in keys)]
        print(table(hit) if hit else "沒有符合的元件，試試較少或較短的關鍵字。")
        print(f"\n共 {len(hit)} 筆（關鍵字：{' '.join(argv[2:])}）")
        return
    if len(argv) > 2 and argv[1] == "show":
        r = next((r for r in rows if r["name"] == argv[2]), None)
        if not r:
            sys.exit(f"沒有 {argv[2]}；用 find 搜尋名稱")
        for k, v in r.items():
            print(f"{k:10s} {v}")
        txt = (SYM_DIR / f"{argv[2]}.sym").read_text(errors="ignore")
        m = re.search(r'template="(.*?)\n"\s*$', txt, re.S | re.M) or re.search(r'template="(.*?)"\s*$', txt, re.S | re.M)
        print("\n符號預設參數（template，放進 Xschem 時的初始值）：")
        for line in (m.group(1) if m else "").splitlines():
            print("  " + line.replace('\\\\"', '"'))
        return
    print(table(rows))
    with open(OUT_DIR / "pdk_catalog.csv", "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    md = ["| 元件 | 大類 | 電壓 | L 範圍 (µm) | W 範圍 (µm) | .lib 段落 | 說明 |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        lr = f"{r['Lmin_um']}–{r['Lmax_um']}" if r["Lmin_um"] else ""
        wr_ = f"{r['Wmin_um']}–{r['Wmax_um']}" if r["Wmin_um"] else ""
        md.append(f"| `{r['name']}` | {r['category']} | {r['voltage']} | {lr} | {wr_} | `{r['lib']}` | {r['note']} |")
    (OUT_DIR / "pdk_catalog.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    from collections import Counter
    c = Counter(r["category"] for r in rows)
    print(f"\n共 {len(rows)} 個元件：" + "、".join(f"{k} {v}" for k, v in c.items()))
    print(f"已寫出 {OUT_DIR / 'pdk_catalog.csv'} 與 pdk_catalog.md")


if __name__ == "__main__":
    main(sys.argv)
