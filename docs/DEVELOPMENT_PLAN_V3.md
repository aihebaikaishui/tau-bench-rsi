# DEVELOPMENT_PLAN_V3 — 架构路线调整：B4 渐进式增强

> 2026-12-04，PM 依据用户路线调整文件（2026-12-04）、A1/A2 方案设计（`docs/M4_ARCH_GAP.md`/`M4_ARCH_GAP_EVAL.md`/`M4_ARCH_PLAN.md`）与复核 72/73 起草。
> 历史版本 `DEVELOPMENT_PLAN.md` / `V2` / `V2_1` **原样保留不动**；V3 只记路线调整与 M4/M5 前的实施计划，不推翻 M0–M3.1 已验收结论。状态：**DRAFT——待用户确认后生效**。变更单 PC-026。

## 1. 背景：为什么调整路线

1. **公平性与开销**：M2/M3 在公平对照约束下，DSH 跨进程冷启动链（每 step 新起 Node+bridge，M3 实测 30.5s/格）与跨进程状态复杂度（R24）是结构性成本；C 82.00% vs B4 81.33%（+0.67pp，CI [−8.0,+9.3]）**不显著**，而单格墙钟 121.0s vs 54.8s。
2. **M3.1 常驻化的边界**：传输层常驻化实测 -76.9%（点估计 0.7689、CI95 [0.7616, 0.7752]）**为假模型受控口径**，不外推真实模型；即便常驻化，C 仍剩 LLM 次数/输出长度等行为差异。
3. **结论**：继续以 DSH 为主线的边际收益低、工程与状态成本高；以 B4 原生 τ² 架构为基础做渐进式增强，是服务 M4 首错定位与根因验证的更短路径。

## 2. 五条决策（用户 2026-12-04 定）

| # | 决策 | 说明 |
|---|---|---|
| 1 | **后续主线 = B4 原生架构渐进式增强** | 不再以 DSH 为主线 |
| 2 | **DSH 路线退出主线** | M2/M3/M3.1 全部成果冻结保留，作为历史与对照，不删除不覆盖 |
| 3 | **B4 原始基线保持可复现** | A-002/B4 frozen 不动；增强版未启用干预时**保持 B4 原执行语义**（硬要求） |
| 4 | **τ²-bench 原生 Retail 环境与评估机制不变** | 任务、工具、数据库、评估标准全部不改 |
| 5 | **LangGraph 等框架按需引入，不做整体迁移** | A2 结论：**一期不引入**——固定顺序 pipeline 无图需求；checkpoint+fork 自建约 3–5 人日低于框架成本；图框架要求接管 loop 所有权与「不改上游」直接冲突。**再评估触发（预注册）**：M5 出现多 Agent 编排/非线性流程需求时 |

## 3. M4/M5 定位（不变）

- **M4 = 评测与归因**：三层九维扩展到诊断全量 + Stage1–2 归因 + Stage3 根因验证（Oracle Context / 前缀重放 / 工具结果替换 / 模型替换）。
- **M5 = 归因驱动持续进化**：Optimizer 只产最小可审计补丁 + Release Gate。
- 架构补强（P0–P3）服务 M4 的首错定位与根因验证能力，**暂不启动 M4 正式研究与付费实验**。

## 4. 七项能力与差距结论（A1）

效率 / 可靠性 / 可观测性 / 上下文干预 / 工具结果干预 / 执行流程干预 / 实验状态管理。差距清单见附件：Dev `docs/M4_ARCH_GAP.md` 与 Evaluator `docs/M4_ARCH_GAP_EVAL.md`（交叉一致，最大缺口=checkpoint/轨迹分叉/step 级状态锚点；复核 72 判 4 项分歧为待决项，A2 已定稿）。

## 5. 最小补强方案（A2，`docs/M4_ARCH_PLAN.md`）

三层干预 registry（上下文注入 → 工具结果受控替换 → 执行流程干预【生成侧短路起步；以 `docs/M4_ARCH_PLAN.md` 正式命名为准】，flag 关=磁盘零工件）、checkpoint（sha 锚校验 + **真实状态恢复四要素**，fail-closed）、trace_v2 在线产出三挂点 + step 锚、fork_runner + 配对对照、**模型替换（可插拔假模型替换点，真实模型留 P4 付费另立项）**。分歧定稿：input_sha256 用 `_history_sha` 语义；expected-state 规则形状迁给 checkpoint、落盘机不迁；墙钟主口径 `duration_seconds`；seed 透传列待验。

## 6. 实施计划（P0–P4，复核 73 三条 MINOR 已处理）

| 阶段 | 内容 | 依赖 | 验收标准 | 预计 | 主要风险 |
|---|---|---|---|---|---|
| P0 | trace_v2 在线产出 + step 锚 + **完整性缺陷修复**（三挂点 + db_sha 轻锚 + system_prompt_sha256；verification 一一对应、orphan_result、证据引用后向可达三项判据） | 无 | completeness 判据实跑 GAP 显式清零/列明（含三项新判据）；在线与离线导出 sha 对账 + **在线/离线共有字段一致性验证**；**新证据（逐 step db_sha 锚、prompt sha）独立验收** | **2.5 人日** | db_sha 逐 step 开销（P0 实测，>5%/step 降频采样并记口径） |
| P1 | 干预 registry 三层 | P0 | 三层各 ≥2 正向+≥2 负向；flag 关逐字节等价断言；「替换不改 DB」断言；**增强假模型测试矩阵**：实际工具读写、工具失败注入、多轮交互、状态恢复、干预前后行为对照（46 格固定响应等价仅作传输层回归，不再是唯一验收） | **3.5 人日** | 干预对 provider prefix-cache 的副作用（如实记录不掩盖） |
| P2 | checkpoint + 断点续跑 + **模型替换能力（假模型可插拔）** | P0 | kill 注入续跑 reward 全等（假模型）；fail-closed 三态测试；**真实状态恢复四要素实测**：Agent 消息史、UserSim 状态（对话位置/停机判定）、Env/DB（快照或重放）、执行位置（step 索引+turn 游标）；**replay 与 checkpoint 依赖顺序理顺**（replay 依赖 checkpoint 提供的状态锚，先恢复后重放）；**模型替换覆盖四类根因验证**（Oracle Context/前缀重放/工具结果替换/模型替换，真实模型替换留 P4）；marker 命名 `ckpt_pending`/`ckpt_complete` 与 expected-state 区分（M73-2） | **2.5 人日** | checkpoint 写入放大 IO（完整 DB dump 载体，隔步快照+replay 补齐缓解） |
| P3 | fork_runner + replay_runner（**归属 P3，M73-1**）+ 46 条配对对照 + **四类根因验证机制各跑通一次** | P1+P2 | 假模型配对 reward 全等复现 G4 结论；paired_keys B4 版冻结清单 | **3 人日** | 采样非确定性分叉不逐 token 可比（配对协议覆盖，标边界） |
| P4 | 真实模型语义验收 | P0–P3 全过 + 用户批 | 干预前后语义对照（**付费另行立项**，不预设额度） | 另计 | 付费；gateway seed 透传未测 |

**成本**：P0–P3 全零付费（本地开发+假模型）约 **11.5 人日**（分项 2.5/3.5/2.5/3；B0 五点补充较原估 10 人日增加 1.5 人日——P0 判据三修复 +0.5、P1 模型替换与测试矩阵扩展 +0.5、P2 DB dump 载体与 replay 对账 +0.5）；P4 付费另立项。

**待验三项（P3 内核验，A2 移交）**：① `duration_seconds` 字段定义（含/不含 judge、单 trial 口径）——**列入 P3 待验第 1 项（M73-3）**；② gateway seed 透传；③ 逐 step 锚点性能开销（P0 内先测）。

**四大风险总览**：① 逐 step 锚点开销未实测；② 干预破坏 prefix-cache（记录不掩盖）；③ seed 透传未测；④ 上游 orchestrator 子类化与「不改上游」的张力——**一期全部避开 loop 改写**。

## 7. 附件索引

`docs/ARCH_ROUTE_ADJUSTMENT_20261204.md`（用户路线调整文件原文逐字存档，本计划的对表依据）、`docs/M4_ARCH_GAP.md`（Dev 差距清单）、`docs/M4_ARCH_GAP_EVAL.md`（Evaluator 独立清单）、`docs/M4_ARCH_PLAN.md`（A2 补强方案，`a8f0d30`）、`docs/REVIEW.md` 复核 72（A1 抽验）/ 复核 73（A2 复核，3 MINOR 已在本计划处理）/ 复核 74（A3 终判）。
