# M4-1 B4+ 新鲜轨迹采集 preflight 包（交 Chief 过目后执行）

- 日期：2026-12-05；依据：M4_PROTOCOL_DRAFT §1/§5.1（真实参考集 = DEV-DEV 10 任务 × 3 trial fresh B4+，ck 全开）。历史 v1 轨迹缺 step 锚/Context/Verification 证据，**不足以支撑 D7 与证据关联评测**，按协议需新鲜采集。

## 1. 采集清单（M4-1 金标+E1 所需）

| 批 | 内容 | 格数 | 预估 |
|---|---|---|---|
| 批 1（本包） | DEV-DEV 10 任务（7/27/57/76/82/0/24/43/67/101）× 3 trial，B4+ 全开（在线 trace+ck+分账+预算闸），P4Orchestrator 正式链路 | 30 | ≈**$5.4**（P4 实测均值 $0.178/格 ×30；重试缓冲 ×1.3） |
| 批 2（批 1 验收后） | 注入集 ≥30 格（DEV-DEV 宿主、C/T/V/状态类 + S0 关键注入 ≥10，逐类预注册配方） | ≥30 | ≈$5.4–7 |
| 批 3（M4-1 后段） | DEV-REVIEW 20 任务 × 1 trial（独立复核真实集） | 20 | ≈$3.6 |
| 批 4（M4-5 前） | Reg16 × 1 trial 回归 | 16 | ≈$2.9 |

## 2. 配置冻结（与 P4 探针同口径，逐项 sha 记档）

agent=enhanced/B4 组、K3（reasoning none/max_tokens 4096）、user=GLM-5（1024）、judge=GLM-5（1024）、seed=20261124+trial、max_steps 200/max_errors 10、B4+ flags（RETAIL_TRACE_V2_OUT 按 run_id 分文件 + ck per-step + 预算闸 cap **$8.0 批内硬上限**、单格 $0.35/80 调用/1200s、cost/wall 两闸硬性）。

## 3. preflight 步骤（付费前全过才跑）

1. 网关起（kare_harness/.env，token/key 不打印）→ 401/200 探测（200 腿最小付费 ≈$0.0001）；
2. 价表 sha 与 P4 冻结版一致（`144e3ce3…`）或变更已记录；
3. 台账新账起 0（experiments/m4-gold/collection_ledger.json，$8.0 上限写死）；
4. P4 遗留门禁 ⑤（Fork/Judge 延迟入账修复）核验——主批走 driver 逐调用 record（P4 探针 driver 已具此口径）；
5. b4plus-101 教训：trace 文件按 run_id 命名（重跑不 append）。

## 4. 风险与停止

- 网关 Bedrock 瞬时抖动（P4 已遇 1 次）：同格单次重试、2 次即停批报 Chief；
- 单格触闸（$0.35/80/1200s）：暂停整批报 Chief（不自动记 0）；
- 批硬停 $8.0（=预算闸）；实花超预估 ×3 → 暂停报告。

## 5. 验收

30 格齐：逐格官方 reward + reward_info 全分解 + 在线 trace 联合完整性 0 INCONSISTENT + ck complete + 分账/台账一致；产物落 experiments/m4-gold/collection/（cells/traces/ck/ledger）。批 1 通过即解锁金标标注派发与 E1。
