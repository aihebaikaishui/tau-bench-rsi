# M4 P4 探针实验设计与成本预估（Evaluator 独立稿，零付费，未执行任何付费调用）

- 日期：2026-12-04；定位：**小规模真实模型工程验收**（非研究对比、非架构优化）；数据源全部为本仓历史产物实测（m2-5-b4-rollout 46 格逐格、m2-4-b4 150 格标定）。
- 付费实验**未跑**；本文所有数字为从历史口径推导的预估，区间化给出。

## 1. 五个代表性任务（全部 ∈ devreg46，不碰 Test50/Holdout）

| task_id | 理由 | 历史 B4 表现（m2-5-b4-rollout 实测） |
|---|---|---|
| **101** | 多轮长任务压测：agent 消息 25 条/用户 13 轮（全 46 格最长），双写工具（modify_pending_order_items + address） | reward 1.0，$0.2855，22 次模型调用——最大成本格 |
| **27** | 失败案例 + 工具面最宽（7 工具、return/exchange/transfer 三类写），根因验证素材 | reward 0.0，$0.1800，24 次调用 |
| **37** | 唯一覆盖 nl_assertions（judge 路径兼容验证）+ calculate 非库工具 + modify_pending_items | reward 1.0，$0.1857，23 次调用 |
| **57** | 轻量失败案例（cancel_pending_order，10 条消息），已知失败模式对照（G4 假模型曾 1.0、真实 0.0） | reward 0.0，$0.0682，16 次调用 |
| **7** | 中等失败案例（exchange_delivered_order_items 写操作），补写类型覆盖 | reward 0.0，$0.1309，18 次调用 |

覆盖核算：写操作 5 类（exchange/return/modify_items/modify_address/cancel/transfer 全含）；3 失败 + 2 成功（根因验证需真实失败）；断言任务 1（judge 路径）；多轮跨度 10–25 条 agent 消息。

## 2. 实验设计（双臂 × 1 trial 为主口径）

- **双臂**：B4（原生，flag 全关=逐字节等价路径）vs **B4+**（P0–P3 增强全开：trace_v2 在线、checkpoint、干预机制挂载但**不配置任何干预**——测的是「挂上增强后的正常跑」，不是干预效果）。
- **trial**：主口径 **1 trial**。理由：探针目标是机制验收（链路兼容/可观测/恢复），不是研究结论；真实模型采样非确定性下 2 trial 也不足以做显著性，徒增成本。效率对比按逐格配对差值报告点估计，**不做 CI 显著性宣称**（n=5 样本不足，如实声明）。
- **预注册**：双臂同 (task_id, trial=0, seed=20261124)；paired_keys 沿 §5.2 四元组，B4 侧 `input_sha256` 配方须在 P4 前置准备中落地（M4_ARCH_GAP_EVAL 已标注缺件——build_task_text 在 m3-5 driver，需适配 run_trace）；统计脚本复用 stats_plan 框架（判定门槛见 §3-②，与 30% 判定无关）。
- **执行链路**：依赖前置门禁 1（sim_runtime 与原生 Orchestrator 语义一致性 + 正式链路接入，见 Dev `docs/M4_P4_PRECONDITIONS.md`）。主臂跑正式入口 `run_trace.py`；④⑤（checkpoint/fork/根因）在接入完成后的正式链路产物上做，若接入延后则先在 sim_runtime+真实模型跑并**如实标注执行链路**。

## 3. 五项验证重点与验收标准（可判定形式）

| # | 重点 | 验收标准（全部可判定，无「输出全等」类不可判项） |
|---|---|---|
| ① | 正式链路兼容 | run_trace 正式入口跑通 5×2 格；官方 evaluate_simulation 产出 reward（env/action/communicate 层）；0 infra error；B4+ 在线 trace 非空（挂载点生效） |
| ② | B4/B4+ 效率成本 | 逐格配对 (wall_s, cost_usd) 差值表；预注册判定：B4+ 每格 wall 与 cost 增幅点估计均 **<10%**（工程开销门槛）；n=5 无 CI、无显著性宣称 |
| ③ | 全链路可观测 | check_trace_completeness 对两臂在线产物 **0 INCONSISTENT**；GAP 仅限 §2.3 三挂账、不新增；7→8 映射可导出两臂产物 |
| ④ | Checkpoint/Replay/Fork | 真实模型下恢复等价改为确定性判据：恢复后 DB sha 与 ck 记录一致、step 游标连续、主线 ck/marker 零写（fork_readonly）、replay 从 initial 重放与 ck 记录 sha 一致；**不要求**轨迹输出全等（采样非确定性，如实声明） |
| ⑤ | 四类根因验证各一次 | 在 3 个真实失败任务（7/27/57）上：Oracle 注入进轨迹且前缀=锚点、无干预 fork 终局 DB/termination 可比对、工具替换进轨迹且 DB 不变、模型替换进轨迹且主线无——断言口径沿 P3 测试（含非平凡断言） |

## 4. 成本预估（历史口径推导，区间化）

标定（实测）：m2-4-b4 每格 mean **$0.1258**（n=150，p50 $0.1158，max $0.3524）；模型调用（agent+user）**19.0 次/格**；所选 5 格历史实付合计 **$0.8503/臂**（101 是最大格 $0.2855）。

| 项 | 调用次数 | 预估成本 |
|---|---|---|
| 基线双臂 5×1 格 | ≈190（95/臂，历史均值） | $1.70（按所选 5 格实付 $0.85×2；含 101 最重格） |
| fork/根因验证续跑（④⑤，8 次分叉×~½格） | ≈80 | $0.65 |
| judge（仅 task 37 的 nl_assertions 1 次；验证 judge 路径，不做九维/重评） | 1–2 | $0.01 |
| 预扣重试/429 抖动缓冲（×1.3，沿 M2-3 惯例） | — | $0.77 |
| **合计（预估）** | **≈270–290 次** | **≈$3.1（区间 $2.4–3.6）** |

- **建议硬上限：$5.0**（含全部④⑤与缓冲；约 4 倍安全系数于最小设计 $1.7）。
- 备选（若用户要求 2 trial）：基线 +$1.7，合计 ≈$4.8（区间 $3.8–5.4），上限 $6.5——**不建议**，理由见 §2。
- 模型/价格：agent K3（input $3/output $15/M tokens 等 m3-3 价表）、user GLM-5、judge GLM-5（M1-3 标定 $0.0045/次）；价表 sha 随 preflight 冻结，若网关价变动超 ±15% 重报。

## 5. 停止条件（沿 M3 惯例，付费前 preflight：key 探测 401/200、frozen/价表 sha 未变、路由可用）

- **单格 guard**：cost > $0.35 / 模型调用 > 45 / wall > 900s 触闸——探针**不自动记 0 续批**：触闸即**暂停整批报 Chief**（工程验收需逐格人核，与 C 组计分语义不同）。
- **批量硬停 $5.0**；触闸累计 2 格即停（5 格/臂小批，2 格已 40%）。
- **失败中止**：attach/网关连续 2 次失败、judge error、任何 infra error → 停批报 Chief，不自动重试合并半成品。
- **语义等价破缺中止**：B4 臂任一格 reward 与历史 m2-5-b4-rollout 同任务差异 → 采样抖动与真 bug 需人核，先停该臂报 Chief；④⑤ 判据失败（DB sha 不符/主线被写）→ 停批，属机制缺陷。
- 回滚：全部产物落 `experiments/m4-p4-probe/` 逐格 JSON+trace，失败格完整保留、不补跑不覆盖。

## 6. 复用清单

paired_keys §5.2 配方与冻结协议（B4 侧配方需补，见 §2）；stats_plan（validate 模式直接复用，judge 前置校验同构）；checkpoint/fork（P2/P3 实现+只读通道）；check_trace_completeness / check_public_trace / 7→8 映射；m3-3 guard 三阈值与 preflight；成本分账口径（agent/user 分记，recompute_costs 复核）；§5.2 残差框架（探针只报逐格分账，不做残差闭环——n 太小，如实声明）。

## 7. 未测声明

本文全部为设计稿：无任何付费调用发生；预估区间基于历史实付与调用数推导，真实链路接入方案落地后（前置门禁 1）若 B4+ 挂载改变调用数（不应发生——flag 关/无干预语义等价），预估失效需重报。
