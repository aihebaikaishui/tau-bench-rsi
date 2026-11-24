# Retail Agent Evolution Lab 开发计划书（V2 修订版）

> 状态：**修订版，待 Reviewer / Evaluator 独立审核**（2026-11-24 生成）。
> 原件 `docs/DEVELOPMENT_PLAN.md`（用户批准版，542 行）**一字未改，继续保留**；本文件只写变更与变更后的完整口径。
> 依据：用户 2026-11-24 启动报告 8 项决定 + 四份计划审查（`docs/reviews/`）+ `docs/REVIEW.md` PLAN-001。
> 变更来源与审批：见 `docs/PLAN_CHANGES.md` PC-001…PC-011；本文件不自行新增口径。
> 阅读方式：每节标 **【不变】** 或 **【变更】**；变更节给「改了什么 / 为什么 / 影响」。

## 变更索引

| 原章节 | 变更摘要 | 变更卡 | 审批 |
|---|---|---|---|
| §一 目标 | 补「不要求正向结果，但要求真实可信可复现」 | PC-011 | 用户 |
| §三 3.2 选型 | 模型后端定为 Bedrock GLM-5 网关；实验/团队消耗分账 | PC-008 / PC-010 | 用户 |
| §四 4.2 | 冒烟命令改为 `--task-ids` 显式指定，禁用 `--num-tasks` | PC-003 | 用户 |
| §四 4.3 | 指标改三层，结果主口径对齐官方实现 | PC-009 | 用户 |
| §四 4.4 | 离线复算改为三档可判定 | PC-009 | 用户 |
| §五 5.5 | 5pp 降为方向性期望，主结论改效应量 + 配对 CI | PC-006 | 用户 |
| §六 6.4 | 增工具执行归属二选一、单进程约束、模型后端验证 | PC-008 | 用户 |
| §七 7.2 / 7.7 | 增 judge 冻结、校准集与优化集隔离、报告口径 | PC-009 | 用户 |
| §八 8.1 | Test = retail_50；Dev 30 / Regression 16 / Holdout 18 | PC-003 / PC-007 | 用户 |
| §八 8.2 | 控制变量补齐；规模表按 PC-004 口径 | PC-004 | 用户 |
| §八 8.3 | 结果表重做（去掉单列 DB / Communication，增 CI 与成本） | PC-009 | 用户 |
| §九 目录 | 增 V2 文档、评估三档目录、Holdout 说明 | PC-011 | 用户 |
| §十 里程碑 | M0 加出口条件；M3 后端写定 | PC-007 / PC-008 | 用户 |
| §十一 开发要求 | 增成本分账、三层复算、Test/Holdout 禁用规则 | PC-009 / PC-010 | 用户 |

---

## 一、项目目标

**【变更：补一条底线】**

原文照旧：以 τ²-bench Retail 为统一实验环境，通过 A/B/C/D 四组渐进实验，研究算法设计、Agent Harness、持续进化机制对客服 Agent 能力的影响；不做模型微调、强化学习、前端开发与真实生产接入。

新增（用户 2026-11-24）：

- 核心目标不变：A/B/C/D 对照，研究三者的实际价值。
- **不要求正向结果**，但**要求真实、可信、可复现**：负结果照实报告，不得挑选、不得硬凑、不得用测试集失败轨迹做优化。

- 为什么：避免为了「好看的提升」而污染口径；负结果同样有研究价值。
- 影响：报告与验收不设「必须提升」的门槛，改为检查口径、证据链与可复现性。

## 二、参考资料

**【不变】** 原文表格 8 条链接继续有效，接口一律以 M0 锁定版本核实，禁止凭印象实现。

补充（不入外链表，属内部环境）：模型后端 = Bedrock GLM-5 本地网关 `127.0.0.1:8787`（model `zai.glm-5`，region `us-west-2`），key 走环境变量，不写入代码/文档/日志。

## 三、整体实验方案

### 3.1 四组实验

**【不变】** A Baseline / B Enhanced / C DSH / D Self-Evolving，对照关系 A↔B（算法）、B↔C（Harness）、C↔D（进化）。

**【补充】** 公平对照的技术前提（用户决定③）：

- 四组统一使用**同一模型后端**（Bedrock GLM-5 网关），Agent / User Simulator / Judge 均走该网关。
- 必须在 τ²-bench 与 DSH **两套 Runtime** 上分别验证：模型接入、工具调用兼容性、推理参数一致性；不满足公平对照就提替代模型方案，**不得静默换模型或混用后端**。
- 开发团队自身的模型消耗与客服 Agent 实验消耗**分开统计**（PC-010）。

### 3.2 技术选型

**【变更：新增/替换 3 行】**

| 模块 | V2 方案 | 变更说明 |
|---|---|---|
| 模型接入 | Bedrock GLM-5 网关（`127.0.0.1:8787`，`zai.glm-5`，`us-west-2`），Agent/User/Judge 统一 | 新增；替代「各自选模型」的隐含假设 |
| 成本记录 | 按角色分账：agent / user simulator / judge 各自 token + cost | 新增（PC-010） |
| 评估记录 | JSONL trace + `frozen.json` + 三档复算脚本 | 原「JSONL + SQLite」保留，补充冻结与复算 |

其余（Python/uv、τ²-bench Baseline、DSH SDK、MCP、BM25/Embedding、pytest、Git、Markdown 报告）**不变**。

- 为什么：单一后端才能把 A/B/C/D 差异归因到算法与 Harness；分账才能给成本收益结论。
- 影响：M0 需先验证网关可用；若不可用，按 PC-008 备选另报，不在实验中混用。

## 四、Phase 1：Baseline 复现与评测

### 4.1 开发目标

**【不变】** 直接复用 τ²-bench 原生 Agent 跑通 Retail，建立可复现基准。

### 4.2 开发任务与命令

**【变更：命令口径】**

- 拉取并锁定 commit（M0-1 记录 40 位 commit 与 sha256）。
- 冒烟 5 条必须用 **`--task-ids` 显式指定**，禁止 `--num-tasks 5`（原命令取 base 前 5 条 `0–4`，含 open issue task 4；若改 `--benchmark text` 取到 `6/8/11/13/14` 则落在 retail_50 测试集与官方 train）。
- 运行形态：默认单进程（`--workers 0`）锁定，M3 前不启用多进程（工具/DB 进程内共享约束）。

- 为什么：任务集必须可审计；冒烟不得触碰 Test/Holdout。
- 影响：任何「冒烟」结果只在显式 task_id 列表下有效；换列表即换实验，需记录。

### 4.3 统一评估指标（**三层**）

**【变更：重做指标口径，对齐官方实现】**

| 层次 | 指标 | 口径与计算 | 是否 gate 官方 Reward |
|---|---|---|---|
| 结果 | Task Success（官方 Reward） | 官方 reward；分母剔除 `INFRASTRUCTURE_ERROR`，单列 `error_trials` | 是（唯一主口径） |
| 结果 | Reward 分量 | Retail `reward_basis` = `(DB, NL_ASSERTION)` ×112、`(DB)` ×2；分量为乘积因子，不单列为 accuracy | 是（分量） |
| 结果 | `pass_hat_k` | 沿用官方 `C(s,k)/C(n,k)`，k=3；**必须绑 trials≥3**（官方实现 trial<3 直接 `raise ValueError`），开发期 1 trial 记 N/A，不写 0 | 否（稳定性诊断） |
| 过程 | Tool Execution Success | 成功工具调用 / 总工具调用（仅机械可算部分） | 否 |
| 过程 | 违规 / 虚假承诺 / 过度拒绝 | 有定义、有分母、有缺失与 uncertain 规则后才计；Judge 类标「M4 前未测」 | 否 |
| 质量 | Response Quality | LLM Judge + Rubric，记录 judge 版本与 prompt hash | 否 |

**成本记账的硬依赖（PC-010 + D-1）**：官方 `SimulationRun` 的 `reward_info` 只含 reward / db_check / env_assertions / action_checks / nl_assertions，**不含 judge 的 token 与调用信息**——所以 judge 调用级记账必须由我方 trace schema 补：每条 judge 调用记 模型 / prompt hash / tokens / 单价版本，否则成本分账不可执行。这是 **M0-4 的硬依赖**。
| 效率 | Tool Calls / Token / Latency / Cost | 按角色分账；Latency 用 simulation duration，报 **avg + P50 + P90**；P95 只在 n≥100 时报告（n=50 不给 P95） | 否 |

**明确删除**：`Communication Accuracy`（Retail 114 条 COMMUNICATE 出现 0 次，算不出来）；`DB Accuracy` 不再单列（它是 reward 乘积因子）。

- 为什么：原表把 reward 分量写成并列 accuracy、把不存在的量列为主指标，数字不可核对。
- 影响：报告主表只留 TSR + 分量 + 稳定性；其余标 diagnostic，不混算。

### 4.4 验收标准

**【变更：离线复算改三档】**

- 原生 Agent 可通过统一命令运行（显式 task_ids、单进程、后端固定）。
- 结果可从 trace 离线复算，判定分三档：
  1. **确定性评估**（DB 状态、工具回执等）：逐任务完全一致，不一致即失败；
  2. **缓存评分复算**（复用首轮 judge verdict）：差异必须为 0；
  3. **LLM Judge 重评**：只报翻转率 + judge 模型/版本/prompt hash，不作为一致证据。
- 输出 Baseline 报告与典型成功/失败案例；建立失败分类体系。
- 成本：实验侧按角色分账出表；团队侧不可测标 N/A。

## 五、Phase 2：Enhanced Agent 构建与评测

### 5.1–5.4

**【不变】** 设计目标、7 个增强模块、配置化开关、B0–B4 消融全部保留；增强模块仍须由 Baseline 真实 Bad Case 驱动，RAG/Skills 不得读取 Test/Holdout 金标。

### 5.5 预期效果

**【变更：目标降级为方向性】**

- 原文「任务成功率绝对提升 5pp 以上、违规率相对下降 30%」改为**方向性期望**，不作为验收门槛。
- 主结论表述：效应量 + 任务级配对 Bootstrap CI（10k 次、固定 seed）+ 是否与 A 组噪声下限分离 + 稳定性 + 过程指标 + 成本收益。
- 为什么：n=50 时 5pp ≈ 2.5 个任务，单比例 95% CI 半宽约 ±13.9pp，5pp 不可判定。
- 影响：M2/M6 报告不得声称「显著提升 5pp」；只能给估计值与区间。

## 六、Phase 3：DSH Agent 构建与评测

### 6.1–6.3

**【不变】** 目标、模块表、架构图保留；DSH 具体接口以锁定源码为准，不得假设 API。

### 6.4 开发任务

**【变更：新增两条硬约束】**

1. **工具执行归属二选一**，M0-2 spike 给出 go/no-go 后写进 DESIGN：
   - (a) DSH 内部执行工具、Adapter 只回文本（官方 trace 无 tool 消息，过程指标只能取自研 trace）；
   - (b) 拦截 DSH 工具执行交给 Orchestrator（需 DSH SDK 支持外部执行器的证据）。
   禁止两个 Runtime 重复执行同一业务工具。
2. **模型后端与公平性对照**：DSH 侧必须与 τ²-bench 侧使用同一网关、同一参数；给出两套 Runtime 的参数对照表（温度/top_p/max_tokens/停止条件/工具调用格式），不满足即按 PC-008 提替代方案。
3. 单进程约束：`--workers 0`；若需多进程，必须先证明进程内 MCP 与 per-task DB 路由不失效。

- 为什么：工具双执行与后端不一致会让 C 组结论无法归因。
- 影响：M3 开工前必须有 spike 结论 + 参数对照表，否则不进入实现。

### 6.5 / 6.6

**【不变】** C0/C1/C2 设计、C1 主对照；不保证 DSH 优于 Enhanced，若无提升需分析原因并保留真实结果。

## 七、Phase 4：DSH + 自动评估与持续进化

### 7.1 开发目标

**【不变】** 构建 trace 驱动的优化闭环，复用教材第 9 章实验。

### 7.2 自动评估系统

**【变更：补隔离与冻结】**

- 三层 Verifier（结果/过程/质量）不变。
- **Judge 冻结**：judge 模型、版本、prompt hash 随 run 写入 `frozen.json`；判分 verdict 落 trace。
- **校准集与优化集隔离**：Optimizer 不得看到测试任务、Holdout 金标、Judge prompt；校准集只用于验证 Verifier 本身。
- 低置信度/争议诊断进人工复核，不直接用于自动优化（原文保留）。

- 为什么：否则等于对着评分器优化，且 C/D 组可直接读 `data/` 取答案。
- 影响：M4 需要进程级隔离与工具白名单证据，写入验收。

### 7.3–7.6

**【不变】** 失败归因表、进化架构、迭代示例、D0–D3 策略与 Optimizer 权限边界全部保留。

### 7.7 进化评估

**【变更：补报告口径】**

- Learning / Transfer / Adaptation / Retention / Efficiency 保留。
- 新增：任何进化结论必须附**Holdout 结果**与**Regression 门禁结果**；Test 集不参与门禁（原文保留）。
- 3 轮迭代不变；每轮记录补丁、实验、接受/拒绝原因与成本分账。

## 八、统一实验规范

### 8.1 数据隔离（**变更：定版划分**）

上游锁定：`sierra-research/tau2-bench`，`retail/tasks.json` 最后修改 commit `01e812d1d1c4df6d8d2299bf175e482527112244`（2026-03-18），tasks.json sha256 `8e03ebce…`，n=114；`split_tasks.json` sha256 `ed0580ec…`（train 74 / test 40）；`retail_50.json` sha256 `dc7490f0…`（n=50，与 train 重叠 28、与 test 重叠 22）。

定版划分（PC-003 + PC-007）：

| 集合 | 规模 | 规则 |
|---|---|---|
| Test | 50（`retail_50.json`，FROZEN） | 封存，仅最终评估；不得用于 Prompt/Skill/Harness 优化；与官方 train 重叠 28、与官方 test 重叠 22，须在报告声明 |
| Dev | 30 | 失败分析与优化唯一来源（Smoke 5 若与 Dev 冲突，须落在 Dev 内或作其子集，M0-6 核实） |
| Regression | 16 | 回归验证与候选版本选择 |
| Holdout | 18 | 任何阶段不得用于开发/调参/优化，只在最终报告启用 |
| Smoke | 5（⊂ Dev，不独立占额） | 冒烟与成本标定，显式 `--task-ids`（`3,46,67,76,99`），禁用 `--num-tasks` |

- 合计：50 + 64 = 114；Smoke 是 Dev 的子集（`smoke_from_dev=true`），其余两两不交；**已核实定稿**（2026-11-24，Evaluator 实测），各集合 sha256 见 `data/splits/retail50/manifest.json`，唯一提交 `bc3134d`。
- 已知 issue 任务 4/5/7 保留不剔除，且**全部落在 Dev**（Test 无 issue）：Dev 分析报「含/不含 issue」两版 TSR，报告主表不单列；失败分析时人工标注，不计「模型错误」。Dev 扣掉 Smoke 5 后有效分析基数 = **25**。
- 原「优先将官方冻结 50 作测试集、从剩余任务构造开发/回归」的口径作废；`official40`（官方 test 40）manif 状态为 **`BACKUP-ALTERNATIVE`**（原计划文称 ARCHIVED-BACKUP，语义一致：备选保留、不用于实验、不删除），不用于正式评估。
- 跨语言同源任务不得作为独立未见样本（原文保留）。

### 8.2 控制变量与规模

**【变更：补齐 + 规模表规则】**

四组统一锁定：基础模型与全部推理参数（同一网关）、User Simulator 模型、Judge 模型与评估 Prompt、τ²-bench commit、任务 ID 集合与语言、业务库与政策、`max_steps` / 超时 / Token 预算、并发（`--workers 0`）、随机种子、trials、价格表版本。

- 开发阶段每任务 1 次；最终实验每任务 ≥3 次（原文保留）。
- 规模表按 PC-004 口径：主实验 / 消融 / 迭代三张表，每行「配置数 × 任务数 × trials × 模型调用次数」；**「模型调用次数」必须含 agent + user simulator + judge 三类**（只算 agent 会低估约 3 倍）；成本 = Σ(角色 token × 单价) + judge 调用，标定后乘 ≥1.3 安全系数；**per successful task 与 TSR 同时报**（分子分母可达性清楚）。
- **预算边界**：M1 预算未授权，M0 成本标定后另报；未获批不得跑 M1-2。

### 8.3 最终实验结果表

**【变更：重做表头】**

| 指标 | A | B | C | D |
|---|---|---|---|---|
| Task Success（官方 Reward，n，含/不含 issue） | 待测 | 待测 | 待测 | 待测 |
| Reward 分量（DB / NL_ASSERTION） | 待测 | 待测 | 待测 | 待测 |
| `pass_hat_k`（k=3） | 待测 | 待测 | 待测 | 待测 |
| 过程诊断（工具成功率 / 违规 / 虚假承诺 / 过度拒绝） | 待测 | 待测 | 待测 | 待测 |
| 平均工具调用数 / Token（分角色） | 待测 | 待测 | 待测 | 待测 |
| Latency avg / P50 / P90（P95 仅 n≥100） | 待测 | 待测 | 待测 | 待测 |
| 单任务成本（per scored / per successful） | 待测 | 待测 | 待测 | 待测 |

每个数字必须带：口径（retail50）、集合名、n、是否含 issue 任务、CI（任务级配对 Bootstrap 10k 次、固定 seed）。禁止编造数据。

### 8.4 进化发布门禁

**【不变】** 目标 Bad Case 改善、回归不退化、无新安全问题、不超时延/成本预算、测试通过、可审计可回滚；Test 集不作门禁。

**【补充】** 门禁不得使用 Holdout；Holdout 结果只在最终报告出现一次（防 Goodhart）。

## 九、项目目录结构

**【变更：补 4 项】**

- `docs/` 增 `DEVELOPMENT_PLAN_V2.md`（本文件）、`PLAN_CHANGES.md`、`REVIEW.md`、`EXPERIMENTS.md`、`QA.md`、`RISKS.md`、`STARTUP_REPORT.md`。
- `src/evaluation/` 下明确三档复算：确定性复算 / 缓存 verdict 重放 / judge 重评（分别脚本与测试）。
- `data/splits/` 增 `retail50/holdout.json` 与 `official40/`（ARCHIVED-BACKUP）。
- `experiments/<id>/` 必含 `trace.jsonl` 与 `frozen.json`；`trace.jsonl` 必含 judge 调用级记账（模型/prompt hash/tokens/单价版本），`frozen.json` 必含缓存 verdict 的 sha256（M1-3 缓存 0 差异的重放依据）。

其余目录树、上游引用方式（submodule 或锁定依赖）**不变**。

## 十、开发里程碑

**【变更：M0 出口与 M3 后端】**

| 里程碑 | 核心任务 | 交付物（V2 补充） |
|---|---|---|
| M0 | 调研与初始化 | 上游锁定 + 假设核实表；划分 FROZEN（含 Holdout）；Trace schema；指标口径；M0-2 不阻塞 |
| M1 | Baseline 复现 | 冒烟 + 成本标定（先标定后报批）+ 三档复算 + 失败分类 |
| M2 | Enhanced Agent | 增强模块 + B0–B4 消融 + 效应量/CI 报告 |
| M3 | DSH Agent | **后端写定 Bedrock GLM-5 + 两套 Runtime 参数对照表** + 工具执行归属结论 |
| M4 | 自动评估 | 三层 Verifier + 校准集 + judge 冻结 + 隔离证据 |
| M5 | 持续进化 | Optimizer + Release Gate + 回归/成本分账 |
| M6 | 最终实验 | 四组对照 + Holdout + 泛化/抗遗忘 + 负结果照实报告 |

M0 出口：M0-1…M0-7 验收 + Reviewer 通过 + QA 无阻塞项 + 用户确认。**M0 验收不以 M0-2 为 gate**（PC-005）。

## 十一、对 Coding Agent 的开发要求

**【变更：在原 10 条上补 4 条】**

原文 1–10 条继续有效（逐步开发、先读源码、复用原生能力、单测、保存配置与 trace、预算先批、禁止硬编码、每里程碑一次提交、兼容先最小验证、key 只走环境变量）。

新增：

11. **成本分账**：实验侧按角色记录 token/cost；团队侧不可测标 N/A，不许估造（PC-010）。
12. **复算三档**：确定性分量逐任务全等；缓存 verdict 差异 0；judge 重评只报翻转率与版本（PC-009）。
13. **Test / Holdout 禁用**：不得用其金标或失败轨迹做优化；Optimizer 不得读取 `data/` 金标；违规即废弃该轮结果。
14. **后端一致性**：两套 Runtime 必须同网关同参数；发现差异先停下报批，不得静默适配。

## 十二、当前执行任务

**【变更：更新为 2026-11-24 状态】**

只执行 M0 与 M1。当前：

1. M0-3a 环境与 M0-1 上游锁定（关键路径起点）。
2. M0-6 划分定版：Test 50 FROZEN、Dev 30 / Regression 16 / Holdout 18、Smoke 5 显式 task_ids；Evaluator 核实可行性并重建，产物入库。
3. M0-4 Trace schema（含分角色 token/cost；**必须补 judge 调用级记账**，官方 `reward_info` 不含；`frozen.json` 记缓存 sha256）。
4. M0-5a 指标口径（三层，删除 COMMUNICATION/DB Accuracy 单列）。
5. M0-2 DSH spike（不阻塞 M0；预算上限 ¥20）。
6. 本 V2 待 Reviewer / Evaluator 独立审核。

M1 在 M0 验收 + 成本标定报批后开始；未获批不跑正式实验。

---

## 附录 A 待审核问题（交给 Reviewer / Evaluator 独立判断）

1. Dev 30 / Regression 16 / Holdout 18 与 Smoke 5 的 ID 关系是否可行（64 = 30+16+18，Smoke 是否必须 ⊂ Dev）。
2. Holdout 18 的统计功效与「只在最终报告启用一次」的规则是否写清。
3. 三层指标中，过程层哪些可机械计算、哪些必须等 M4 judge（避免 M1 报出不可复现数字）。
4. Bedrock GLM-5 网关对两套 Runtime 的工具调用格式是否等价，是否需要 adapter 规范化（M0-2/M3 前给证据）。
5. 离线复算三档的判定阈值是否够严（尤其缓存 verdict 的 0 差异如何证明）。
