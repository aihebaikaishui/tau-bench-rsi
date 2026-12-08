# EVL-0 代码资产盘点（Dev · 代码节，2026-12-08）

- 分支：`feat/evl-v1` @ 自 `feat/M0-4` `3870ec8` 拉出；M4 全部历史只读。
- 计划书归档：`docs/EVL_DEVELOPMENT_PLAN.md`（逐字，426 行，md5 `dbd16d2a083458207b7e8167f2bbf9c0`，sha256 前缀 `9b3373a1…`）。
- 本节按计划 §2.2 分类表逐资产盘点；`437 tests green` 不作为 EVL 可靠性证明（§2.2 明文）。

## 1. 冻结为 P0 对照基线（原算法/配置不动，仅外层适配）

| 资产 | 位置（commit `3870ec8`） | 冻结口径 | 外层适配点 |
|---|---|---|---|
| M4 九维 EV2 | `src/retail_lab/m4_evaluator/`（deterministic/fusion/judge/metrics/schema，~960 行） | 评测算法、rubric v2、`check_budget`/门禁分类、四值语义全冻结；**P0 组唯一来源**（§3.4：冻结 EV2 原实现） | 适配仅允许：输入装载（Trace→消息记录映射）、结果包装进新版统一报告；**禁止**改 verdict 语义/阈值/rubric 文本 |
| P0-new 候选映射（若引擎差异大，§3.4） | 同上 | 未定案：固定维度/子判据**预注册映射**接入新引擎，不回改 P0 | 映射表在 EVL-1 设计定案 |

## 2. 经审查复用（记录复用点与差异面）

| 资产 | 位置 | 复用点 | 差异面/差异风险 |
|---|---|---|---|
| 确定性规则层 | `m4_evaluator/deterministic.py` | 证据链方法学（回执→写对象链、确认顺序、Error 前缀防线）可直接进入 Domain Adapter | **Retail 硬编码**：AUTH_TOOLS/WRITE_TOOLS 工具名集合、身份核验政策语义、`_has_confirmation` 习语表——全部属 Retail 适配器内容，不进通用核心 |
| LLM Judge 层 | `m4_evaluator/judge.py` | 工程契约可直接复用：无效证据引用拒收、关键词单判拒收、rubric/prompt 版本化、**MajorityJudgeLayer k 票**（全票留档/严格多数/平局 UNKNOWN/拒收单列） | rubric 维度文本（D1–D9 Retail 味）属适配器；k 票成本 ×k 须进 EVL 预算；`invalid_citation` 门与计划 §3.6「证据校验查对应关系」一致但更浅——EVL 需扩展**结论-证据对应性**校验（差异点，EVL-1 新建） |
| 证据校验 | `m4_evaluator/judge.py`（gate）+ `check_trace_completeness.py` | 引用有效性机械校验模式（0 无效引用已实证两臂） | EVL 要求更强（§3.6：引用存在 + 结论对应），需新增强校验模块 |
| Trace v1/v2 + 官方 reward 接口 | `trace.py`/`trace_v2.py`/`orch_adapter.py::P4Orchestrator`（`_finalize` 官方 SimulationRun） | 输入接口与完整性判据（7 类记录、联合校验 J1–J5、run 级隔离、污染排除）整体复用 | 不改写历史轨迹；官方 reward 只读引用；D7 双口径差异在 EVL 报告须显式声明（金标按轨迹语义评） |
| 预算/成本纪律 | `budget.py`（调用前 ≥ 拒发三路同账）+ `pairing.py`（`_history_sha` 配对） | 逐调用记账、preflight 台账、配对协议原样复用 | 按计划 §5.1 加**分用途**记账（Agent 执行/提取/检查 Judge/标注/重试作废/开发）——现台账无用途维度，需扩展字段（兼容追加） |
| Checkpoint/Fork | `sim_runtime.py` + `orch_adapter.py` | 保留不扩展；EVL 不做根因干预（§2.2：不扩展根因干预能力） | #6 官方 reward 接 fork 继续挂账不补强 |

## 3. 冻结暂停开发（隔离声明，不设 EVL 依赖）

- `src/retail_lab/m4_attributor/`（事件索引/30 类编码/输出协议）——**冻结**；注意其 `build_from_package` 等通用件**不被 EVL 依赖**（EVL 不做归因）。
- `src/retail_lab/m4_validator/`（四态判定/G0-G1-G2）——**冻结暂停**；两项已知判定风险（零效应判 Supported 边界、负控无特异性）不在本阶段修。
- `src/retail_lab/m4_failurebank/`——**只读保留**（hash 链实测 52 案例+6 簇通过）；既有归因/分类**不作为新验收真值**（§2.2）。
- `agents/interventions.py` 等干预层——EVL 不用于改 Agent 行为（计划边界：不修改 Agent 正式 Prompt/Harness）。

## 4. 核心-适配器解耦初判（EVL-1 输入）

**可通用核心候选**（无 Retail 语义，可直接进 `evl_core`）：
- `m4_evaluator/schema.py`：四值 verdict（PASS/FAIL/UNKNOWN/N/A）、S0/S1/S2、子判据聚合规则——与计划 §3.6 判定语义逐条对齐；
- Judge 门（无效引用/关键词拒收/版本化/k 票）——引擎无关；
- 证据校验/融合骨架（客观优先、冲突转复核、UNKNOWN 不被忽略）；
- Trace 接口（完整性判据、事件索引构造器）、预算/配对纪律、判据脚本。

**Retail 适配器内容**（必须剥离）：
- 工具名集合（AUTH/WRITE_TOOLS）、身份核验/确认政策语义、rubric 维度文本、`_has_confirmation` 习语、policy.md 引用；
- τ² 专有：orchestrator/官方 Evaluator 接线、`db_canon`、RetailDB 约定。

**解耦风险**：m4_evaluator 的确定性层与 fusion 把「通用判定骨架」与「Retail 规则」写在同模块——EVL-1 提取时按**类/函数级搬迁 + 适配器注入工具语义**（不复制粘贴漂移），P0 冻结副本保持原文件不动。

## 5. 隔离检查实测（2026-12-08，零付费）

- Test50/Holdout18 冻结断言：`tests/test_m4_4_failurebank.py` + `tests/test_m4_0_gates.py` **15 passed**（冻结拒入/污染排除/run 隔离全过）；
- M4 产物只读抽查：Failure Bank hash 链 `52 cases / 6 clusters` 校验通过；`m2-4-b4`（4522 条，`8b9e6501…`）与 `m2-5-b4-rollout`（1383 条，`762e0387…`）trace_sha256 与冻结账逐位一致——**历史未被改写**。

## 6. 复用/新建初步清单（EVL-1 输入，非定案）

- 直接复用：Judge 契约与 k 票、schema 四值、融合骨架、Trace 判据、预算/配对、P4Orchestrator 链路（只读）。
- 适配迁移：确定性规则→Domain Adapter（Retail 首个实现）；P0 九维→外层适配装载。
- 新建（计划 §3 明确要求）：动态约束生成 `extract_constraints`、统一检查引擎 `check_constraints`、结论-证据对应性校验、结果评测器四指标 `evaluate_outcome`、`aggregate_metrics`/`compare_versions`、Coding 领域适配器（轻量）。
