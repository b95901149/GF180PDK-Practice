"""Appendix A: medians of data/bench_raw.txt -> data/bench.json + img/a5_benchmark.png."""
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

H = Path(__file__).resolve().parent.parent
JOBS = [("sp", "S-param 201 pts"), ("noise", "Noise 201 pts"),
        ("sweep", "VDD sweep 61 x S-param"), ("tran", "Transient 20 ns (20k steps)"),
        ("tran200", "Transient 200 ns (200k steps)")]
TOOLS = [("ngspice", "ngspice 45", "#257de0", "o"), ("vacask", "VACASK 0.3.4", "#00b894", "s"),
         ("xyce", "Xyce 7.10", "#f2a600", "D")]


def main():
    raw = defaultdict(list)
    for line in (H / "data/bench_raw.txt").read_text().split("\n"):
        p = line.split()
        if len(p) == 3:
            raw[(p[0], p[1])].append(float(p[2]))
    med = {f"{tool} {job}": float(np.median(raw[(tool, job)])) for tool, *_ in TOOLS for job, _ in JOBS
           if raw[(tool, job)]}
    med["vacask_cold sp"] = raw[("vacask_cold", "sp")][0]
    out = {"median_s": med, "runs": {f"{k[0]} {k[1]}": v for k, v in raw.items()},
           "speedup_vacask_vs_ngspice": {j: med[f"ngspice {j}"] / med[f"vacask {j}"] for j, _ in JOBS},
           "speedup_vacask_vs_xyce": {j: med[f"xyce {j}"] / med[f"vacask {j}"] for j, _ in JOBS}}
    (H / "data/bench.json").write_text(json.dumps(out, indent=1))

    fig, ax = plt.subplots(figsize=(8.2, 3.9), dpi=150)
    y = np.arange(len(JOBS))[::-1]
    for (tool, label, col, mk), dy in zip(TOOLS, (0.18, 0, -0.18)):
        xs = [med[f"{tool} {j}"] for j, _ in JOBS]
        ax.scatter(xs, y + dy, s=46, color=col, marker=mk, label=label, zorder=3,
                   edgecolors="white", linewidths=1.5)
        for x, yy in zip(xs, y + dy):
            ax.text(x * 1.12, yy, f"{x:.2f} s" if x < 10 else f"{x:.1f} s", va="center",
                    fontsize=7.5, color="#333")
    ax.set_xscale("log")
    ax.set_xlim(0.03, 60)
    ax.set_xticks([0.03, 0.1, 0.3, 1, 3, 10, 30], ["0.03", "0.1", "0.3", "1", "3", "10", "30"])
    ax.minorticks_off()
    ax.set_yticks(y, [lbl for _, lbl in JOBS], fontsize=8.5)
    ax.set_xlabel("wall-clock time, median of 5 runs (s, log scale)  -  1 CPU, WSL Ubuntu")
    ax.grid(axis="x", which="both", color="#e5e5e5", lw=0.6)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, fontsize=8, frameon=False)
    fig.suptitle("Chapter 0 LNA (BSIM4, about 15 devices): run time per job", fontsize=10, x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(H / "img/a5_benchmark.png")
    for k, v in med.items():
        print(f"{k:16s} {v:7.3f} s")
    print("VACASK speed-up vs ngspice:", {k: round(v, 2) for k, v in out["speedup_vacask_vs_ngspice"].items()})
    print("VACASK speed-up vs Xyce:   ", {k: round(v, 2) for k, v in out["speedup_vacask_vs_xyce"].items()})


if __name__ == "__main__":
    main()
