# M4 P4 验收页：小规模真实模型工程验收（P4）

- 日期：2026-12-04 ｜ 状态：**ACCEPTED（有保留接受，用户 2026-12-04）——架构准备阶段结档**
- P4 定位（用户 2026-12-04 批准）：小规模真实模型工程验收，非新架构优化；5 个代表性 Dev 任务探针；通过后结束架构准备阶段，M4 正式研究另待用户与 ChatGPT 讨论后启动。
- 方案：`docs/M4_P4_PROPOSAL.md` v2（用户批 $2.4–3.6、硬上限 $5.0，附 3 项补充：10% 门槛只看 Harness 开销、reward 偏差三档归因、预算门禁调用前拒发）。

## 1. 执行链

| 阶段 | 内容 | 状态 |
|---|---|---|
| D1 前置门禁+付费工程项 | 四项 ChatGPT 门禁：sim_runtime 语义一致性（路线 B P4Orchestrator）、Context 三分关联键、干预隔离收紧（once:true+trial 四元组）、Checkpoint 完整性校验（config_sha/invariants/fileset）；+ 调用前预算闸、LLM/Harness 耗时分账、paired_keys B4 配方 | **DONE**：`c85ef38`+返工 `2ef4172`+`5af04e8`；全量 361 green；复核 80（含返工追加）0 BLOCKER |
| D2 付费探针 | 5 任务双臂 ×1 trial + causes 四类根因 | **DONE**：`a69b1d1`；10/10 格齐；复核 81 过程抽查 0 BLOCKER/0 MAJOR/3 MINOR |
| D3 收口 | 正式报告 + GitHub 同步 + 阶段验收 | **进行中**：报告由 Evaluator 出稿；本页 PM 落档 |

## 2. 五项验证重点结果（探针 REPORT §2，复核 81 独立复算）

| # | 重点 | 判定 | 关键证据 |
|---|---|---|---|
| ① | 正式链路兼容 | **过** | 10/10 格经 P4Orchestrator+run_simulation 官方评估出 reward；judge 路径实测（37 两臂各 1 次）；终批 0 infra |
| ② | Harness 开销（用户口径） | **过** | 任务内配对 Δh=[+8.64,−28.19,−2.31,+1.06,−4.09]s，点估计 **−21.33%**（门槛 <+10%，负值通过）；LLM 耗时单独分账；n=5 无 CI，如实注记 |
| ③ | 可观测性 | **过（2 注记）** | 4/5 干净 trace 判据 0 INCONSISTENT；b4plus-101 在线 trace 被作废首跑 append 污染（判据正确抓出、单列作废归探针工件）；⑤⑦ 记录级边界留待 v1 落盘复验 |
| ④ | Checkpoint/Replay/Fork | **过（1 注记）** | replay 重放 8 工具调用 == 终局 ck sha；fork 4 次主线 ck/marker 零写；step 级 ck 全落盘；driver 未收 ck.complete() 已修、5 格事后补 complete 有注记 |
| ⑤ | 四类根因验证 | **过** | 真实失败格 27 各一次：Oracle 注入/无干预 fork 前缀一致/工具替换/模型替换，非平凡断言全过 |

## 3. reward 与归因（真实模型非确定性）

- 101/27/37 三任务与历史一致；**57/7 双臂由历史 0→1**，按 §5a 流程归因 **A 档采样随机性**（轨迹实证：历史 57 用户同意整单取消且执行 cancel；探针 18 条轨迹无 cancel_pending_order、双臂 1.0/1.0 排除 B4+ 因果；7 同型）。边界：历史各仅 1 条轨迹，A 档依据=轨迹内证据+双臂一致，非历史分布。
- 101-b4 顶层 reward 曾因 driver 误读 `run.reward` 就地修补为官方 `reward_info.reward=1.0`（VOID_NOTE 注明、reward_info 支撑）——**显式披露**（复核 81 M81-3）。

## 4. 预算与停止条件执行

- 实花 **$2.3711 / 283 次调用**（台账口径；消息级含 user sim 为 300+judge 2，双口径注记 M81-2）——低于预估下沿 $2.4，硬上限 $5.0 未触，无 HARD_STOP；调用前闸全程生效（含 fork/judge 同账）。
- 三方复算一致（复核 81/82）：cells $1.7840 + 作废 $0.2878（101-b4 $0.2093 序列化 bug、101-b4plus $0.0785 网关 BadGateway，ABORT_INFRA 停批）+ causes 四笔 **$0.2991**（prefix-replay $0.0448、oracle $0.0702、tool-replace $0.0713、model-replace $0.1128，载体见 CAUSES_COSTS_NOTE.md）+ preflight ≈$0.0001 = **$2.3711**；构成口径与报告 §账目一致。
- 一次触闸：b4-27 触 45 调用闸（55 次）→ Chief 裁定采样方差、按自然结果计 0.0 不作废；调用闸 45→60 仅限 P4，成本/墙钟闸维持硬性（VOID_NOTE 落档）。

## 5. 复核链

- 复核 79（立项方案 v2）0 BLOCKER；复核 80（D1 门禁+付费工程，含返工 `2ef4172`）0 BLOCKER；复核 81（D2 过程抽查：预算账/停止条件/产物完整性/归因/五项判定独立复算）0 BLOCKER/0 MAJOR/3 MINOR（账目明细与口径注记级，随 D3 处理）。

## 6. 已知注记与改进项（不阻塞验收）

1. 探针 driver 未捕 v1 trace → 全 schema completeness（⑤verification/⑦evaluation）未在本探针复验，转 driver 改进项。
2. 在线 emitter 按 run 分文件（作废重跑不 append 同文件）。
3. run_cell 收 `ck.complete()` 已修；探针期间无 resume、无双重花费。
4. Δh −21.3% 仅作工程观察（n=5、方差由 27 轨迹长度主导），不作结论。
5. n=5×1 trial 无显著性宣称；Test50/Holdout18 未触碰。

## 7. 用户确认栏

**有保留接受，2026-12-04 项目群确认——架构准备阶段结档。** 正式确定以 **B4+（B4 渐进式增强 Harness）** 作为后续研究基础，不再启动独立架构优化阶段；版本冻结声明见 `docs/DEVELOPMENT_PLAN_V3.md`「架构准备阶段结档」节。

## 8. 保留点（ChatGPT 独立审查，2026-12-04）——转 M4 实验前置门禁

以下五条为**记录与挂账**，不启动全面返工或新工程里程碑，按 M4 研究需要处理：

1. 真实 LLM 模型替换尚未验证（P4 实际采用预置输出替换）。
2. Fork 路径与原生 Orchestrator 的语义一致性及官方 Evaluator 接入仍需验证。
3. 补齐 v1/v2 Trace 联合完整性验证、run 级文件隔离。
4. 保留 CAUSES_SUMMARY 中 C0 原始失败及事后修复记录（不删改）。
5. 修复 Fork 费用延迟入账问题，落实逐调用预算检查与保守费用上界。
