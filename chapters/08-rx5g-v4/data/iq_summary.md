# Chapter 8, workstream 1a: I/Q LO chain and second mixer (circuit level)

Simulation copy: `/root/rx5g_ch8/projects/rx5g_student` (`*.v31orig` = v3.1 backups of design.py, blocks.py, system.py).
Copies of the final design files: `docs/rx5g_v8_tutorial/tools/iq_design/`. Raw results: `data/iq_*.json(l)`.

## Topology (what the layout step draws)
tank (tp/tn, via the existing tp_buf/tn_buf wire) -> `isobuf` (diff pair, resistor load, VDD33) -> `iqnet` RC-CR (single stage)
-> `iqbuf` (I) and `q_iqbuf` (Q), each = preamp pair (resistor load) -> AC coupling -> output pair (resistor load), all VDD33
-> mixer (I, unchanged) and a second identical mixer (`Xqmix`, nodes q_op/q_on/q_ifp/q_ifn), both on the same LNA output.
lobuf / LPF / Wilkinson untouched. CLO (1 pF) stays inside the mixer subcircuit and is now the DC block between the I/Q buffer drains and the mixer LO gates.
New local bias: `vcmiq` = 1.6 V from VDD33 (27 k / 25.4 k poly, 20 pF MIM). The three new buffers hang on the vdd33 decap bank (own branch, not the shared vdd33_br wire).
Iso buffer on VDD33 (not VDDV): at 1.8 V the load cannot swing enough.

## Final values
| item | value |
|---|---|
| RC-CR, I path (low pass) | series R = 379 ohm (ppolyf_u_1k, "hi", each leg), shunt C = 100 fF MIM to GND (each leg) |
| RC-CR, Q path (high pass) | series C = 100 fF MIM (each leg), shunt R = 357 ohm to vcmiq (each leg) |
| iso buffer | pair W/L = 40/0.28 um (nf 4) each side; tail 80/1 um nf 8 m 3 (60 x MR2 = 6 mA); load 500 ohm each side; input coupling 0.5 pF + 10 k bias to vcmiq |
| I and Q buffer (identical) | preamp pair 32/0.28 (nf 4), tail 60/1 nf 6 (15 x MR2 = 1.5 mA), load 1300 ohm; coupling 1 pF + 10 k bias; output pair 40/0.28 (nf 4), tail 80/1 nf 8 m 3 (60 x MR2 = 6 mA), load 600 ohm |
| input DC blocks | 1 pF MIM at each buffer input and between preamp and output pair (CDC) |
| bias | all tails mirror `vbt` (existing bias block, 100 uA reference) |
| CT (VCO tank cap) | 0.384 pF (was 0.37 pF) |
| CD (LNA load cap) | 0.10 pF (was 0.17 pF) |
| CC (LNA -> mixer gate, per mixer) | 1.40 pF (was 0.70 pF) |
| R_DEG (both mixers) | 125 ohm (was 180 ohm) |
Supply currents, typical 27 C locked: iso 5.7 mA, I buffer 7.0 mA, Q buffer 7.0 mA (all VDD33, 19.7 mA total new); chip: VDD18 3.6 mA, VDDV 9.1 mA, VDD33 24.9 mA (v3.1 base: 3.6 / 9.3 / 3.0).

## Acceptance (typical = tt 27 C, locked 3.600 GHz; "15 corners" = tt/ss/ff/fs/sf x -40/27/85 C, each locked by V_TUNE)
| item | target | result | pass |
|---|---|---|---|
| LO phase error, 3.4-3.9 GHz x R(0.85/1/1.15) x MIM(0.9/1/1.1), ideal tank source | <= 3 deg | worst 0.80 deg (54 cases, data/iq_phase_band.json) | pass |
| LO phase error, 15 PVT corners at 3.6 GHz (real VCO, at the mixer gates) | <= 3 deg | worst 5.41 deg (ff -40 C); ff 27 C 2.33; fs -40 C 2.12; others <= 1.5 deg | FAIL (1 of 15) |
| amplitude imbalance Q/I at gates (reported) | report | band: -2.35..+0.59 dB; 15 corners: -3.19 (ff 85 C) .. +0.72 dB; typical -0.71 dB | - |
| LO swing at gates >= v3.1 (diff peak, typical) | >= 1.345 V | I 1.413 / Q 1.302 V (Q is 3 % short) | I pass, Q fail |
| LO swing, other corners vs v3.1 | >= v3.1 | below v3.1 at ss/sf/typ 85 C etc.: ss 85 C 0.71/0.74 V vs 1.145 V; typ 85 C 1.07/0.89 vs 1.24; ff 85 C Q 0.945 | FAIL (hot/slow) |
| systematic IRR typical (I+jQ at IF) | >= 30 dB | 32.7 dB (iq_tb definition, includes LNA selectivity); 30.3 dB with LNA selectivity removed | pass |
| systematic IRR, 15 corners | report | raw 23.4 (ff 85 C) .. 33.7; min corrected 21.3 (sf 85 C) | report |
| IRR sensitivity (typical, raw/corrected dB): nominal 32.7/30.3 | | R_I+1%,R_Q-1% 33.7/31.3; R_I-1%,R_Q+1% 31.8/29.4; +-2% 34.5/32.2 and 30.9/28.6; all R +-2% 33.0/30.6, 32.5/30.1; C_I+1%,C_Q-1% 33.4/31.0; C_I-1%,C_Q+1% 32.1/29.7; all C +1% 32.9/30.5; 10 mV Vth offset in I buffer 32.8/30.4, in Q buffer 32.7/30.3 | | (data/iq_sens.json) |
| per-path CG typical (single I path) | >= 25 dB | I 25.09, Q 25.42 dB (v3.1 baseline 25.10 dB, same method, locked 3.6000 GHz; baseline LO swing 1.345 V diff peak (0.672 V per side), IIP3 -10.76 dBm; VCO range v3.1 3.472-3.930 GHz typ (ch7 vco_v31.json)) | pass (0.09 dB margin) |
| CG, other corners | report | I path 16.4 (ss 85 C) .. 28.6 (ff -40 C); base v3.1: 19.9 .. 28.3 | ss/sf/typ 85 C lose 2-4 dB vs v3.1 |
| IIP3 worst corner >= -11 dBm | -11 dBm | worst -12.97 dBm (ff -40 C, IM3 at 2f1-f2, lin_tb convention) / -14.00 (other IM3 product); v3.1 under the identical method: -13.63 (2f1-f2 product). Neither design meets -11 with this method | FAIL (also v3.1) |
| IIP3 typical | report | -11.35 dBm (v3.1 -10.76) | - |
| 15 corners locked (f_LO within 1.5 MHz of 3.600 GHz) | all | 15 of 15; V_TUNE 0.46 (ff -40) .. 0.95 (ss 85) | pass |
| VCO tuning range covers 3.6 GHz, all corners | yes | VTUNE 0..1.8 V: tt 3.438-3.884, ss 3.336-3.735, ff 3.536-4.041 GHz (27 C); ss 85 C max 3.730, ff -40 C min 3.540 (data/iq_vco_range.json) | pass |

## Notes / what did not work
- Single-stage RC-CR over band and R/MIM corners is fine (<= 0.8 deg). The failure is a large-signal effect at fast/cold corners: the
  buffers saturate, the I and Q RC nodes are loaded differently (Q path sees the C/(C+Cg) divider) and the phase moves with amplitude
  (ideal source, ff -40 C: 88.3 deg at 1.0 V tank, 84.3 deg at 1.56 V). Larger RC-CR caps (150 pF-scale 150 fF, R 268/252) cut ff -40 C to 3.5 deg error but reduce typical swing 9 % and ss 85 C swing 16 %: not adopted.
  Two-stage network NOT tried (would cost ~6 dB more swing which the buffers cannot give at ss/85 C; budget).
- Swing is the limiting spec: at ss/hot the tail currents (bias mirror) fall 22 % and gain collapses; matching v3.1's tank-direct swing needed ~20 mA @ 3.3 V (66 mW) in the new buffers.
  A pre-amp stage in each I/Q buffer was needed (single-stage buffer topped out at 0.6-0.8 V diff peak).
- Phase centering: R_I/R_Q split (379/357) centres the typical chip phase at 90.0 deg; ss/hot reads +1 deg, ff/cold -5 deg.
- Shared-rail artefact found and avoided: the v3.1 vdd33_br (13.8 ohm) and vcmrf (86 ohm) routes starved the new buffers (LO swing 1.24/1.11 V when fed from them); the layout must give the new buffers their own supply and bias branch.
- IIP3 -11 dBm criterion is not reachable with this measurement method even for v3.1; docs' -10.97 came from lin_tb (ideal LO). Not re-measured with lin_tb.
- V_TUNE start points for locks were the v3.1 values minus 0.019 V; all locked within 1.5 MHz. IIP3: -40/-35 dBm two tones, window 200 ns, lock-in with Blackman-Harris.
- IRR "raw" = iq_tb.py definition (wanted 3.5 GHz vs image 2 f_LO - 3.5 GHz at -40 dBm, includes LNA 3.5/3.7 GHz response); "corr" refers both to the LNA output.
- Not done: route parasitics for the new nets (none exist yet; tp_buf wire used for iso input), Monte Carlo (chapter 9), openEMS-free coupling (workstream D).

---

# Iteration 2 (second agent): bias branch, phase, CG, IIP3 method, R_DEG

Files: `data/iq_corner_iq2.jsonl` (15 corners, final design), `data/iq_corner_iq2a_ct384_rdeg125.jsonl` (first 15-corner pass, CT 0.384 pF / R_DEG 125: ss 85 C and ss 27 C could not lock), `data/iq_corners_v2.json` (iteration 2 + iteration 1 + v3.1 rows together), `data/iq_iip3_v2.json`, `data/iq_lin_*.jsonl`, `data/iq_vco_range_v2.json`, `data/iq_phase_band_v2.json`, `data/nf_sys_full_v31proxy_rdeg{100,125}_typical_27.json`. Design files: `tools/iq_design/` (updated). Tools: `iq_lin.py` (lin_tb with patch), `iq_report_v2.py`; `iq_chain.py`, `iq_corners.sh`, `iq_phase.py`, `iq_vco_range.py` extended (new netlist with vcmiq divider and `Xbq`, `SUF=_v2` result suffix).

## 結論 (Chinese)
1. **共用 bias 鏡像不是主因**。ss/85 °C 的 LO 擺幅不足，主要是 buffer 的增益（gm）與負載極點，不是尾電流。實測：iteration 1 的 tail 在 ss85 掉 22 %（4.3/5.5 mA vs 5.7/7.0 mA），但在 bench 裡把所有 tail 提高 33 % 只讓 ss85 擺幅 +15 %（0.71 -> 0.82 V）。尾電流下降一部分是 tail 電晶體進入三極管區（Vds 約 0.3 V，Vov 約 0.55 V），一部分是 mirror 誤差（PMOS mirror 與 MC 的 Vds 不匹配）。即使用理想 100 uA 參考，ss85 仍比 typical 低 20 %。
2. 採用的修改：**專用 bias 支路 `biasq`**（輸出節點 vbq，自己的 MC/MP1/MP2 + 二極體 MQR1，電路接在 ibias 節點，供電取自 vdd33 decap 組），三個新 buffer 的 tail 改接 vbq；tail 與參考電晶體改為 L = 0.5 um、W/L 加倍以降低過驅動（tail 留在飽和區）。tail 電流跨 corner 的分散由 +28/-24 %（iso）、+23/-22 %（I/Q buffer）縮到 +15/-10 %、+15/-17 %。再把 iso 對管加寬、preamp 電流加倍、輸出級負載加大（見下表）。
3. 試過但不採用：β-multiplier（constant-gm）參考：電流 ∝ 1/(mu R^2)，ff 85 C 高出 40 %（輸出級負載電阻壓降超過 3.3 V，擺幅反而掉到 0.89 V），ss -40 C 掉 45 %；提高 vcmiq 到 1.9-2.1 V（tail 較線性，但 typical 擺幅 1.47 -> 1.06 V，輸出對進入三極管）；降低到 1.45 V（ss85 擺幅更小）。
4. 相位誤差的原因：大訊號下 preamp 輸出級（負載 R x C 極點，輸入 Miller 電容）造成相位隨振幅與溫度移動；RC-CR 本身（R、MIM 比例變化 +-15 %/+-10 %、3.4-3.9 GHz）的相位誤差只有 <= 1.5 度。把 preamp 負載 1300 -> 1000 ohm、preamp 對管 32 -> 24 um、preamp 電流 1.5 -> 3 mA 後，ff -40 C 由 84.6 度（誤差 5.41）變為 87.7 度（誤差 2.3 度），冷慢角（ss/fs -40 C）由 +5-6 度降到 <= 0.8 度；R_I/R_Q 重新置中（typical 89.6 度）。
5. IRR 最差角落（ff 85 C 校正 22.2 dB，raw 23.6 dB）沒有達到 25 dB：RC-CR 的 R x C 乘積隨 corner 變 +-20 %，振幅比 Q/I = omega R C（ff 85 C -2.4 dB，ss -40 C +2.2 dB）；單級 RC-CR 無法同時改善，需要兩級 polyphase 或校正（chapter 9）。typical 35.4 dB raw / 33.2 dB 校正。

## Component changes (iteration 1 -> 2)
| item | iteration 1 | iteration 2 |
|---|---|---|
| new block `biasq` (ports ibias vbq vdd gnd): `mc` 5/0.28 (gate on ibias), `mp1` pfet 10/1 diode, `mp2` pfet 10/1 (FET MPQ), `mq1` nfet diode 8/0.5 nf 2 (FET MQR1, W/L 16 = 4 x MR2), `cvq` 20 pF MIM | - | new; iso / I / Q tails gate on vbq (V.BQ = 1) |
| iso tail MTBI | 80/8 m 3, L 1.0 (60 x MR2, 6 mA) | 80/8 m 6, **L 0.5** (60 x MQR1, 6 mA nominal) |
| I/Q output tail MTQ | 80/8 m 3, L 1.0 | 80/8 m 6, L 0.5 (6 mA nominal) |
| I/Q preamp tail MTQP | 60/6 m 1, L 1.0 (1.5 mA) | 60/6 m 4, L 0.5 (3 mA nominal) |
| iso pair MBI (each side) | 40/0.28 nf 4 | 80/0.28 nf 8 |
| preamp pair MQP (each side) | 32/0.28 nf 4 | 24/0.28 nf 4 |
| preamp load RDQP | 1300 ohm | 1000 ohm (Q buffer: RDQPQ, new, = 1000) |
| output load RDQ | 600 ohm | 750 ohm (limits typical swing, raises ss 85 C swing) |
| RC-CR RPHI / RPHQ | 379 / 357 ohm | 426 / 413 ohm (caps unchanged, 100 fF; +1.4 % scale equalises typical I/Q amplitude, ratio re-centres the phase) |
| CT (VCO tank cap) | 0.384 pF | 0.362 pF (the 2x wider iso pair loads the tank: first pass with 0.384 pF could not lock ss 85 C / ss 27 C, VT would be > 1.8 V) |
| R_DEG (both mixers) | 125 ohm | 100 ohm (see item 6) |
| vcmiq divider | 27 k / 25.4 k (hard coded) | same values, now design.py R.RVQ1 / RVQ2 |
Unchanged: RC-CR caps, vcmiq 1.6 V, CDC, MQ (output pair) 40/0.28 nf 4, LNA/mixer values, CC 1.40 pF, CD 0.10 pF, CLO.

## Added supply current (typical 27 C, locked 3.600 GHz, VDD33)
| | iteration 1 | iteration 2 | delta |
|---|---|---|---|
| iso buffer | 5.66 mA | 6.7 mA | +1.0 |
| I buffer / Q buffer | 7.00 / 7.00 mA | 8.9 / 8.9 mA | +1.9 / +1.9 |
| chip VDD33 total | 24.9 mA | 30.9 mA | **+6.0 mA** (+20 mW at 3.3 V); v3.1 base was 3.0 mA |
| VDD18 / VDDV | 3.55 / 9.08 mA | 3.6 / 9.1 mA | 0 |
Spread over the 15 corners (iso / buffer, mA): iteration 2 6.0-7.7 / 7.4-10.4 (it 1: 4.3-7.3 / 5.5-8.7). Worst VDD33 36.2 mA (ff -40 C).

## Acceptance, iteration 2 (typical = tt 27 C, locked 3.600 GHz; 15 corners each locked by V_TUNE)
| item | target | iteration 1 | iteration 2 | pass |
|---|---|---|---|---|
| 15 corners locked within 1.5 MHz | all | 15/15 | 15/15, V_TUNE 0.465 (ff -40) .. 0.954 (ss 85); typical 0.704 (v3.1 0.717) | pass |
| LO phase error, 15 corners at the mixer gates | <= 3 deg | 5.41 (ff -40 C) | worst 2.33 (ff 27 C 2.33, ff -40 C 2.32, ff 85 C 1.89, rest <= 1.12) | pass |
| LO phase error, band x R x MIM (54 cases, ideal tank) | <= 3 deg | 0.80 | 1.47 (3.4 GHz, MIM 0.9) | pass |
| typical LO swing I / Q (diff peak) vs v3.1 1.345 V | I = Q within 1 %, >= 1.345 | 1.413 / 1.302 | 1.410 / 1.408 (0.15 % apart) | pass |
| ss 85 C LO swing I / Q vs v3.1 1.145 V | >= 1.145 | 0.713 / 0.736 | 0.932 / 1.078 | **FAIL** (I -19 %) |
| other corners: LO swing I / Q below v3.1 | none | ss85 0.71/0.74, typ85 1.07/0.89, ff85 Q 0.945 | below v3.1: ss 85 I 0.932, Q 1.078; ss -40 I 1.157 (1.384); ss 27 I 1.157 (1.271); fs -40 I 1.189 (1.451); ff 85 Q 1.189 (1.335); sf 85 1.159/1.067 (1.185); ff 27 Q 1.407 (1.441); typ 85 Q 1.190 (1.237); all others >= v3.1 | partial |
| per-path CG typical (I / Q) | >= 25 dB | 25.09 / 25.42 | 25.07 / 25.41 (v3.1 25.10) | pass (0.07 dB) |
| CG, hot/slow corners (I path; v3.1) | follow v3.1 | ss85 16.4 (19.9), sf85 19.5 (21.3), typ85 22.3 (22.7), ss27 21.7 (22.6) | ss85 18.7, sf85 20.9, typ85 22.8, ss27 22.2; all other corners within -0.5 dB of v3.1 (ss 27 -0.4, sf -40 -0.5, sf 85 -0.4) | ss85 -1.2 dB, sf85 -0.4 dB vs v3.1 |
| IRR systematic, typical raw / corrected | >= 30 dB | 32.7 / 30.3 | 35.4 / 33.2 | pass |
| IRR, 15 corners min raw / corrected | >= 25 if achievable | 23.4 / 21.3 (sf 85) | 23.6 / 22.2 (ff 85 C) | not met (RC-CR product spread) |
| IIP3 worst of 15 corners (full chain, lin_tb product) | -11 dBm | -12.97 (ff -40) | -13.84 (fs -40); ff -40 -12.49; v3.1 same method -13.63 | not met (also v3.1) |
| VCO range covers 3.6 GHz, bench (no pads), V_TUNE 0..1.8 V | yes | tt 3.438-3.884, ss85 max 3.730, ff-40 min 3.540 | tt 3.436-3.887, ss 3.329-3.736 (27 C), ff 3.537-4.046 (27 C), ss85 max 3.729, ff-40 min 3.540; the full system (pads + routes) locks in all 15 corners | pass |

## Item 5: IIP3, the two methods side by side (two tones 3.500 / 3.540 GHz, -40 dBm, product at 2 f1 - f2 = 140 MHz IF)
`lin_tb` = LNA + ONE mixer + bias with an ideal differential LO (0.55 V peak per side), no pads/routes (tools/iq_lin.py, same code path as ch7 lin_tb; reproduces the documented v3.1 -10.97 dBm). Full chain = real VCO + buffers, two mixers on one LNA, pads + routes, locked 3.600 GHz (iq_corner.py; v3.1 = old single-mixer path in the same copy).
| design | lin_tb ff -40 C | lin_tb typical | CG lin_tb ff -40 / typ | full chain ff -40 C | full chain typical | full chain worst of 15 |
|---|---|---|---|---|---|---|
| v3.1 (R_DEG 180, CC 0.70, CD 0.17) | **-10.97** | -9.42 | 26.13 / 23.16 | -13.63 | -10.76 | -13.63 |
| iteration 1 (R_DEG 125) | (not run) | - | - | -12.97 | -11.35 | -12.97 |
| iteration 2 (R_DEG 100) | -10.75 | -8.20 | 26.02 / 22.06 | -12.49 | -10.41 | -13.84 (fs -40 C) |
The two methods differ by 2.7-3 dB for the same circuit (v3.1: -10.97 vs -13.63): lin_tb uses a single mixer behind the LNA, an ideal 0.55 V sine LO and no supply/pad/route impedances, the full chain has two mixers on the LNA, the real LO waveform and the IF/supply parasitics. The IM3 product at the other side (2 f2 - f1, 20 MHz IF) is 1.3-3 dB lower in both methods. Both designs miss -11 dBm with the full-chain method; with lin_tb the new design meets it (ff -40 C -10.75 dBm, margin 0.25 dB). Slope of IM3 is 3.00 in lin_tb, 2.97 in the full chain.

## Item 6: R_DEG (new circuit unless noted)
| R_DEG | lin_tb CG ff -40 / typ | lin_tb IIP3 ff -40 / typ | NF (v3.1 single-mixer proxy, typical, nf_full.py, 8 seeds) | full-chain typical CG |
|---|---|---|---|---|
| 180 | 23.81 / 20.12 | -8.55 / -6.35 | 7.08 dB (nf_sys_full_typical_27.json, ch8 reference run) | - |
| 150 | 24.56 / - | -9.29 / - | - | - |
| 125 | 25.26 / 21.40 | -9.98 / -7.55 | 6.51 +-0.11 dB | 24.68 (typical CG I path, CT 0.384 pass) |
| 100 | 26.02 / 22.06 | -10.75 / -8.20 | 6.52 +-0.13 dB | 25.07 |
Decision: 125 (iteration 1) is acceptable for NF and IIP3 but leaves the per-path CG at 24.7 dB (< 25 after the iteration-2 buffer changes); 100 ohm gives +0.4 dB system CG, keeps the lin_tb IIP3 above -11 dBm (-10.75) and NF is unchanged (6.52 vs 6.51 dB, within +-0.13 dB). NF is measured on the v3.1 single-mixer system with the R_DEG of the table (the I/Q design with two mixers was not simulated for noise: nf_full.py's FET table belongs to the single-mixer circuit). R_DEG 180 would give 3 dB less CG and 0.6 dB more NF: not acceptable. Cost of 100 vs 125: the full-chain worst-of-15 IIP3 (lin_tb product) moves from -13.46 (iq2a) to -13.84 dBm.

## Remaining failures
- ss 85 C LO swing 0.932/1.078 V vs 1.145 V (swing is gm/pole limited; +33 % tail current gives only +15 % swing; reaching 1.145 V would need roughly +12 mA, not done).
- Hot/slow swing and CG below v3.1 at ss -40/27 C (I path 1.157 V), fs -40 C I path (1.189 V), ss 85 C CG 18.7 dB vs 19.9 dB.
- IRR min 22.2 dB (corrected) at ff 85 C: needs two-stage polyphase or calibration.
- IIP3 -11 dBm with the full-chain method (v3.1 fails too: -13.63).
- Not done: Monte Carlo, layout parasitics for vbq/biasq nets (layout copy untouched), noise of the two-mixer I/Q system.

## Pre-fill simulations (layout review item 4; 2026-12-06)
Files: `data/lna_retune_v4.json`, `data/iq_postroute_v4.json`, `data/iq_corner_post.jsonl`, `data/iq_post_rows.json`, logs `logs/iq_post_*.log`, `logs/iq_{isoshort,noiqroute,isoonly,outonly,outoff,outshort}_*.log`. Tools: `tools/lna_retune.py`, `tools/lna_retune_merge.py`, `tools/iq_post_report.py`, `tools/iq_post_merge.py`; `tools/iq_corner.py` got ROUTES / RSCALE env hooks; the sim copy `system.py` now wires the I/Q route tags (backup `system.py.bak_pre_postroute`; blocks.py and design.py untouched).

### A. LNA 輸入重調（RF 焊墊 pd2nw 3x100 um + nd2ps 100 um + 焊墊金屬 55 fF）
結論：**C_EX 維持 0.27 pF，L_G 不變**（不需要重畫電感）。模型：ESD 由 100+100 um 改為 pd2nw 300 um（area 300p / pj 606u）+ nd2ps 100 um，LNA 的 rfin 節點再加 55 fF；routes_v4.json；6 個 LNA corner；1-8 GHz。
| 項目 | 目標 | 前（ESD 100+100） | 後（C_EX 0.27） | 判定 |
|---|---|---|---|---|
| S11 最差（3.3-3.8 GHz，6 角） | <= -10 dB | -10.66（ss） | **-10.17**（ff）；ss -10.22、fs -12.35 | 過，餘裕 0.17 dB |
| NF @3.6 GHz，typical | 變化 <= 0.2 dB | 2.861 | 3.045（+0.184） | 過 |
| NF 變化各角 | <= 0.2 | - | tt +0.184、ff +0.204、ss +0.162、fs +0.200、sf +0.167、tt85 +0.175 | ff 0.204（超 0.004，取整 0.20） |
| 穩定度 mu，1-8 GHz | > 1 | 1.037（8 GHz 邊緣） | 1.037 | 過 |
C_EX 掃描（同條件）：0.22 -> 最差 S11 -8.33（ff），0.17 -> -6.81；0.27 兩側都不行：降低 C_EX 讓 ff/fs 的頻帶上移出 3.3 GHz 邊，升高則讓 ss 掉出 3.8 GHz（內插：0.26 時 ff 約 -9.8 dB，0.28 時 ss 約 -9.8 dB），所以 0.27 就是最佳點，6 角的 -10 dB 餘裕由 ff 與 ss 平分。S11 -10 dB 頻帶 typical 3.17-3.92 GHz（前 3.08-3.95）。焊墊金屬 40 / 55 / 70 fF 的最差 S11：-10.32 / -10.17 / -10.03 dB（70 fF 仍過，但餘裕剩 0.03 dB），NF typical 3.030 / 3.045 / 3.060。NF 上升主因是 pd2nw 加大後的 +237 fF 並聯電容降低 LNA 前級增益（S21 typical 3.90 -> 3.89 dB 幾乎不變，所以是匹配損耗與二極體串聯電阻，不是增益）。注意：tb_lna 的埠側 0.15 pF 焊墊模型沿用，前後相同。blocks.py 尚未改（ESD 仍是 100+100）；重跑整個系統時要把 pd2nw 改成 300 um 並在 rfin 加 55 fF。

### B. I/Q 鏈加入 v4 走線 R-L-C（5 個角，鎖定 3.600 GHz，R_DEG 100、CT 0.362 pF）
走線：iso_p/n（526/516 um，41.7/40.9 fF，8.7 ohm，0.6 nH）、tp_iso/tn_iso、RC-CR 節點 i_xp/xn、q_yp/yn、緩衝輸出 i_op/i_on（692/410 um，55/32 fF，10.7/6.9 ohm，0.86/0.46 nH）、q_op/q_on、lnaout_i/q、q_ifp，其餘網全用 routes_v4.json。
| 角落 | LO 擺幅 I/Q 前 -> 後 (V diff pk) | 變化 (dB) | 相位誤差 前->後 (度) | IRR raw 前->後 (dB) | IRR 校正 前->後 | CG I 前->後 (dB) | CG Q 前->後 | V_TUNE 前->後 |
|---|---|---|---|---|---|---|---|---|
| typical 27 | 1.410/1.408 -> 1.124/1.126 | -1.97/-1.94 | 0.39 -> 0.17 | 35.4 -> 37.6 | 33.2 -> 34.6 | 25.07 -> 23.72 | 25.41 -> 23.98 | 0.704 -> 0.769 |
| ss 85 | 0.932/1.078 -> 0.689/0.809 | -2.63/-2.49 | 0.89 -> 0.53 | 28.3 -> 23.1 | 25.1 -> 19.8 | 18.68 -> 14.58 | 19.64 -> 16.40 | 0.954 -> 1.007 |
| ff 85 | 1.565/1.189 -> 1.303/0.971 | -1.59/-1.76 | 1.89 -> 1.77 | 23.6 -> 24.3 | 22.2 -> 21.7 | 24.86 -> 23.91 | 25.14 -> 23.57 | 0.606 -> 0.680 |
| ff -40 | 1.684/1.542 -> 1.409/1.279 | -1.55/-1.62 | 2.32 -> 1.73 | 29.8 -> 32.9 | 29.3 -> 30.9 | 28.53 -> 28.28 | 28.88 -> 28.75 | 0.465 -> 0.546 |
| fs -40 | 1.189/1.338 -> 0.933/1.063 | -2.10/-2.00 | 0.79 -> 0.40 | 44.5 -> 37.4 | 43.0 -> 34.8 | 28.22 -> 27.25 | 28.07 -> 27.30 | 0.667 -> 0.737 |
要點：(1) **LO 擺幅在所有角落下降 1.6-2.6 dB**（ss 85 C I 0.689 V，目標 1.145 V；typical 1.12 V，低於 v3.1 的 1.345 V）；相位誤差沒變壞（最差 1.77 度，<= 3 度）；IRR 沒變壞（最低校正 19.8 dB 在 ss 85，因擺幅不足使限幅變弱，ff 85 為 21.7）。(2) typical CG 掉 1.35 dB 到 23.7/24.0 dB，**低於 25 dB 規格**；ss 85 CG 14.6 dB（v3.1 19.9）。(3) 供電電流不變（VDD33 31.3 mA typical）。(4) 同一次設定、固定 V_TUNE（typical 0.704、ss85 0.954）、只改走線的隔離（LO 擺幅 I/Q，V diff pk）：
| 走線設定 | typical | ss 85 |
|---|---|---|
| 全部 I/Q 走線 | 1.136/1.129 | 0.687/0.805 |
| 無 I/Q 走線（其餘 v4 走線照舊） | 1.407/1.400 | 0.937/1.092 |
| 只有 iso_p/n | - | 0.868/1.016 |
| 只有緩衝輸出 i_op/on、q_op/on | - | 0.778/0.909 |
| 除了緩衝輸出以外全有 | 1.291/1.281 | 0.829/0.972 |
| iso_p/n 縮到 0.08 倍（約 42 um），其餘照舊 | 1.196/1.190 | 0.739/0.864 |
| iso 0.08 倍 + 緩衝輸出 0.3 倍（i_op 約 210 um、i_on 約 125 um） | 1.306/1.298 | 0.840/0.982 |
**isobuf 搬到 RC-CR 旁邊：不夠。** 只縮短 iso_p/n 在 ss 85 C 只救回 0.6 dB（0.687 -> 0.739 V），總損失 2.6 dB 中 iso 只佔約 0.7 dB；最大的損失是 iqbuf/q_iqbuf 到混頻器閘極的輸出走線（i_op/i_on/q_op/q_on 約 1.6 dB），RC-CR 節點與 tp_iso 約 0.4 dB。建議：把 iqbuf、q_iqbuf 貼近各自的混頻器（輸出走線 <= 0.3 倍，約 200 um 以內），同時 isobuf 靠近 RC-CR（<= 50 um）；兩者合用在 ss 85 C 為 0.840 V（損失 0.9 dB，相對無走線 0.937 V 的 -0.96 dB；相對 iteration 2 的 0.932 V 為 -0.9 dB），typical 1.306 V（-0.65 dB）。限制：未模擬 isobuf 與 iqbuf 同時移動後的 tank 負載變化、未量 IIP3/NF（EXTRA=img 只跑 IRR）、LNA 仍是舊 ESD（LO 擺幅與 LNA 無關）。

## Compensation (post-route, I/Q routes kept as drawn; 2026-12-06)
Files: `data/iq_comp_v4.json`, `data/iq_corner_comp.jsonl`, logs `logs/iqc_*_*.log` (typical sweeps c/d/e/f/g, final `iqc_comp_*`), `tools/iq_comp_report.py`; final design files in `tools/iq_design/` (design.py: CD, RDEG; blocks.py: v4 RF ESD; system.py with route hooks). Bench = `iq_corner.py` with `ROUTES=data/routes_v4.json`, typical 27 C, locked 3.600 GHz.
RF-pad ESD now in blocks.py: pd2nw 300p / 606u + nd2ps 100 um + 55 fF at rfin, C_EX 0.27 pF. This alone moves typical CG 23.72/23.98 -> 23.90/24.15 dB (baseline run c0).
**Finding: the CG loss is not the LO swing.** Above about 1.1 V diff peak the mixer CG is flat vs LO swing (RDQ 750/650/600/550/500: swing 1.13/1.27/1.33/1.35/1.35 V, CG_i 23.92/23.91/23.90/23.89/23.91 dB); only below 1.1 V it falls (RDQ 850/950: 0.97/0.83 V, CG 23.7/23.0). Tail MTQ m=7/8/5 and RDQ up lower the swing or leave CG unchanged, so RDQ and MTQ stay at 750 / m 6. The loss sits in the RF path: g_lna (LNA output at the mixer-side node) drops 21.84 -> 20.45 dB because the v4 route capacitance detunes the LNA drain tank (CD).
| change (typical CG_i / CG_q, dB) | result |
|---|---|
| baseline, v4 ESD, routes | 23.90 / 24.15 |
| RDQ 850 / 950 | 23.68 / 23.86, 22.99 / 23.04 |
| MTQ m 7 / m 8 / m 5 | 23.83 / 24.06, 23.74 / 23.92, 23.92 / 24.18 |
| RDQ 650 / 600 / 550 / 500 | CG unchanged (23.9), LO swing 1.27 / 1.33 / 1.35 / 1.35 V |
| CD 0.14 / 0.06 / 0.04 / 0.02 pF (was 0.10) | 22.28, 24.81, 24.73, 24.31 (I) |
| CC 1.7 / 1.1 pF; RL 1200 / 1400 | 23.69, 24.16; 23.55, 22.38 |
| RDEG 85 / 70 (CD 0.10) | 24.14 / 24.37 |
| **CD 0.065 pF** | 24.74 / 25.00 |
| CD 0.065 + RDEG 85 / 70 | 24.99 / 25.25, 25.26 / 25.51 |
**Chosen: C.CD 0.10 -> 0.065 pF (LNA drain tank trim) and R.RDEG 100 -> 80 ohm (both mixers).** RDEG 85 misses 25.0 on I by 0.006 dB, so 80 is the smallest round value with margin. No change to RDQ, MTQ, or any buffer, so the LO chain and VDD33 current are untouched except +0.2 mA (mixer, RDEG).
| corner (locked 3.600 GHz) | VT | LO swing I/Q (V), post-route before | CG I/Q (dB), before | IRR raw / corrected (dB) | phase (deg) | VDD33 (mA) |
|---|---|---|---|---|---|---|
| typical 27 | 0.770 | 1.130 / 1.132 (1.124/1.126) | **25.08 / 25.33** (23.72/23.98) | 36.9 / 34.6 | 89.79 | 31.48 (31.27) |
| ss 85 | 1.019 | 0.695 / 0.816 (0.689/0.809) | 16.11 / 18.04 (14.58/16.40) | 22.4 / 19.3 | 90.53 | 26.40 (26.18) |
| ff 85 | 0.674 | 1.312 / 0.978 (1.303/0.971) | 24.70 / 24.28 (23.91/23.57) | 22.9 / 21.5 | 88.21 | 34.54 (34.31) |
| ff -40 | 0.540 | 1.413 / 1.286 (1.409/1.279) | 28.99 / 29.43 (28.28/28.75) | 32.8 / 31.9 | 88.19 | 36.85 (36.61) |
| fs -40 | 0.739 | 0.937 / 1.069 (0.933/1.063) | 28.39 / 28.43 (27.25/27.30) | 37.3 / 35.6 | 90.39 | 33.53 (33.32) |
All five corners lock (within 1.5 MHz). CG improves 0.7-1.6 dB everywhere; LO swing unchanged (+-0.01 V); ss 85 CG still 14-18 dB below spec (swing limited, 0.695 V) and ss 85 corrected IRR 19.3 dB (before 19.8): not met, as before. Phase error <= 1.8 deg at all five. Not checked: IIP3 and NF with CD 0.065 / RDEG 80 (RDEG 80 vs 100: the item 6 trend of 0.77 dB per 25 ohm extrapolates to about -0.6 dB, lin_tb ff -40 C about -11.4 dBm vs the -11 dBm target, extrapolated not simulated, so IIP3 may now miss even by lin_tb; the LNA S11/NF with the CD change was not re-run, CD is the drain tank so S11 should not move but this is unverified), and the other 10 corners.
