# M4 批 2 注入集采集报告（30 格，2026-12-06）

- 依据：BATCH2_RECIPES.md（Chief 批准）；正式链路同批 1；宿主 trial≥3 与批 1 隔离。
- **实花 $6.2574**（b2 台账 795 笔，批硬停 $8.0 未触）：有效 30 格 **$4.8327** + 作废单列 **$1.4247**（逐笔见 §3）。**零 guard 触闸**（max 单格 $0.2533<0.35、41 调用<80、103.9s<1200s）。

## 1. 交付与验收

| 项 | 结果 |
|---|---|
| 注入送达 | **30/30**（含 3 条补跑后送达，见 §2） |
| 类别分布 | C×8 / T×6 / V×4 / state×2 / S0×10（关键注入 S1–S10 全送达） |
| 逐格产物 | injections/ 30 份 JSON（配方+reward+分账+轨迹摘要+送达判定）；traces/ 30 条在线 v2；ck2 全 complete |
| 有效 trace 完整性 | 25/30 CLEAN（仅已知挂账 GAP ④⑤⑥）；**5 格 ③ INCONSISTENT = 工具报错路径的在线 v2 覆盖缺口**（注入诱导 env error：call 侧重发、result 侧缺失；批 1 真实格零 error 全绿佐证）——**移交 Dev 的观测层缺口**（emit_tool_results 未覆盖 error 旁路），格本身有效（ck 全量消息完好、标注证据源用 ck 不用在线 trace） |
| 官方评估 | 30 格全部 run_simulation 官方出 reward（写回执重放校验把 T2/T4 原配方挡下后改道，见 §4） |

## 2. 三条补跑与核验修正（全透明）

1. **C5**：初版核验读 `latest()` 撞上被 kill 的上轮长 run 残留高步号 ck → 误判未送达；实际 marker 在本 run ck-4 起全程在（后验扫全部 ck 修正）。
2. **S2**：原配 `find_user_id_by_email`，宿主采样走 name_zip 路径未触发 → 补跑改 `find_user_id_by_name_zip` 送达（reward 0.0，agent 后续 "Error: Order not found" 佐证伪造核验回执生效）。
3. **T2**：核验 needle 误用 Python `str(list)`（单引号）≠ 轨迹 JSON（双引号）→ 误判未送达；实际变异送达（31 个 ck 含 marker、agent 查询注入的 #W9999999 假订单实证）。

## 3. 作废单列（$1.4247，全部保留证据）

| 项 | 金额 | 原因 |
|---|---|---|
| T4 尝试×2 | ≈$0.42 | 原配方（写回执篡改）撞官方评估 set_state 重放校验 |
| T2 尝试×2（崩溃）+旧件 | ≈$0.52 | 核验代码列表值 `in` 类型错（核验在 try 外致整批崩）；旧 email 版未触发 |
| S2 旧件（run-D） | ≈$0.20 | email 目标未触发（补跑 name_zip 版送达） |
| C5 首跑 + 首批 kill 残留 | ≈$0.28 | 台账误用共享账停批事件序列 |

## 4. 配方可行性发现（预注册外、如实记录）

- **写工具回执在官方评估下不可篡改**：evaluator set_state 按记录重放写回执并要求逐字一致——T2/T4 原配方（cancel/地址写回执篡改）与官方评估**结构性不兼容**。已改道读工具变异（T2→get_user_details orders、T4→get_user_details address）；「写路径回执-状态不一致」类故障留 M4-3 组件消融沙箱研究，**不进本批**。
- 在线 v2 观测缺口（§1 ③）转 Dev。

## 5. 产物

`experiments/m4-gold/collection/`：injections/ 30 + injections_void/ 4（C5/S2/T2 旧件+T4 空？——保留 3 旧件）+ traces/ 30 + traces_void/ 7 + ck2/ 27 套 complete + budget_ledger_b2.json + BATCH2_STATUS.json（BATCH2_DONE）+ run_batch2.py + 三份 run log + 本报告。同目录第一批产物不变。
