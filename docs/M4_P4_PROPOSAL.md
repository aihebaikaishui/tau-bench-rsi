# M4 P4 立项方案：小规模真实模型工程验收

- 版本：v1.0（2026-12-04，PM 汇总 Dev `docs/M4_P4_PRECONDITIONS.md`（`8442cc0`）、Evaluator `docs/M4_P4_DESIGN_EVAL.md`（`1153eac`）、验收页 §6a 四条保留点）
- 状态：**DRAFT——待 Reviewer 复核 0 BLOCKER 后交用户批准预算；批准前不跑任何付费调用**

## 1. 定位与边界

P4 = **小规模真实模型工程验收**（5 任务探针），非架构优化、非研究对比；P4 通过后进入 M4 评测与归因。只用 Dev30 探针任务；Test50 只作评估集、Holdout18 一律不碰；B4 历史基线与 frozen 不动。

## 2. 执行序列（依赖理顺）

**阶段一（零付费，约 7 人日）——四项前置门禁**（用户 2026-12-04 四条保留点；Dev 评估全部零付费可就绪）：

| # | 前置门禁 | 工作量 | 要点 |
|---|---|---|---|
| ① | sim_runtime ↔ 原生 Orchestrator 语义一致性 + 正式链路接入 | 验证 1.5d + 接入 2.5d | 双循环逐消息 diff（差异面白名单断言）；**推荐路线 B：增强挂回原生 Orchestrator**（run_trace 正式入口，checkpoint 以 BaseOrchestrator 子类包 step() 不改上游，官方 Evaluator 直消费 `_finalize`）；run_sim 降级为离线工具；step 边界差一拍在验证中显式对齐 |
| ② | 逐步 Context 三分（模型原始输出/Policy Guard 决策/实际执行） | 1d | 数据已在线产出，补关联键：model_call 加 policy_guard_ref/all_call_ids/kept_call_ids；tool_event 加 `executed`；correction 加 model_call_ref |
| ③ | 干预精确定位与隔离 | 1d | `call_id:"*"` 通配收紧为显式 opt-in + `once:true` 一次性消费；定位四元组（task/trial/step/call_id）入干预记录 |
| ④ | Checkpoint 完整性校验 | 1d | 补 config_sha 校验（fail-closed）、恢复后 invariants、marker-ck 文件集一致、prompt sha 对账；只读 fork 通道同过校验 |

前置自测全绿 + Reviewer 复核 0 BLOCKER 后才进阶段二。**paired_keys B4 侧 `input_sha256` 配方落地**（按 A2 定稿口径：`_history_sha` 消息前缀 sha，ARCH_PLAN §1.4，P3 已按此实现；Evaluator 标注的 B4 正式链路侧缺件）也在本阶段。

**阶段二（付费，待用户批准预算）**——5 任务探针双臂 run（§3–§5）。

## 3. 探针设计（Evaluator 稿）

- **5 任务**（全 ∈ devreg46）：**101**（多轮长压测，25 agent 消息/双写，历史最大成本格 $0.2855）、**27**（失败+最宽工具面，3 类写）、**37**（唯一 nl_assertions→judge 路径 + calculate 非库工具）、**57**（轻量失败，已知对照）、**7**（中等失败，exchange 写）。覆盖：写操作全含、**3 失败+2 成功**（根因验证需真实失败）、断言 1、多轮 10–25 条。
- **双臂 × 1 trial**：B4（flag 全关）vs **B4+**（增强全开、**不配置干预**——测挂载开销）；同 (task_id, trial=0, seed=20261124)，paired_keys 预注册。
- **五项验证重点与可判定验收标准**：
  ① 正式链路兼容：run_trace 跑通 5×2 格、官方 evaluator 出 reward、0 infra、B4+ 在线 trace 非空；
  ② 效率成本：B4+ 每格 wall/cost 增幅点估计 **<10%**（n=5 无 CI、**不做显著性宣称**）；
  ③ 可观测性：completeness **0 INCONSISTENT**、GAP 不新增；
  ④ Checkpoint/Replay/Fork：恢复等价 = **DB sha 与 ck 记录一致 + 游标连续 + 主线零写**（不要求真实模型输出全等，采样非确定性如实声明）；
  ⑤ 四类根因验证：在 3 个真实失败任务上各跑一次，非平凡断言沿 P3 口径。

## 4. 成本与预算申请

- 标定依据：m2-4-b4 150 格实测 **$0.1258/格、19 次调用/格**；所选 5 格历史实付 $0.8503/臂。
- 构成：基线双臂 ≈190 次/$1.70；fork/根因续跑 ≈80 次/$0.65；judge 仅 task 37 一次 ≈$0.01；缓冲 ×1.3。
- **预计 270–290 次调用 / 预估 $2.4–3.6 / 硬上限 $5.0**（2-trial 备选 ≈$4.8 不建议，理由在 Evaluator 稿）。

## 5. 停止条件

- 付费前 preflight（401/200、价表 sha 冻结）；单格 $0.35/45 调用/900s 触闸即**暂停整批报 Chief**（工程验收不自动记 0 续批）；批量硬停 **$5.0**；累计 2 格触闸即停；attach 连续 2 失败/judge error/infra error 停批；B4 臂 reward 与历史偏差、④⑤ 判据破缺（DB sha 不符/主线被写）→ 停批人核。产物逐格落 `experiments/m4-p4-probe/`，失败格完整保留不补跑。

## 6. 复用清单

paired_keys 协议与 stats_plan validate、P2/P3 checkpoint+fork 只读通道、completeness 判据与 7→8 映射、m3-3 guard+preflight、成本分账与 recompute_costs、M2/M3/M3.1 历史成本口径。

## 7. 风险与如实声明

- 真实模型采样非确定性：验收标准已全部改为可判定形式（§3），不写「输出全等」。
- 路线 B 的 checkpoint step 边界对齐风险：在门禁①验证中显式处理。
- n=5 不做 CI 与显著性宣称；效率对比只报逐格配对差值点估计。
- 阶段一若有超范围发现（如语义差异面白名单外的新差异），停下报 Chief 转 P4 变更，不自行扩大。
