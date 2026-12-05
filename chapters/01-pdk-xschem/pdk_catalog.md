| 元件 | 大類 | 電壓 | L 範圍 (µm) | W 範圍 (µm) | .lib 段落 | 說明 |
|---|---|---|---|---|---|---|
| `cap_mim_1f0fF` | 電容 |  |  |  | `mimcap_typical` | 金屬-絕緣層-金屬電容 1.0 fF/µm²，線性好，RF 匹配首選 |
| `cap_mim_1f5fF` | 電容 |  |  |  | `mimcap_typical` | 金屬-絕緣層-金屬電容 1.5 fF/µm²，線性好，RF 匹配首選 |
| `cap_mim_2f0fF` | 電容 |  |  |  | `mimcap_typical` | 金屬-絕緣層-金屬電容 2.0 fF/µm²，線性好，RF 匹配首選 |
| `cap_mim_2p0fF` | 電容 |  |  |  | `mimcap_typical` | 金屬-絕緣層-金屬電容 2.0 fF/µm²，線性好，RF 匹配首選（已淘汰的舊名，等同 cap_mim_2f0fF） |
| `cap_mim_analog` | 電容 |  |  |  | `—` | 金屬-絕緣層-金屬電容，線性好，RF 匹配首選（注意：ngspice 模型檔裡沒有這個元件，無法模擬） |
| `cap_nmos_03v3` | 電容 | 3.3 V |  |  | `moscap_typical` | 3.3 V NMOS 閘極電容（可當變容器 varactor） |
| `cap_nmos_03v3_b` | 電容 | 3.3 V |  |  | `moscap_typical` | 3.3 V NMOS 閘極電容（可當變容器 varactor），在獨立井中（_b） |
| `cap_nmos_06v0` | 電容 | 6 V |  |  | `moscap_typical` | 6 V NMOS 閘極電容（可當變容器 varactor） |
| `cap_nmos_06v0_b` | 電容 | 6 V |  |  | `moscap_typical` | 6 V NMOS 閘極電容（可當變容器 varactor），在獨立井中（_b） |
| `cap_pmos_03v3` | 電容 | 3.3 V |  |  | `moscap_typical` | 3.3 V PMOS 閘極電容（可當變容器 varactor） |
| `cap_pmos_03v3_b` | 電容 | 3.3 V |  |  | `moscap_typical` | 3.3 V PMOS 閘極電容（可當變容器 varactor），在獨立井中（_b） |
| `cap_pmos_06v0` | 電容 | 6 V |  |  | `moscap_typical` | 6 V PMOS 閘極電容（可當變容器 varactor） |
| `cap_pmos_06v0_b` | 電容 | 6 V |  |  | `moscap_typical` | 6 V PMOS 閘極電容（可當變容器 varactor），在獨立井中（_b） |
| `diode_dw2ps` | 二極體 |  |  |  | `diode_typical` | PN 接面二極體（深 N 井 / P 基板） |
| `diode_nd2ps_03v3` | 二極體 | 3.3 V |  |  | `diode_typical` | PN 接面二極體（N+ 擴散 / P 基板） 3.3 V |
| `diode_nd2ps_06v0` | 二極體 | 6 V |  |  | `diode_typical` | PN 接面二極體（N+ 擴散 / P 基板） 6 V |
| `diode_nw2ps_03v3` | 二極體 | 3.3 V |  |  | `diode_typical` | PN 接面二極體（N 井 / P 基板） 3.3 V |
| `diode_nw2ps_06v0` | 二極體 | 6 V |  |  | `diode_typical` | PN 接面二極體（N 井 / P 基板） 6 V |
| `diode_pd2nw_03v3` | 二極體 | 3.3 V |  |  | `diode_typical` | PN 接面二極體（P+ 擴散 / N 井） 3.3 V |
| `diode_pd2nw_06v0` | 二極體 | 6 V |  |  | `diode_typical` | PN 接面二極體（P+ 擴散 / N 井） 6 V |
| `diode_pw2dw` | 二極體 |  |  |  | `diode_typical` | PN 接面二極體（P 井 / 深 N 井） |
| `nfet_03v3` | MOSFET | 3.3 V | 0.28–50.001 | 0.22–100.001 | `typical` | 3.3 V NMOS 電晶體，一般類比/數位電路首選 |
| `nfet_03v3_dss` | MOSFET | 3.3 V | 0.28–50.001 | 0.22–100.001 | `typical` | 3.3 V NMOS 電晶體，汲/源極加 salicide block（耐 ESD，I/O 用） |
| `nfet_05v0` | MOSFET | 5 V | 0.6–50.001 | 0.3–100.001 | `typical` | 5 V NMOS 電晶體 |
| `nfet_06v0` | MOSFET | 6 V | 0.6–50.001 | 0.3–100.001 | `typical` | 6 V NMOS 電晶體 |
| `nfet_06v0_dss` | MOSFET | 6 V | 0.6–50.001 | 0.3–100.001 | `typical` | 6 V NMOS 電晶體，汲/源極加 salicide block（耐 ESD，I/O 用） |
| `nfet_06v0_nvt` | MOSFET | 6 V | 1.8–50.01 | 0.8–100.01 | `typical` | 6 V NMOS 電晶體，native（原生）低臨界電壓 |
| `nfet_10v0_asym` | MOSFET | 10 V |  |  | `—` | 10 V NMOS 電晶體，非對稱 LDMOS（高壓開關用）（注意：ngspice 模型檔裡沒有這個元件，無法模擬） |
| `nplus_u` | 電阻 |  |  |  | `res_typical` | N+ 擴散電阻，無 salicide（_u，阻值較高、較準） |
| `npn_00p54x02p00` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 NPN 雙極電晶體，射極 0.54 × 2.00 µm（能隙參考、溫度感測） |
| `npn_00p54x04p00` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 NPN 雙極電晶體，射極 0.54 × 4.00 µm（能隙參考、溫度感測） |
| `npn_00p54x08p00` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 NPN 雙極電晶體，射極 0.54 × 8.00 µm（能隙參考、溫度感測） |
| `npn_00p54x16p00` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 NPN 雙極電晶體，射極 0.54 × 16.00 µm（能隙參考、溫度感測） |
| `npn_05p00x05p00` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 NPN 雙極電晶體，射極 5.00 × 5.00 µm（能隙參考、溫度感測） |
| `npn_10p00x10p00` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 NPN 雙極電晶體，射極 10.00 × 10.00 µm（能隙參考、溫度感測） |
| `npolyf_s` | 電阻 |  |  |  | `res_typical` | N+ 多晶矽電阻，有 salicide（_s，阻值很低） |
| `npolyf_u` | 電阻 |  |  |  | `res_typical` | N+ 多晶矽電阻，無 salicide（_u，阻值較高、較準） |
| `nwell` | 電阻 |  |  |  | `res_typical` | N 井電阻（片電阻大、溫度/電壓係數大） |
| `pfet_03v3` | MOSFET | 3.3 V | 0.28–50.001 | 0.22–100.001 | `typical` | 3.3 V PMOS 電晶體，一般類比/數位電路首選 |
| `pfet_03v3_dss` | MOSFET | 3.3 V | 0.28–50.001 | 0.22–100.001 | `typical` | 3.3 V PMOS 電晶體，汲/源極加 salicide block（耐 ESD，I/O 用） |
| `pfet_05v0` | MOSFET | 5 V | 0.5–50.01 | 0.3–100.01 | `typical` | 5 V PMOS 電晶體 |
| `pfet_06v0` | MOSFET | 6 V | 0.5–50.01 | 0.3–100.01 | `typical` | 6 V PMOS 電晶體 |
| `pfet_06v0_dss` | MOSFET | 6 V | 0.5–50.01 | 0.3–100.01 | `typical` | 6 V PMOS 電晶體，汲/源極加 salicide block（耐 ESD，I/O 用） |
| `pfet_10v0_asym` | MOSFET | 10 V |  |  | `—` | 10 V PMOS 電晶體，非對稱 LDMOS（高壓開關用）（注意：ngspice 模型檔裡沒有這個元件，無法模擬） |
| `pnp_05p00x00p42` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 PNP 雙極電晶體，射極 5.00 × 0.42 µm（能隙參考、溫度感測） |
| `pnp_05p00x05p00` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 PNP 雙極電晶體，射極 5.00 × 5.00 µm（能隙參考、溫度感測） |
| `pnp_10p00x00p42` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 PNP 雙極電晶體，射極 10.00 × 0.42 µm（能隙參考、溫度感測） |
| `pnp_10p00x10p00` | BJT |  |  |  | `bjt_typical` | 寄生垂直型 PNP 雙極電晶體，射極 10.00 × 10.00 µm（能隙參考、溫度感測） |
| `pplus_u` | 電阻 |  |  |  | `res_typical` | P+ 擴散電阻，無 salicide（_u，阻值較高、較準） |
| `ppolyf_s` | 電阻 |  |  |  | `res_typical` | P+ 多晶矽電阻，有 salicide（_s，阻值很低） |
| `ppolyf_u` | 電阻 |  |  |  | `res_typical` | P+ 多晶矽電阻，無 salicide（_u，阻值較高、較準） |
| `ppolyf_u_1k` | 電阻 |  |  |  | `res_typical` | P+ 多晶矽電阻，無 salicide（_u，阻值較高、較準），高阻 ≈1 kΩ/□ |
| `ppolyf_u_1k_6p0` | 電阻 |  |  |  | `res_typical` | P+ 多晶矽電阻，無 salicide（_u，阻值較高、較準），高阻 ≈1 kΩ/□，6 V 版本 |
| `ppolyf_u_2k` | 電阻 |  |  |  | `res_typical` | P+ 多晶矽電阻，無 salicide（_u，阻值較高、較準），高阻 ≈2 kΩ/□ |
| `ppolyf_u_2k_6p0` | 電阻 |  |  |  | `res_typical` | P+ 多晶矽電阻，無 salicide（_u，阻值較高、較準），高阻 ≈2 kΩ/□，6 V 版本 |
| `ppolyf_u_3k` | 電阻 |  |  |  | `res_typical` | P+ 多晶矽電阻，無 salicide（_u，阻值較高、較準），高阻 ≈3 kΩ/□ |
| `rm1` | 電阻 |  |  |  | `res_typical` | Metal1 金屬線電阻（很小，用來量測/拆分網路） |
| `rm2` | 電阻 |  |  |  | `res_typical` | Metal2 金屬線電阻（很小，用來量測/拆分網路） |
| `rm3` | 電阻 |  |  |  | `res_typical` | Metal3 金屬線電阻（很小，用來量測/拆分網路） |
| `sc_diode` | 二極體 |  |  |  | `diode_typical` | 蕭特基二極體 |
