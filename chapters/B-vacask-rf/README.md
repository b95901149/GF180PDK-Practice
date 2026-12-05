# 附錄 B：VACASK 的諧波平衡與 openEMS 電感／Appendix B: VACASK harmonic balance and an openEMS inductor

| 中文 | English |
|---|---|
| 只做 VACASK 擅長、ngspice 沒有的分析：**諧波平衡（HB）**。第 0 章的 LNA：HB 小訊號增益和附錄 A 的 S21 差 0.00004 dB；單音掃描 51 點 1.4 秒，輸入 P1dB −6.8 dBm；雙音 IIP3 3.3 dBm，IM3 和暫態 + FFT 差 ≤ 0.004 dB。同精度下雙音一個功率點 HB 約 2 秒，暫態 540 秒。5 階 HB 就夠。 | Only what VACASK is good at and ngspice lacks: **harmonic balance (HB)**. On chapter 0's LNA, the HB small-signal gain matches appendix A's S21 to 0.00004 dB; a 51-point single-tone sweep takes 1.4 s, input P1dB −6.8 dBm; two-tone IIP3 3.3 dBm, IM3 within 0.004 dB of transient + FFT. At equal accuracy one two-tone power point takes about 2 s in HB and 540 s in transient. Order 5 is enough. |
| 用 **openEMS**（GPU，RTX 3080，CUDA 13.2）模擬 LG 螺旋電感，疊層取自 PDK 的 Magic 技術檔，另外從晶片 GDS 直接匯入一次。3.5 GHz：L 4.52 vs 5.02 nH、Q 4.47 vs 7.76（解析模型）。損耗主要在基板支路；接地參考的位置讓 L 差 16 %。 | The LG spiral inductor in **openEMS** (GPU, RTX 3080, CUDA 13.2), with the stack from the PDK's Magic tech file, plus one run imported directly from the chip GDS. At 3.5 GHz: L 4.52 vs 5.02 nH, Q 4.47 vs 7.76 (analytic model). The loss is mostly in the substrate branch; the position of the ground reference changes L by 16 %. |
| 把擬合出的 π 模型放回 LNA：NF +0.9 dB、增益 −1.07 dB、S11 最低點 3.73 → 3.96 GHz。這是兩種模型之間的差，不是晶片量測。 | With the fitted π model back in the LNA: NF +0.9 dB, gain −1.07 dB, S11 minimum 3.73 → 3.96 GHz. This is a difference between two models, not a silicon measurement. |

| 檔案／File | 內容／Contents |
|---|---|
| [GUIDE_VACASK_RF.md](GUIDE_VACASK_RF.md)（`.html`、`.pdf`） | 教學文件（中文）／Guide (Chinese) |
| [GUIDE_VACASK_RF.en.md](GUIDE_VACASK_RF.en.md)（`.html`、`.pdf`） | 教學文件（英文）／Guide (English) |
| `tools/rf_lab.py`、`rf_plots.py` | HB 與暫態的網表、執行、P1dB／IIP3、圖／HB and transient netlists, runs, P1dB/IIP3, figures |
| `tools/build_openems_wsl.sh`、`build_openems_gpu_wsl.sh` | 編譯 openEMS（CPU，再加 GPU 引擎）／Build openEMS (CPU, then the GPU engine) |
| `tools/em/spiral_openems.py`、`gds_lg_openems.py` | LG 的 openEMS 模型（依幾何／從 GDS 匯入）／openEMS models of LG (from geometry / from GDS) |
| `tools/em/fit_pi.py`、`plot_em.py` | L、Q 萃取、π 模型擬合、圖／L and Q extraction, π-model fit, figures |
| `tools/b6_em_lna.py` | LNA 換上 openEMS 電感後重跑／LNA rerun with the openEMS inductor |
| `tools/make_video.py` | 配音教學影片（中文旁白、字幕，edge-tts）→ `video/VACASK_RF_tutorial.mp4`、`.srt`／Narrated tutorial video (Chinese narration and subtitles, edge-tts) |
| `sim/`、`data/`、`img/` | 網表、數據（JSON、Touchstone）、圖／Netlists, data (JSON, Touchstone), figures |

## 影片／Video

| 中文 | English |
|---|---|
| `video/VACASK_RF_tutorial.mp4`：約 8 分鐘的中文配音影片，內嵌字幕，另附 `.srt`。旁白為 AI 合成語音（Microsoft Edge neural TTS，zh-TW）。重做：`python3 tools/make_video.py`（WSL，需要 ffmpeg 與 edge-tts，旁白文字會送到 Microsoft 的線上 TTS 服務）。 | `video/VACASK_RF_tutorial.mp4`: a narrated video of about 8 minutes in Chinese with burned-in subtitles, plus an `.srt`. The narration is AI speech (Microsoft Edge neural TTS, zh-TW). Rebuild: `python3 tools/make_video.py` (WSL, needs ffmpeg and edge-tts; the narration text is sent to Microsoft's online TTS service). |

## 重現／Reproduce (WSL)

見教學文件第 10 節。／See section 10 of the guide.

```bash
H=/mnt/d/cursor/openPDK/docs/vacask_rf_tutorial
source ~/.vacask_env && cd $H
python3 tools/rf_lab.py setup && python3 tools/rf_lab.py hb1 && python3 tools/rf_lab.py hb2 10
bash tools/build_openems_wsl.sh && bash tools/build_openems_gpu_wsl.sh
```
