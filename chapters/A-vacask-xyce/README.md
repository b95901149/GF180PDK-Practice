# 附錄 A：VACASK 與 Xyce／Appendix A: VACASK and Xyce

| 中文 | English |
|---|---|
| 把第 0 章的電晶體（T10）與 LNA（T5、T9）放進另外兩個開源模擬器——**VACASK 0.3.4** 與 **Xyce 7.10**——和 ngspice、ADS 逐項比對，並比較速度。重點是怎麼在 WSL Ubuntu 把環境建對。 | Chapter 0's transistor (T10) and LNA (T5, T9) run in two more open-source simulators — **VACASK 0.3.4** and **Xyce 7.10** — compared item by item with ngspice and ADS, plus a speed benchmark. The focus is setting the environment up correctly in WSL Ubuntu. |
| 主要發現：VACASK 與 ngspice 的 0.08 % 電流差、以及 0.37 dB NF 差裡的 0.33 dB，來自 GF180 模型卡的 `version = 4.5`。VACASK 只有 BSIM4 4.8；把 ngspice 也改成 4.8 後，電流一致到 10⁻⁵ %、S 參數到 10⁻⁷ dB。其餘 0.04 dB 是 ngspice 的 ppolyf 電阻本體不產生雜訊。 | Key finding: the 0.08 % current gap and 0.33 dB of the 0.37 dB NF gap between VACASK and ngspice come from `version = 4.5` in the GF180 cards. VACASK only has BSIM4 4.8; with ngspice forced to 4.8 the current agrees to 10⁻⁵ % and the S-parameters to 10⁻⁷ dB. The remaining 0.04 dB is ngspice's noiseless ppolyf body resistor. |
| Xyce 也是 BSIM4 4.8，但 PDK 附的 Xyce 模型卡有兩個問題要先修：`nf` 沒傳給電晶體、多晶矽電阻的基板電容是 0。修好後和 ngspice（4.8）的 LNA S 參數差 ≤ 0.022 dB。 | Xyce also uses BSIM4 4.8, but the PDK's Xyce cards need two fixes first: `nf` is not passed to the transistor, and the poly resistors' substrate cap is 0. After the fixes the LNA S-parameters agree with ngspice (4.8) to ≤ 0.022 dB. |
| 速度（單核）：小訊號分析都在 0.6 秒內，比的是啟動時間；200 ns 暫態 VACASK 7.5 秒、ngspice 12.9 秒、Xyce 19.4 秒。這種規模的電路，速度不是換模擬器的理由。 | Speed (one core): every small-signal job finishes within 0.6 s, so it measures start-up time; a 200 ns transient takes 7.5 s in VACASK, 12.9 s in ngspice and 19.4 s in Xyce. At this circuit size, speed is not a reason to switch simulators. |

| 檔案／File | 內容／Contents |
|---|---|
| [GUIDE_Simulators.md](GUIDE_Simulators.md)（`.html`、`.pdf`） | 教學文件（中文）／Guide (Chinese) |
| [GUIDE_Simulators.en.md](GUIDE_Simulators.en.md)（`.html`、`.pdf`） | 教學文件（英文）／Guide (English) |
| `tools/setup_vacask_wsl.sh` | 安裝 VACASK、轉換並修補 GF180 模型／Install VACASK, convert and patch the GF180 models |
| `tools/build_xyce_wsl.sh` | 從原始碼編譯 Trilinos 與 Xyce／Build Trilinos and Xyce from source |
| `tools/make_sims.py`、`make_xyce.py`、`make_bench.py` | 產生網表／Generate netlists |
| `tools/run_all.sh`、`compare.py` | 跑模擬並比對／Run and compare |
| `tools/bench.sh`、`bench_plot.py` | 速度比較／Benchmark |
| `tools/make_crt_stub.py` | Windows 原生 VACASK 的連結修補（不建議）／Windows-native VACASK link workaround (not recommended) |
| `sim/`、`data/`、`img/` | 網表與結果、數據、圖／Netlists and outputs, data, figures |

## 重現／Reproduce (WSL)

```bash
T=/mnt/d/cursor/openPDK/docs/vacask_tutorial/tools
bash $T/setup_vacask_wsl.sh
bash $T/build_xyce_wsl.sh
bash $T/run_all.sh
N=5 bash $T/bench.sh
```
