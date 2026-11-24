# Retail Agent Evolution Lab 开发计划书（V2 修订版）

> 状态：**修订版，待 Reviewer / Evaluator 独立审核**（2026-11-24 生成）。
> 原件 `docs/DEVELOPMENT_PLAN.md`（用户批准版，542 行）**一字未改，继续保留**；本文件只写变更与变更后的完整口径。
> 依据：用户 2026-11-24 启动报告 8 项决定 + 四份计划审查（`docs/reviews/`）+ `docs/REVIEW.md` PLAN-001。
> 变更来源与审批：见 `docs/PLAN_CHANGES.md` PC-001…PC-011；本文件不自行新增口径。
> 阅读方式：每节标 **【不变】** 或 **【变更】**；变更节给「改了什么 / 为什么 / 影响」。

## 变更索引

| 原章节 | 变更摘要 | 变更卡 | 审批 |
|---|---|---|---|
| §一 目标 | 补「不要求正向结果，但要求真实可信可复现」 | 用户 2026-11-24 启动报告决定（无对应 PC） | 用户 |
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
| §八 8.5 | 新增：judge 溯源、统计参数、成本算式、M1 可算清单、Holdout tripwire | PC-009 / PC-010 | Chief 指派 + V2-Evaluator B1–B3 / M1–M5 |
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

**命令模板（必须照抄，V2-Reviewer M1）**：

```bash
# 冒烟（5 条显式 task_ids，全部来自 Dev，不在 retail_50 冻结子集内 → 必须 benchmark none）
# 按 ADR-0007 / PC-015：要落 trace 的 run（含 M1-1 冒烟）一律走单入口脚本
uv run python scripts/run_trace.py \
  --benchmark none --domain retail --language en \
  --task-ids 3 46 67 76 99 \
  --seed 20261124 --workers 0 \
  --user-llm <网关模型名> --agent-llm <网关模型名>

# Test（完整 50 条；retail_50 冻结子集）
# 按 PC-015：正式 run 必须走单入口脚本，禁止 tau2 run --benchmark text 直接产 trace
uv run python scripts/run_trace.py \
  --benchmark text --domain retail --language en \
  --seed 20261124 --workers 0 \
  --user-llm <网关模型名> --agent-llm <网关模型名>
```

- **入口唯一（PC-015 / ADR-0007）**：**模板里不存在 `tau2 run`**——凡产出 trace、进报告或冻结的 run（**含 M1-1 的 5 条冒烟**），一律经 `scripts/run_trace.py`。`tau2 run --benchmark none` 只保留给「不动账的连通性/参数探索」，其输出不得进 `experiments/`（ADR-0007 影响段）。理由：`tau2 run --benchmark text` 在 released 模式下把 `--workers 0` 提升为 1 个 worker **进程**，judge 调用落在子进程里、无法回落到父进程的 trace 记账，`judge_call` 与 judge token/cost 会丢失（M0-4 复审 MAJOR-2）。因此**凡进报告或冻结的数字，必须由 `scripts/run_trace.py`（in-process 直调 `run_simulation`）产出**；冒烟仍可用 `tau2 run --benchmark none` 做连通性验证。

- **`--domain retail --language en` 必须显式写**（Reviewer PLAN-004 实测，`tau2 run --benchmark text --dry-run --json` exit 0）：`--benchmark text` 不给 domain/language 会选中**全部已发布语言**（`src/tau2/runner/presets.py:62-64`），即 **6 语言（en/es/pt/hi/zh/ko）× 3 domain（airline/retail/telecom）= 18 个 cell、900 个槽位**（`data/tau2/benchmarks/text.json` 的 `cells`=18），不是 50 条。此处数字直接进 M1-2 规模与成本估算，不得写错。

- **模式口径写死**：冒烟用 `--benchmark none`；Test 用 `--benchmark text`。`--benchmark text` 下 `--task-ids` 必须 ⊂ 冻结子集，否则报 `Requested task IDs are outside the frozen subset; use --benchmark none for custom tasks`（`src/tau2/runner/presets.py:288-294`）。冒烟 5 条不在 retail_50 内，**套 text 必失败**。
- **两种模式默认 User Simulator 不同**（custom 默认 `gpt-4.1-2025-04-14`，released 默认 `gpt-5.5`），所以命令**必须显式 `--user-llm`**，并把该参数记入 §8.2 控制变量；漏写即不可比。
- **`--workers 0` 语义**：released（`--benchmark text`）下 0 会被提升为 1 个 worker 进程；只有 custom（`--benchmark none`）才是真正 in-process（`src/tau2/runner/cli.py:284-296`）。报告里必须写明该 run 用的是哪种形态。
- 禁止 `--num-tasks 5`（会取到 Test / 含 issue 任务）。

- 为什么：任务集必须可审计；冒烟不得触碰 Test/Holdout。
- 影响：任何「冒烟」结果只在显式 task_id 列表下有效；换列表即换实验，需记录。

### 4.3 统一评估指标（**三层**）

**【变更：重做指标口径，对齐官方实现】**

| 层次 | 指标 | 口径与计算 | 是否 gate 官方 Reward |
|---|---|---|---|
| 结果 | Task Success（官方 Reward） | 官方 reward；分母剔除 `INFRASTRUCTURE_ERROR`，单列 `error_trials` | 是（唯一主口径） |
| 结果 | Reward 分量（**DB / NL 分列**） | Retail `reward_basis` = `(DB, NL_ASSERTION)` ×112、`(DB)` ×2；**DB 是确定性分量、NL_ASSERTION 走 LLM judge**，两者必须分列；分量为乘积因子，不单列为 accuracy | 是（分量） |
| 结果 | `pass_hat_k` | 沿用官方 `C(s,k)/C(n,k)`，k=3；**必须绑 trials≥3**（官方实现 trial<3 直接 `raise ValueError`），开发期 1 trial 记 N/A，不写 0 | 否（稳定性诊断） |
| 过程 | Tool Execution Success | 成功工具调用 / 总工具调用（仅机械可算部分） | 否 |
| 过程 | 违规 / 虚假承诺 / 过度拒绝 | 有定义、有分母、有缺失与 uncertain 规则后才计；Judge 类标「M4 前未测」 | 否 |
| 质量 | Response Quality | LLM Judge + Rubric，记录 judge 版本与 prompt hash | 否 |
| 效率 | Tool Calls / Token / Latency / Cost | 按角色分账；Latency 用 simulation duration，报 **avg + P50 + P90**（`numpy.percentile` 线性插值，写进表注）；P95 只在 n≥100 时报告（n=50 不给 P95）；**n<100 一律写「样本不足，未报」，不写「近似」也不省略** | 否 |

**成本记账的硬依赖（PC-010）**：官方 `SimulationRun` 的 `reward_info` 只含 reward / db_check / env_assertions / action_checks / nl_assertions，**不含 judge 的 token 与调用信息**，且官方 `get_cost` 只汇总 agent + user 两侧（`src/tau2/utils/llm_utils.py:778`）。所以 judge 调用级记账必须由我方 trace schema 补：每条 judge 调用记 模型 / prompt hash / tokens / 单价版本，否则成本分账不可执行。这是 **M0-4 的硬依赖**。

**明确删除**：`Communication Accuracy`（Retail 114 条 COMMUNICATE 出现 0 次，算不出来）；`DB Accuracy` 不再单列（它是 reward 乘积因子）。

- 为什么：原表把 reward 分量写成并列 accuracy、把不存在的量列为主指标，数字不可核对。
- 影响：报告主表只留 TSR + 分量 + 稳定性；其余标 diagnostic，不混算。

### 4.3.1 judge 溯源与自我偏好（**BLOCKER B1**）

**事实（V2-Reviewer 2026-11-24 校正，已对照 `main@768f3d8` 源码）**：Retail 112/114 条 `reward_basis` 含 `NL_ASSERTION`，其判定走 LLM（`src/tau2/evaluator/evaluator_nl_assertions.py:118-121`）。上游默认 **NL-assertion judge 是 `gpt-5.4-mini-2026-03-17`、`reasoning_effort=low`**（`src/tau2/config.py:49-50`）；`gpt-4.1-2025-04-14` 是 **agent/user 默认**（`config.py:30-31`；:28-29 是 `AGENT_IMPLEMENTATION`/`USER_IMPLEMENTATION`），别混。该版本**没有** `TAU2_NL_ASSERTIONS_LLM` 之类的环境变量（全仓 grep 为空），**换判分模型只能 patch 上游 `config.py` 或运行时覆盖模块全局**；本项目采用后者（PC-014：patch 会让上游工作树变脏，`ensure_locked` 门禁直接拒跑）。**所以「TSR」不是纯确定性量**。

**写死规则**：

1. `frozen.json` 必须有 `judge` 块：`provider` / `model` / `version`（或可 pin 的 revision）/ `temperature` / `reasoning_effort` / `prompt_sha256` / `is_upstream_default`。用 GLM-5 当 judge 属**非上游默认**：按 PC-014 用**运行时覆盖** `tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS(_ARGS)`，**不打文件 patch**（保持工作树干净，门禁不放宽）；`frozen.json` 记**实际生效值** + `is_upstream_default=false` + 覆盖代码位置（模块/行/注入点）；无 patch 故不需要 patch sha256。缺任一项该 run 不可复核，不进主表。
2. 结果表把 **DB 分量（确定性）与 NL_ASSERTION 分量（judge）分列**；TSR 的离线复算必须依赖**缓存 verdict**（见 §4.4 档②），不允许重跑 judge 后声称「复算一致」。
3. **换 judge 即换口径**：judge 不是上游默认值时，不得声称与上游公开榜单（或任何引用上游数字的对比）可比；只能与本项目内同 judge 的 run 横比。
4. **自我偏好风险**：本计划让 judge 与 agent 同为 Bedrock GLM-5（§3.2），LLM-as-judge 存在对同族模型的自我偏好。报告必须显式标注该风险，并至少做一次**敏感性检查**：在 Dev 上抽子集换用另一后端判分，报翻转率与 TSR 差值，作为附录，不替换主口径。**边界（评审补）**：该检查属**独立诊断**，只做一次、单独报批、不进主结果、不参与任何组间比较，也不得据此改判分口径；与 PC-008「两套 Runtime 不得混用后端」不冲突（后者约束正式 run，前者只约束诊断）。
5. judge 校准集**只能用 Dev（30 条）**构造，禁止使用 Test / Holdout 的任何金标或轨迹。

### 4.4 验收标准

**【变更：离线复算改三档】**

- 原生 Agent 可通过统一命令运行（显式 task_ids、单进程、后端固定）。
- 结果可从 trace 离线复算，判定分三档：
  1. **确定性评估**（**只含 DB 分量 + action/env 断言**，`action_checks` 仅诊断、不 gate）：逐任务全等；DB 快照先做规范化（canonical JSON：键排序、数值统一格式）再比，浮点统一 `1e-6` 容差（与官方 `is_successful` 一致）。**完整 `reward` 的比对属于档②**（NL 分量依赖 judge），档①不得声称「reward 差异=0」；
  2. **缓存评分复算**（复用首轮 judge verdict）：差异必须为 0。cache key = `run_id`(或 `trace_sha256`) × `task_id` × `trial` × `assertion_index`(或断言文本 sha256) × judge 三元组 × `prompt_sha256`（缺 `assertion_index` 无法定位一题多断言；缺 run 作用域会跨配置命中造假 0 差异，见 RISKS R15），并校验 cache 文件 sha256；空缓存不得算「0 差异」，记 `cache_missing` 单列；重放时离线、只读缓存；
  3. **LLM Judge 重评**：只报翻转率 + judge 模型/版本/prompt hash，不作为一致证据；翻转率**分母按 assertion 数**（不按任务数），并分方向（对→错 / 错→对）。
- judge 差异校准：在 Dev 上构造校准集量化 judge 影响（报 flip rate），结论只作诊断。
- 输出 Baseline 报告与典型成功/失败案例；建立失败分类体系。
- 成本：实验侧按角色分账出表；团队侧不可测标 N/A。

## 五、Phase 2：Enhanced Agent 构建与评测

### 5.1–5.4

**【不变】** 设计目标、7 个增强模块、配置化开关、B0–B4 消融全部保留；增强模块仍须由 Baseline 真实 Bad Case 驱动，RAG/Skills 不得读取 Test/Holdout 金标。

### 5.5 预期效果

**【变更：目标降级为方向性】**

- 原文「任务成功率绝对提升 5pp 以上、违规率相对下降 30%」改为**方向性期望**，不作为验收门槛。
- 主结论表述：效应量 + 任务级配对 Bootstrap CI（10,000 次、seed=`20261124`）+ 是否与 A 组噪声下限分离 + 稳定性 + 过程指标 + 成本收益。
- 为什么：n=50 时 5pp ≈ 2.5 个任务；p=.5 的单比例 **Wilson** 95% CI 半宽约 **±13.4pp**（正态近似给 13.9，统一按 Wilson 报并注明方法）；5pp 不可判定。统计参数详见 §8.5。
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
4. **DSH profile 隔离（2026-11-24 补，STARTUP_REPORT P0-4 关闭条件）**：Agent 侧不可读 `data/`（金标、Test/Holdout 不得出现在其可见路径）；工具白名单（允许调用的 MCP 工具列表）必须写入 trace，可逐 run 复核。缺证据不进 C 组。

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
- 影响：**M3** 需要进程级隔离与工具白名单证据，写入验收（原写 M4，2026-11-24 更正；判断点应在 C 组开工前，不是等自动评估阶段）。
- **硬约束（2026-11-24 补，关闭 STARTUP_REPORT P0-4）**：DSH profile 必须做到 **Agent 侧不可读 `data/`**（工作目录只挂载代码与运行产物，金标与 Test/Holdout 不在可见路径），且**工具白名单写入 trace**；两项都有实测证据才允许 C 组开跑。

### 7.3–7.6

**【不变】** 失败归因表、进化架构、迭代示例、D0–D3 策略与 Optimizer 权限边界全部保留。

### 7.7 进化评估

**【变更：补报告口径】**

- Learning / Transfer / Adaptation / Retention / Efficiency 保留。
- 新增：进化结论必须附 **Regression 门禁结果**；**Holdout 按「预注册 tripwire」使用，不是第二主口径**（见 §8.5）：n=18 的 Wilson 95% CI 约 ±21pp、配对 MDE ≈29.5pp，撑不起「泛化/保持/提升」这类结论。结论句式只允许「Holdout 未发现退化」；阈值 X 在 M5 Release Gate 前写死并预注册，事后不得调。
- **越线后果写死**：Holdout 越线只记负结果并在报告中列出，**不改变已发布的版本**、不触发自动回滚；**M6 验收不以 Holdout 为门**（门是 Regression + 官方 Test）。
- Test 集不参与门禁（原文保留）；Test 与 Holdout 的金标、失败轨迹都不得进入任何优化环节。
- 3 轮迭代不变；每轮记录补丁、实验、接受/拒绝原因与成本分账。

## 八、统一实验规范

### 8.1 数据隔离（**变更：定版划分**）

上游锁定：`sierra-research/tau2-bench`，`retail/tasks.json` 最后修改 commit `01e812d1d1c4df6d8d2299bf175e482527112244`（2026-03-18），tasks.json sha256 `8e03ebce…`，n=114；`split_tasks.json` sha256 `ed0580ec…`（train 74 / test 40）；`retail_50.json` sha256 `dc7490f0…`（n=50，与 train 重叠 28、与 test 重叠 22）。

定版划分（PC-003 + PC-007）：

| 集合 | 规模 | 规则 |
|---|---|---|
| Test | 50（`retail_50.json`，FROZEN） | 封存，仅最终评估；不得用于 Prompt/Skill/Harness 优化；与官方 train 重叠 28、与官方 test 重叠 22，须在报告声明 |
| Dev | 30 | 失败分析与优化唯一来源；**Smoke 5 是其子集，不另占额**（已核实，`bc3134d`） |
| Regression | 16 | 回归验证与候选版本选择 |
| Holdout | 18 | 任何阶段不得用于开发/调参/优化，只在最终报告启用 |
| Smoke | 5（⊂ Dev，不独立占额） | 冒烟与成本标定，显式 `--task-ids 3 46 67 76 99`（CLI 为 `nargs="+"`，**空格分隔**，逗号会被当成一个 ID），禁用 `--num-tasks` |

- 合计：50 + 64 = 114；Smoke 是 Dev 的子集（`smoke_from_dev=true`），其余两两不交；**已核实定稿**（2026-11-24，Evaluator 实测），各集合 sha256 见 `data/splits/retail50/manifest.json`；划分创建于 `bc3134d`，`smoke.json` 的 `status` 字段由 `8138257` 补（该次使 smoke sha 变为 `ec1fc9aa…`，其余四份逐字节不变）。
- 已知 issue 任务 4/5/7 保留不剔除，且**全部落在 Dev；Test 内无已知 issue**，因此**不设「含/不含 issue 的 TSR」两套分母**（retail50 下是空转）。口径定稿：Dev 报告 TSR 分母 = **30**；失败分析基数 = **22**（30 − Smoke 5 − issue 3，人工标注 4/5/7、不计「模型错误」）；另报剔 issue 的敏感性表，分母 **27**；任何分母变化必须在报告中声明。
- 原「优先将官方冻结 50 作测试集、从剩余任务构造开发/回归」的口径作废；`official40`（官方 test 40）manifest 状态为 **`BACKUP-ALTERNATIVE`**（原计划文称 ARCHIVED-BACKUP，语义一致：备选保留、不用于实验、不删除），不用于正式评估。
- 跨语言同源任务不得作为独立未见样本（原文保留）。

### 8.2 控制变量与规模

**【变更：补齐 + 规模表规则】**

四组统一锁定：基础模型与全部推理参数（同一网关）、User Simulator 模型、Judge 模型与评估 Prompt、τ²-bench commit、任务 ID 集合与语言、业务库与政策、`max_steps` / 超时 / Token 预算、并发（`--workers 0`）、随机种子、trials、价格表版本。

**上游默认 → 本实验取值（M0-1 实测，`docs/M0-UPSTREAM.md` §7.2；改任何一项都要写进 `frozen.json`）**：

| 参数 | 上游默认 | 本实验取值 | 依据 |
|---|---|---|---|
| `seed` | **300** | `20261124` | 固定可复现；42 只是 retail_50 抽样种子，不是 run 种子 |
| `max_steps` | 200 | 200（沿用） | `config.py:4`；改动单独记录 |
| `max_errors` | 10 | 10（沿用） | `config.py:5` |
| `max_concurrency` | 3 | 3（沿用；受网关并发限制可下调并记录） | `config.py:9` |
| `workers` | 0 | 0 | 进程内 MCP/DB 约束 |
| `language` | en | en | `zh` 等会替换 DB/任务内容，不可跨语言比 reward |
| `agent-llm` | `gpt-4.1-2025-04-14` | GLM-5 网关 | 用户批准的模型后端 |
| `user-llm` | `gpt-4.1-2025-04-14` | GLM-5 网关（**必须显式传**） | 两 benchmark 模式默认值不同 |
| communicate judge | `gpt-5.5` + `reasoning_effort: low` | **一次都不会调用**（Retail 114 条 `reward_basis` 均不含 COMMUNICATE） | `src/tau2/evaluator/evaluator.py:216-222` 仅当 `COMMUNICATE ∈ reward_basis` 才调 `CommEvaluator`；因此 **cost = 0、`communicate_checks = null`**，不得计入成本 |
| `review_model` | `claude-opus-4-5` | 不启用 | 仅上游人工复核用 |
| NL-assertion judge | `gpt-5.4-mini-2026-03-17` + `reasoning_effort: low` | GLM-5（**运行时覆盖**，记生效值 + 注入点，PC-014） | §4.3.1 |
| `num_trials` | 1 | 开发 1 / 最终 ≥3 | §8.2 正文 |

**逐项写死（缺一项即不可复核，V2-Evaluator M4）**：

| 控制项 | 数值 / 规则 |
|---|---|
| 基础模型 | Bedrock GLM-5 网关 `zai.glm-5`，`us-west-2`，`127.0.0.1:8787`；网关返回的 revision 若可 pin 则写 revision，不可 pin 标注「浮动」 |
| 推理参数 | temperature / top_p / max_tokens / 停止条件 全部写入 `frozen.json`，四组一致 |
| User Simulator | 模型 + 推理参数 + 其 prompt sha256，与 agent 分开记录 |
| Judge | provider / model / version / temperature（默认 0）/ prompt sha256 / 是否偏离上游默认（见 §4.3.1） |
| `max_steps` 与超时 | 写具体整数（M0-1 以锁定 commit 的默认值为基线，改则记录理由） |
| 每 trial 种子 | 列表写死，主实验 seed=`20261124`；同 run 内每任务每 trial 独立记录 |
| 价格表 | **`configs/pricing.yaml`** 的版本号 + 生效日期 + 单价（输入/输出分列），随 `frozen.json` 冻结；PC-012 |
| 运行模式 | 冒烟 `--benchmark none`；Test `--benchmark text`（见 §4.2）；**同一次比较内不得混用** |
| `--user-llm` | 必须显式指定（两模式默认值不同：custom `gpt-4.1-2025-04-14` / released `gpt-5.5`）；写入 `frozen.json` |
| `--workers` | `0`；released 下等价 1 个 worker 进程、custom 为 in-process，报告需注明 |
| 工具重试 | 最大重试次数与退避策略写死；重试计入 tool calls |
| `error_trials` | 定义：`INFRASTRUCTURE_ERROR`（网关/超时/环境崩溃，非模型决策）→ 单列、不计入 TSR 分母；模型自身放弃/拒答**算失败**，不算 error |
| `k` 与 trials | `pass_hat_k` 的 k=3 必须配每任务 trials≥3；trials<3 记 N/A，不写 0 |

- 开发阶段每任务 1 次；最终实验每任务 ≥3 次（原文保留）。
- 规模表按 PC-004 口径：主实验 / 消融 / 迭代三张表，每行「配置数 × 任务数 × trials × 模型调用次数」；**「模型调用次数」必须含 agent + user simulator + judge 三类**（只算 agent 会低估约 3 倍）；成本 = Σ(角色 token × 单价) + judge 调用，标定后乘 ≥1.3 安全系数；**per successful task 与 TSR 同时报**（分子分母可达性清楚）。
- **预算边界**：M1 预算未授权，M0 成本标定后另报；未获批不得跑 M1-2。

### 8.3 最终实验结果表

**【变更：重做表头】**

| 指标 | A | B | C | D |
|---|---|---|---|---|
| Test TSR（n=50）+ Wilson 95% CI | 待测 | 待测 | 待测 | 待测 |
| Reward 分量：DB（确定性）/ NL_ASSERTION（judge）**分列** | 待测 | 待测 | 待测 | 待测 |
| `pass_hat_k`（k=3，trials≥3） | 待测 | 待测 | 待测 | 待测 |
| `error_trials`（单列，不入分母） | 待测 | 待测 | 待测 | 待测 |
| **Regression 16** 门禁 TSR | 待测 | 待测 | 待测 | 待测 |
| **Holdout 18** TSR（tripwire 用，只写「未发现退化」） | 待测 | 待测 | 待测 | 待测 |
| 配对比较（vs A）：Δpp + Bootstrap CI + discordant (b,c) | 待测 | 待测 | 待测 | 待测 |
| judge 翻转率（重评子集，含 judge 版本） | 待测 | 待测 | 待测 | 待测 |
| 过程诊断（工具成功率等 M1 可机械算项） | 待测 | 待测 | 待测 | 待测 |
| 平均工具调用数 / avg turns / Token（分角色） | 待测 | 待测 | 待测 | 待测 |
| Latency avg / P50 / P90（P95 仅 n≥100，n<100 写「样本不足，未报」；线性插值） | 待测 | 待测 | 待测 | 待测 |
| 成本：per scored task / per successful task | 待测 | 待测 | 待测 | 待测 |

每个数字必须带：口径（retail50）、集合名、n、CI 方法（Wilson 或任务级配对 Bootstrap 10k 次、seed=`20261124`）、judge 三元组摘要。禁止编造数据；`successes=0` 时 per-success 记 **N/A**，不记 0 或 ∞。

### 8.4 进化发布门禁

**【不变】** 目标 Bad Case 改善、回归不退化、无新安全问题、不超时延/成本预算、测试通过、可审计可回滚；Test 集不作门禁。

**【补充】** 门禁不得使用 Holdout；Holdout 结果只在最终报告出现一次（防 Goodhart）。

### 8.5 统计、成本与「M1 到底能算什么」

**【新增：按 V2-Evaluator B1–B3 / M1–M5 收口】**

#### 8.5.1 统计参数（写死）

| 项 | 值 |
|---|---|
| 主口径 | 官方 Reward（TSR），Test n=50 |
| 单比例区间 | **Wilson 95%**；p=.5 时半宽 **±13.4pp**（正态近似 13.9 仅作注，不采用） |
| 配对单位 | **`task_id`**；trials 嵌套在任务内，**禁止按轨迹重采样** |
| Bootstrap | 10,000 次，seed=`20261124`，配对重采样任务 |
| 配对报告 | 同时报 discordant 对 `(b, c)` 与 `b − c`，不只报 Δ |
| 最小可检测效应 MDE | 配对 MDE ≈ **12.5–21.7pp**（discordance 0.1–0.3）；5pp@80% 需 **314–942** 任务 → 不可判 |
| 多重比较 | A/B/C/D 共 **6 个两两比较**：必须**预注册主比较**；其余标为探索性，或做 Holm/BH 校正，不得挑选最优者当结论。**A vs D 只是总效应**，不能单独支撑 §3.1 的链式归因：如要归因，需预注册链式比较 **A vs B（增强）/ B vs C（Harness）/ C vs D（进化）**，并对这一组做 Holm 校正后报；不做链式检验时，报告只能写「A 与 D 的总差异」，不得写「X 模块贡献 Y」 |
| Holdout | n=18：Wilson ±21.0pp、配对 MDE ≈29.5pp → **只能 tripwire**（预注册阈值，M5 前写死），结论句式限「未发现退化」 |

#### 8.5.2 成本算式（BLOCKER B3）

```text
cost_total      = Σ_{roles = agent + user} (tokens_in × price_in + tokens_out × price_out) + judge_cost
judge_cost      = Σ_judge_calls (tokens_in × price_in + tokens_out × price_out)
per_scored      = cost_total / scored_tasks        # scored = 成功 + 失败（不含 error_trials）
per_success     = cost_total / successes
```

- 官方 `get_cost` 只覆盖 agent + user 两侧（`src/tau2/utils/llm_utils.py:778`），**不得直接当总成本**；judge 成本由我方 trace 补录。
- 求和口径：`Σ_roles` 中 **roles 只含 agent + user**，judge 单独一项，**禁止把 judge 同时算进 roles 再另加一次**（会重复计数）。
- 价格表版本 + 生效日期随 `frozen.json` 冻结。
- 单任务成本与 per-success 的 CI：**任务级配对 Bootstrap 同时重算分子与分母**（不是对已有比率再重采样）。
- `successes = 0` → per-success 记 **N/A**；`scored_tasks = 0` → per-scored 记 N/A。不得记 0 或 ∞。

#### 8.5.3 M1 可机械计算的指标清单（V2-Evaluator M2）

| 类别 | 指标 | M1 能否计算 |
|---|---|---|
| 可机械算 | 官方 reward 的 DB 分量（逐任务，`1e-6` 容差） | ✅ |
| 可机械算 | tool calls（数、成功/失败按工具回执） | ✅ |
| 可机械算 | 分角色 token（agent / user / judge） | ✅ |
| 可机械算 | `duration` 的 avg / P50 / P90 | ✅ |
| 可机械算 | agent / user / judge cost（按价格表） | ✅ |
| 依赖 judge | TSR / reward 的 NL 分量 | ⚠️ 必须带 judge 三元组 + 缓存 verdict |
| M4 前统一「未测」 | Tool Semantic Accuracy、Policy Violation、False Promise、Over-refusal、Response Quality | ❌ 出现任何数字即违规 |

#### 8.5.4 5 任务成本标定（V2-Evaluator M3）

- **只报逐任务 min–max 与最坏任务（max）**，用于预算量级；**不报 CI**（n=5 的 Bootstrap 值全同时退化为单点，易被误读为「稳定」）。
- 1.3 安全系数是工程余量，**不是统计上界**，报告中不得这么写。
- Smoke 每任务建议 ≥2 trials 后再谈方差；否则标「方差未测」。
- task 3 含 12 个金标动作，成本显著偏高，**单列作为上界**，不用均值掩盖。

## 九、项目目录结构

**【变更：补 4 项】**

- `docs/` 增 `DEVELOPMENT_PLAN_V2.md`（本文件）、`PLAN_CHANGES.md`、`REVIEW.md`、`EXPERIMENTS.md`、`QA.md`、`RISKS.md`、`STARTUP_REPORT.md`。
- `src/evaluation/` 下明确三档复算：确定性复算 / 缓存 verdict 重放 / judge 重评（分别脚本与测试）。
- `data/splits/` 增 `retail50/holdout.json` 与 `official40/`（**`BACKUP-ALTERNATIVE`**，与 §8.1/manifest 统一）。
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
2. ✅ M0-6 划分**已完成并 DONE**（`bc3134d`）：Test 50 FROZEN、Dev 30 / Regression 16 / Holdout 18、Smoke 5 显式 task_ids；Reviewer 复核 PASS；Test 无已知 issue。
3. M0-4 Trace schema（含分角色 token/cost；**必须补 judge 调用级记账**，官方 `reward_info` 不含；`frozen.json` 记缓存 sha256）。
4. M0-5a 指标口径（三层，删除 COMMUNICATION/DB Accuracy 单列）。
5. M0-2 DSH spike（不阻塞 M0；预算上限 ¥20）。
6. 本 V2 已按 Evaluator 审核（`docs/reviews/V2-Evaluator.md`，3 条 BLOCKER + 5 条 MAJOR）修订完成；**待 Reviewer 结论收口**，通过后 M0 可验收。

M1 在 M0 验收 + 成本标定报批后开始；未获批不跑正式实验。

---

## 附录 A 待审核问题与结论（2026-11-24 收口）

| # | 问题 | 结论 | 落点 |
|---|---|---|---|
| 1 | Dev 30 / Regression 16 / Holdout 18 与 Smoke 5 的 ID 关系是否可行 | **可行，已定稿**：并集 114、Test/Dev/Regression/Holdout 两两不交、Smoke `3 46 67 76 99` ⊂ Dev（不另占额）；issue `4/5/7` 全在 Dev，Test 无 issue | `data/splits/retail50/manifest.json`、`bc3134d` |
| 2 | Holdout 18 的功效与「只在最终报告启用一次」是否写清 | **功效不够**：Wilson ±21.0pp、配对 MDE≈29.5pp → 改为**预注册 tripwire**，结论限「未发现退化」，阈值 X 由 M5 Release Gate 写死 | §7.7、§8.5.1 |
| 3 | 三层指标中哪些可机械算 | 已给三档清单：可机械算 / 依赖 judge / M4 前未测；M1 出现第三类数字即违规 | §8.5.3 |
| 4 | 两套 Runtime 工具调用格式是否等价 | 评测侧只要求：不等价则 `tool calls` 不可跨组直比，报告标注 trace 来源差异（判定归 Dev，M0-2/M3 前给证据） | §6.4、§8.5.3 |
| 5 | 离线复算三档阈值是否够严 | 已加：Tier① `1e-6` 容差；Tier② cache key + cache 文件 sha256 双重证明、空缓存记 `cache_missing`、重放离线只读；Tier③ 只报翻转率 | §4.4 |

原五问正文保留如下（供追溯）：

1. Dev 30 / Regression 16 / Holdout 18 与 Smoke 5 的 ID 关系是否可行（64 = 30+16+18，Smoke 是否必须 ⊂ Dev）。
2. Holdout 18 的统计功效与「只在最终报告启用一次」的规则是否写清。
3. 三层指标中，过程层哪些可机械计算、哪些必须等 M4 judge（避免 M1 报出不可复现数字）。
4. Bedrock GLM-5 网关对两套 Runtime 的工具调用格式是否等价，是否需要 adapter 规范化（M0-2/M3 前给证据）。
5. 离线复算三档的判定阈值是否够严（尤其缓存 verdict 的 0 差异如何证明）。
