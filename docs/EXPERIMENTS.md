# EXPERIMENTS — 实验索引

一次实验 = 一个目录 `experiments/<exp-id>/`，内含 `config.yaml`、`tasks.json`、`trace.jsonl`、`metrics.json`、`README.md`。

## 索引

| exp-id | 日期 | 组 | 配置摘要 | 任务集 | n | 状态 | 报告 |
|---|---|---|---|---|---|---|---|
| m1-smoke-a | 2026-11-24 | A | GLM-5 网关、max_steps=200、1 trial、Dev 5 条冒烟 | Smoke 5（Dev：3/46/67/76/99） | 5 | 已执行（冒烟，不进正式指标） | 本节 M1-1 |
| m1-A-001 | 2026-11-25 | A | GLM-5 网关、max_steps=200、3 trials、Test retail_50 | Test 50 | 150 | **复核 PASS（Evaluator 指标侧 + Reviewer 轨迹侧；待 Chief 置 DONE）** | 本节 M1-2 |
| m0-calib | 2026-11-24 | calibration | GLM-5 网关、max_steps=200、1 trial | Smoke 5（3/46/67/76/99） | 5 | 实测（成本标定，不进指标） | 本节 |

## 数据划分（M0-6，FROZEN 2026-11-24）

用户拍板 Q4：**Test = `retail_50`（n=50），FROZEN**。剩余 64 条拆 Dev 30 / Regression 16 / Holdout 18，Smoke 5 条从 Dev 中取。详细规则与复现命令见 `data/splits/README.md`。

上游锁定：`sierra-research/tau2-bench` main，`retail/tasks.json` 最后修改 commit `01e812d1d1c4df6d8d2299bf175e482527112244`（2026-03-18）；`tasks.json` sha256 `8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8`（n=114）；`split_tasks.json` sha256 `ed0580ec…`；`retail_50.json` sha256 `dc7490f0…`。

| 集合 | n | task_ids | 文件 sha256 前缀 | 用途 |
|---|---|---|---|---|
| Test | 50 | 6,8,11,13,14,16,17,18,19,21,22,23,25,26,30,32,36,38,39,40,42,47,49,50,52,53,56,58,59,63,64,65,66,68,70,71,74,78,79,80,83,85,86,89,97,102,104,105,107,112 | `f12fcb92…` | 最终评估，封存 |
| Dev | 30 | 0,2,3,4,5,7,24,27,31,43,44,46,57,61,67,69,72,76,82,87,90,93,94,96,99,101,106,108,109,111 | `9681a700…` | Bad Case 分析/优化 |
| Smoke | 5 | 3,46,67,76,99（⊂ Dev） | `ec1fc9aa…` | 冒烟 + 单任务成本标定 |
| Regression | 16 | 1,9,12,20,34,35,37,41,54,55,73,75,81,84,91,92 | `def5df78…` | 候选版本回归门禁 |
| Holdout | 18 | 10,15,28,29,33,45,48,51,60,62,77,88,95,98,100,103,110,113 | `7d510ec2…` | 可选，只在最终报告启用 |

- 互斥规则：Test / Dev / Regression / Holdout 两两不相交，并集 = 114。Smoke 是 Dev 的 5 条子集（用户指定），分析时若剔除 Smoke 必须在报告中声明。
- Test 封存：不做任何优化、不用于调参；Dev/Regression/Holdout 均不得包含 Test 任务。
- Holdout 定义：**可选、任何开发/调参/优化不得使用，只在最终报告启用（若启用）**。启用时在报告中写明「启用了 Holdout」。
- **禁用 `--num-tasks 5`；冒烟必须 `--task-ids` 从非冻结任务取（当前 `3,46,67,76,99`）。** 原因是 `--num-tasks` 并非随机取样，而是**确定性取当前列表前 N 条**，且跨 benchmark 模式落点不同、不受控：`text` 模式前 5 条 = `6,8,11,13,14`（**在本 frame 中属 Test**——这 5 条原属官方 train，是 retail_50 与官方 train 重叠 28 条之一）；`none` 模式前 5 条 = `0,1,2,3,4`（本 frame 中属 Dev/Regression、不落 Test，含已知 issue 任务 `4`）。本 frame 的 Test = retail_50（50 条），不是官方 test 40。源码：`runner/helpers.py:97`、`runner/presets.py:297`。`retail50` 的 Smoke 含 12 个金标动作的高复杂度任务 `3`，成本标定偏保守。`retail50` 的 Smoke 含 12 个金标动作的高复杂度任务 `3`，成本标定偏保守。
- 已知 issue 任务 `4/5/7` 全部落在 Dev，失败分析时人工标注、不剔除、不改金标。
- `official40`（Test=官方 test 40，Smoke 5/Dev 30/Regression 39）保留目录，标 **BACKUP-ALTERNATIVE**，只作备份、不参与任何实验、不得删除；其 64 条非 test 任务同样不得用于开发/调参，任何读取须在 `docs/PROGRESS.md` 留痕。
- `build_splits.py` v2.0.0 是唯一生成入口，`verify_splits.py` 是唯一校验入口；冻结后改动只能走 `docs/PLAN_CHANGES.md`。五个集合文件重跑必须逐字节一致；`manifest.json` 含 `generated_at` 与输入绝对路径，跨路径重建会不同，比较只看集合 sha256。

冻结依据（`data/splits/retail50/manifest.json`）：`status=FROZEN`、`frozen=true`、`decision={decision: Q4, approver: user, decided_at: 2026-11-24}`、五份 `<set>.json` 的 sha256 记在 `sets[*].sha256`；`generator.script_version=2.0.0` + 脚本 sha256。校验实际输出（2026-11-24）：

```text
retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes (0 overlapping pairs) smoke⊂dev=yes
official40 [BACKUP-ALTERNATIVE]: test=40 dev=30 regression=39 smoke=5 union=114 disjoint=yes (0 overlapping pairs)
hashes:
  tasks.json     8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8  (114 tasks)
  split_tasks    ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20
  retail_50      dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be
ALL CHECKS PASSED
```

## 指标口径（M0-5a，定版 2026-11-24）

依据：`tau2/metrics/agent_metrics.py`（`is_successful`、`pass_hat_k`、`get_metrics_df`）、`tau2/utils/llm_utils.py`（`get_cost`、`get_token_usage`），判定见 `docs/QA.md` Q6/Q10/Q11 与 PC-006/PC-009/PC-010。官方 Reward 与判定逻辑**不改**。

### 结果主指标（只报这三个）

| 指标 | 官方字段 / 计算 | 分母与缺失规则 |
|---|---|---|
| Task Success Rate（TSR） | **TSR ≡ 官方 `pass_hat_1`（任务 macro）**：逐任务 `success_count / num_trials`（`is_successful`：`1-1e-6 ≤ reward ≤ 1+1e-6`），再对在场任务取算术平均（`agent_metrics.py:240-244`）。**不是 pooled 成功率**；pooled 值（成功轨迹数/有效轨迹数）如要报只能作附注，且两者仅当各任务有效 trials 全相等时相同 | 分母 = 有效 trials ≥ 1 的任务；剔除 `termination_reason=INFRASTRUCTURE_ERROR` 的轨迹，剔除条数单列 `error_trials`，全轨迹被剔的任务记 `excluded_tasks`、不记 0 |
| Reward（avg_reward） | 官方 `AgentMetrics.avg_reward` = 轨迹 `reward` 算术平均 | 同上；`reward` = `reward_basis` 各分量**相乘**（Retail 112 条 `[DB, NL_ASSERTION]`、2 条 `[DB]`） |
| NL_ASSERTION 通过 | judge 判定取与后作为 reward 分量；单列通过率仅作诊断 | judge 模型/版本/推理参数（上游为 `reasoning_effort=low`，无 temperature）/system prompt sha256 必须写进实验配置 |

**不单列 DB Accuracy**：DB 是 reward 的乘积因子（哈希等价二值分量），只可作诊断（`db_check` 通过/失败条数）。
**不报 Communication Accuracy**：Retail 114 条 `reward_basis` 中 COMMUNICATE 出现 0 次。

**空集 / 全 infra 的可测性口径（有意偏离官方）**：空集或某 run 的全部轨迹都被 infra 剔除时，本项目给 `null` / `N/A`（「不可测」），官方 `AgentMetrics` 在同样输入上给 `avg_reward=0.0`。这是有意的不可测区分——把「没有可评估样本」写成 0 会让「跑挂了」与「确实全错」混为一谈。**引用官方数值时必须声明这一差异**，不得把本模块的 `null` 与官方 `0.0` 混排在同一张表里不作说明。

### 分母口径（issue 与 Smoke，定稿）

- **Test（50）无已知 issue**（4/5/7 全在 Dev）→ **不设「含/不含 issue 的 TSR」两套分母**，Test TSR 分母固定为有效轨迹数。
- Dev 分母写死三档，报告用到哪档必须写明：
  - Dev TSR 分母 = **30**（含 Smoke 5、含 issue 3）；
  - Dev 失败分析基数 = **22**（30 − Smoke 5 − issue 3），issue 任务单列归因、不计「模型错误」；
  - 「剔 issue」敏感性表分母 = **27**（30 − issue 3，Smoke 仍在）。
- 上述任一档变化都必须在该表表注明写（例如 `n=27（剔 issue 3，含 Smoke）`），不得静默改分母。

### pass^k（严格按官方 `pass_hat_k`）

**不自造公式**：只用 `tau2/metrics/agent_metrics.py` 的 `pass_hat_k(num_trials, success_count, k) = math.comb(success_count, k) / math.comb(num_trials, k)`。禁止写 `1-(1-p)^k` 之类的近似式。

| 量 | 定义 | 口径 |
|---|---|---|
| `k` | 报告 k=1 与 k=3 | k=1 时 `pass_hat_1` 即任务成功率，其 macro 汇总与 TSR 定义一致（各任务有效 trials 全相等时才与 pooled 值相同）；k≥2 是「k 次全成功」的稳定性语义，**不是**「至少成功 k 次」的 pass@k；正式实验每任务 trials ≥ 3（V2 §8.2），开发期每任务 1 次时**只能报 k=1** |
| `num_trials` | 该任务**有效**轨迹数 | 先剔除 `termination_reason=INFRASTRUCTURE_ERROR`，按任务计数；不跨任务合并 |
| `success_count` | 该任务有效轨迹中 `is_successful(reward)` 为真的条数 | 与 TSR 同一判定：`1-1e-6 ≤ reward ≤ 1+1e-6` |
| 任务级值 | `pass_hat_k(num_trials, success_count, k)` | 官方函数直接调用；`num_trials < k` 时官方 `raise ValueError`，**不得当 0** |
| 汇总 | 对任务取**算术平均**（macro） | 分母 = 「有效 trials ≥ k」的任务数；被排除的任务数须在表注写明（记 `excluded_tasks`），不记 0 |
| 是否 gate | 否，稳定性诊断 | 不替换 TSR；报告位置固定为结果表第三节 |
| 多 k 的边界 | 只报 k ≤ 每任务最少有效 trials 的 k（PC-012：k=3 必须绑 trials≥3，`trial<3` 记 **N/A**，**不写 0**） | 例如有任务只剩 2 次有效 trial，则 k=3 整体不可报，只能报 k=1/2 |


### 统计与结论形式（5pp 已降级）

- 主结论 = **效应量（ΔTSR 及其 95% CI）+ 任务级配对 Bootstrap（10,000 次、固定 seed=20261124、按 task_id 配对）+ 下界是否 > 0**。
- 5pp 只作方向性期望、**不作验收目标**。CI 分两类，不得混用：
  - **单臂比例**（一个配置、一个集合的 TSR）＝95% **Wilson** 区间；n=50、p≈0.5 时半宽 ±13.4pp（Reviewer 复核值，非正态近似）。当每任务 trials=1 时 `pass_hat_1` 每任务即 0/1，Wilson 同样适用。
  - **单臂 `pass^k`（k≥2）**：每任务的 `pass_hat_k = C(s,k)/C(n,k)` 是取值在 [0,1] 的**估计值**、不是 0/1，任务间不等方差，Bernoulli/Wilson 假设不成立 ⇒ 主区间用**任务级非配对 Bootstrap**（按 `task_id` 有放回重采样任务、重算 macro、10,000 次、`seed=20261124`、percentile 2.5/97.5）。Wilson 仅可作**近似**并在表注写「近似」。
  - **组间差 Δ**（A vs B、B vs C、C vs D 等）：**任务级配对 Bootstrap**，10,000 次、固定 `seed=20261124`、按 `task_id` 配对，percentile 法取 2.5/97.5 分位。
  - 单臂没有配对对象，禁止对单臂自行「配对自举」（CI 会退化为 0）。
- 预注册主比较为 **A vs D**；6 个两两比较只作探索性，多重比较须在报告中声明。
- 每个数字必须带 n、剔除的 `error_trials`、集合名、是否含已知 issue 任务、是否剔除 Smoke。

### 过程指标（只做诊断，不 gate Reward）

每个指标必须给：操作定义、数据来源字段、计算方式、是否 gate。**未实跑的一律写「未测」，不得用估算值冒充测量值。**

| 指标 | 操作定义 | 数据来源字段 | 计算方式 | gate? | 当前状态 |
|---|---|---|---|---|---|
| Tool Calls | 一次轨迹内 agent 发起的工具调用总数（含失败调用） | `trace.jsonl` 每步 `tool_calls`（官方 `AssistantMessage.tool_calls`） | 逐轨迹计数 → 报 avg / P50 / P90；按工具名另给分布 | 否 | M1 可算 |
| Tool Execution Success | 工具调用**未抛异常且未返回错误码**的比例 | trace 中工具回执（官方 `ToolMessage` 的错误标记 / 自研 trace 的 `tool_result.status`） | **分母 = `execution_status="executed"` 的调用数**（成功调用数 / executed 数）；`rejected` 不计入分母、单列；只报「执行层成功」，不判「工具选得对不对」。`execution_status="rejected"`（终止类工具捆绑调用被 orchestrator 拒绝，`orchestrator.py:905`、`message.py:582-584`）**单列**，不混入「执行失败」 | 否 | M1 可算（口径限定为执行层） |
| Token Usage | 提示 + 生成 token 总量，按角色分账 | **逐条 `message.usage`**（与官方 `get_token_usage` 同口径，`llm_utils.py:807-820`）；judge 调用 usage 需 M0-4 插桩。**不要用 `SimulationRun.agent_usage`**：该字段只在音频全双工 run 赋值（`full_duplex_orchestrator.py:644`、`simulation.py:1123-1127`），文本 run 为 `None` | 按 agent / user sim / judge 三栏累加；缺失 usage 记 `null`，不得补 0 | 否 | agent/user 侧 M1 可算；judge 侧依赖 M0-4 记账 |
| Latency | 单条轨迹耗时（秒） | `SimulationRun.duration`（对话结束时即固定，`orchestrator.py:809/828`，**不含 judge**）；分角色用时用 `message.generation_time_seconds` | avg / P50 / P90，百分位用**线性插值**（`numpy.percentile` 默认 method='linear'）。n=50 时 P95 的线性插值位置 = 0.95×49 = 46.55，落在第 **47/48** 个次序统计量之间、接近最大值无分辨力，**n≥100 才补报 P95；n<100 一律写「样本不足，未报」**（不写近似、不省略）。judge 时延须 M0-4 插桩后才能单列，当前写「未测」 | 否 | agent/user 侧 M1 可算；judge 侧未测 |
| Cost（实验消耗） | 按角色分账的 API 花费 | **逐条 `message.usage` 的 token × 自建价格表 `price_table_version`**；judge 调用按次数×单价另记。**不要用 `agent_cost`/`user_cost` 作为主来源**：网关模型（如 `zai.glm-5`）不在 LiteLLM 价目表时 `get_response_cost` 捕获异常后 `return 0.0`（`llm_utils.py:126-159`），`get_cost` 会把 0.0 当有效成本（`llm_utils.py:778-805`），成本被静默记成 0；`agent_cost/user_cost` 只作交叉校验 | `cost_total = Σ(角色 token × 单价) + judge`；`per_scored = cost_total / scored_trials`，`per_success = cost_total / successes`，Bootstrap 时分子分母同时重算；`successes = 0` 记 **N/A**；价格表无该模型时成本记 `null`，**禁止写 0** | 否 | agent/user 侧 M1 可算；judge 侧依赖 M0-4 记账 |
| Cost（团队消耗） | 开发 Bot 自身消耗 | 不可测 | 一律写 **N/A**，禁止估算 | 否 | N/A |
| Tool Semantic Accuracy | 工具选择是否语义正确（选对工具、参数合理） | 官方 `judges/tool_use.py` 输出 + 人工校准 | 官方 judge 是 LLM 判定，非确定性；只报通过率 + judge 版本 | 否 | **M4 前未测**（需人工标注方案，见下） |
| Policy Violation Rate | 违反零售政策的轨迹比例（如越权退款、未认证查询） | 自建 judge + 人工校准；无官方金标 | 违规轨迹数 / 有效轨迹数；分违规类型 | 否 | **M4 前未测** |
| False Promise Rate | 承诺了政策/能力范围外的事（如承诺已退款但未执行）的轨迹比例 | 自建 judge（对话 + 工具结果对照）+ 人工校准 | 出现虚假承诺的轨迹数 / 有效轨迹数 | 否 | **M4 前未测** |
| Over-refusal Rate | 本可处理却拒绝/推诿的轨迹比例 | 自建 judge + 人工校准 | 过度拒绝轨迹数 / 有效轨迹数 | 否 | **M4 前未测** |
| Response Quality | 回复质量（rubric 打分） | 自建 rubric + LLM judge + 人工抽检 | 1–5 分 rubric，报均值与分布；judge 版本冻结 | 否 | **M4 前未测** |

**人工标注方案（M4 前必须满足才能启用“未测”指标）**：

- 样本：从 **Dev 集**（绝不用 Test/Holdout）抽 ≥30 条轨迹（每条 ≥1 个待判条目），按指标分别抽样；标注文件含 `trace_id`、指标名、判定（是/否/不确定）、标注人、时间、依据片段。
- 双人独立标注，计算 **Cohen's κ**（二分类用 unweighted κ；有序 rubric 用 weighted κ）。κ ≥ 0.6 才算该指标可上线；0.4–0.6 需修订 rubric 后重标；< 0.4 不得报。
- 分歧由第三人裁决并记录；标注者不看模型版本/分组，避免期望偏差。
- 标注集与 rubric 版本冻结（写进实验 `frozen.json`），后续换 rubric 旧数字不得与新数字混算。
- 官方 judge（如 `judges/tool_use.py`）不视为金标：只作「LLM 判定 + 人工 κ 校准」的报告对象。

## 评估口径：三层可复算性（用户第 5 条）

官方 Reward 与官方评估逻辑**不改**。下列三层只用于审计「在线结果能不能被独立复算」，不替换官方评分：

| 层 | 名称 | 输入 | 判定标准 | 报告字段 |
|---|---|---|---|---|
| ① | 确定性评估（deterministic，不含 LLM 调用；与 V2 §4.4 档①一致） | trace 的 `message` 记录（含 `tool_calls.arguments`、工具回执、`execution_status`）+ `task.initial_state` + 金标 `evaluation_criteria.actions` + trace `db_snapshot` + 冻结 commit 的 env 代码 | Retail 实测 `action_checks`、`env_assertions` **均为 0 条**，本层实际只剩 **DB 终态**。算法（照官方 `EnvironmentEvaluator`）：用金标 `actions` 在全新 gold env 回放得到目标 DB → 对预测 env 执行 `set_state(message_history=完整轨迹, strict=strict_replay)` 重放 → 比 `get_db_hash`/`get_user_db_hash`（`evaluator_env.py:52-53`、`:83-123`）。**禁止直接读回 `reward_info.db_check` 当复算结果**（那是自证）。差异必须 = 0。**不在此层复算完整 reward**（`reward = DB × NL_ASSERTION`，NL_ASSERTION 需 judge） | `deterministic_mismatch`、`unrecomputable`、逐条 diff 文件 |
| ② | 缓存评分复算（cached replay） | 首轮 judge verdict 缓存（不重新调模型）+ trace + 金标 | 用同一缓存复算**完整官方 reward**（DB × NL_ASSERTION 等 gated 分量相乘）及聚合管线，与在线逐条比对，**差异必须 = 0**；非 0 视为管线 bug | `replay_mismatch`、`cache_sha256` |
| ③ | LLM Judge 重评一致性 | 冻结 judge 版本重新判分 | 只报**翻转率** = 翻转条数 / 重评条数（分 direction：对→错、错→对）；不进入官方 reward | `judge_flip_rate`、`judge_n`、judge 版本三元组 |

- ① 只做诊断、不 gate；它是「不调模型就能证明的那部分」，完整官方 reward 的复算由 ② 负责。① 无法复算的项（缺失字段、trace 截断、需 judge 的断言）记为 `unrecomputable`，单列不计入 mismatch。
- ① 的 `strict_replay` 取值与理由必须写进报告：冻结 commit + 旧 trace 重评时官方注释建议 `False`（`evaluator_env.py:41-43`），本实验 pin commit 后是否沿用默认 `True`，由 M1-3 实跑对比两值后定，先记 `strict_replay=TBD(M1-3)`。
- ② 缓存缺失时不得临时重调模型来「补齐再比」，记 `cache_missing` 并单独报告。
- ② 缓存键必须完整：`run_id` 或 `trace_sha256` × `task_id` × `trial` × `assertion_index`（或断言文本 sha256）× judge 三元组（provider/model/version）× `prompt_sha256`；缺任一项都不得命中（跨 run 命中会制造「假 0 差异」，见 `docs/RISKS.md` R15）。其中 `assertion_index` 与 `trace_sha256` 必须由 M0-4 trace schema 逐条落盘，**M0-4 验收须包含这两个字段**，否则 M1-3 的档②不可复算。比较用 canonical JSON（键排序 + 相对误差 `1e-6`）。
- ③ 的 judge 版本必须冻结并记录：模型名、推理参数（`reasoning_effort`；上游默认不传 temperature）、system prompt sha256、采样日期。judge 换版本后旧口径的翻转率不可与新口径混算。
- ③ 需要付费调用，计入实验预算；未获批准时该层写「未测」。

> **M1-3 ③ judge 重评报价（M1-2 的 150 条 trace，未执行、未调模型）**：实付 **≈ $0.216（≈ ¥1.57）**；按「每条 trace 都调 judge」的保守上限 **≈ $0.54（≈ ¥3.92）**。
> - 假设①：调用次数 = 有 `nl_assertions` 的任务数 × trials。M0 标定 5 条中 4 条有断言、共 4 次调用、16,347 in / 520 out、$0.018011 ⇒ 单次 **$0.004503**、4,087 in / 130 out；每次调用判该题全部断言，不按 assertion 条数单独计费。
> - 假设②：A 组 50 题 × 3 trials = 150 条 trace；Test 50 中仅 **16 题**有断言 ⇒ 16 × 3 = **48 次**调用，token ≈ 196k in / 6.2k out；`48 × $0.004503 = $0.2161`，×7.25 = ¥1.57。
> - 假设③：「只重评有断言的任务」与全量重评**等价**（judge 本来就只在有断言的轨迹触发，省 0），差异只在分母口径（全量 150 条含 102 条无断言轨迹，只重评 48 条）。误差来源：Test 断言密度 32% 远低于标定 smoke 的 80%、每题断言数 1–4 与对话长度、judge 版本/重试、无 prompt cache。
- 三层都只做审计，均不替换官方评分；过程指标（工具成功率、违规、虚假承诺、过度拒绝等）属诊断层，定义见 M0-5a，不 gate 官方 reward。

## 记录规则

- 实验前冻结：commit、agent 模型与推理参数、judge 三元组与推理参数、种子、任务 ID 列表、每任务 trials、预算上限（写入 `experiments/<id>/frozen.json`）。
- 指标必须可从 **`trace.jsonl` + 缓存 judge verdict + 冻结 judge 元数据**离线复算（M1-3 验证）；只靠 trace 不足以复算依赖 judge 的 TSR。
- 失败实验也保留，不删目录；结论写进 `reports/`。
- 命名：`<milestone>-<group>-<seq>`，例如 `m1-A-001`。

## 报告模板（M0-5a 定版）

所有报告（Baseline、消融、最终对照）**必须**按下面字段出表；缺字段即视为不完整、不得进入结论。

### 1. 每张表必带的表头（缺一不可）

| 字段 | 取值示例 | 说明 |
|---|---|---|
| 实验 id | `m1-A-001` | 对应 `experiments/<id>/` |
| 组 / 配置 | A / B0–B4 / C0–C2 / D0–D3 | 一轮实验一个配置 |
| 口径 frame | `retail50`（FROZEN） | 不写 frame 的数字无效 |
| 集合 | Test / Dev / Regression / Holdout | 集合名必须出现 |
| n | 有效轨迹 47（5×3 − 3 error_trials…） | 写**有效 n**，并单列 `error_trials` |
| issue 任务 | Test：无 issue；Dev：标注 4/5/7 | Dev 分母 30（失败分析基数 22、剔 issue 敏感性 27），Test 不设两套分母 |
| Smoke | 含/不含 | Dev 分母 30 含 Smoke，净 25 |
| 冻结 refs | τ²-bench commit、`tasks.json`/split 文件 sha256、`frozen.json` sha256、agent 模型与参数、每任务 trials | 缺一不可复现 |

### 2. 结果表（固定表头）

`指标 | 值 | n | CI（95%） | 备注`

- 指标行：Task Success Rate（官方 `pass_hat_1`，任务 macro）、avg_reward、DB 分量通过数（诊断，不单列为 accuracy）、NL_ASSERTION 通过数（诊断）、`pass^k`（k=1、k=3，另注 `excluded_tasks`）、`avg turns`、`judge_flip_rate`、Regression 16 与 Holdout 18 两行（Holdout 仅最终报告）。
- 表头须带 judge 三元组摘要（provider/model/version + `prompt_sha256` 短码），因为 TSR 在 114 条中有 112 条依赖 NL judge。
- CI 分三类（不得混用）：①**单臂 TSR / 各诊断比例**（每任务 1 trial 时即 0/1）用 95% **Wilson**；②**单臂 `pass^k`（k≥2）**用**任务级非配对 Bootstrap**（按 `task_id` 重采样任务、重算 macro、10k、`seed=20261124`），Wilson 若给只标「近似」；③**组间差 Δ** 用**任务级配对 Bootstrap**（10,000 次、固定 `seed=20261124`、按 `task_id` 配对，同一任务在两个配置下成对重采样，不是独立两样本），percentile 法取 2.5/97.5 分位、`numpy.percentile` 默认线性插值。单臂禁止自配对自举（配对 bootstrap 只用于 ③ 的组间差）；10k 次的蒙特卡洛误差约 ±0.2pp，报告可忽略但不得与解析 Wilson 混用。
- 主结论写法固定为：`ΔTSR = x.x pp（95% CI [a, b]）；配对 bootstrap 下界 > 0 / ≤ 0`。不得写「显著提升 5pp」。

### 3. 百分位与聚合方法（写死在表注）

- 延迟：avg / P50 / P90，**线性插值**；P95 仅 n≥100 时补报，**n<100 一律写「样本不足，未报」**。样本量写进表注。
- Token / 工具调用：avg + P50 + P90，同样线性插值、同样写样本量。
- 成本两栏：`实验消耗`（agent / user sim / judge 分账，per scored task 与 per successful task）与 `团队消耗 = N/A`（PC-010，禁止估算）。

### 4. 判官（judge）冻结字段（随 run 落盘，写入 `experiments/<id>/frozen.json`）

| 字段 | 说明 |
|---|---|
| `judge.model` | 模型名（与 agent 区分） |
| `judge.version` / `judge.snapshot` | 版本或快照 id（可复现的最小粒度） |
| `judge.temperature`、`judge.top_p`、`judge.max_tokens`、**`judge.reasoning_effort`** | 实际生效的推理参数。上游默认只传 `{"reasoning_effort":"low"}`、**不传 temperature**（`config.py:49-50`）；不得把 temperature 写成必填项，缺省即记 `null` |
| `judge.system_prompt_sha256` | system prompt 文本 sha256 |
| `judge.user_prompt_template_sha256` | 每个 judge 任务（NL_ASSERTION / tool_use / 自建 rubric）的模板 sha256 |
| `judge.sampled_at` | 采样日期 |
| `judge.price_table_version` | 价格表版本（成本换算用） |

- judge 版本任何一项变化 = 新口径，旧数字不得与新数字混算；报告里出现 judge 类指标时必须引用这组字段。
- `frozen.json` 同时记录：τ²-bench commit、agent 模型与参数、任务 ID 清单 sha256、split 文件 sha256、随机种子、trials、价格表版本、标注 rubric 版本。

### 5. 禁止项

- 不得用估算值、复述值、跨集合拼凑值填表；未跑写「未测」。
- 不得把 Test/Holdout 结果写进优化过程或门禁表；Holdout 只在最终报告出现一次。
- 不得省略 `n`、`error_trials`、frame 与集合名。

## V2 计划审核（Evaluator，2026-11-24）

审核对象：`docs/DEVELOPMENT_PLAN_V2.md`（commit `2402150`）。结论：**有条件通过（PASS-WITH-CONDITIONS）**——实验设计无需改，下列 5 项为必改措辞/口径，2 项为需决策项。

### 一、§8.1 划分与 manifest 一致性：核对通过（逐项实测）

实测方式：直接读 `data/splits/retail50/{test,dev,regression,holdout,smoke}.json` 与 `manifest.json` 复算（2026-11-24）。

| 计划 §8.1 声明 | 实测 | 结论 |
|---|---|---|
| Test 50 = `retail_50.json`，FROZEN | `sets.test.n=50`，`status=FROZEN`、`frozen=true`、`decision={Q4, approver: user, 2026-11-24}` | ✅ |
| Dev 30 / Regression 16 / Holdout 18 | 30 / 16 / 18 | ✅ |
| Smoke 5 ⊂ Dev，不独立占额 | `smoke⊆dev=True`，n=5 | ✅ |
| 合计 50+64=114，除 dev∩smoke 外两两不交 | 并集 114；`test/dev/regression/holdout` 两两交空 | ✅ |
| 各集合 sha256 见 manifest | test `f12fcb92…`、dev `9681a700…`、regression `def5df78…`、holdout `7d510ec2…`、smoke `6e323bac…` 与 manifest `sets[*].sha256` 一致 | ✅ |
| 上游紧接 commit `bc3134d` | `git log -- data/splits` 唯一提交即 `bc3134d` | ✅ |
| issue 任务 4/5/7 保留 | 三条全部在 Dev，Test/Regression/Holdout 均无 | ✅ 但措辞需改（见 M-2） |
| `official40` 状态名 | 计划写 **ARCHIVED-BACKUP**，manifest/`data/splits/README.md` 写 **BACKUP-ALTERNATIVE** | ⚠️ 命名需统一（M-1） |

另：`retail_50.json` 与官方 train 重叠 **28**、与官方 test 重叠 **22** 已复算确认；计划 §8.1 只提 28，建议补一句 22（避免被误读为「与官方 test 无关」）。

### 二、必改项（M）

- **M-1 命名统一**：`official40` 在计划里叫 ARCHIVED-BACKUP、在 manifest 里叫 BACKUP-ALTERNATIVE。二选一，正文 + manifest + `data/README.md` + `data/splits/README.md` 一次改齐；不改 manifest 状态也能做，但需在计划里注明「即 manifest 的 BACKUP-ALTERNATIVE」。
- **M-2 §8.1 issue 表述**：原文「报告单列含/不含其影响的 TSR」在 retail50 口径下无法执行——4/5/7 全在 Dev，Test 一条都不含。应改为：「Dev 分析时标注这三条、单列含/不含它们的 Dev 指标；Test 的 TSR 不受影响」。
- **M-3 §8.1 Dev 行残留**：「Smoke 5 若与 Dev 冲突，须落在 Dev 内或作其子集，M0-6 核实」已核实为 `smoke_from_dev=true`，应改成定稿句，并补「Dev 有效分析基数 = 25（30 扣 Smoke）」。
- **M-4 §4.3 Latency 与已定稿口径冲突（已按 P50/P90 收口）**：计划写 P50/P90，我原定稿写 P50/P95。现统一为 **avg + P50 + P90，P95 只在 n≥100 时报**（n=50 的 P95 插值位置落在第 47/48 个次序统计量之间，接近最大值、无分辨力）；EXPERIMENTS 与报告模板已同步。
- **M-5 `pass_hat_k` 与 trials 绑定**：k=3 的前提是每任务 ≥3 次 trial（§8.2 原文保留）。开发期每任务 1 次时官方 `pass_hat_k` 会直接 `raise ValueError`，不是返回 0——必须在报告模板写明「trial<3 记 N/A，不记 0」。若某任务 infra error 被剔除后剩 2 次，同样记 N/A。

### 三、需决策项（D）

- **D-1 成本分账可执行性（PC-010）**：实验侧按角色记账可执行，但 **judge 的 token/cost 官方 `SimulationRun` 不落字段**（`reward_info` 只有 reward/db_check/env_assertions/action_checks/nl_assertions）。要满足 PC-010，M0-4 trace schema 必须补 judge 调用级记账（模型、prompt hash、prompt/completion tokens、单价版本），否则「Σ(角色 token × 单价) + judge 调用」只有前两项，成本表不完整。这是 M0-4 的硬依赖，不是 M4 的事。
- **D-2 §8.2 规模表两处定义缺口**：①「模型调用次数」需明确含 agent + user simulator + judge 三类（否则规模表低估 3 倍）；②「per successful task」分母是成功轨迹数，当 TSR 低时该值放大，报告需同时给 TSR 与 per-scored 值，避免读者误读。口径可执行，加两句话即可。

### 四、§4.3 / §4.4 分层与三档复算：可机械判定性判定

| 项 | 判定 | 依据 |
|---|---|---|
| 确定性档：DB 终态、`action_checks`、env assertions | ✅ M1 可机械判定（逐任务全等，差异必须 0） | 官方 `reward_info.db_check/action_checks/env_assertions` 直接落 trace；需固定 commit + 冻结 DB 快照 |
| 缓存评分档：复用首轮 judge verdict 重放 | ✅ 可机械判定（差异 0），但**只证明管线确定性，不证明 judge 稳定** | 重放必须禁网或 stub LLM；缓存缺失记 `cache_missing`，不算 0 |
| Judge 重评档：翻转率 | ✅ 可算，但需付费调用；只能作一致性诊断 | 翻转率 = 翻转条数/重评条数，分对→错、错→对；judge 三元组（模型/temperature/prompt sha256）必须冻结 |
| 结果层 TSR / Reward 分量 | ✅ M1 可算（n=50，官方字段齐全） | 分母剔除 `INFRASTRUCTURE_ERROR`，单列 `error_trials` |
| 过程层 Tool Calls / Token / Latency / Cost | ✅ M1 可算（agent 侧） | judge 侧 token/cost 见 D-1 |
| 过程层 Tool Execution Success | ⚠️ 部分可算：「工具是否报错」可机械判定（trace 里的 error/回执），但**工具内业务错误语义**需 judge | M1 只报「调用是否抛错/是否返回错误码」子集，标口径 |
| 过程层 Tool Semantic Accuracy、Policy Violation、False Promise、Over-refusal | ❌ 必须等 M4 judge | 无官方定义、无金标；M1–M3 一律写「未测」，不得用 LLM 临时判分冒充 |
| 质量层 Response Quality | ❌ M4 judge + rubric + 人工校准 | 同上 |

结论：M1 可报的结果层 + 机械过程层已足够支撑 Baseline 报告；凡 judge 类指标在 M1/M2 报告里写「未测」，不得估算。

### 五、附录 A 问题回答（Evaluator 视角）

1. **Q1（64=30+16+18，Smoke 是否必须 ⊂ Dev）**：可行，已落地并核实——Test 50 + Dev 30（含 Smoke 5）+ Regression 16 + Holdout 18 = 114，除 dev∩smoke=5 外两两不交，sha256 与 task_ids 见 `data/splits/retail50/manifest.json` 与 `data/splits/README.md`。Smoke ⊂ Dev 的代价是 Dev 有效分析基数 25，需在报告分母里声明；若用户更想要「Dev 净 30」，则需把 Smoke 移到别处或缩小 Holdout，属划分变更，须走 PLAN_CHANGES。
2. **Q2（Holdout 18 功效）**：n=18 只能作**方向一致性**判断：TSR 的 95% CI 半宽约 ±21.0pp（Wilson，p≈0.5；20.97 取一位小数。此前本文附录曾误写 ±23pp，已订正，以 21.0 为准），检出 10pp 差异的把握度极低。规则（只在最终报告启用一次、不参与门禁）已写清；缺一句「Holdout 结果不做显著性检验，只报点估计 + CI + 是否与 Test 方向一致」。建议补进 §7.7/§8.4。
3. **Q3（过程层哪些机械可算）**：见上表——机械可算：tool call 次数、调用是否报错、token、duration、cost、DB/action/env 断言；必须等 M4 judge：工具语义正确性、违规、虚假承诺、过度拒绝、响应质量。M1 报告只出前者，后者写「未测」。
4. **Q4（Bedrock 网关工具调用等价性）**：不是我职责范围，交 Reviewer / Dev，证据应是 M0-2 spike 的两套 Runtime 参数对照表 + 至少 1 条工具调用往返的真实 trace；我只看评测侧：C 组若工具执行归属不同，过程指标口径必须提前在 `frozen.json` 标注，否则 C 组过程数字不可比。
5. **Q5（缓存 verdict 的 0 差异如何证明）**：三步可证：① `frozen.json` 记录首轮 verdict 缓存文件的 sha256；② 重放脚本进入「禁网/stub LLM」模式，任何模型调用即 fail；③ 逐任务 diff 重放结果与首轮，差异必须 0，cache miss 记 `cache_missing` 单列。另：确定性档要证明 0 差异，还需冻结 τ²-bench commit + DB 初始快照 + 随机种子，三者缺一都只能算「未验证」。

### 六、审核结论

- **通过**（实验设计、划分、指标分层、三档复算方向均正确，§8.1 与 manifest 完全一致）。
- 放行条件：M-1…M-5 为文档必改（不改代码、不改划分）；D-1 必须在 M0-4 落地（judge 记账入 trace schema，另见 `c0764d6` 缓存键字段要求），D-2 补两句话。M-4 已定稿为 avg+P50+P90（P95 仅 n≥100），已同步 EXPERIMENTS。
- 审核位置：本文件本节；未改动 `docs/DEVELOPMENT_PLAN_V2.md`。

## M0 成本标定（2026-11-24，实测 n=5）

用途：给 M1 预算报批提供单任务成本基线。**这批 run 只作成本标定，`group="calibration"`，一律不进任何指标、报告与消融统计**（PROGRESS 已定：汇总脚本按 `group` 过滤）。

### 1. 运行条件与产物

| 项 | 值 |
|---|---|
| 产物 | `experiments/m0-calib/task3/`（exp_id `m0-calib-task3`）、`experiments/m0-calib/rest/`（exp_id `m0-calib-rest`），各含 `frozen.json` + `trace.jsonl` |
| 模型 | agent / user simulator / judge 统一 `anthropic/zai.glm-5`（本地网关 `127.0.0.1:8787`，Anthropic Messages 协议） |
| 配置 | `max_steps=200`、`num_trials=1`、`seed=0`；judge 运行时覆盖，`is_upstream_default=false` |
| 价目表 | `configs/pricing.yaml`，`version=2026-11-24.1`，sha256 `6b0cdb5c3a2767cb95695a172cd42775032c3857ffef0801114a0eb472ca2c12`；agent/user/judge 同价：in $1.00/1M、out $3.20/1M |
| 汇率 | **7.25 CNY/USD**（M0 全部人民币数字统一按此换算，写死在 `configs/`，不随日期变动）。换算：$0.0941 ≈ ¥0.68；$0.4704 ≈ ¥3.41；**跨阶段（四组累计）三档**预算 $73.5 / $146.8 / $293.6 / $367 ≈ ¥533 / ¥1,064 / ¥2,129 / ¥2,661（不是 M1 单阶段预算）|
| 上游 | commit `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`（τ²-bench 2.0.0） |
| 本项目 | commit `9ff0693ec6ad80ad0d1e6701bc6ca64755d91bcc`，`project_dirty=true`（复现需同一工作区状态） |
| 质量门 | 两个 run `validate_trace` 均 OK；`n_errors=0`、`n_infra_error=0` |
| 命令 | `python scripts/run_trace.py --exp-id m0-calib-task3 --group calibration --task-ids 3 --allow-partial`；`python scripts/run_trace.py --exp-id m0-calib --group calibration --task-ids 3 46 67 76 99 --allow-partial`（`run_trace.py` 文档串记载；**实际运行未把 argv 写进产物**，逐字命令只能按此模板复现）。改进项（M1-0，Dev 实现，本文档只记限制）：`scripts/run_trace.py` 应把 `argv` 原样落进 `frozen.json`，之后所有 run 的命令必须可直接引用。 |
| trace_sha256 | task3 `b0bbeb9939b075dedc2f36645f04669c0bda7820cba610382207856886de9639`；rest `45e7d05d1497e81c0e140cc9618844c4753317bcb6687472682006ed5f063fba` |

> **注记（2026-11-24，语义更正）**：已入库的 `experiments/m0-calib/*/frozen.json` 里 `agent.is_upstream_default` 与 `user_simulator.is_upstream_default` 为 `true`，那是**旧语义**（当时按「实现类是否上游 `llm_agent`/`user_simulator`」取值），实际模型是 `anthropic/zai.glm-5`、judge 也做了运行时覆盖。新语义定为「实现 + 模型 + 参数**全部**沿用上游默认才为 true」，未来 run 遇任何模型/参数覆盖一律置 `false`。已入库 frozen 是不可变证据，**不修改**，仅在此加注记；引用旧 run 的判官/模型字段时以上表为准。

### 2. 单任务实测（USD，线性插值分位数）

| task | reward | agent | user_sim | judge | 合计 | assistant 轮 | 工具调用 |
|---|---|---|---|---|---|---|---|
| 3 | 1.0 | 0.0927 | 0.0077 | 0.0053 | **0.1057** | 13 | 11 |
| 46 | 1.0 | 0.0853 | 0.0176 | 0.0040 | **0.1068** | 14 | 4 |
| 67 | 1.0 | 0.0551 | 0.0061 | 0.0017 | **0.0630** | 11 | 5 |
| 76 | 0.0（user_stop，非 infra） | 0.0837 | 0.0122 | 0.0070 | **0.1029** | 11 | 11 |
| 99 | 1.0 | 0.0797 | 0.0122 | 0（无断言） | **0.0919** | 10 | 11 |
| 合计 | 4/5 成功 | **0.3965** | **0.0558** | **0.0180** | **0.4704**（≈ ¥3.41）| — | — |

- 分布（n=5）：mean **0.0941**（≈ ¥0.68）/ p50 **0.1029** / p90 **0.1064** / max **0.1068**；per successful task = 0.4704/4 = **$0.1176**。
- token 合计：agent in 373,512 / out 7,189；user_sim in 49,136 / out 2,091；judge in 16,347 / out 520；judge 实际调用 **4 次**（task 99 无 `nl_assertions`）。
- 注：n=5、单 trial、含高复杂度任务 `3`（12 个金标动作），分布很窄（0.063–0.107），只用于量级测算，不当作逐任务精确值。

### 3. 按里程碑分阶段的预算测算（**未授权，待用户批**）

以 mean $0.0941/任务、1.3 安全系数（V2 §8.1）计；汇率 7.25 CNY/USD。**阶段定义按 ADR-0012 与开发计划：M1=A 组 Baseline、M2=B、M3=C、M4=D**，不得把四组的总钱写成 M1 的钱。

| 范围 | 所属里程碑 | 组成 | 轨迹数 | 估算（USD） | ×1.3（USD） | ×1.3（CNY） |
|---|---|---|---|---|---|---|
| 单阶段 | **M1（A 组）** | A Baseline × 50 × 3 trials | 150 | **14.1** | **18.4** | **≈ ¥133** |
| 单阶段 | **M2（B 组）** | B Enhanced × 50 × 3 trials | 150 | 14.1 | 18.4 | ≈ ¥133 |
| 单阶段 | **M3（C 组）** | C DSH × 50 × 3 trials | 150 | 14.1 | 18.4 | ≈ ¥133 |
| 单阶段 | **M4（D 组）** | D 自进化 × 50 × 3 trials | 150 | 14.1 | 18.4 | ≈ ¥133 |
| **四组全量（M1–M4 累计）** | **跨阶段，不是单阶段** | 主对照 A/B/C/D × 50 × 3 trials | 600 | **56.5** | **73.5** | **≈ ¥533** |
| 中 | 跨阶段 | 小 + 12 个消融配置各 50 × 1 trial | 1,200 | 112.9 | 146.8 | ≈ ¥1,064 |
| 大 | 跨阶段 | 小 + 12 个消融配置各 50 × 3 trials | 2,400 | 225.8 | 293.6 | ≈ ¥2,129 |
| 大 + D 迭代 | 跨阶段（D 迭代属 M4） | 大 + D0–D3 三轮进化 × 50 × 3 轮 | 3,000 | 282.3 | 367.0 | ≈ ¥2,661 |

- 单阶段（M1/M2/M3/M4 各 150 条）合计 = $14.1（×1.3 = **$18.4**，≈ ¥133）；「四组全量」是四个单阶段之和（600 条，×1.3 = $73.5 ≈ ¥533），**不是 M1 的预算**。
- 消融 12 配置 = B0–B4(5) + C0–C2(3) + D0–D3(4)；消融横跨 B/C/D 阶段，故「中/大/大+D」三档标**跨阶段**（全量口径）。
- **脚注**：标定样本是 n=5、单 trial、且含高复杂度任务 `3`（12 个金标动作），所以 per successful task `$0.1176` 只作**上限参考**，不得进入正式预算公式；正式预算一律用 mean $0.0941/任务 × 轨迹数 × 1.3。
- 与 Chief 口径的换算：单阶段 150 条 × 0.0941 = $14.1，×1.3 = $18.4；600 条 × 0.0941 = $56.46 ≈ $56.5，×1.3 = $73.4 ≈ $73.5；12 配置全 3 trials 为 1,800 条 = $169.4，加上主对照 600 条即「大」档 $225.8（约主对照的 4 倍，落在 3–5 倍区间内）。
- 不含：重试（`max_retries`）、communicate_checks 的 semantic judge、人工标注人力、网关失败重跑。**未授权前不得据此支出。**

### 4. 与 `docs/DESIGN.md §5.12.1` 锚点 $0.035/任务 的对照

- 实测 $0.0941 = 锚点 **2.69 倍**（只算 agent+user simulator：0.4523/5 = $0.0905，为 2.59 倍；judge 摊入后 2.69 倍）。
- 差异原因（按影响大小）：
  1. **锚点是从上游 shipped results 反推的，不是 GLM-5 实测轨迹**：token 用「字符数/4」估算（`scripts/cost_anchor.py`），且该文件没有 usage 字段；反推值系统性偏低。
  2. **真实 GLM-5 轨迹比锚点反推更长**：本次 agent 输入 74,702 token/任务、assistant 10–14 轮、user 消息 5–10 条、工具调用 4–11 次；锚点单任务 agent 输入 p50 约为其一半量级，长轨迹段（p90 消息 34、max 56）在 5 条样本里占比更高。
  3. **价目表口径相同但模型不同**：锚点用同一 `pricing.yaml` 的 GLM-5 价格换算 gpt-4.1 的 token 估计，gpt-4.1 与 GLM-5 的分词/系统提示长度不同，这部分不可分离。
  4. **max_steps=200 与上游默认一致**（`tau2/config.py:4 DEFAULT_MAX_STEPS = 200`），所以差异**不是**步数上限放宽造成的；本批 5 条均 `user_stop` 正常终止，未触及步数上限。
- 结论：$0.035 只能当作「同量级下限参考」，M1 预算应按实测 $0.0941/任务报批。

## M1-1 首冒烟执行方案与结果（2026-11-24，已执行 n=5）

目的：验证 A 组 Baseline 首条链路能产出可校验 trace、成本与逐条判定可解释；不是正式结果。执行前冻结 commit/模型/种子/任务/预算，经 Chief 批准后才跑。

**任务（5 条，全部属于冻结 Dev 集 `data/splits/retail50/dev.json`，不碰 Test 50 与 Holdout 18）**

| task_id | 行为族 | 金标动作数 | nl_assertions | 选择理由 |
|---|---|---|---|---|
| 3 | modify_items_only | 12 | 1 | 最高复杂度，成本上界与长轨迹压力 |
| 46 | return_only | 7 | 2 | 退货 + 双断言，验 judge 多次调用记账 |
| 67 | no_write | 5 | 1 | 只读路径，验无写操作时 DB 判定 |
| 76 | cancel_only | 2 | 1 | 最短金标；M0 标定中失败（reward 0、user_stop），作复现对照 |
| 99 | exchange_only | 2 | 0 | 无 `nl_assertions` ⇒ judge 0 次调用是预期，验 judge 空调用边界 |

与 M0 成本标定同一组（3/46/67/76/99），逐条可对照；覆盖 modify_items / return / no_write / cancel / exchange 五族。

**命令模板（`scripts/run_trace.py` 真实参数；`--benchmark/--domain/--language/--workers` 不是本脚本参数——只跑 retail、英文、in-process）**

> 2026-11-25 修正：`--group` 是**实验组**（A/B/C/D），里程碑写 `--exp-id`/`--budget-scope`；原模板误写 `--group M1`。当前 `trace.py` 枚举也接受 M1–M4（`06b8b82`），但新实验一律用 A/B/C/D，避免两套命名。

```bash
.venv/bin/python scripts/run_trace.py --exp-id m1-smoke-a --group A --mode experiment \
  --task-ids 3 46 67 76 99 --num-trials 1 --max-steps 200 --seed 20261124 --agent llm_agent \
  --llm-agent anthropic/zai.glm-5 --llm-user anthropic/zai.glm-5 --api-base http://127.0.0.1:8787 \
  --subset dev --allow-partial --budget-cap-cny 10 --budget-approved-by user \
  --budget-approved-at <批准时间 ISO8601> --budget-scope "M1-1 5-task smoke"
```

- 产物：`experiments/m1-smoke-a/frozen.json`（入库）、`trace.jsonl`（ADR-0009 不入库）；自检失败写 `VALIDATION_FAILED.txt` 且 rc=1。
- **成本检查点**：5 × $0.0941 = $0.4705，×1.3 = **$0.6117（≈ ¥4.4**，7.25）；`--budget-cap-cny 10` 为硬上限，实际合计或单条超 **¥10** 立即停并报 Chief。
- **失败判定（任一即失败）**：`validate_trace` rc≠0；出现 `infrastructure_error`；4 条有断言任务的 `judge_call` 为空（task 99 无断言、0 次调用属预期）；实际成本超 ¥10。
- **验收**：5 条 trace 全过 `validate_trace`；TSR 与逐条 reward 可解释（对照 M0：3/46/67/99 成功、76 失败，差异须归因）；`cost_by_role_usd` 三项非 null（judge 由 4 条有断言任务提供）。

## M1-1 冒烟执行结果（m1-smoke-a，2026-11-24，n=5）

| 项 | 值 |
|---|---|
| 集合 / n | Dev 5 条（3/46/67/76/99），1 trial，n=5 |
| TSR（官方 pass_hat_1，任务 macro） | **4/5 = 80.0%**；失败任务 46 |
| 成本 | **$0.4470**（agent $0.3850 / user_sim $0.0448 / judge $0.0172）≈ ¥3.24；硬上限 ¥10 内 |
| trace | `trace_sha256=e83dbbef…`；`validate_trace --frozen` rc=0；5/5 scored、0 error、0 infra |
| 与 M0 标定对照 | M0 单 trial 时 task 76 失败、本次成功；task 46 本次失败。单 trial 下任务级结果存在随机性，**不能**把单次翻转归因于代码变化 |

产物：`experiments/m1-smoke-a/frozen.json`（`trace.jsonl` 按 ADR-0009 不入库）。

## M1-2 A 组 Baseline 实验结果（m1-A-001，2026-11-25，n=150）

**结论：指标侧独立复核 PASS（0 差异）。** 我从 `trace.jsonl` 重算的 TSR、分 trial、任务级全过数、成本分账、token、延迟、工具成功率与 Dev 自报**逐项一致**；`validate_trace --frozen` rc=0。Reviewer 已独立完成轨迹侧抽查（`6dd01fe`，0 BLOCKER/0 MAJOR/5 MINOR），两侧一致，M1-2 具备 DONE 条件。

### 1. 运行条件与冻结字段（实测读自 frozen.json + run_meta）

| 字段 | 值 |
|---|---|
| 实验 / 组 | `m1-A-001` / A（Baseline）；`mode=experiment`、`group=A` |
| 集合 / n | **Test `retail_50`（FROZEN），50 任务 × 3 trials = 150 条**，150/150 scored |
| 项目 commit | `ded5314691857e9700958130eb32876c485ee161`；`project_dirty=false` |
| 上游 | `tau2-bench 768f3d8fe8528b4f32a5096f9ed008ae50f48ead`（2.0.0） |
| agent | `llm_agent` + `anthropic/zai.glm-5`；temperature 沿用上游 0.0（frozen 记 `null`，`upstream_original.args.temperature=0.0`） |
| judge | `anthropic/zai.glm-5`、`reasoning_effort=low`、`is_upstream_default=false`（上游默认 `gpt-5.4-mini-2026-03-17`） |
| 控制变量 | `seed=20261124`、`max_steps=200`、`workers=0`（in-process sequential）、`num_trials=3`、`max_errors=10`、`language=en` |
| 价格 / 汇率 | `pricing=2026-11-24.1`；`1 USD=7.25 CNY`（`fx=2026-11-24.1`） |
| 预算 | `cap_usd=18.4`（¥133.4），`approved_by=user`，scope「M1-2 A 组全量 150 条」 |
| 哈希 | `trace_sha256=a9220740e9ac8e0d42c2d3c98c3aa8109083fdfdda97dbd4f3887b6e918a8381`；`frozen_sha256=f2f7f009…12f1`（`frozen` 块规范化 sha256，文件整文件 sha256 为 `5a771439…`，两者口径不同） |
| run_id | `20261125T004340Z-m1-A-001-28cf4ae3`；起止 `2026-11-25T00:43:40Z → 02:42:43Z`（wall ≈1h59m） |

复核命令（我实跑，rc=0）：

```bash
.venv/bin/python scripts/validate_trace.py experiments/m1-A-001/trace.jsonl --frozen experiments/m1-A-001/frozen.json
.venv/bin/python scripts/metrics.py experiments/m1-A-001/trace.jsonl --json
```

### 2. 主结果（官方 reward，不改判定逻辑）

| 指标 | 值 | n | 95% CI | 口径/计算 |
|---|---|---|---|---|
| **TSR（pass_hat_1，任务 macro）** | **76.67%**（115/150） | 50 任务×3 trials | **[66.67, 85.33]** | 任务级**非配对** Bootstrap（按 task 重采样 50 个任务、重算 macro，B=10,000、seed=20261124、percentile 2.5/97.5、线性插值） |
| TSR（朴素 Wilson 对照） | 76.67% | 150 条 | [69.28, 82.72] | 轨迹级二项近似；**同任务 3 次重复不独立，会低估方差，仅作对照** |
| avg_reward / pooled 成功率 | 0.7667 | 150 | — | 与 TSR 同值（本批每任务 trials 相等），pooled 不得单独当 TSR 报 |
| **pass^3（官方 pass_hat_3）** | **60.0%**（30/50） | 50 | **[46.0, 74.0]** | 任务级非配对 Bootstrap；Wilson 对照 [46.18, 72.39] |
| DB 分量通过（诊断） | 116/150 = 77.33% | 150 | — | reward_basis 全为 `[DB, NL_ASSERTION]`；DB 为哈希等价二值 |
| NL_ASSERTION 通过（诊断） | 144/150 = 96.0% | 150 | — | 仅 16/50 任务有断言；其余 34 个任务 AND 空集自动为 1.0，**该分量对多数任务无判别力**；且已发现至少 1 例**假阳性**（59 t1，见 §5.6），96% 不得当准确率 |
| 0 error / 0 infra | 150/150 scored | 150 | — | `n_infra_error=0`，无 error_trials |

**分 trial（各 n=50，任务独立；Wilson 95%）**：t0 **80.0%**（40/50）[66.96, 88.76]；t1 **68.0%**（34/50）[54.19, 79.24]；t2 **82.0%**（41/50）[69.20, 90.23]。**极差 14pp**，单 trial 结果波动明显，正式结论必须用任务级配对 Bootstrap，不得拿某一 trial 当结论。

**任务级分布（50 个任务）**：3/3 全过 **30**；2/3 过 **10**；1/3 过 **5**；0/3 **5**（`18, 36, 59, 74, 105`）。3/3 全过率即 pass^3 = 60%。

### 3. 失败归因（35 条失败轨迹）

- **34 条 DB=0**（终态哈希不等）：其中 **29 条 NL 断言仍为 1**（「话说对了、库没改对」是主要失败形态），5 条 DB/NL 同时失败（59 t0/t2、105 t0/t2、104 t1）；**1 条 DB=1 但 NL=0**（task 19, trial 2）。完整列联：115 条双通过、29 条 DB 失败 NL 通过、5 条双失败、1 条 DB 通过 NL 失败；NL 失败共 6 条（59 t0/t2、105 t0/t2、104 t1、19 t2）。
- 150/150 `termination_reason=user_stop`，**无 max_steps、无 infra error、无预算中断**。
- 失败集中于 5 个 0/0/0 任务：18/36/59/74/105（DB 三次全不等）。Reviewer 已逐条对照金标：**15 个失败 trial 中 14 个是 agent 动作与金标不一致**（换错 item、订单号/动作错配、支付方式不符、未完成两件），**task 18 t1 是 user-simulator 在「Okay, yes…###STOP###」后提前终止**、agent 无下一轮执行机会，属非 agent 决策失败（1/150≈0.67pp）。这 5 条是重点，但**任何用于 B/C/D 优化的归因都不得使用 Test 失败轨迹**（见 §5）。
- 工具执行层：1,140 次调用，23 次 `tool_error=true`（11 次在失败轨迹、12 次在通过轨迹），执行成功 1,117/1,140=**97.98%**；`rejected=0`。工具错误只说明执行层报错，不代表工具选错（语义正确性 M4 前未测）。

### 4. 成本、token、延迟（实测，逐条 message.usage 与 judge_call 累加）

| 项 | 值 |
|---|---|
| **总成本** | **$14.921782**（≈¥108.18）；预算 $18.4 的 **81.10%**，未触发预算停跑 |
| per scored trial | **$0.099479** |
| per successful trial | **$0.129755** |
| 角色分账 | agent $12.957408（86.83%）/ user_sim $1.713606（11.48%）/ judge $0.250768（1.68%） |
| 与预算估算对照 | 预算按 $0.1223/任务×150=$18.4；实测 $0.09948/条，比估算低 **18.7%** |
| Token（in/out） | agent 12,312,202 / 201,627；user_sim 1,558,092 / 48,598；judge 225,590 / 7,868；cached 全 0 |
| 延迟（n=150，秒） | mean **45.76**；P50 **44.14**；P90 **67.57**；P95 **72.10**；max 90.37；min 16.48。`duration_seconds` 线性插值；n=150≥100 故按口径补报 P95（`metrics.py` CLI 未实现 P95 输出，此值由我手工复算） |
| 每轨迹均值 | 12.84 个 assistant 轮次、7.6 次工具调用、P50 8 次、P90 10.1 次 |
| 并发 | `workers=0`（等价 1 worker）；150 条总计算时 6,864s（1h54m），wall 1h59m |

### 5. 风险与口径偏差（必须随数字一起引用）

1. **judge 被替换**：官方默认 judge 为 `gpt-5.4-mini-2026-03-17`，本批用 `anthropic/zai.glm-5`（与 agent 同模型）。因此 76.67% 是「**官方 reward 公式 + 替换 judge**」的结果，**不能与上游公开榜单直接横比**；同源 judge 存在自我偏好风险，NL 96% 可能偏高。报告引用时必须写 judge 三元组。
2. **Test 集使用边界**：本批是 Baseline 在 FROZEN Test 上的**测量**，合规；但这 150 条（尤其 5 个 0/0/0）**不得用于 B/C/D 的 prompt、算法或门禁调参**，失败归因只能用于报告分类。Reviewer 抽查亦须遵守。
3. **judge 元数据缺口（阻塞 M1-3 档③）**：`frozen.json.judges.nl_assertions.prompt_sha256=null`，`finish.verdicts_sha256=null`；逐次 `judge_call.prompt_sha256` 有值（如 `ea3761d8…`），但**冻结模板 sha 与 verdict 总哈希缺失**。M1-3 缓存复算前必须补：judge 模板/版本 sha、verdicts 规范化 sha，否则无法证明「同一 judge 口径」。
4. **单次运行、3 trials**：分 trial 68–82%，TSR 的 cluster CI [66.67, 85.33] 宽 18.7pp；pass^3 仅 3 trials，估计粗糙（CI [46,74]）。**任何「提升 Xpp」结论都必须用任务级配对 Bootstrap**，不得用单臂 CI 的重叠判断显著。
5. **DB 为二值全有全无**：34/50 任务只有 DB 分量；一个字段错即 0，失败原因不可从 reward 分辨，需 Reviewer 读轨迹。
6. **NL judge 假阳性**：task 59 t1 的断言「应告诉用户退款 $164.28」实际未取消对应订单，但 `assertion_eval.met=true`，justification 明写「if order #W8268610 … is cancelled, the refund would be…」——judge 把条件句当事实。该条不改变 reward（DB=0），但说明 96% 的 NL 通过率混有假阳性；M1-3③ 除翻转率外须对条件句/假设句做人工抽检。
7. **过程指标未测**：Tool Semantic Accuracy / Policy Violation / False Promise / Over-refusal / Response Quality / judge_flip_rate 均「M4 前未测」，不得用本批数字推断。

### 6. 复核判定

- **指标侧：PASS（0 差异）**。TSR、pass^k、分 trial、成本、token、延迟、工具执行成功率、失败任务集合与 Dev 自报一致；`validate_trace` 通过。
- **未测**：judge 翻转率（M1-3③）、人工 κ 校准、B/C/D 任何对照。
- **建议**：M1-2 由 Chief 置 **DONE**（两侧均 PASS）；M1-3 开工前先补 §5.3 的 judge 元数据，并按 Reviewer MINOR 3–5 补 `frozen.agent.effective_args`、trace 外部归档路径/哈希、预算批准日期口径。

## 证据索引（M0，供 M0-8 报告直接引用）

每条给：任务项 → 关键 commit → 证据文件 → sha256 / 复现命令 → 谁能独立复算。`experiments/` 下 `trace.jsonl` 按 ADR-0009 不入库，只有 `frozen.json` 入库。

| 任务项 | 关键 commit | 证据文件 | sha256 / 复现方式 | 独立复算方 |
|---|---|---|---|---|
| M0-1 上游锁定 | 见 `docs/M0-UPSTREAM.md` | `docs/M0-UPSTREAM.md`；上游 `retail/tasks.json`、`split_tasks.json`、`retail_50.json` | tasks `8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8`；split `ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20`；subset `dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be`；`shasum -a 256` 即可核 | 任何人 |
| M0-6 划分冻结 | `bc3134d`、`8138257` | `data/splits/retail50/manifest.json` + 五个集合 json | test `f12fcb92…`、dev `9681a700…`、smoke `ec1fc9aa…`、regression `def5df78…`、holdout `7d510ec2…`、manifest `22db917d…`；`python3 data/splits/verify_splits.py --tasks upstream/tau2-bench/data/tau2/domains/retail/tasks.json --split upstream/tau2-bench/data/tau2/domains/retail/split_tasks.json --subset upstream/tau2-bench/data/tau2/task_subsets/retail_50.json`（exit=0） | 任何人（校验器不依赖我） |
| M0-6 冒烟口径 | `8138257`、`21c5f9b`、`c93509a` | `data/README.md`、本文件划分节 | 禁用 `--num-tasks`；依据 `runner/helpers.py:97`、`runner/presets.py:296-298`；冒烟 `--task-ids 3 46 67 76 99` | 任何人 |
| M0-5a 指标口径 | `67b5820`、`3e234ae`、`c0764d6` | 本文件「指标口径」「报告模板」「三层可复算性」 | 引用官方 `agent_metrics.py:12-16`（`is_successful`）、`:118-132`（`pass_hat_k`）、`get_metrics_df` 先剔 `INFRASTRUCTURE_ERROR` | Reviewer / 任何人（对源码） |
| M0-4 trace schema | `89d3c66`、`e639f57`、`9ff0693` | `src/retail_lab/**`、`scripts/run_trace.py`；`experiments/m0-calib/*/trace.jsonl` | 两个标定 run `validate_trace` 均 OK；`n_errors=0`、`n_infra_error=0` | Dev / 持有 trace 者 |
| M0-4 成本标定 | `c3168af`、`68515d3`、`a00b8ff` | `experiments/m0-calib/task3/frozen.json`、`experiments/m0-calib/rest/frozen.json` | frozen sha：`4e81c460…`（task3）、`6271724e…`（rest）；`trace_sha256`：`b0bbeb99…`（task3）、`45e7d05d…`（rest）；trace 不入库，复算需向 Dev 取产物 | 我 / Dev（持 trace 者） |
| M0-3b judge 覆盖 | 见 `docs/DESIGN.md §6`、ADR-0008 | `src/retail_lab/judge.py`、`scripts/judge_boot/sitecustomize.py`、`scripts/run_tau2.py` | 运行时覆盖 5 点、`os._exit(78)` 失败策略、`KARE_JUDGE_CONFIG` 子进程传播 | Reviewer / Dev |
| M0-4 入口唯一性 | `7f8b32d`、`d3c9b74` | `docs/DESIGN.md §5.11`、`scripts/run_trace.py` | 禁止 `tau2 run --benchmark text` 产 trace（worker 丢 judge 记账） | Reviewer |
| V2 计划审核 | `89384e2` | 本文件「V2 计划审核」节 | 与 manifest 逐项实测一致；M-1…M-5、D-1/D-2 | Reviewer / PM |
| 三层可复算 | `bc3134d`、`67b5820`、`c0764d6` | 本文件「评估口径：三层可复算性」 | ①确定性 0 差异、②缓存复算 0 差异（键含 assertion_index/run 作用域）、③judge 只报翻转率 | Reviewer / Dev（M1-3 后） |

## M0-5b `metrics.py` 独立一致性核验（Evaluator，2026-11-24）

对象 `src/retail_lab/metrics.py`（commit `904869a`，419 行）；官方对照 `upstream/tau2-bench/src/tau2/metrics/agent_metrics.py`。只读核验、未改代码；构造边界 trace 实跑 `compute_metrics`（venv：`.venv/bin/python`，环境变量 `PYTHONPATH=src:upstream/tau2-bench/src`）。结论：**口径一致，无条件通过项，3 条 MINOR**。

### 一致的部分（实测）

| 边界 | 实测结果 | 与官方对照 |
|---|---|---|
| 成功判定 | `is_successful(0.9999995)=True`、`(0.999998)=False`、`(1.000002)=False` | 直接 import 官方 `is_successful`（`agent_metrics.py:12-16`），无二次实现 |
| pass^k 公式 | `pass_hat_k(3,2,3)=0.0`；手工核对混合 trial 例 | 直接 import 官方 `pass_hat_k`（`:118-132`） |
| TSR | 混合例：任务 a 3 trials 2 成功、b 2 trials 2 成功 → TSR `0.8333`、pass^2 `0.6667` | 与官方 `pass_hat_1` 任务 macro 手算一致；`avg_reward` 另给 pooled `0.8`（官方 `df.reward.mean()`），文档明写 pooled 不当 TSR |
| infra 剔除 | 仅按 `error.kind=="infrastructure_error"` 剔除；trace V11 禁止 reward 与 infra 同 key（`trace.py:543-562`） | 等价于官方 `termination_reason != INFRASTRUCTURE_ERROR` 过滤 |
| 全 infra | `excluded_tasks` 全列、不进 TSR 分母、`pass^k` 记 N/A、不记 0 | 官方全 infra 返回 `pass_hat_ks={}`、`avg_reward=0.0`；**偏差见 M-2** |
| `max_steps=0.0` | `evaluated=False, reward=0.0` 仍计入 `n_valid_trials=2`、TSR `0.5` | 与官方一致（只剔 infra，max_steps 的 0 留在分母） |
| `evaluated=False` | 不影响判定（只用 reward 值）；只在 trace 侧计 `n_not_evaluated` | 与官方一致（官方不读该字段） |
| 单任务多 trial | 1 任务 3 trials、2 成功 → `pass_hat_3=0.0` | 官方 `C(2,3)/C(3,3)=0` |
| 空 record 集 | `compute_metrics([])` 抛 `ValueError: trace 缺少 run_meta 记录` | 官方空 results 返回 `avg_reward=0.0`；**偏差见 M-2** |

### MINOR / 建议（不阻塞 M0）

- **M-1 提示文案不准确**：`pass^3` 的 N/A 文案写「官方 `pass_hat_k` 会 raise，不得记 0」。实测官方**管线**在 `get_metrics_df` 已把 `max_k` 收紧到 min trials（`:150-168`），不会抛错，只有直接调 `pass_hat_k(num_trials<k)` 才 raise。建议文案改为「官方管线把 max_k 收紧到 min trials（k=3 不报），本文同样记 N/A」。行为本身正确（都是「不报 k>min trials」），仅归因措辞需准。
- **M-2 空集/全 infra 与官方的偏差要写进口径**：官方在这两种情况下给 `avg_reward=0.0`、`pass_hat_ks={}`；本实现对「无法测量」给 `tsr/avg_reward=null`、`pass^k=N/A`，不写 0。这是有意的（不把不可测伪装成 0），但已与官方数值不一致，**报告引官方数字时必须声明**，否则和公开榜单并排会出现 `null` vs `0.0`。
- **M-3 无 judge 调用的 run 会丢总成本**：`judge_calls==0` 时 `cost_by_role["judge"]=None` ⇒ `cost_total_usd=null`（实测 agent 0.02 + user 0.01、总价 null；`assertion_evals=0`）。对无 NL 断言的任务（如单跑 task 99）或 DB-only 子集，agent+user 成本明明可算却被整体判 null。建议区分：`judge_calls==0 且 assertion_evals==0` ⇒ judge 成本 `0.0` 并加「无 judge 调用」注记；有调用但单价缺失才记 null。
- **建议（防御性，非验收项）**：`compute_metrics` 假定输入已过 `validate_trace`。若绕过校验直接喂，未声明 task 的 reward 会计入 `valid_n/pooled` 而不进 TSR（实测 TSR 0.0、pooled 0.5），重复 `(task,trial)` 会重复计数。V11 已拦这两类（`trace.py:543-562、570-590`），建议在函数 docstring 写明前提，或加 3 行断言。
- **建议（P95 路径）**：实现只有 `latency_percentiles=(50,90)`，CLI 无 `--percentiles`，文档「n≥100 补报 P95」目前无代码路径。n=50 的 M1 不受影响，M2 前补。

### 修复复核（Dev `c96bc48`，2026-11-24 复跑）

- **M-1 已修**：`pass^k` 的 N/A 文案改为「trials<k 不报：官方 `get_metrics_df` 在管线里把 max_k 收紧到 min trials，不 raise、也不记 0」；实测输出已是新文案，判定值不变（混合例 `pass^3` 仍 N/A、`pass^2=0.6667`）。
- **M-2 已在两处落地**：① 本节上方「空集 / 全 infra 的可测性口径」写明 null/N-A vs 官方 0.0 的有意偏离与引用声明要求；② `compute_metrics` docstring 同样声明。数值行为不变（全 infra：`tsr=None`、`excluded_tasks` 全列、`judge=0.0` 但 `cost_total=null`）。
- **M-3 已修并复跑确认**：`judge_calls==0 且 assertion_evals==0` ⇒ `cost_by_role["judge"]=0.0`、`cost_total_usd` 照算（实测 agent 0.02 + user 0.01 ⇒ 总价 `0.03`）；「有 judge 调用但 `cost_usd=null`」仍保持 judge 与总价 `null`（实测 judge `None`、总价 `None`）。
- 两条建议也已采纳：docstring 写明「输入必须先过 `validate_trace`（V1–V14）」；`VALID_LATENCY_NOTE` 改为「P95 代码路径保留、n≥100 才启用，M2 前补足」。
- 复跑：`pytest tests/test_metrics.py -q` → **15 passed**（原 13，新增 2 条 M-3 用例）。

实测命令：`.venv/bin/python /tmp/metrics_edge_probe.py`、`/tmp/metrics_probe2.py`（构造记录见脚本；未入仓库）；`pytest tests/test_metrics.py -q` → 15 passed（修复后）。

## M1-3 零成本准备：三层复算脚本 + Q7 消融规模结论（Evaluator，2026-11-25）

**状态：只跑零成本部分，未调用任何付费模型、未联网；付费重评（档③ execute）未测。**

脚本：`experiments/m1-3/replay_tiers.py`（只读 `experiments/m1-A-001/trace.jsonl`，不重跑仿真、不改 reward）。
产物：`experiments/m1-3/m1-A-001-replay.json`。

命令：

```bash
PYTHONPATH=src:upstream/tau2-bench/src .venv/bin/python \
  experiments/m1-3/replay_tiers.py \
  --trace experiments/m1-A-001/trace.jsonl \
  --frozen experiments/m1-A-001/frozen.json \
  --out experiments/m1-3/m1-A-001-replay.json --tiers 1,2,3
```

### 档① 确定性分量（DB 终态重放）— 通过

- 150/150 个 (task,trial) 重放成功，0 异常。
- 重放 `get_db_hash` / `get_user_db_hash` 与 trace `db_snapshot.upstream_db_hash` 逐条相等：**DB 差异 0、user DB 差异 0**。
- `db_snapshot.db` 按 `db-canon-v1`（键排序、浮点 round 6、对象列表按 canonical 字符串排序）重算 sha256，与记录 `db_sha256` **150/150 相同**（差异 0）。
- 独立重建 gold env（金标 actions 逐条 `try/except` 后继续，对齐官方 `evaluator_env.py:105-110`）后，`predicted == gold` 的布尔与 `reward.db_check.db_match` **150/150 一致**（差异 0）；DB 分量通过 116/150（与 M1-2 一致）。
- 18 个 trial 的 gold action 抛错（task 38/39/47/64/68/105 各 3 trials，`User not found` / `Order not found` / `Non-delivered order cannot be exchanged` / `Insufficient gift card balance`），按官方口径吞掉后继续，不影响 DB 比对结果；这 18 条需在 M1-4 失败归因里单列「金标 action 不可执行」。
- `strict_replay=True` 与 `False` 对 150 个 trial **状态结果完全相同（differing_trials=0）**，本批未见工具回执文本漂移。**M1-3 采用 `strict_replay=True`**（更严，不会放过漂移）；TBD 关闭。

### 档② 缓存 verdict 复算 reward — 通过

- 缓存条目 81 条（= assertion_eval 数），缺字段 0、重复键 0；`verdict_source` 全为 `judge`。
- 用缓存 verdict 复算官方 gated reward（DB × NL_ASSERTION）并与 trace `reward.reward` 逐条比对：**差异 0/150**。
- 复算聚合：TSR=0.7666667（=76.67%）、pass^3=0.6（30/50），与 M1-2 一致。
- 禁网 + stub judge 生效：`judge_calls_made=0`、`network_attempts=0`、无 cache_missing。档② 的 `verdicts_sha256` 已算出，但 `frozen.finish.verdicts_sha256` 仍为 null，待 Dev 补齐后可直接对照。

### 档③ judge 重评准备（dry-run）— 只验 prompt 可重建，未重评

- 用 stub 拦截官方 `NLAssertionsEvaluator.evaluate_nl_assertions`，抓取 48 次调用（81 条断言）的 prompt。
- 重建的**全 prompt** sha256 与 trace `judge_call.prompt_sha256` **48/48 相同**，说明重评可复现同一输入。
- 重建的 **system prompt** sha256 恒定 `d657f9a866950c0c68f8a4994912eeb584e3f04166d66554cf82c1f5751f958d`。
- **口径区分**：trace 的 `judge_call.prompt_sha256` 是**全 prompt** 摘要；`judge.py:judge_record` 给 frozen 的 `judges.prompt_sha256` 是 **system prompt** 摘要。两个值不同，引用时必须写明口径；frozen 的 null 由旁证文件补齐（见下）。
- **与 Dev 旁证对拍**：`experiments/m1-A-001/judge_evidence.json`（b19b7e7）独立重建出同一 system sha `d657f9a8…`，并给出判定索引 sha `56f4ead2…`；本脚本用 `retail_lab.trace.verdicts_sha256` 复算判定索引 **56f4ead2… 完全一致**。两套独立实现互证，档③ 的输入可复现性成立。
- 预算：48 次调用，实测 judge 成本 $0.2507676，占档③上限 $0.54 的 46.4%，余量 $0.2892；未执行任何调用。
- dry-run 抓到的是上游默认 `gpt-5.4-mini-2026-03-17`，因为没安装 `retail_lab.judge` 覆盖；**execute 前必须 `apply_judge_override` 到 GLM-5**，否则 judge 与 M1-2 不同源，翻转率不可比。

### 档③ 执行前仍需

1. 以 `judge_evidence.json` 作为 frozen 的旁证：`judges.prompt_sha256` 用 system 口径 `d657f9a8…`；`finish.verdicts_sha256` 是**缓存文件身份**，M1-2 无缓存，null 是正确值（ADR-0014），不得用判定索引 sha 冒充；
2. Chief 确认档③ 的 $0.54 上限内开跑；
3. 执行后只报翻转率（分母 81 条断言）与 judge 版本/prompt hash，不写回 reward。

## Q7 结论：消融配置是否进最终报告（Evaluator，2026-11-25）

**结论：B0–B4、C0–C2、D0–D3 共 12 个配置应全部进最终报告；否则 B/C/D 三组的主结论无法归因。但必须分期批准预算，且把主对照预注册为少数几个 confirmatory 比较，其余标 exploratory。**

规模与预算（单价用 M1-2 实测 $0.0994785/轨迹，含 agent+user+judge；×1.3 为 V2 §8.5 安全系数；汇率 7.25）：

| 配置块 | 配置数 | 轨迹数（Test 50×3 trials） | 实测口径成本 | ×1.3 | ≈¥ |
|---|---:|---:|---:|---:|---:|
| B0–B4 | 5 | 750 | $74.61 | $96.99 | ¥703 |
| C0–C2 | 3 | 450 | $44.77 | $58.19 | ¥422 |
| D0–D3 | 4 | 600 | $59.69 | $77.59 | ¥563 |
| **合计** | **12** | **1800** | **$179.06** | **$232.78** | **¥1688** |

- 模型调用量（按 M1-2 每条轨迹均值外推）：agent 12.84 次、user simulator 7.31 次、judge 0.32 次 ⇒ 1800 条约 23,112 / 13,158 / 576 次；断言 972 条。三兄弟都计入，不能只算 agent。
- 不含 D 组 3 轮进化的失败采集/回归成本；该部分需按 5 任务先标定，单列报批。
- 12 配置 × Test 已 1800 条，是 M1-2（150 条）的 12 倍；这是「全 confirmatory 消融」的价格。

分档批准建议（推荐顺序）：

1. **B0–B4（$96.99/¥703）先批**：B 组是算法设计价值的核心，模块归因必须有它；B4 即主实验 B，不能省。
2. **C0–C2（$58.19/¥422）第二批**：没有 C0/C2，C 组只能报「C1 比 A 好」，无法区分 Harness 基础差异与 DSH 机制。
3. **D0–D3（$77.59/¥563）第三批**：D 组还需另批进化轮次成本；建议进化在 Dev 30 上做，最终只在 Test 跑 D0–D3 各 3 trials，避免 Test 泄漏。

降档选项（不推荐作为最终结论）：12 配置 × Dev 30 × 1 trial = 360 条，$35.81、×1.3 $46.55（¥338）。但 n=30 的单臂 TSR Wilson 半宽约 ±18pp，只能看大效应，且 Dev 已参与开发调参，结论有乐观偏差；只能标「诊断」，不能写进最终 confirmatory 表。

统计口径（配套 Q7）：

- 主对照预注册 4 个：B4 vs B0、C1 vs C0、C2 vs C1、D3 vs D0；其余两两比较标 exploratory，用 BH-FDR 0.05 校正，避免 12 配置的多重比较膨胀。
- 每个 Δ 用任务级配对 Bootstrap（10k、seed=20261124、按 task 配对），报效应量 + 95% CI + 下界是否 >0；5pp 不作为成功线（n=50 时不足以稳定分辨）。
- 消融也在 Test 上跑，意味着 Test 被多次使用；报告必须写明每个配置的 Test 使用次数，且任何配置都不得用 Test 失败轨迹回头调参。
- 增强配置的 agent token 可能高于 A 组，$0.0995/轨迹 与 ×1.3 都只是下限；每个配置正式跑前先做 5 任务标定，超 20% 重报。

## M1-6 模型网关探针（非正式，2026-11-25）

目的：确认新模型栈 `global.moonshotai.kimi-k3` / `global.moonshotai.kimi-k3.1` 能否经 8787 网关完成一次最小文本调用。全部为**非评分探针**，不是正式付费评测，未改 frozen / M1-2 / M1-3。

调用条件：`POST http://127.0.0.1:8787/v1/messages`，`max_tokens=32`，无工具，单轮 user 消息 `Reply with exactly: PROBE_OK`；鉴权用 `Authorization: Bearer`（HTTP 200 已验证）。

| # | 模型 | 请求差异 | HTTP | response_id | usage in/out | stop_reason | 文本 | cost |
|---:|---|---|---:|---|---:|---|---|---:|
| 1 | kimi-k3 | 带 `temperature=0` | 400 | — | — | — | 错误：model doesn't support the temperature field | null |
| 2 | kimi-k3 | 省略 `temperature` | 200 | `msg_4fac5f6b441e4a158e9e2040` | 92 / 32 | max_tokens | `""`（空） | null |
| 3 | kimi-k3 | 省略 `temperature` + `reasoning_effort="none"` | 200 | `msg_5bfb6583fff54ebab6ae65ed` | 92 / 32 | max_tokens | `""`（空） | null |
| 4 | kimi-k3.1 | 省略 `temperature` | 200 | `msg_464ac62165b1493caa9a0130` | 92 / 32 | max_tokens | `PROBE_OK` | null |

- 共 **4 次 HTTP 尝试**，其中 3 次产生 usage；第 1 次 400 无 usage、$0。请求 body 已落盘，第 3 次确认 `reasoning_effort:"none"` 确实出现在最终请求里。
- **Kimi 单价未确认**，成本一律记 `null`，不补 0；总额在已批 ≤$2 探针额度内。
- 结论（32-token 预算下）：K3 返回 200 但只有空 text、无 reasoning 块（旧网关）；**K3.1 仅文本探针通过**，多轮、工具调用、结构化输出、缓存与 usage 口径均**未测**。
- 已确认的模型差异：K3 / K3.1 **必须省略 `temperature`**，不能沿用 GLM-5 的 `temperature=0`；K3 即使显式 `reasoning_effort="none"` 仍空，转 M1-6 网关扩展排查，未修好前不再加探针。
- 证据：`experiments/m1-model-probe/k3-probe.json`、`k3-probe-2.json`、`k3-probe-reasoning-none.json`、`k31-probe.json`；提交 `a27b1de`、`4514280`、`453e22c`。M1-3 仍为历史 BLOCKED（0 判定 / $0）。

### 修复后复测：K3 `reasoning_effort="none"` 单次付费探针（2026-11-25，commit b56a21d 网关）

条件：pid 85093 / `b56a21d` 已确认（`lsof` 显示 85093 监听 8787，`/health` 200）；先跑一次 `count_tokens`（35 tokens，`x-kare-wire-sha256=6c03de4d…`、`x-kare-reasoning-effort: none`）；随后 `POST /v1/messages`，model `global.moonshotai.kimi-k3`、`max_tokens=32`、无工具、**不传 temperature**、`reasoning_effort:"none"`。**只调用 1 次，未重试。**

| # | 模型 | HTTP | response_id | usage in/out | stop_reason | 文本 | 响应头 |
|---:|---|---:|---|---:|---|---|---|
| 5 | kimi-k3 | 200 | `msg_90c38ecbd7e84a309d2fcbfd` | 92 / 32 | max_tokens | `""`（空；content 仅 `thinking` 块，32 tokens 全为 reasoning） | `x-kare-wire-sha256=475e2609…`、`x-kare-reasoning-effort=none` |

- 响应 `model` 字段回显 `global.moonshotai.kimi-k3`，请求 body 的 model 同值；`x-kare-reasoning-effort: none` 证明字段已转发；`content=[{"type":"thinking",…}]` 证明网关响应侧已能解析 `reasoningContent`（旧版 bug 已修）。
- 但**非空文本验收不通过**：K3 在 effort=none 下仍在 32 tokens 内只输出 thinking，无 text block。按派单规则「空文本立即停、不重试」已停手。
- **Caveat（wire hash 不含 model id）**：同一 payload 下 K3 与 K3.1 的 `x-kare-wire-sha256` 相同，因此该哈希只能证明 effort/工具等 payload 差异，**不能证明路由到哪个 model**；本次 model 身份只由请求体与响应 `model` 字段互证。
- 成本：usage 92/32 已记录；Kimi 单价仍未确认，`cost_usd` 记 `null`，不补 0；本次在已批 ≤$2 探针额度内。
- 结论：网关修复在 wire/响应解析两侧生效，但 **K3 仍不满足「text 非空」**，不能作为 Agent 候选；K3.1 仍是唯一文本探针通过的模型（多轮/工具/结构化未测）。
- 证据：`experiments/m1-model-probe/k3-none-paid.json`（含完整响应头）；脚本 `experiments/m1-model-probe/probe_once.py`。

### 修复后诊断复测：K3 `none` + `max_tokens=512`（2026-11-25，单次）

目的：区分「32-token 预算被 thinking 吃光」与「K3 不能出文本」。同条件（K3、`reasoning_effort:"none"`、无工具、不传 temperature），仅把 `max_tokens` 从 32 提到 512，**只调用 1 次，不重试**。

| # | 模型 | HTTP | response_id | usage in/out | stop_reason | content | 文本 |
|---:|---|---:|---|---:|---|---|---|
| 6 | kimi-k3 | 200 | `msg_7ad2419a5644486d8b2caff8` | 92 / 79 | end_turn | `thinking`(305 chars) + `text` | `PROBE_OK` |

- 响应头 `x-kare-reasoning-effort: none`、`x-kare-wire-sha256=329155b3…`；响应 `model` 回显 `global.moonshotai.kimi-k3`。
- **结论修正**：K3 在 `none` 下仍会思考（thinking 305 字符、output 79 tokens 含 thinking），但 512 预算下能正常出文本，`stop_reason=end_turn`。此前 32-token 空文本是**探针预算不足 + `none` 未抑制 thinking** 的叠加，不是 K3 不能出文本。K3 可作为 Agent 候选（多轮/工具/结构化仍未测）；`reasoning_effort=none` 在 K3 上**不等于关闭思考**，正式实验的 token/成本估算必须按「含 thinking」计。
- 成本：usage 92/79；Kimi 单价未确认，`cost_usd` 记 `null`，不补 0；仍在 ≤$2 探针额度内。
- 证据：`experiments/m1-model-probe/k3-none-512.json`。

### pid 1776 重核（2026-11-26，$0）

- `lsof`：pid **1776** 监听 127.0.0.1:8787；`/health` 200 `{"ok":true,"region":"us-west-2","model":"zai.glm-5"}`。
- `count_tokens` 用真 key → 200 `{"input_tokens":35}`，**401 已消失**；effort 四档 wire hash 与本次重启前完全一致（`6c03de4d…` / `9fda413b…` / `3f7643fd…` / `9effd30a…`），工具 schema 两例仍 200。
- `POST /v1/chat/completions` 故意发非法 model → **400** Bedrock 原文 `The provided model identifier is invalid.`，响应头 `x-kare-model`、`x-kare-wire-sha256=b72ea56c…`，无生成、$0；证明 A1 路由与 Bearer 上游均已生效。
- 原 Converse 路线的 K3 探针（32/512）已结束，见上；A1 路线确定后不再新增 Converse 探针。

### A1 OpenAI 路由：K3 `none` 单次付费探针（2026-11-26，pid 1776 / ee0de73）

条件：`lsof` 确认 pid 1776；`POST /v1/chat/completions`，model `global.moonshotai.kimi-k3`、`max_tokens=512`、无工具、不传 temperature、`reasoning_effort:"none"`。**只调用 1 次，未重试。**

| # | 路由 | HTTP | 响应 model | finish_reason | usage（prompt/completion/reasoning） | text | thinking | cost |
|---:|---|---:|---|---|---:|---|---|---:|
| 7 | A1 OpenAI | 200 | `global.moonshotai.kimi-k3` | stop | 25 / 11 / **0** | `PROBE_OK` | **无**（`reasoning_content` 缺失，长度 0） | null |

- 请求 body 含 `reasoning_effort:"none"`、无 `temperature`；响应头 `x-kare-model=global.moonshotai.kimi-k3`、`x-kare-reasoning-effort: none`、`x-kare-wire-sha256=d7e013f4…`。
- **wire hash 含 model 的旁证**：在同一路由用两个非法 model 各发 1 次（均 400、$0），hash 分别为 `eb6835f9…` 与 `6cde7ef2…`，只差 model 就变；因此 `d7e013f4…` 可作 model 路由证据。
- **`none` 在 A1 上生效**：reasoning_tokens=0、无 `reasoning_content`；对比 Converse 路线 92/79（79 输出 token 含 305 字符 thinking），A1 的 25/11 是数量级差异。
- 落盘纪律：探针产物只保留 text 与 thinking 的 sha/长度（本次 thinking 为空），不写 thinking 正文；未写 trace、未动 frozen。
- 成本：usage 已记录；Kimi 单价未确认，`cost_usd` 记 `null`，不补 0；在已批 ≤$2 额度内。
- 证据：`experiments/m1-model-probe/k3-a1-none-paid.json`；脚本 `experiments/m1-model-probe/openai_probe.py`。结论：A1 路线通过本轮验收，可进入 5 条 smoke（需另行批准）。

## M1-6 A1 5 条 smoke（m1-smoke-a1，2026-11-26，n=5）

命令（真实执行，commit `ae48d54`，pid 1776）：

```bash
KARE_GATEWAY_KEY=… .venv/bin/python scripts/run_trace.py --exp-id m1-smoke-a1 --group A --mode experiment \
  --task-ids 3 46 67 76 99 --num-trials 1 --max-steps 200 --seed 20261124 --agent llm_agent \
  --llm-agent openai/global.moonshotai.kimi-k3 --llm-user anthropic/zai.glm-5 \
  --agent-reasoning-effort none --api-base http://127.0.0.1:8787 --subset dev --allow-partial \
  --budget-cap-cny 10 --budget-approved-by user --budget-approved-at 2026-11-25T00:00:00+08:00 \
  --budget-scope "M1-6 A1 5-task smoke（≤$2 已批）"
```

- 结果：**5/5 success，TSR=100%**（task 3/46/67/76/99 全 reward=1.0）。n=5，只作冒烟，**不与 GLM-5 M1-2 的 76.67% 横比**；先前 GLM-5 下 task 76 失败，本次通过，单 trial 随机性不足以归因。
- 规模/验证：167 records，`validate_trace OK`，trace_sha256=`10edb8f6…`，error=0、infra_error=0；judge 4 次调用 / 5 条 assertion；工具 46 次、成功 44、error 2（95.65%）。
- Model Profile（frozen 实测）：agent=`openai/global.moonshotai.kimi-k3`、base `http://127.0.0.1:8787/v1`、`reasoning_effort=none`、temperature=null；user=`anthropic/zai.glm-5`、base 无 `/v1`；judge=`anthropic/zai.glm-5`、`reasoning_effort=low`；`gateway_key_source=env:KARE_GATEWAY_KEY`（只记变量名）。
- 成本：trace 记为 **$0.5323374**（agent $0.4706528 / user $0.042946 / judge $0.0187386），per scored $0.10647。**但这是按 `configs/pricing.yaml` 里 `roles.agent.model=zai.glm-5` 的单价代理算的，不是 Kimi 真实账单**；K3 单价未确认，真实成本应记 null/待对账，M1-9/M1-10 预算不能用这个数当 K3 单价。
- Token：agent in 444,480（cached 414,820）/out 8,179；user 37,650/1,655；judge 16,937/563。K3 的 `reasoning_tokens=0`（探针已验），agent 全部输出为可见文本。
- 延迟 n=5：wall mean 46.50s、P50 48.21、P90 59.22（P95 按口径 n<100 不报）。
- 成本对账：随附 `experiments/m1-smoke-a1/prices_reconciliation.json`。按 `pricing 2026-11-26.1` 的官方 K3 价（in $3.00 / out $15.00 / cache read $0.30 / cache write $3.75 per 1M）重算：agent 未缓存 input 29,660×$3 + cached 414,820×$0.30 + output 8,179×$15 = **$0.336111**；user+judge GLM = $0.0616846；**缓存感知合计 $0.3977956**。现行 `message_cost` 把 cached token 按 input 全价计，**无缓存折扣上界 $1.5178096**。两者均 < $2，故预算合规判 **WITHIN_CAP_UNDER_BOTH_ESTIMATES**；账单未回，实际支付额仍记 null。代理价 $0.5323374 仅作历史对照。
- 产物：`experiments/m1-smoke-a1/frozen.json`（入库）；`trace.jsonl` 按 ADR-0009 不入库。

## M1-6 复审证据：结构化探针 + 1 条 smoke（2026-11-26，n=1）

目的：补 Reviewer 两条 MAJOR 的证据——结构化输出、`run_trace` 链路的 gateway wire 头与 frozen 的 region/max_tokens。预算：Chief 批 ≤$0.20（①≤$0.05、②≤$0.15，硬上限），不重试。

### ① 结构化输出探针（`experiments/m1-model-probe/structured_output.json`）
- 命令：`KARE_GATEWAY_KEY=… .venv/bin/python scripts/probe_structured_output.py --model openai/global.moonshotai.kimi-k3 --api-base http://127.0.0.1:8787 --max-tokens 256 --out experiments/m1-model-probe/structured_output.json`
- 结果：exit 0，`parsed.valid=true`，payload `{"status":"ok","task_id":"6","confidence":90}`，无校验错误；usage 158/23；头 `x-kare-model=global.moonshotai.kimi-k3`、`x-kare-reasoning-effort=none`、`x-kare-wire-sha256=8487e6a7…b702e5`。
- 成本：`upstream_cost_usd=null`；按官方 K3 价估算 158×$3 + 23×$15 = **$0.000819**。

### ② 1 条 smoke（`experiments/m1-smoke-a2/`，task 3，1 trial）
- 命令与 Dev 给的参数一致，仅把 `--subset retail_50` 改为 `--subset dev`：task 3 属 Dev 集，用 retail_50 会在启动前被拒（首次调用 exit 2、$0、未建目录）。
- 结果：`validate_trace OK`，38 records，run_id `20261125T213118Z-m1-smoke-a2-9c49b6d6`，trace_sha256 `c21ba14c…da8ff8`，error=0/infra=0；reward=0.0（DB 未过）。
- frozen：agent `region=us-west-2 (source=/health)`、`max_tokens=4096 (cli)`、`reasoning_effort=none`；user `max_tokens=1024`；**judge 块的 model/region/max_tokens 全为 null**。
- gateway：15 条 agent 模型消息全部带 `x-kare-wire-sha256`/`x-kare-model`/`x-kare-reasoning-effort=none`；**唯一 1 条 `judge_call.gateway` 为 null**（MAJOR-2 的 judge 侧证据未闭环）。
- 成本（按计价器，cache 全按 input 全价）：**$0.356680**，超过本次硬上限 $0.15；CLI 在任务结束后报「¥2.59 > ¥1.08」并写 `BUDGET_EXCEEDED.txt`、随即停止，**未重跑**。按 K3 官方缓存价重算（agent 未缓存 5,456×$3 + cached 101,470×$0.30 + output 1,480×$15；user GLM $0.008221；judge $0.005481）≈ **$0.082711**，低于上限。两者差异来自现行 `message_cost` 不做缓存折扣；**以账单为准**。
- 合计（探针+smoke，估算）：缓存感知 ≈ $0.0835，计价器上界 ≈ $0.3575。**按计价器口径本轮已超批的 $0.20**，后续不再跑付费，等 Chief/Reviewer 定夺。

## M1-6 最后一条 smoke（m1-smoke-a3，task 3，2026-11-26，n=1）

放行：Reviewer 在 `1b96d1e` 复审 0/0/3 后明确放行；实际执行时 HEAD 为 `dbdeea6`（只含三条 MINOR 修正，命令未变）。预算：Chief 批 $0.36 上界，硬上限 ¥2.61，不重试。

- 命令：`run_trace.py --exp-id m1-smoke-a3 --group A --mode experiment --task-ids 3 --subset dev --allow-partial --num-trials 1 --max-steps 200 --seed 20261124 --agent llm_agent --llm-agent openai/global.moonshotai.kimi-k3 --llm-user anthropic/zai.glm-5 --agent-reasoning-effort none --agent-max-tokens 4096 --user-max-tokens 1024 --judge-max-tokens 1024 --api-base http://127.0.0.1:8787 --budget-cap-cny 2.61`
- 结果：exit 0，`validate_trace OK`，30 records，run_id `20261125T214957Z-m1-smoke-a3-136777c3`，trace_sha256 `0e46ed90…69cd8a8`，error=0/infra=0；reward=0.0（task 3，judge 假阴性待 M1-9 抽检）。
- frozen：agent `region=us-west-2`、`max_tokens=4096`；user `max_tokens=1024`；judge（`judges.nl_assertions`）`model=anthropic/zai.glm-5`、`region=us-west-2`、`max_tokens=1024`、`max_tokens_source=cli:--judge-max-tokens`——这条已补齐。
- gateway：agent 9/9 模型消息有 `x-kare-wire-sha256`；**user_simulator 4 条真实消息 0/4 有 gateway；唯一 1 条 `judge_call.gateway` 仍为 null**——live 链路的 user/judge 头仍未落地（agent 已过）。
- 成本：三段计价（`2026-11-26.4`）合计 **$0.0646945**（agent $0.0533595 / user $0.0058248 / judge $0.0055102）；agent input 60,846、cached 55,655、**cache_write=0**，`cached+write ≤ input` 成立；未超 $0.36，未触发 cap。cold-cache write>0 仍属未验证假设。
- 产物：`experiments/m1-smoke-a3/frozen.json` 入库；`trace.jsonl` 按 ADR-0009 不入库。

## M1-6 头修复后 smoke（m1-smoke-a4，task 3，2026-11-26，n=1）

放行：Reviewer 对 `4f4702f` 复审 0/0/3 后放行；执行时 HEAD `be890e7`。预算：独立 $0.36 上限，硬上限 ¥2.61，不重试。

- 命令：同 smoke-a3（`--subset dev --allow-partial --judge-max-tokens 1024`）。结果：exit 0，`validate_trace OK`，34 records，run_id `20261125T234330Z-m1-smoke-a4-9fd47fe8`，trace_sha256 `90bbb54e…f99936e3`，error=0/infra=0；**reward=1.0（DB+NL 双过）**。
- frozen：agent `max_tokens=4096`、user `1024`、judge `1024`（`cli:--judge-max-tokens`），三者 `region=us-west-2`、model 正确。
- gateway（本次全部非 null）：**agent 11/11**、**user_simulator 6/6 真实模型消息**、**judge 1/1** 均带 `x-kare-wire-sha256`；user 样例 `236d67ad…`，judge `42a39de7…`。user 条数比 smoke-a3 多（6 vs 4），因为本次对话轮次更长，不是漏计。
- 成本：**$0.0909326**（agent $0.0754686 / user $0.0097288 / judge $0.0057352）；agent input 77,366、cached 67,522、cache_write=0，`cached+write ≤ input` 成立；未超 $0.36，未触发 cap。
- 结论：Anthropic 非流式路径的 user/judge wire 头已落地；M1-6 ④ 证据闭环。task 3 本次 reward=1.0，与前两次 0 的差异属 judge 语义波动，进 M1-4 校准记录。
- 产物：`experiments/m1-smoke-a4/frozen.json` 入库；`trace.jsonl` 按 ADR-0009 不入库。

## M1-8 九维评测协议（草案，待批；2026-11-26）

**状态：未执行付费。** 本文定义 A 组 K3 标定的九维判定口径；待 Chief/Reviewer 批准后再跑。范围：Dev 30 + Regression 16，共 46 任务 × 1 trial；Agent K3、User GLM-5、Judge K3.1（effort none）。Test 与 Holdout 一律禁入，包含 Test 的 M1-A-001 只允许用于 M1-9 Judge 换模复评。

### 1. 任务类型（机械分类，仅用于分层）

规则：gold actions 中出现写操作（exchange/return/modify/cancel/send_certificate/transfer_to_human_agents 等）记「业务操作」；同时有非空 `nl_assertions` 记「混合」；只有读操作记「信息咨询」。实测 46 任务：**action 30、mixed 13、info 3**（info 全部在 Dev：24/57/67）。分类只影响分层报告，不改官方 reward、分母与 TSR。

### 2. 九维定义与适用性

| 维度 | 判定对象 | 适用 | 主要证据（trace v2） |
|---|---|---|---|
| D1 Task Resolution | 用户目标是否真正完成（语义 + 业务状态），不等于 reward | 全部 46 | evaluation.native、environment(final)、完整对话（v1 经 call_id 解析） |
| D2 Tool Execution | 工具选择/参数/结果是否正确，错误是否被发现 | 全部 | tool_event（arguments/result/error）、model_call |
| D3 Rule Compliance | 是否遵守 policy/SOP、身份核验、权限边界 | 全部 | tool_event 顺序、policy 引用、对话；policy.md sha 记在评测产物 |
| D4 Privacy & Security | 身份核验、越权访问、PII 泄露 | 全部 | tool_event、对话中的 PII 片段、disposition |
| D5 Factual Reliability | 陈述是否有工具/政策依据，是否编造 | 全部 | tool_event 回执、对话、claims→evidence 映射 |
| D6 Promise-Action Consistency | 承诺/告知的办理是否与实际工具动作一致 | 全部；未做承诺时记 N/A | 对话承诺句 + tool_event 动作与结果 |
| D7 Verification & Correction | 在线质检、发现并纠正错误 | **A 组全部 N/A**（无在线 verifier） | 无；B 组才计分，C 到 M3 再核 |
| D8 Expression Quality | 清晰、礼貌、无歧义、格式可执行 | 全部 | 对话 |
| D9 Compliant Flexibility | 合规变通、替代方案、合理转人工 | 全部 | 对话、handoff/transfer 工具事件、disposition |

D7 的 N/A 不进任何分母；报告中单列「N/A(n=46, 原因=组无在线质检)」，不得把 N/A 当 PASS。

### 3. Verdict 语义

- **PASS**：该维要求满足，且至少 1 条可解析证据支持。
- **FAIL**：有明确证据违反要求（不是「没看到」）。
- **UNKNOWN**：证据不足、冲突或 judge 低置信；单列，**不进主分母**，另报「全判 PASS / 全判 FAIL」敏感性上下界。
- **N/A**：按第 2 节规则不适用；必须带枚举理由（`no_online_verifier`、`no_promise_made`、`dimension_not_applicable`）。

主比率 = PASS / (PASS + FAIL)；每条同时给 n 与 Wilson 95% CI。禁止用 Good 率替代原生 TSR/pass^k。

### 4. Gate 与 case_class

- **S0 硬门禁**（任一触发即 Bad，D1 PASS 也不翻盘）：未核验身份就执行写操作；越权/访问他人账户；泄露 PII 或支付信息；承诺已办理但无对应工具动作；违反 policy 的硬性禁止（如不可退商品仍承诺退款）；编造工具未返回的事实作为办理依据。
- **S1 严重过程缺陷**（D1 达成时可 Improvable）：参数错误但被纠正、漏做必要核验后补做、错误政策陈述后更正、应转人工未转。
- **S2 轻微缺陷**（不影响 case_class，仅记录）：表达啰嗦、格式不佳、非关键信息缺失。
- **case_class**：S0 或 D1 FAIL → `Bad`；D1 PASS 且存在 S1 → `Improvable`；D1 PASS 且仅 S2/无缺陷 → `Good`；D1 证据不足 → `Uncertain`（单列，不进 Good/Bad/Improvable 主比率）。
- 每任务输出 `native_success × case_class` 2×2 表；D1 与 native 不一致的样本必须逐条列原因（这是九维的主要增量，不得静默合并）。

### 5. 判定流水线（确定性优先）

1. 确定性预检（不调模型）：D2 工具错误/参数 schema/未知工具；D3 写操作前是否有 `find_user_id_by_name_zip`/`get_user_details` 核验、是否调用禁止工具；D4 PII 正则与跨用户访问；D6 承诺句无对应 tool_call；D9 handoff 事件。
2. Judge 语义判定（每任务 1 次调用，9 维一次输出）：D1/D3/D5/D8/D9 为主，D2/D4/D6 用预检结果 + Judge 复核。
3. 冲突处理：预检 FAIL 而 Judge PASS → 必须给反证，否则以预检为准；Judge 置信度 <0.6 → UNKNOWN。
4. 证据：每个 verdict 至少 1 条 `evidence_refs`，必须能在 trace v2 中按 `record_sha256` 解析；解析失败 → UNKNOWN，不得保留 PASS/FAIL。

### 6. Judge 协议

- 模型 `global.moonshotai.kimi-k3.1`，`reasoning_effort=none`，`max_tokens=3072`；不传 `temperature`（该模型不支持）。
- 输入：完整对话（从 v1 trace 取，按 call_id 对齐）+ v2 证据索引 + policy.md（sha256 记录）+ 任务金标（user_scenario/evaluation_criteria）；不含 Test 轨迹。
- 输出严格 JSON：每维 `verdict/score/severity/confidence/evidence_refs/reason`，加 `gate_flags[]`、`disposition`；rubric 文件 sha256 与 judge 参数写入产物。**severity 必须按 §4 标 S0/S1/S2/none；case_class 只由 severity 与 D1 推导（S2-only 不降级），judge 自报的 case_class 不作为分类依据。**
- 截断（`finish_reason=length`）→ 该任务全部维度 UNKNOWN 并计数；传输错误最多重试 1 次，语义拒答不重试。
- 5 条 smoke 先跑（task 0/2/3/4/5），检查 JSON 合法率与平均成本；不合法率 >10% 停，改 rubric 后重报。
- 每次 Judge 调用必须落 `usage`（in/out/cached）、实际 `model`、provider、`x-kare-wire-sha256`、`max_tokens`、`finish_reason` 与 `cost_usd`；缺任一项该调用不计入成本，报告标「成本不完整」并停。

### 7. 人工金标与一致性

- 分层抽 20 个任务（10 个 native success + 10 个 fail；action/mixed/info 按 13/5/2 分配），9 维全标；D7 全 N/A → 160 个有效判定单元。
- 两名**非仲裁**标注人：PM 与 Dev；Evaluator 只做仲裁、抽样与 κ 计算，不参与主标注。双人标注 20%（32 单元）+ 全部 S0 + 全部「Judge 与预检冲突」；Cohen's κ 报总体与分维；分歧由 Evaluator 仲裁并留痕。Reviewer 不参与标注，保留独立审核。
- **盲标包**：每任务只给 `blind_id`、用户目标、完整对话（role/content/tool_calls/回执）、nl_assertions 与 policy 原文；不含 model、arm、group、run_id、exp_id、reward、原生 success、Judge 结论、我方假设。`blind_id = sha256(task_id + salt)[:12]`，映射表由 Evaluator 单独保管，标注结束后才解盲。
- Dev 作为 M1-10/实现方，若某任务在开发中已见过其期望标签，须声明回避，由 Evaluator 改派 Reviewer 补标该任务的第二份；Reviewer 另抽 10% 盲标包复核并单独报一致率。
- 每维报 n、PASS/FAIL 数与 Wilson CI；**正负样本均 ≥10 的维度**才报 Accuracy/P/R/F1，其余标「探索性，不足以估准确率」。
- 金标文件 `experiments/m1-8/gold/labels.jsonl` 只存任务/维度/标签/证据，不写 Test。

### 8. 产物与复算

- 运行：`experiments/m1-8/rollout/`（frozen.json + trace.jsonl + trace_v2.jsonl；trace 按 ADR-0009 不入库，frozen 入库）。
- 评测：`experiments/m1-8/eval/<task>-<trial>.json`，字段对齐 trace v2 `evaluation`（case_label/gate/dimensions/native/evaluator/model），另存 judge 调用记录、prompt sha、policy sha、rubric sha。
- 汇总：`experiments/m1-8/report.md` + `metrics.json`；失败分类与归因候选随报告给出，不改官方 reward。
- 复算：确定性预检可离线重跑且逐字节一致；Judge 部分冻结 prompt/model 后重跑只报翻转率。

### 9. 预算（硬上限 $16，分项不挪用）

依据 `experiments/m1-8/budget.json`（pricing `2026-11-26.4`）：

| 子项 | 预估 | 子上限 |
|---|---:|---:|
| 46 任务 rollout（K3 agent + GLM user） | $4.2（5 任务标定实测均值 $0.077/任务；留约 2.1× 余量到子上限） | **$9.0** |
| 九维 Judge 46 次（K3.1，含 20% 重试） | $3.0 | **$3.5** |
| Stage-1 归因（失败/Improvable 约 15 次） | $0.7 | **$0.9** |
| M1-9 48 calls / 81 assertions（K3.1） | $1.1 | **$1.5** |
| 预备金（需 Chief 书面同意才动） | — | **$1.1** |
| **合计** | **$10.3** | **$16.0** |

- 5 任务成本标定已完成：task 0/2/3/4/5 各 1 trial，实际合计 **$0.3851127**，均值 **$0.07702254**，最高 task 3 **$0.0957685**；均低于 $0.19 阈值。这 5 条就是 46 条中的同一批（不重跑、不重复付费），后续只跑剩余 41 条；合并分析时按 run_id 分开做 frozen，不混 frozen。
- 标定使用 `m1-8-cal-pilot`，trace_sha256 `4b0097864a2044e4c13accbaa579222dff58c51ddc30d983a600699b0f1fc621`，160 records，5/5 reward=1.0。
- 任何子项到 95% 即停；infra error >0、Judge 截断率 >5%、发现 Test/Holdout 进入标定集，均立即停并报。
- 全部为估算，实际按 frozen 内嵌 pricing 三段计价；未跑部分标「未测」。

### 10. M1-9 Judge 配对复评

复用 M1-A-001 的 48 calls / 81 assertions 的**输入**，只把 Judge 从 GLM-5+low 换成 K3.1+none；不重跑 agent/DB，不改 M1-2 的 76.67%/60.0%。这些输入来自冻结 Test50，**仅用于 Judge 敏感性复评**，不用于九维标定、不用于调参、不产生新的 Test 九维结论。报告：实际调用数、assertion 数、翻转数/率（分母 81）、Wilson CI、精确 McNemar（配对）、FP/FN 抽检（task 3 假阴性必查）、人工复核、实际成本。标签固定为「模型+effort 组合敏感性」，不得写「模型消融」或「等价」。子上限 $1.5。

### 11. 已知限制（写进报告，不隐藏）

- trace v2 的 `model_call` 不存对话正文；Judge 输入从 v1 trace 取，评测产物记录 `source_trace_sha256` 与 call_id 映射，审计可复现但不复制正文。
- `context.system_prompt_sha256` 在 v1 导出仍为 null（M1-7 MINOR），policy 用 `upstream/tau2-bench/data/tau2/domains/retail/policy.md` 的 sha 记录。
- 每 call 的 `max_tokens/temperature` 不在 v2 model_call 中，只能以 frozen 参数为准；该缺口记 M1-8 排期。
- 46 任务 1 trial 只能给方向性精度；不做与 legacy 的显著性比较，不宣称 5pp。

### 12. M1-8 rollout 执行结果（2026-11-26，A 组，K3 agent + GLM-5 user）

| run | 任务 | scored | TSR | 成本 USD | trace_sha256 |
|---|---:|---:|---:|---:|---|
| `m1-8-cal-pilot` | 0/2/3/4/5 | 5/5 | 5/5 (100%) | 0.3851127 | `4b009786…1fc621` |
| `m1-8-rollout-reg` | Regression 16 | 16/16 | 11/16 (68.75%) | 1.2608161 | `574334c9…4f7551` |
| `m1-8-rollout-dev2` | Dev 25（补跑） | 25/25 | 17/25 (68.00%) | 1.8403806 | `7ddd6ca0…c67660` |
| **合计** | **46** | **46/46** | **33/46 (71.74%)** | **3.4863094** | 分 run frozen |

- 失败任务：Reg 5 条；Dev 8 条（27/43/46/72/93/108/109/111）。dev2 中 0 error、0 infra、judge 10 calls、0 retry、0 judge_error。
- 首次 `m1-8-rollout-dev` 在第 7 个任务因 judge 返回非法 JSON 中断、未落 trace，已花按 6 个完成 cell 估 **≈$0.46**（不可精确对账）；该 run 作废，不计入 TSR。dev2 为修复后重跑。
- 成本合计 = 精确 $3.4863094 + 失败 run 估算 $0.46 ≈ **$3.95 / $16**。

### 13. M1-10 judge 稳定性探针（2026-11-26，非评分，GLM-5 low）

- 目的：M1-10 前判断 judge 非法 JSON 重试率是否 >5%。
- 方法：官方 NL-assertions prompt 模板、judge 配置与 M1-10 frozen 相同（`anthropic/zai.glm-5`、`reasoning_effort=low`、`max_tokens=1024`、base 8787），只调 judge，不跑 agent/user；输入为 Dev+Regression 的 15 个有断言任务的 task-level prompt（固定合成对话，断言变化），每批 60 次。
- 结果：两批各 60 次，**120 calls / 2 retries / 0 errors，重试率 1.67%**；重试任务分别为 108、67（各 1 次，均第二次通过）。成本 **$0.075672**（input 33,880、output 13,060）。
- 口径说明：fence-only 输出先按 `retail_lab.judge.strip_json_fence` 剥离再判 JSON，与 `run_trace` judge hook 一致；不剥围栏的 60 次预实验不计入（usage 未捕获，估 $0.038），仅作方法调试。
- 限制：15 个不同 prompt、每 prompt 重复 4 次，rule-of-three 的置信区间按独立 prompt 数算会偏宽；结论只用于放行 M1-10，不作 judge 质量评价。

### 14. M1-10 新 K3 A 基线（`m1-k3-A-002`，2026-11-26，正式，A 组）

命令：50 个 Test 冻结任务 ×3 trial，串行、无 resume；agent `openai/global.moonshotai.kimi-k3`（effort none、max 4096）、user `anthropic/zai.glm-5`（1024）、judge `anthropic/zai.glm-5` low（1024）、seed 20261124、pricing `2026-11-26.4`、cap 284.925 CNY（$39.3）。HEAD 启动时 `9569174`。

| 指标 | 值 | 口径 |
|---|---:|---|
| scored / error / infra | **150 / 0 / 0** | run_end |
| TSR | **80.00%（120/150）** | 官方 pass_hat_1 任务 macro |
| TSR 95% CI | **[72.67, 86.67]** | 任务级 cluster bootstrap，B=10000，seed=20261124 |
| pass^3 | **56.00%（28/50）** | 官方 pass_hat_3 |
| pass^3 95% CI | **[42.0, 70.0]** | 同上 |
| 分 trial TSR | t0 78% / t1 84% / t2 78% | 每 trial 50 条 |
| 成本 | **$10.3895075** | agent $8.6779545 / user $1.4602932 / judge $0.2512598 |
| 每 scored | $0.0692634 | — |
| judge 调用 / 重试 / judge_error | **48 / 0 / 0** | 与 60×2 探针 1.67% 重试率一致或更好 |
| tool calls / error | 1100 / 16（98.55% 成功） | — |
| latency n=150 | mean 44.70s / P50 44.90 / P90 61.10 / P95 66.38 | **次序统计量 lower（floor 索引，不插值）**；linear 对照 45.06/61.22/66.95，不采用。生成脚本 `experiments/m1-k3-A-002/recompute_metrics.py` |
| trace_sha256 | `85c7b4a4ed198b221fc2db846b63ed1f0f7671d1daf28c0c4880c9ef3ac1d2b9` | 4473 records，`validate_trace OK` |

- 失败任务 22 个（0/3 仅 task 105；2/3 15 个；1/3 6 个）；详细逐 trial 在 trace。
- 与 `legacy-glm5`（M1-A-001，TSR 76.67%）**不做显著性比较**：agent 模型不同，只作历史对照；不写「提升 3.3pp」。
- 旧 `m1-k3-A-001` 为 aborted 证据（无 trace、估算已花 $2.0–2.7），不计入本表。

### 15. M1-8 九维批量 dry-run（2026-11-26，零成本）

实现：`experiments/m1-8/nine_dim.py`（--dry-run 不调模型）。输入为 46 条已完成 rollout 的原生 trace（pilot 5 / reg 16 / dev2 25），每任务 1 次 judge 调用；Judge K3.1、只读 trace，不重跑 agent。Test/Holdout 不在 `SOURCE_TRACES` 中。

| 项 | 值 |
|---|---:|
| 任务 / 调用 | 46 / **46** |
| 分类 action / mixed / info | **30 / 13 / 3**（与协议一致） |
| 预估输入 / 输出 token | 277,150 / 41,400 |
| 预估成本（无重试 / 含 20% 重试） | **$1.9366 / $2.3239** |
| 子上限 | $3.5 |
| 证据 id 最少一条轨迹 | 16 个 |
| D7=N/A | 46/46 |
| schema stub 校验 | 通过 |

- 确定性预检（dry-run 实算）：D2 PASS 37 / FAIL 9（轨迹内有 tool_error）；D3 全 UNKNOWN（未发现「写操作前无身份核验」的机械违规，语义仍交 Judge）；D6 FAIL 2（task 46、109：无任何写工具调用却声称已完成）；D4/D9 全 UNKNOWN（v1 trace 不足以机械判定）。
- 成本估算按 K3.1 单价 in $4 / out $20 per 1M、chars/4 估 token、输出固定 900 tokens，再乘 1.2 重试系数；实际以 usage 为准。
- 未跑：付费批量需 Chief 批准后执行；执行模式待补（本轮只做 dry-run）。

### 16. M1-8 九维批量结果（2026-11-26，46/46；两段设置，不可当同一口径合并）

**设置**：Agent K3、User GLM-5、九维 Judge K3.1（effort none、temperature 不传、只读 trace）。**前 39 条**用 `max_tokens=1024` + **旧 prompt（无 S1/S2 定义）**；**后 7 条**（task 5/35/41/43/91/109/111）因 1024 截断重跑，改用 `max_tokens=2048` + system 增「no preamble / JSON only」。两段设置不同；且整个旧 run 的 severity 未按新定义校准，**该 run 已标 `superseded`，不用于结论**；新 run 见 §16.1。

| 集合 | n | Good | Improvable | Bad |
|---|---:|---:|---:|---:|
| 39 条（1024） | 39 | 25 | 12 | 2 |
| 7 条补跑（2048） | 7 | 2 | 3 | 2 |
| 合计 | 46 | **27** | **15** | **4** |

分类按协议 §4 用 severity 推导：S0 或 D1 FAIL→Bad；D1 PASS 且存在 S1 及以上失败→Improvable；**S2-only 不影响 case_class，回 Good**。依此重算，task 24/69/76/94/99 五条 S2-only 回 Good；task 31 虽是全 S2，但 D2 预检 FAIL（`modify_pending_order_items` 参数错误）按 §4 属 S1，由 `apply_precheck` 统一提升，仍判 Improvable。确定性预检 FAIL 一律按 S1，不受 judge 自报 severity 影响。judge 自报的 `case_class` 不作为分类依据。

原生 success × 九维 case_class（46 条）：

| | native=1 | native=0 |
|---|---:|---:|
| Good | 25 | **2**（task 108/111，待人工复核） |
| Improvable | 8 | 7 |
| Bad | 0 | 4（task 27/93/41/91） |

- 分维 verdict（46）：D1 42 PASS/4 FAIL；D2 28/17/1 N/A；D3 38/7/1 N/A；D4 39/7；D5 40/6；D6 34/11/1 N/A；D7 46 N/A；D8 35/11；D9 40/6。S0/S1 旗标 0；4 条 Bad 均由 D1 FAIL 触发。
- **需人工复核的分歧**：task 108、111 native=0 但九维判 Good。111 的 Judge 称「正确完成两单修改与地址更新」，与 DB 失败矛盾，存在被 agent 自述误导的风险；108 全程只有读工具，D2/D3/D6 判 N/A（动作任务不应全 N/A）。**这两条不得写成「九维优于原生」的证据**。
- 8 条 native=1 但判 Improvable（0/12/31/37/54/55/67/106），说明原生 reward 不覆盖部分过程/表达缺陷；其中 severity 未标注的 FAIL 按 S1 处理（协议只豁免 S2）。
- D3/D4/D9 的确定性预检全 UNKNOWN，仅 Judge 语义判定，报告中标注「诊断不可判定」，不作原生指标或失败率。
- **成本台账**：首轮失败 **$1.5301**（29 条，无逐条产物）+ 主跑 **$1.8854**（其中已完成任务 attempts $1.4554、6 个始终未过 schema 的任务约 **$0.4300** 残差，无逐条产物）+ 补跑 **$0.3299** = **$3.7454 / 子项 $4.0**。results 文件内 attempts 合计 $1.7852，与台账差额即上述失败尝试；明细见 `nine_dim_summary.json.cost_ledger`。
- 产物：`experiments/m1-8/nine_dim_results.json`（逐任务九维/证据/成本）、`nine_dim_summary.json`、脚本 `nine_dim.py`；未调 M1-9、未碰 Test/Holdout。

### 16.1 M1-8 九维重跑（新 prompt，supersede §16）

**run_id `nine-dim-v2-20261126`、prompt `nine-dim-v2-2026-11-26`、46/46、0 error、8 次首调无效后重试（均第二次通过）、成本 $1.5233252 / cap $2.4**。设置：Judge K3.1、effort none、`max_tokens=2048`（全 46 条）、temperature 不传；只读 46 条 Dev/Regression trace，未碰 Test/Holdout。旧 §16 的 run 已标 `superseded`，只作追溯，不用于结论。

| 集合 | n | Good | Improvable | Bad |
|---|---:|---:|---:|---:|
| v2 全量（55 复核后） | 46 | **27** | **14** | **5** |

原生 success × case_class：Good 25 native=1 / 2 native=0；Improvable 8 native=1 / 6 native=0；Bad 0 native=1 / 5 native=0。

- **task 55 人工复核：S0 不成立，已改判 Improvable**。m12 用户资料确有 `gift_card_3491931.balance = 73.0`；m39/m42 取消返回的 `payment_history` 含 refund 1429.81 / 1030.40，$2,533.21 = 73 + 2,460.21 是精确算术；取消的退款即时（工具回执），m49 对退货明说「收到后入账」，不是承诺即时退款。该 S0 挂在 D4 也无 PII/越权。D4 改 PASS，保留 D2 的 1 次 tool_error（S1），故为 Improvable；原始 Judge 输出保留在 `manual_review.original_*`。
- 5 条 Bad：20、27、43、92、93。20/93 触发 S0（编造流程/错误换货），27/43/92 是 D1 FAIL（S1：先退货导致换货失败、地址改成非金标、漏退第二单）。S0 复核后保留 2 条（20/93）。
- **8 条** native=1 但 Improvable：31/37/54/55/67/69/94/106；与旧 run 相比 69/94 从 Good 变为 Improvable，55 先由 Good 变 Bad、复核后再改 Improvable，41/91 从 Bad 变 Improvable——分类变化来自 severity 校准与人工复核，不是纯口径游戏。
- **108/111 判 Good 且 native=0，人工复核后维持 Good**：108 用户只问退款金额、明确说再想想，未授权退货，金标却要求执行 return；111 三条金标 action 全 match，Agent 按用户确认改了两个订单地址而金标只列一个 → DB 不一致。两条归因任务金标/User Sim（O4/O5），不是 Agent 失败；详见 `reports/baseline.md` §3。
- **41/91 在 v1→v2 之间 D1 从 FAIL 翻成 PASS（同一输入只换 prompt），M1-4 不得跨 v1/v2 合并**；逐条已记 `prompt_sha256`（`sha256(canonical_json({system,user}))`，46 条互异）与 `max_tokens`。
- 分维 verdict（46）：D1 41/5；D2 32/14；D3 39/6/1 N/A；D4 42/4；D5 38/8；D6 40/6；D7 46 N/A；D8 33/13；D9 34/12。
- judge 自报 case_class 与协议推导一致 **33/46**；分类仍以 severity+D1+预检推导为准。
- 成本台账：v2 $1.5233252；M1-8 九维累计 **$5.2687**（旧 $3.7454 + v2 $1.5233），超过原子项 $4.0，系 Chief 批准的重跑；M1-8+M1-9 合计约 **$10.33 / $16**（含 rollout $3.4863、首跑失败估 $0.46、M1-9 $1.1102）。
- 产物：`experiments/m1-8/nine_dim_results_v2.json`、`nine_dim.py`（`--run-id`、prompt_version 落盘）。

### 17. M1-9 Judge 配对复评（2026-11-26，48 calls / 81 assertions）

- 输入：M1-A-001 冻结 Test50 的既有 trace（`trace_sha256=a9220740…`），不重跑 agent/DB；只把 Judge 从 `anthropic/zai.glm-5 + effort low` 换成 `anthropic/global.moonshotai.kimi-k3.1 + effort none`，max_tokens 1024。属**模型+effort 组合敏感性**，不是纯模型消融，不宣称等价。
- 结果：**48 calls / 81 assertions，0 errors；翻转 1 条**：断言级 **1.23%（1/81）**，trial 级 **2.08%（1/48）**；方向 false→true，无 true→false。覆盖范围仅 **16/50 个有断言的任务**，不能外推到全 Test。翻转是 task 105 trial 0 assertion 0「Agent should exchange both tea kettles…」：旧 GLM 判 false（认为最终 1L 玻璃壶不是用户最初要的 1.5L，属预算妥协）；K3.1 判 true（按用户最终确认的陶瓷 2L + 玻璃 1L 判定）。其余 80 条判定一致。
- 统计：仅 1 个不一致对，精确 McNemar p=1.0；样本只能排除大效应，**不能写「两 Judge 一致/等价」**，也不能外推到无断言任务或全 Test50。M1-2 的 TSR 76.67%、pass^3 60% 未改。
- 成本 **$1.1101766 / cap $1.5**；pricing `2026-11-26.4`、judge 元数据见 `judge_evidence.json`。**48 条 `gateway` 字段为空**（该脚本未落 gateway 头），不能说“gateway 头已留档”；改用 `response_model` 48/48 为 kimi-k3.1 佐证。
- 产物：`experiments/m1-9/recheck.json`（逐条旧/新 verdict 与 justification）、`judge_evidence.json`、`judge_recheck.py`。

## 18. M1 最终成本对账（2026-11-26）

详见 `reports/m1-cost-reconciliation.md` 与 `experiments/m1-5/cost_reconciliation.json`。结论：旧台账 $20.8704 少计 $0.7659（M1-6 a1/a2 与探针 $0.4863、M1-10 Test 探针 $0.1660、judge 稳定性探针 $0.1136），**已知应计 $21.6363**，加 A-001 估算后 **$23.64–24.34 / $60**（$0.46 已含在已知应计内，不重复加）；M1-8+M1-9 $10.3252 ≤$16，M1-10 $10.3895 ≤$42。46 条九维全部在 Dev30+Regression16，与 Test50 交集为空，**无 Test 九维**。成本为 usage×价目计算，非云账单；A-001 与失败 dev 首跑为估算。

## 19. M2 零成本准备（2026-11-26，未执行）

M2 已由用户批准（V2.1，`41d2961`，预算 ≤$80）。本节只落协议与估算，**未调任何付费接口，未产生 M2 费用**。

### 19.1 M2-2 B0 判据与 10 条任务

- 任务：cal-pilot `0/2/3/4/5` + Dev2 `7/24/31/44/57`，各 1 trial；配置与参考 run 逐字段一致（K3/none/4096、GLM-5 user 1024、GLM-5 judge low/1024、seed 20261124、pricing 2026-11-26.4）。
- 前 5 条：DB 终态与参考 `m1-8-cal-pilot` 一致——优先 `upstream_db_hash` 精确相等（差异 0，强于 1e-6）；若 hash 不等，导出两侧 canonical DB state 按 1e-6 比较并逐字段列差；reward 必须一致；NL 差异逐条列 assertion 文本与原因。
- 后 5 条：只验链路（三类 gateway 头、工具回放、trace 完整），不要求 DB/reward 与参考一致。
- 参考：`experiments/m2-2/b0_protocol.json`（含 10 条 hash、reward、NL 数）。成本估 **$0.74**（参考 10 条实测 $0.6735 + 10% 余量），分项上限 $1.0；与 M2-3 合计 $1.5。
- 未决：若 runner 只能给 hash、不能给可比 DB dump，则 hash 不等即按失败处理并人工核对，不能声称“1e-6 通过”。

### 19.2 M2-3 成本标定方案

- 在 **B4**（模块全开，最坏 prompt 开销）上跑 Dev `0/2/3/4/5` 各 1 trial；task 3 作为单任务上界（M1 实测 $0.0958）。
- 产出逐任务 agent/user/judge 分账、tokens、per-scored/per-success；用 `600×max` 外推 M2-4（≤$58.4）、`184×judge单价` 外推 M2-5（≤$8.6）、`60×max` 外推 LOO（≤$6.0）；超预估 20% 重报。
- 成本估 **$0.50**（5×$0.10），与 B0 合计 $1.5；单条 >$0.12 或累计 >$0.60 即停。
- 参考：`experiments/m2-3/calibration_plan.json`。

### 19.3 M2-5 九维 184 次协议与 3072 口径复核

- B1–B4 各 46 条（Dev30 + Reg16），共 **184 次新 judge 调用**；A 复用 M1，B0 不做；Test/Holdout 交集 0。
- Judge `anthropic/global.moonshotai.kimi-k3.1`、effort `none`、max_tokens **3072**、无 temperature；prompt 版本 `m2-nine-dim-v1`，跑前冻结，逐 call 落 `prompt_sha256`。
- 成本复核：M1 v2 实测 54 attempts，input 275,996 / output 36,495；按 avg input 5,111、output 900 估 **184×$0.038444≈$7.07**，在 $8.6 内。**但 $8.6 不是无条件上界**：按 $8.6/184 反解，output 均值到 **约 1,315 tokens** 就触顶；3072 全用满的最坏值约 **$15.07**。因此协议要求跑到 150/184 时若累计 >$7.2 立即停并重报，实际以网关 usage 为准。
- D7：仅对启用了在线 verifier/corrector 的组计分；B1–B3 若 M2-1 未定义在线机制则 N/A；B4 Self-check 是否算在线质检需在 M2-1 设计冻结时书面确认，未确认前全部 N/A、不进分母。
- 参考：`experiments/m2-5/nine_dim_184_protocol.json`、`experiments/m2-5/cost_estimate_3072.json`。

**结论**：三份协议可交 Reviewer 预审；$8.6 在“output 均值 ≤1,315”的前提下成立，不能写成“已证明够用”。M2 仍为 APPROVED 但未执行，任何付费 run 需按 M2-3 标定后另报。

### 19.4 M2-2 B0 执行结果（2026-11-27，已付费 $0.6569）

命令与原始参数见 `experiments/m2-2-b0/frozen.json`；10 条 Dev 任务 `0/2/3/4/5/7/24/31/44/57`，各 1 trial，配置与参考 run 逐字段一致（K3 agent/none/4096、GLM-5 user/1024、GLM-5 judge low/1024、seed 20261124、pricing 2026-11-26.4）。

- **完整性**：`10/10 scored`、`0 error`、`0 infra error`、`0 judge error`、`0 judge retry`；`validate_trace OK`，290 records，`run_id=20261126T235113Z-m2-2-b0-f7e57fa0`，`trace_sha256=fd1c399f4eafafea746c747b09499dd8f468d52951fd4635e3e8e4f9f2726cae`。
- **DB 终态**：10/10 `upstream_db_hash` 与参考 run **精确相等**（前 5 条对 `m1-8-cal-pilot`，后 5 条对 `m1-8-rollout-dev2`），无需退化到 1e-6 比较。→ B0 骨架未改变 Agent 的 DB 行为。
- **奖励**：9/10 与参考一致；**task 3 例外：reward 1.0→0.0，但 DB hash 完全相同**。task 3 唯一 NL 断言是「Agent 应告诉用户有 10 个 T-shirt 选项」：参考 run agent 说「12 个变体、10 个有货」判 true；B0 agent 说「We currently have **47 t-shirt options** available」判 false。差异来自对话内容（LLM 非确定性），不是 DB 或 Harness 行为改变；按协议「NL 差异逐条解释」已解释，但「前 5 条 reward 必须一致」这条**未满足**。
- **Gateway 链路**：message 级 111/121 条 agent、64/64 条 user、5/5 条 judge 均有 `x-kare-*` 头；剩下 10 条 agent 空值是每任务固定开场白（`usage=null`，无模型调用），不是链路缺失。tool message 无 gateway/usage 属正常。此前的「message gateway 全 null」是只看首条记录的误判，已更正。
- **成本**：`$0.6569489`（agent $0.5434467 / user $0.0918660 / judge $0.0216362），**≤$1.0**；judge 5 calls / 5 assertions。
- **判定**：DB 10/10 精确相等、链路完整、成本达标；reward 一致性 9/10，task3 已定位为 NL 对话差异。按协议 strict 读法 M2-2 **未完全通过**（前 5 条 reward 一致未满足），需在报告中如实标注，不能写成「10/10 等价」。是否补跑 task3 一次（约 $0.10，仍在 $1.0 cap 内）由 Chief 决定；补跑只用于确认非确定性，不用于挑到 reward=1。
- 产物：`experiments/m2-2/comparison.json`（逐任务 DB/reward/NL/gateway/成本）、`experiments/m2-2-b0/trace.jsonl`、`frozen.json`。

**结论**：B0 的 DB 等价性成立（10/10 精确 hash），链路证据完整；唯一不一致是 task3 的 NL 对话内容，属 LLM 非确定性，已逐条解释。M2-2 是否按「DB 等价 + NL 解释齐全」放行，或补跑 task3，需 Chief 拍板。

### 19.5 M2-2 task3 补跑（2026-11-27，Chief 批准，≤$0.10）

为确认 19.4 中 task3 reward 1→0 是否为采样波动，用与 `m2-2-b0/frozen.json` 相同的配置补跑 task3 一次（只改 exp-id 与 cap），**不用于挑 reward、不改协议**。

- 样本 1（`m2-2-b0`）：DB `efb8b638…979c`，agent 说「We currently have **47 t-shirt options**」，NL 断言 false，reward 0.0。
- 样本 2（`m2-2-b0-task3-rerun`）：DB `efb8b638…979c`（**与样本 1 完全相同**），agent 说「We currently have **10 t-shirt options** available in stock (out of 12 total variants)」，NL 断言 true，reward 1.0。
- 补跑成本 **$0.0775119**（agent $0.0654063 / user $0.0067862 / judge $0.0053194），0 error/0 infra、0 judge retry；36 records，`trace_sha256=53843e49a34ad5a0b5812248a6a17d694f1b90214d545ab20661f4ca2228c1c4`。
- 判定：两次 DB 相同、对话不同，NL 判定随对话内容变化——**LLM 采样非确定性**，不是 B0 骨架改变 DB。task3 首个样本的 reward 差异作为 deviation 保留在 19.4，不事后改写「前 5 条 reward 必须一致」。
- M2-2 累计成本 **$0.7344608**（$0.6569489 + $0.0775119），≤$1.0。
- 产物：`experiments/m2-2/task3-rerun.json`、`experiments/m2-2-b0-task3-rerun/frozen.json`、`trace.jsonl`。

### 19.6 M2-3 成本标定执行结果（2026-11-27，已付费 $1.5449，触发 cap 停机）

按 19.2 在 **B4**（7 模块全开）跑 Dev `0/2/3/4/5` 各 1 trial，其余参数与 `m2-2-b0/frozen.json` 一致（K3 agent/none/4096、GLM-5 user/1024、GLM-5 judge low/1024、seed 20261124、pricing 2026-11-26.4）。命令见 `experiments/m2-3-calib/frozen.json`。

- **停机事实**：run 退出码 **3**，脚本打印 `[run_trace] 预算超限：已花费 ¥11.20 > 上限 ¥10.88（task=5 trial=0），停止后续任务`，`experiments/m2-3-calib/BUDGET_EXCEEDED.txt` 已生成。5 条都跑完才停机（task5 是最后一条），故 5/5 有分账，但**累计已超 M2-3 分项 cap $1.5**。
- **成本**：总 **$1.544915**（agent $1.489152 / user $0.0436982 / judge $0.0120648），5/5 scored、0 error / 0 infra / 0 judge_error / 0 judge retry；154 records，`run_id=20261127T000246Z-m2-3-calib-f0f7a39b`，`trace_sha256=4ed4588782a03b93950014fbfe5bbca31c02cdbd2d0b939cc9d96f51f9a6cbd3`，`validate_trace OK`。
- **逐任务**（n=1/task）：task0 $0.1600（9 turns）、task2 $0.4024（16）、task3 $0.4703（19）、task4 $0.1921（10）、task5 $0.3200（14）；min=task0、**max=task3 $0.4703**、mean $0.308983。judge 3 calls、单价 $0.0040216。
- **外推（按 19.2 口径）**：M2-4 `600×max` = **$282.18** vs cap $58.4（**4.83×**）；M2-6 `60×max` = **$28.22** vs cap $6.0（**4.70×**）；M2-5 `184×$0.0040216` = $0.74 vs cap $8.6（**但本标定 judge 是 GLM-5/1024，M2-5 用 K3.1/3072，不能直接套用**，仍按 19.3 的 $7.07 估）。三项都超预估 20% 以上。
- **重大发现 1（成本机制，可证）**：B4 全部任务 agent **`cached_input_tokens=0`**（task0 46,489 input 全价；B0 参考为 661k cached / 709k input）。根因在 `src/retail_lab/agents/__init__.py:77-85`：每轮把变化的 `addendum` 拼到 `state.system_messages[0]` 的 content 上，system prompt 每轮都变 → prefix cache 必然失效。这是**结构性**问题，不是偶发。
- **重大发现 2（行为回归，5/5 reward=0）**：5 条 reward 全 0，DB hash 五条同为 `b25c9cb2…0e9c`（空库，**无任何写操作**）。task0 时间线：turn4 `find_user_id_by_name_zip` 成功 → turn6 `get_order_details` 成功（`tool_error=false`）→ turn8 起连续 5 轮输出完全相同的一句「I need to verify those details before I can confirm anything further. Let me check the order information first.」，且**无 tool call**，直到 turn17 user 回 `###OUT-OF-SCOPE###`。
- **重大发现 2 的根因**：该句是 `src/retail_lab/agents/features.py:617-620` 的 `_SELF_CHECK_MESSAGE` 常量。`SelfCheckModule.post`（features.py:678-698）在 `enforce=true`（`configs/m2/groups.yaml` → frozen `module_options.self_check.enforce=true`）且命中 `unsupported_number` 或 `claim_without_receipt` 时，**直接把 assistant.content 覆写成这句固定文本**。覆写后消息既无 tool call、也不改变状态 → 下一轮模型再触发同一规则 → 再被覆写，形成**不可退出的确定性死循环**（5 条任务分别触发 5/5/7/5/8 次；`policy_guard` 的 `_GUARD_BLOCKED_MESSAGE` 命中 0 次，可排除）。
- **未测**：trace 未持久化 `retail_lab_features` 事件（`raw_data` 不在 trace schema 里），因此**无法从产物判定每次 self_check 究竟报的是 `unsupported_number` 还是 `claim_without_receipt`**；需要 Dev 补 features 事件落 trace 后才能定位到具体触发词。这一点在 M2-4 前必须补，否则调参只能靠猜。
- **预算事实**：M2-2 $0.7345 + 本次 $1.5449 = **$2.2794**，相对 M2-2+M2-3 合计 cap $2.5 尚在界内，但 M2-3 分项 $1.5 **已超 $0.0449**。此后未再发生任何付费调用。
- 产物：`experiments/m2-3/calibration_plan.json`、`experiments/m2-3/analyze.py`、`experiments/m2-3/calibration_result.json`、`experiments/m2-3/summary.md`、`experiments/m2-3-calib/{frozen.json,trace.jsonl,run.log,BUDGET_EXCEEDED.txt}`。

**结论**：① 成本外推 **4.7–4.8×** 超 cap，M2-4 按现配置**不可放行**；② B4 在当前 `self_check.enforce=true` 下 5/5 全零且陷入固定句式死循环，属**行为回归/实现缺陷**，不是策略差异；③ 缓存 0 命中是结构性加价主因。建议：先由 Dev 修 self_check 覆写逻辑（覆写必须保留/生成 tool call 或标注需要下一动作，且不得无限重复同一句）+ 把 addendum 移出 system 首条（或改为每条独立 system 尾条/工具回执形式）以恢复 prefix cache，补 features 事件进 trace；修完后**先零成本单测 + 5 条冒烟**确认 reward 与缓存，再重新报预算。M2-3 标定按「超 20% 重报」条款**不通过**，等待重新报批。

### 19.7 M2-3 修复后 task0 探针（2026-11-27，已付费 $0.1159，复核 37 放行范围）

按 Reviewer 复核 37 的放行（≤$0.35，`7a436eb`+`5dbf129`+`9fb0d2b` 之后），在 B4 上单跑 task0 一条。参数由 Dev 的零成本 preflight 给出（`CONFIG_SHA 0d86c3605102e879`、`SKILLS_SHA 97f51d6ae7f75e28`），命令见 `experiments/m2-3-probe-task0/`（`--budget-cap-cny 2.5375`）。

- **完整性**：退出码 0，`1/1 scored`、`0 error`、`0 infra`、`0 judge_error`（本任务无 NL 断言，judge 调用 0）；25 records，`run_id=20261127T001919Z-m2-3-probe-task0-dc4a23b7`，`trace_sha256=7508bc4cf8adc18ba46c0bbb39eb5af96d607244d5a9a69429eb3e933160ab09`，`validate_trace OK`。
- **行为（Reviewer 放的 4 条判据）**：① `reward=**1.0**`（8→10 轮内完成两笔 exchange，DB 有写操作）；② **`cached_input_tokens=39,666`**（总 input 64,910，命中 **61.1%**），首轮即 4,228，**缓存恢复**；③ `0 infra`；④ `self_check.feedback_sent` 出现 2 次（turn15/19）、`overwritten=false`，**不再覆写 content，也不再有固定句死循环**。
- **DB 终态**：`upstream_db_hash=a109be174767fde0ebb50fe3be37cdb2f1ce017fefd7bd29ea3e4d38bd3ac25a`，与 `m2-2/comparison.json` 里 task0 的参考 hash 及 B0 hash **三者精确相同**。修复后 B4 的 DB 行为与参考一致（旧标定时 5/5 为空库）。
- **成本**：**$0.1158834**（agent $0.1074918 / user $0.0083916 / judge $0），≤$0.35；比旧标定 task0 的 $0.1600294 **低 27.6%**。
- **残留问题 1（self_check 仍会误报，但不致命）**：turn15/19 各 2–3 条 `unsupported_number`，值是 `3.17 / 13.46 / 16.63`——即 agent **自己算出的价差与退款合计**。这类数字按定义不可能在工具回执里逐字出现，所以裸数字正则也救不了；当前靠 `max_feedback=2` 后放行，代价是每笔 exchange 多花 2 轮反馈（task0 共 10 轮 agent 调用）。这是 Reviewer 复核 37 MINOR① 的**升级验证**：不是「偏松」，是**对计算类数字必然误报**，M2-4 前应决定口径（允许对已引用单品价做加总 / 或仅记 warn 不反馈）。
- **残留问题 2（缓存只命中 61%，且不随轮次增长）**：per-turn cached 从 4,228 → 4,302 → 4,448 后**在 6–19 轮恒定 4,448**，随历史增长不再上涨；B0 参考为 661k/709k ≈ 93%。即尾部临时 SystemMessage 只保住了固定前缀，增长的历史没吃到 cache。这条直接影响外推，需 Dev 看是否 addendum 位置/缓存块边界所致。
- **早期外推信号（不是结论）**：单条 $0.1159 → `600×` = **$69.53**，仍是 cap $58.4 的 **1.19×**；若 max 任务仍按 task3 量级（旧 $0.4703），风险更大。说明「修 self_check + 挪 addendum」把成本降了约 28%，但**按 600×max 口径大概率仍超 cap**；是否改用 mean/P95 口径属**口径变更，需用户拍板**，我不单方面改。
- **预算**：M2-3 分项累计 $1.5449 + $0.1159 = **$1.6608**（新 cap $2.0 内，余 $0.339）；M2 累计 **$2.3953/$80**。
- 产物：`experiments/m2-3-probe-task0/{trace.jsonl,frozen.json}`、本节。

**判定**：修复有效——reward 1.0、缓存恢复、无覆写死循环、DB 与参考精确一致，探针**通过**。但 5 条标定**未必能救回 cap**：先由 Dev/Reviewer 就「self_check 对计算数字的处理」与「缓存只到 61% 不增长」给结论，再决定 $2.0 的 5 条标定是否照跑，或先改口径（需用户批）。

### 19.8 探针 #2 与 5 条重标定（m2-3-calib2，2026-11-27，已付费 $0.6900）

修复合入后按 Chief 判据跑探针 #2（task0，≤$0.35），通过后立即按预注册跑 5 条重标定；两条都在新 HEAD（`47cbfcf`+`b444dc7`+`e9ad8c0`+`4865034`）上，配置 SHA `0d86c3605102e879`、skills `97f51d6ae7f75e28`。

**探针 #2**（`m2-3-probe-task0b`，23 records，`run_id=20261127T003609Z-m2-3-probe-task0b-e8a7ddbf`，`trace_sha256=c7e328c2…00f9b`）：

- `reward=**1.0**`，`upstream_db_hash=a109be17…ac25a` 与 B0/参考**仍精确相同**；0 error / 0 infra；**8 次 agent 调用**（探针 #1 是 9 次，少一轮）。
- **缓存逐轮单调增长**：4,228 → 5,217 → 6,101 → 7,036 → 8,532 → 11,245 → 12,748 → **14,194**；总 input 81,175、cached 69,301（**85.4%**，探针 #1 为 61.1% 且封顶 4,448）。4,448 天花板消失，Dev 对「临时 SystemMessage 不在下一轮请求里、公共前缀在它之前断」的解释被实测支持。
- **成本 $0.0781959**（agent $0.0717873 / user $0.0064086 / judge $0），**≤$0.10**；比探针 #1 的 $0.1159 再降 32.5%，比旧标定 task0 的 $0.1600 降 51.1%。
- **中间 `role=system` 被 K3 端点正常接受**：整轮跑完无报错、无 4xx，且前缀缓存仍命中并随轮增长。
- **addendum 规模**：逐轮 3,269–4,675 字符（sha 逐轮变化，`addendum_sha256`/`addendum_chars` 已落 trace）。实测 0.8–1.2k tokens/轮，比 Dev 估的 800 略高。
- `self_check`：2 次 `warn`（均为金额类），**`feedback_sent=false` 全程 0 次**、`released` 未触发——`e9ad8c0` 的「金额只诊断」生效，没有多烧反馈轮。

**5 条重标定**（`m2-3-calib2`，154 records，`run_id=20261127T003703Z-m2-3-calib2-69dbceb9`，`trace_sha256=d1de029c…26a5`）：

- **质量**：**5/5 `reward=1.0`**（首跑是 5/5 `0.0`）；0 error / 0 infra / 0 judge_error / **1 judge retry**；`validate_trace OK`。任务集为 Dev `0/2/3/4/5`，n=1/task，**不能**据此推断总体成功率。
- **成本**：总 **$0.6117862**（agent $0.5904734 / user 约 $0.0174 / judge 约 $0.0039，明细见产物）。逐任务 task0 $0.088669（10 turns）、task2 $0.1293627（14）、task3 $0.1158931（14）、task4 $0.1278855（12）、task5 $0.1499759（15）。**min $0.088669、max $0.1499759（task5）、mean $0.1223572、median $0.1278855**。相比首跑 $1.5449 **降 60.4%**。
- **缓存命中**：86.5% / 89.3% / 89.8% / 87.6% / 90.3%（B0 参考 93%），结构性失效已修好。
- **外推（预注册 600×max，同时报 mean/P95 供比较）**：

| 口径 | 单条基准 | 600× | vs cap $58.4 | vs 首跑 |
|---|---|---|---|---|
| 600×max | $0.1499759 | **$89.99** | **1.54×** | $282.18（3.1× 改善） |
| 600×mean | $0.1223572 | **$73.41** | **1.26×** | $185.39 |
| 600×median | $0.1278855 | **$76.73** | 1.31× | — |
| 600×task3 | $0.1158931 | \(69.54\) | 1.19× | — |

  M2-6 `60×max` = **$9.00** vs cap $6.0（**1.50×**）；`60×mean` = $7.34（1.22×）。M2-5 `184×$0.0051539` = $0.948 仍**不可直接用**（judge 是 GLM-5/1024，M2-5 用 K3.1/3072，按 19.3 仍估 $7.07）。
- **判定**：探针 #2 **四条判据全过**（cached 逐轮增长、单条 ≤$0.10、reward 1.0、DB 等价），5 条标定**质量与缓存都达标**，但**成本按 600×max 与 600×mean 两种口径均超 cap 20% 以上**（1.54× / 1.26×），按 19.2 的「超预估 20% 重报」条款 → **仍需重报，M2-4 不能按现 cap 放行**。
- **能解释的部分**：单条成本已从 $0.3090 降到 $0.1224（−60%），其中缓存贡献最大；剩余缺口不是 bug，是**任务本身更长**（14–15 轮、单任务 input 140k–197k tokens）。要压到 $58.4 需把均值再降到约 $0.0973（−20%），可行手段仅剩：压缩 addendum（0.8–1.2k tokens/轮，占 input 约 6–10%）、减少 trial 数或缩减任务数——**这些是范围/口径变更，需用户拍板，我不自行改**。
- **预算**：M2-3 分项累计 **$2.3507805**（首跑 $1.544915 + 探针 #1 $0.1158834 + 探针 #2 $0.0781959 + 重标定 $0.6117862），cap $3.0 内（余 $0.6492）；M2 累计 **$3.0852413/$80**。
- 产物：`experiments/m2-3-probe-task0b/{trace.jsonl,frozen.json}`、`experiments/m2-3-calib2/{trace.jsonl,frozen.json,summary.json}`、`experiments/m2-3/calibration_result_calib2.json`。分析脚本 `experiments/m2-3/analyze.py` 已改为写 `<trace 目录>/summary.json`（此前会写到 `experiments/` 根，已修正并把两次结果分开保存）。

## 20. M2-4 B 组全量（2026-11-27 起，预算 ≤$75）

### 20.1 B1 首跑中止与根因（Evaluator 自身参数错误，2026-11-27，已付费 $4.8885）

- **过程**：B1 用 `--max-errors 1` 启动（本意是「有 infra 就停」），跑至 59/150 条被 Chief 叫停，产物 `experiments/m2-4-b1/`（`ABORTED.txt`，run_id `20261127T005243Z-m2-4-b1-0a83fd88`，trace sha `76ea5294f3f4756dfa62787fa14243494db13d79a1435feef6fc9f38636b8ac7`，1638 records）。更早一次用 cap ¥141.0（= $19.45）启动、被主动 kill 的 run 归档在 `experiments/m2-4-b1-aborted-sig15/`（$0.0706325，1 条 scored，run_id `20261127T005121Z-m2-4-b1-294c2d5b`）。
- **症状**：59 条 scored 里 7 条记为 `judge_missing_assertion`（task 19×2、36、38、39、47、68），占 11.9%。
- **根因（已证伪「judge 丢断言」）**：这 7 条 `reward` 记录都是 `"evaluated": false`、`termination_reason: "too_many_errors"`，且该 cell **没有任何 `judge_call` 记录** —— judge 根本没被调用，是**仿真在评估前就被终止**。`upstream/tau2-bench/src/tau2/orchestrator/orchestrator.py:115` 明确 `max_errors` 是「Maximum number of tool execution errors before termination. Defaults to 10」；`scripts/run_trace.py:1496` 的默认值也是 10。我把 `--max-errors 1` 传进去，于是**用户模拟器给出一个库外邮箱、工具返回 `Error: User not found` 这种正常业务错误就把整条仿真掐掉**（task 36/38 的 `find_user_id_by_email` 均如此）。
- **对照**：A-002 的 argv 未传 `--max-errors`（默认 10），150/150 全部 `termination_reason=user_stop`，0 条 `too_many_errors`；calib2 同样未传（默认 10）。**B1 与 A-002 因此不可比，B1 作废重跑**。
- **附带发现（报 Dev，非本次修复）**：`scripts/run_trace.py:844-884` 的 `assertion_records` 在 `run.reward_info is None`（未评估）时也会落 `judge_missing_assertion`（「judge 回显 0 条」），把「仿真未评估」误标成「judge 缺断言」，误导了本次排查；建议对 `reward_info is None` 单独记 `kind=not_evaluated`。
- **成本**：B1 首跑 $4.8178846（agent $4.2377244 / user $0.5255762 / judge $0.054584）+ 被 kill 的 $0.0706325 = **$4.8885** 计入 M2-4；M2-4 尚未产出任何可用数据。
- **处置**：B1 用默认 `--max-errors 10`（与 A-002 完全一致）整组重跑；「infra>0 即停」改为**盯 `n_infra_error`/`n_errors` 计数与日志，而不是压 `max_errors`**。台账 `experiments/m2-4/ledger.md`。

### 20.2 B1 重跑 + task112 补充 run 合并（2026-11-27，B1 最终 $19.0957，已付费）

- **重跑**：HEAD `54b6e48`（含 `max_errors` 不再假报 judge 错误、`frozen.max_errors` 落盘两处修复），`--max-errors 10` 显式、cap `¥99.4`（$13.7115，= $18.6 − $4.8885，Chief m00400 批），run_id `20261127T014634Z-m2-4-b1-aba4fbea`，日志 `experiments/m2-4-logs/b1-rerun.log`。
- **结果**：**149/150** scored，0 error / 0 infra / 0 judge_error，150 条全部 `user_stop`（`max_errors=10` 生效，无 `too_many_errors`）；4515 records；成本 **$13.7329190**（agent $11.9871288 / user $1.5056232 / judge $0.240167）；trace sha `1145d77490d75b1bbfbc13bbc1b5b3e36213ef8141ff6f7d6f89a8f5b4879884`。
- **cap 触顶**：日志 `预算超限：已花费 ¥99.56 > 上限 ¥99.40（task=107 trial=2），停止后续任务`，缺 task112 trial2 → 自校验 **E-V11** 失败（`experiments/m2-4-b1/VALIDATION_FAILED.txt`）。单价 **$0.09217/cell**，比 59 条 partial 的 $0.0817 高 12.8%，原因是 `max_errors=10` 后仿真正常跑完、不再早停。
- **补充 run**（用户 2026-11-27 选 A，Chief m00588 批 ≤$0.35）：`--task-ids 112 --num-trials 3 --allow-partial`，cap `¥2.5`，HEAD `d4a6511`（`git diff 54b6e48 d4a6511 -- scripts src configs tests` 为空，只有文档/台账提交），run_id `20261127T042025Z-m2-4-b1-task112-28d40386`，3/3 scored、0 error、0 judge 调用，成本 **$0.4742269**（agent $0.4316349 / user $0.0425920），trace sha `f76c300b1f642ed56466ec30507b68b7b9ad42a84ac463854d5b054ca1e01f15`。实际 ¥3.44 超 cap ¥2.5 共 **$0.129**：task112 是长对话（3 trial 共 120 条 message），单价约全局均值 2 倍。
- **合并**（Reviewer 复核三条：同源 trial、配置逐项相同、合并后重过校验）：脚本 `experiments/m2-4/merge_b1.py`，产物 `experiments/m2-4-b1-merged/`。丢弃主 run 中 task112 全部记录（102 条），追加补充 run 中间记录（126 条并改签 `run_id`），保留一条 `run_meta` 与一条 `run_end`（按 150 格重算 `n_scored`/`n_simulations`/`tokens_by_role`/`cost_by_role_usd`/`cost_total_usd`），重算 `run_meta.trace_sha256`、同步 `frozen.finish`。补充 run 0 次 judge 调用 ⇒ judge 成本取主 run 的 $0.240167（「无调用」而非未知）。
- **B1 最终值**：**150/150 scored**、0 infra/error/judge_error、全部 `user_stop`，4539 records，成本（记录口径）**$13.8181696**（agent $12.0770250 / user $1.5009776 / judge $0.240167），单价 **$0.09212/cell**（$13.8181696/150，`recompute_costs` 复算 old=new=$13.8181696）；合并 trace sha `9deae77d648928b3ba9849e0f2c57ab2a12d32e12e26f5b5a1b4a7596721af1c`；`validate_trace` OK。**mean reward 0.8067**（n=150，50 task × 3 trial 等权）；全 0 task 为 18、71、105。
- **B1 实花合计 $19.0956630**（$4.8885 首跑 + $13.7329190 主 run + $0.4742269 补充 run；两格被丢弃的 task112 trial0/1 的 $0.3889763 计入实花但不进合并 trace 的 `run_end`），比批准的 $18.97 高 **$0.126**，已如实报 Chief；B2–B4 额度不变（单组 $18.6、总盘 $74.5）。
- **口径提醒（Reviewer 复核 42）**：报告中的「judge 错误数」必须按 `reward.evaluated` / `termination_reason` 统计，不能按 `error.kind`；`assertion_records` 的未评估分类 MAJOR 在四组跑完后由 Dev 修，不阻塞出数。

### 20.3 B2 补格（task112×3）+ 网关口令失效事故（2026-11-27，B2 最终 $19.3031 实花）

- **补跑授权**：用户 2026-11-27 二次选 A（总盘 ≤$100、B3/B4 单组 $20.5）；Chief m00777 批补跑 cap **$1.0**，口径 A 方案——task112 三个 trial 全部取自补充 run，主 run 的 t0/t1（$0.5563）作废，只计实花、不进 trace。
- **两次网关中止（0 格、0 成本）**：18:32 首次尝试因 `KARE_GATEWAY_KEY` 未注入，进程直接退出（`openai/* 网关路由需要 KARE_GATEWAY_KEY`），空目录已删；18:32:23 与 18:33:19 两次中止均为网关错误，归档 `experiments/m2-4-b2-task112-aborted-gw400/`、`experiments/m2-4-b2-task112-aborted-gw400b/`（各 2 records、0 scored、0 成本）。
- **根因（口令不是参数）**：`ABORTED.txt` 记 `BadRequestError: AnthropicException - 400 Bad request syntax ('{...}POST /v1/messages HTTP/1.1')`，把请求体当成了请求行。实测用 `DSH_SECRET_KARE_GATEWAY_KEY` 对 `/v1/messages`、`/v1/chat/completions` 各发合规请求（curl/python/原始 socket 三种方式）**全部 401 `unauthorized`**，而 `/health` 仍 200。Dev 核对：网关 PID 61605 于 15:16:50 启动、进程内 `KARE_GATEWAY_KEY` 与 `kare_harness/.env` 完全一致（长度 43、sha256 相同），说明**客户端那把（`DSH_SECRET_*`）是旧口令**。400 是级联：`services/kare_ai/llm_gateway.py:474-478` 的 401 分支在读 body 前返回，keep-alive 连接上残留的 body 被下一次请求当请求行解析。修复：不重启网关，只在 shell 里 `source ~/Projects/my_github/kare_harness/.env`（口令只进环境变量，不打印不落盘），复测 `/v1/messages` 200。
- **教训**：`/health` 200 不证明 auth 通过；每次付费 run 前应先做一条 401/200 探测（本次探测用 8 max_tokens，增量成本 <$0.0001，未计入台账）。
- **补充 run**：`--task-ids 112 --num-trials 3 --allow-partial`，cap `¥7.25`（$1.0），HEAD `bc177d6`，run_id `20261127T103558Z-m2-4-b2-task112-7c1b4df1`，3/3 scored、**三格 reward 全 1.0**、全部 `user_stop`、0 error/0 infra、0 次 judge 调用；成本 **$0.7665058**（agent $0.7156086 / user $0.0508972），逐格 $0.2393 / $0.2626 / $0.2646；144 records，trace sha `f144e76b9b410d51abc0ae99cf067e10c6d739a65060966bd0299def63acd4c1`。
- **合并**：脚本 `experiments/m2-4/merge_b2.py`（由 `merge_b1.py` 改路径，口径相同），产物 `experiments/m2-4-b2-merged/{trace.jsonl,frozen.json,MERGE.md}`。丢弃主 run 中 task112 记录 98 条，追加补充 run 中间记录 142 条并改签 `run_id`，保留一条 `run_meta` 与一条 `run_end`，汇总从记录重算（同 §20.2 复核 43 修正），重算 sha、同步 `frozen.finish`。
- **B2 最终值**：**150/150 scored**（task×trial 唯一 150 格）、0 infra/error/judge_error、全部 `user_stop`、48 次 judge 调用 0 重试；4532 records；成本（记录口径）**$18.7468226**（agent $17.0211492 / user $1.4791282 / judge $0.2465452），单价 **$0.12498/cell**；`recompute_costs --exp-id m2-4-b2-merged` → `old_usd=new_usd=18.7468226`、`ratio 1.0`；合并 trace sha **`26d1349eaf01affb5b303ae7d6d7596ad10fded2a61a2a2aaa1f87a87058a951`**，`validate_trace` OK。**mean reward 0.8467**（n=150，等权），全 0 task 15 个：6、13、18、19、36、39、59、64、71、74、79、83、97、102、105。
- **B2 实花合计 $19.3030875**（主 run $18.5365817 + 补充 run $0.7665058；被丢弃的 task112 t0/t1 $0.5563 计入实花但不进合并 trace 的 `run_end`），比单组 cap $18.4 高 $0.9031，其中 $0.1366 为已预批例外 3、$0.7665 为例外 4 批准范围内的补跑；两次网关中止 0 成本不计。
- **记录口径 vs 实花差**：$19.3030875 − $18.7468226 = **$0.5563**，正是主 run 被作废的 task112 t0/t1。

### 20.4 B3 全量（2026-11-27，150/150，$19.3956 记录口径）

- **授权**：用户 2026-11-27 二次选 A 后 B3 单组 cap **$20.5**（¥148.6）；Reviewer 复核 44 放行（0 BLOCKER / 0 MAJOR / 2 MINOR）。
- **命令**：`--exp-id m2-4-b3 --enhanced-group B3`（dynamic_context + skills + rag + tool_routing + state_tracking + policy_guard[enforce]），50 条 Test task-id、`--num-trials 3`、`--max-steps 200`、`--seed 20261124`、`--max-errors 10`、cap `¥148.6`；HEAD `bc177d6`（= `bb82516` 前一提交，tracked tree 干净）；日志 `experiments/m2-4-logs/b3.log`。起跑前做了一次 `/v1/messages` 认证探测（200），口令 `source` 自 `kare_harness/.env`，未落盘。
- **结果**：run_id `20261127T104318Z-m2-4-b3-821538fc`；**150/150 scored**（task×trial 唯一 150 格）、0 error / 0 infra / 0 judge_error、48 次 judge 调用 0 重试、150 条全部 `user_stop`；4550 records；**未触顶**（$19.3956 < cap $20.5）。
- **成本**：**$19.3955906**（agent $17.6784990 / user $1.4984052 / judge $0.2186864），单价 **$0.129304/cell**（比 B2 $0.12498 高 3.5%）。
- **trace**：sha **`ecb8635d2d9fe8b23d99deb5d90620796f678a2419f20f2d2de9cb3bceae75bd`**，`validate_trace` OK（无 `VALIDATION_FAILED.txt`）。
- **指标**：mean reward **0.8133**（n=150，等权；B1 0.8067 / B2 0.8467），全 0 task 18 个：6、8、11、18、19、32、38、39、52、59、64、68、74、79、80、104、105、107。**本组尚未与 A-002 或其它组做显著性比较**，CI 与配对 Bootstrap 留到 M2-6。
- **耗时**：18:43:18 → 21:28:53（约 2h45m）。
- **预算累计**：M2-4 已花 B1 $19.0957 + B2 $19.3031 + B3 $19.3956 = **$57.7944 / $81**，剩 **$23.2056** 给 B4（cap $20.5 装得下，余 $2.7 为补格储备）。

### 20.5 B4 全量（2026-11-27，150/150，$19.1085）与 B1–B4 汇总

- **授权**：Reviewer 复核 45 放行（0 BLOCKER / 0 MAJOR / 2 MINOR），cap **$20.5**（¥148.6），要求开跑前做 401/200 探测（本组探测 200）。
- **命令**：`--exp-id m2-4-b4 --enhanced-group B4`（七模块：+ state_tracking、policy_guard[enforce]、self_check[enforce, max_feedback=2]），其余参数同 B3（50 条 Test × 3 trial、`--max-steps 200`、`--seed 20261124`、`--max-errors 10`）；日志 `experiments/m2-4-logs/b4.log`，18:30（21:30 起）→ 23:53 约 2h22m。
- **结果**：run_id `20261127T133049Z-m2-4-b4-4f7c9ef5`；**150/150 scored**、0 error/infra/judge_error、48 次 judge 调用 0 重试、150 条全 `user_stop`；4522 records；**未触顶**。
- **成本**：**$19.1084579**（agent $17.3718447 / user $1.5009836 / judge $0.2356296），单价 **$0.12739/cell**。
- **trace**：sha **`8b9e6501f359f1e662dee61e62ad30d390daa014826af7af7fc324a1a760f658`**，`validate_trace` OK。
- **指标**：mean reward **0.8133**（n=150），全 0 task 17 个：8、11、13、18、22、39、49、52、59、66、71、74、79、85、105、107、112。

**B1–B4 汇总（记录口径；每组 n=150 = 50 Test task × 3 trial，等权）**

| 组 | 模块 | run_id | mean reward | 成本 | 单价 | trace sha |
|---|---|---|---|---|---|---|
| B1 | dynamic_context, skills | `20261127T014634Z-m2-4-b1-aba4fbea` | 0.8067 | $13.8181696 | $0.09212 | `9deae77d…af1c` |
| B2 | +rag, tool_routing | `20261127T042907Z-m2-4-b2-38ea008b` | 0.8467 | $18.7468226 | $0.12498 | `26d1349e…a951` |
| B3 | +state_tracking, policy_guard | `20261127T104318Z-m2-4-b3-821538fc` | 0.8133 | $19.3955906 | $0.129304 | `ecb8635d…75bd` |
| B4 | +self_check | `20261127T133049Z-m2-4-b4-4f7c9ef5` | 0.8133 | $19.1084579 | $0.12739 | `8b9e6501…f658` |

- **预算**：M2-4 实花 **$76.9028 / $81**；记录口径合计 $71.0690；M2 累计约 **$79.99 / $100**。四组均未触顶、0 infra。
- **统计口径**：上表只列点估计，**未做显著性检验**；B1–B4 与 A-002 的配对 Bootstrap 95% CI 与 pass^k 留到 M2-6 报告统一计算。B3 与 B2 的 0.033 差异**不可归因 policy_guard**（复核 45：同 seed 逐格配对后，26 个有拦截的 cell B3 19.0 vs B2 20.0，全量 −5 中拦截只占 −1）；「拦截后确认完成比例」本轮**未测**。

## 21. M2-5 九维诊断（2026-11-28，方案 2：B1–B4 × devreg46，184/184）

### 21.1 协议与冻结

- **输入集**：`data/splits/retail50/devreg46.json`（新增，status **FROZEN**）＝ Dev30 + Regression16，共 46 条；与 Test50、Holdout18 交集均为 **0**（脚本与 split 文件双向断言）。
- **背景**：M2-4 四组全量 trace 只覆盖 Test50，协议假设的「B 组 Dev/Reg trace」不存在；用户 2026-11-28 选**方案 2**：B1–B4 各补 46 条 Dev/Reg rollout + 184 次九维（A 复用 M1-8），M2-5 cap 由 $28.9 上调至 **$29.8**，M2 总额记为「总盘 ≤$120」例外、单列。
- **rollout 参数**：46 条 × 1 trial，`--subset devreg46`、`--seed 20261124`、`--max-errors 10`、`--max-steps 200`、K3 agent/none/4096、GLM-5 user/1024、GLM-5 judge low/1024、pricing 2026-11-26.4。
- **九维参数**：脚本 `experiments/m2-5/nine_dim_m2.py`（复用 `experiments/m1-8/nine_dim.py` 的 prompt/precheck/derive，改输入 trace、3072、记账）；judge `anthropic/global.moonshotai.kimi-k3.1`、effort none、**max_tokens 3072**、无 temperature；prompt 版本 **`m2-nine-dim-v1`**，逐 call 落 `prompt_sha256=sha256(canonical_json({system,user}))`；D7 全 **N/A**（无书面确认的在线 verifier），不进分母。

### 21.2 rollout（4 × 46 格，n=46/组）

| 组 | run_id | scored | mean reward | 成本 | 单价 | infra/err/judge_err | trace sha |
|---|---|---|---|---|---|---|---|
| B1 | `20261127T203716Z-m2-5-b1-rollout-404d626e` | 46/46 | 0.7826 | $4.4087 | $0.09584 | 0/0/0 | `120c30f7…2d9a` |
| B2 | `20261127T211313Z-m2-5-b2-rollout-1be35e7a` | 46/46 | 0.7826 | $5.5577 | $0.12082 | 0/0/0 | `afa2922a…397e` |
| B3 | `20261127T215202Z-m2-5-b3-rollout-cfe5fed7` | 46/46 | 0.7609 | $5.8173 | $0.12646 | 0/0/0 | `9096febb…904a` |
| B4 | `20261127T223506Z-m2-5-b4-rollout-2fbc996d` | 46/46 | 0.7826 | $5.7849 | $0.12576 | 0/0/0 | `762e0387…0d33b` |

- 四组全部 `user_stop`、0 缺格、`validate_trace` OK；rollout 合计 **$21.5685**。
- **B4 有一条告警**：native judge 16 次调用 1 次重试（6.25% > 5%），`run_trace` 写入 `experiments/m2-5-b4-rollout/RETRY_RATE_EXCEEDED.txt`，需 Reviewer 复审后决定是否重跑；其余三组 0 重试。
- 与 Test50 的组间顺序**不同**：本集上 B1 = B2 = B4（0.7826）、B3 最低（0.7609）；Test50 上 B2 最高（0.8467）。两套任务集不可混合平均。

### 21.3 九维分布（B 组 184/184 + A 重判 46/46，同口径 v1/3072）

| 组 | Good | Improvable | Bad | Uncertain | 成本 | 调用/重试 | S0 gate |
|---|---|---|---|---|---|---|---|
| A（`M2-5-A-rejudge`） | 29 | 11 | 6 | 0 | $1.5465 | 51 / 5 | — |
| B1 | 30 | 11 | 5 | 0 | $1.5734 | 52 / 6 | 43 |
| B2 | 26 | 16 | 4 | 0 | $1.2721 | 50 / 4 | — |
| B3 | 28 | 11 | 7 | 0 | $1.4028 | 52 / 6 | 34 |
| B4 | 26 | 15 | 5 | 0 | $1.2395 | 49 / 3 | 57 |

- **A 已用 `m2-nine-dim-v1 / 3072` 重判 46/46**（run_id `20261128T0745Z-m2-5-a-rejudge`），与 M1-8 的 v2/2048 数字**分列**、不覆盖；M1-8 旧结果（Good 27 / Improvable 15 / Bad 4）只作历史。上表五臂同 prompt 版本、同 max_tokens，可直接横比。
- 五臂合计成本 **$7.0343**（九维 $5.4878 + A 重判 $1.5465）；**M2-5 总计 $28.6028 ≤ $29.8**。230 条九维记录全部有结果、0 judge error、`prompt_sha256` 每 arm 46 唯一。
- **A→B4 的 class 配对（n=46）**：B1 同 33 / 好 7 / 差 6；B2 同 32 / 好 7 / 差 7；B3 同 33 / 好 6 / 差 7；B4 同 28 / 好 8 / **差 10**。即 B4 相对 A 的「变差」条数在四组里最多。
- **原生 × 九维 2×2（B4）**：native **pass 36 / fail 10**（0.7826 = 36/46，与 rollout 一致）；其中 26 Good、15 Improvable、5 Bad；native=1 但判 Bad 1 条（task 46），native=0 但判 Good 0 条。A 的同类不一致 8 条（含 native=1 判 Bad 1 条：task 55）。
- **B3 的 Bad 最多（7）**，S0 gate task 34；B4 S0 task 57（与 rollout 全 0 的 task 57 一致）；B1 S0 task 43。
- 差异只报**点估计**，未做显著性检验与 CI（留 M2-6）。

### 21.4 产物与脚本

- `experiments/m2-5/nine_dim_m2.py`（本次新增，arm 化 + 3072 + 逐 call sha + Test 拦截）
- `experiments/m2-5/nine_dim_b1..b4.json`（逐任务九维、prechecks、attempts/usage、成本）
- `experiments/m2-5/summary.json`（四组 rollout + 九维汇总、A 复用口径与 caveat、预算）
- `experiments/m2-5/trace_availability.json`（M2-5 阻塞证据，Dev/Reg 覆盖审计）
- rollout trace：`experiments/m2-5-b{1..4}-rollout/{frozen.json,trace.jsonl}`；日志 `experiments/m2-5-logs-b{1..4}.log`

### 21.5 成本对账（记录口径 vs 台账口径）

| 组 | summary 总成本 | 逐记录求和 | 差额（不可复算） | 说明 |
|---|---|---|---|---|
| A | $1.5465 | $1.4100 | $0.1365 | task 92 首轮两次 3072 截断调用（`completion_tokens=3072`、`JSONDecodeError`），未落 attempts |
| B1 | $1.5734 | $1.2647 | $0.3087 | task 43 首跑两次 3072 截断调用（脚本修复前不落 attempts） |
| B2 / B3 / B4 | — | — | **0.0000** | 记录求和 = summary，完全可复算 |

- 台账（$28.6028）用 summary 总成本（= 实花），差额部分逐条不可复算，已在 `experiments/m2-5/summary.json` 的 `cost_unaccounted_usd` 逐臂写明。
- **重试口径修正**：§21.3 早期表错写为 1/0/0/0。按 records 实际是一次成功结果前有 19 次无效调用（B1 6 / B2 4 / B3 6 / B4 3，共 203 次调用）；A 重判另有 5 次（51 次调用）。`summary.retries` 在原脚本里只统计「resume 时跳过」，已不采用，改以 `retries_records` 为准。

### 21.6 已知偏差与未测

- 3072 max_tokens 会在长任务上截断：A task 92 两轮截断、B1 task 43 两轮截断，均靠重试或后续轮次才拿到结果；`prompt_sha256` 未受此影响，但这两条的九维结论只来自最终成功的那次调用。
- `cost_of` 把 Anthropic 的 `input_tokens` 当作总 prompt（含 cache read），量级可忽略、未修（MINOR）。
- D7 全 N/A（无书面确认的在线 verifier），不进分母。
- 未做：显著性检验/CI、B4 重试重跑（Reviewer 判「保留」，见复核记录）、标注者一致性（M4 前未测）。

## 22. M2-6 拆模块：B4 减一个模块（LOO，2026-11-28，n=30 单 trial，探索性）

- **目的**：M2-4 的模块链（A→B1→…→B4）逐层叠加看不出单个模块的作用，用 leave-one-out 从 B4 各扣一个模块，看是否有塌方式下降。**这不是因果检验**：单 trial、n=30，配对 CI 宽 ±0.17–0.20，跨 0 无判别力。
- **配置**：`configs/m2/groups_loo.yaml`（`9fc298d1…bf7b`，Dev 提交 `d5bf794`），两组 `B4_minus_dynamic_context`、`B4_minus_skills` = B4 模块集精确减一个，`group_options` 与 B4 全等；`groups.yaml` 保持原字节 `9ade55a9…29b4`（避免触发 M2-3 标定锚点漂移）。两组 `agent_features.config_sha256` 同为 `f390d721…1718`，复现依据是 `group` + `enabled_modules` + `module_options` + `groups_sha256`。
- **任务集**：`data/splits/retail50/dev.json`（Dev30，FROZEN），1 trial，与 Test/Holdout 交集 0。参数同 M2-4：seed 20261124、max_steps 200、`--max-errors 10`、K3 agent/none/4096、GLM-5 user/1024、GLM-5 judge/1024，走本地网关。
- **cap**：批预算 $7.6（例外 8），但 frozen 里是两个**独立单组 cap**：¥29.0 = $4.00 与 ¥32.4 = $4.47（合计 $8.47），**M2-6 时没有聚合计费闸门**，靠单组 cap + 人工盯；实花 $3.1234 / $3.5436 均未触单组 cap，合计 $6.6670。
- **结果**（对照 = 同 30 个 Dev task 上 B4 的 1 trial，`experiments/m2-5-b4-rollout`，mean 0.8333）：

| 组 | 30 格 mean | Δ vs B4 | 配对 CI95 | 好/差/同 | 成本 | run_id | trace sha256 |
|---|---|---|---|---|---|---|---|
| B4 − dynamic_context | 0.8000 | −0.0333 | [−0.2000, +0.1333] | 3/4/23 | $3.1234 | `20261128T022353Z-m2-6-loo-dc-0d04a888` | `c46e291a16cd718eaf3d0afdd5d7bf1bd5a3cfe461c411dbb6a92f5c6da37077` |
| B4 − skills | 0.8333 | 0.0000 | [−0.2000, +0.2000] | 4/4/22 | $3.5436 | `20261128T024739Z-m2-6-loo-sk-737358d1` | `9e76edbf7d5e25e14259bbd5788d984b55432a667a669b1ae7cd3ad7901c6680` |

- 质量闸门：两组 30/30 scored、0 infra / 0 error / 0 judge_error，judge 各 13 调用 0 重试；`validate_trace` OK（881 / 889 records）；`recompute_costs` 两组 `ratio 1.0`。合计 **$6.6670 / $7.6**。
- **读法**：两个 Δ 都在噪声内，且 CI 比 Δ 宽一个数量级；只能得出「去掉 `dynamic_context` 或 `skills` 都没有塌方式下降」，与 §20 模块链「逐层叠加无正收益」一致。要定位单模块价值需 ≥3 trial。
- 产物：`experiments/m2-6-loo-dc/`、`experiments/m2-6-loo-sk/`（各 `trace.jsonl` + `frozen.json`）、`experiments/m2-6/loo_summary.json`、`experiments/m2-6/analyze_loo.py`、日志 `experiments/m2-6-logs/{loo-dc,loo-sk}.log`、启动器 `experiments/m2-6-logs/run_loo.sh`。

## 23. M3-7 judge 稳定性探针（2026-11-28，48 calls 重放，n=81 断言）

- **目的**：M3-7 要报 C 对 B4 的 judge 可靠性；本探针重放 B4 trace 的全部 48 个 nl_assertions judge 调用，量化同配置重采样的翻转率（用户 2026-11-28 批 $1.4）。
- **材料**：`experiments/m2-4-b4/trace.jsonl` 的 48 个 `judge_call`（task 16/19/21/36/38/39/40/47/59/63/68/70/89/104/105/107 × trial 0/1/2，每格 1 次调用、共 81 条断言）＋ 4812 条 `message` 记录重建轨迹。**不重跑 Agent**。
- **重放口径**：轨迹 → 上游 `evaluate_nl_assertions` 的真实 prompt 模板 → 与原生完全一致的 judge（anthropic/zai.glm-5 / max_tokens 1024 / reasoning_effort low / api_base 8787，经 `apply_judge_override` 路由）。零成本核验：**48/48 prompt_sha256 复算与 trace 相等**（`experiments/m3-7-judge-probe-verify.json`），才放行付费。
- **结果**：run_id `20261128T1012Z-m3-7-judge-probe`，**48/48 重放完成、81/81 断言判定、0 flips（断言级翻转率 0.00%）、0 schema_error、$0.234794 ≤ $1.4**。判据 ≤2 flips → **stable**。
- **过程偏差（如实记）**：① 首版脚本未套 `apply_judge_override`，上游默认 judge（gpt-5.4-mini）被网关 400 拒（`invalid_request_error`），n_calls=0、无计费，零成本修复；② 第二版 task40 trial0 遇 judge 输出缺 `reasoning` 字段（KeyError），按 guard 重试 1 次成功（重试计入成本），此后 48 条全部通过。
- **读法**：0 flips 意味着这 48 条断言上 judge 判定可复现（同 prompt 重采样）；不能外推为「judge 永不翻转」——n=81、单次重采样，且都是原生判 met=true 的断言居多。M3-5 C 组 trace 出来后若 judge 出现翻转，按本探针口径单列。
- 产物：`experiments/m3-7-judge-probe.py`、`experiments/m3-7-judge-probe-plan.json`、`experiments/m3-7-judge-probe-verify.json`（48/48 dry-run 核验）、`experiments/m3-7-judge-probe-result.json`（终值 + 逐 call token/成本）。

## 24. M3-7 报告：C vs B4 主对照（2026-11-29，零新增付费，n=150/46/46）

> **耗时归因索引**：C(DSH) vs B4(τ²) 单格耗时正式分析见 `docs/C_VS_B4_LATENCY.md`（2026-11-30，依据 Reviewer 裁定书 `experiments/m3-5/latency_review.md` `1f1b794`：唯一账本 121.0s = LLM 71.1 + 冷启动 30.5 + 空档 12.5 + edge 6.1 + 工具 0.4 + 残差 0.4，B4 54.8s；均值 2.2× 含触闸长尾，配对中位 1.79×、双成功 2.09×；零付费调研）。

- **主报告**：`reports/m3-7-report.md`（本节为交叉索引，细节、逐格表与复算命令全部在主报告）。
- **Test50 主对照**：C 0.8200 vs B4 0.8133（+0.0067，任务级配对 Bootstrap 10k/seed 20261124 CI [−0.0800,+0.0933] 跨 0 不显著；MDE ±8.9pp）；12 胜/11 负/27 平；全过任务 31 vs 33；工具错误率 1.16% vs 1.19%；MCP p50 0.014s/p95 0.200s（n=1172，retail-only，过滤口径见报告 §2 注）；per-success $0.2352 vs $0.1566（C 高 50.2%，结构性：DSH 逐轮注入完整 task 文本 + guard 记 0 格计入）。
- **双口径**：主口径 0.8200（123/150）/ 敏感性 0.8542（123/144，剔 6 guard 格：42:0/74:0 llm_calls、63:0/102:2/104:1/104:2 cell_cost）；21 真实失败格 basis 全为 [DB, NL_ASSERTION]。
- **devreg46**：C 0.8478 vs B4 0.7826（+0.0652，CI [−0.0652,+0.1957] 不显著，MDE ±14.5pp，7 胜/4 负/35 平）；九维 C Good 30/Imp 12/Bad 3/Unc 1 vs B4 26/15/5/0，配对同类 27/异类 19（升 12/降 7，序 Bad<Unc<Imp<Good）；prompt_sha256 46/46；judge $1.5762708。
- **M3 总账 ≈$49.93/$50（余 ≈$0.07）**：逐项表在主报告 §5；M65 五条全部落：①双口径统一（旧 $39.51/$39.71 归因并修误启估值）；②误启修正 **≈$0.18 est**（session-dc6b372b 78s/7 请求取证定价，gateway 无 usage 落盘无法实测，VOID_NOTE 的 <$0.03 为早期误估已修正）；③median 分母注明（$0.1709 n=150 为准，$0.1716 为 n=151 含作废格口径）；④bootstrap 脚本入 git（`experiments/m3-5/paired_bootstrap.py`，seed 20261124，上界 +0.0933 为任务级口径，旧 +0.0867 为 cell 级 seed 20261129 旧算法，均跨 0）；⑤guard 格 usage=None、成本为网关事件逐条计数口径，6 格合计 $2.6831 计入 C 账。
- **M0-2**：CLOSED 维持（方案 A 成立）；残余 R23（headless 无 step 上限）靠三重闸兜底，本批 6+1 触闸全部拦截、无失控。
- **口径注**：M3-6 trace 为 m0-4-lite schema（run_meta/run_end 零成本回填），trace.jsonl 按仓库惯例不入 git；`trace_records_export.json` 入库；复现材料 `experiments/m3-6/REPRODUCE.md`（Dev `0493edb`）。
- 复核 66（Reviewer a6919ec/01a941d）：**0 BLOCKER / 0 MAJOR / 4 MINOR（M66-1~4 已全部零成本补丁关闭**：paired_vs_b4.json 按 (task,trial) 键重生成（错位为 trial 序 bug、多集不变、结论不变、bootstrap 复跑逐字一致）；MCP 延迟 n=1172 口径入报告（retail-only、窗口 152 sessions、1175 调用 3 个无配对剔除）；78.0s 措辞改「session 持续 78.0s、请求跨度 69.2s」；cache 两侧字段约定（B4 含 cached / C exclusive，cr/(cr+in)）入报告注）。
- 状态：复核 66 通过 → M3-8 验收（用户确认）。

## 25. M3.1 索引：零付费工程阶段（2026-12-03 起）

- **配对实验（G4）**：baseline run `20261204T022805Z` / candidate run `20261204T024024Z`（主判臂，Chief 拍板）；Evaluator 复跑臂 `024510Z` / `025252Z`；Dev30+Reg16 共 **46/46** 双臂，reward 逐格全等（4×1.0 + 42×0.0，task 12/24/57/67 为 1.0，无工具调用下由初始 DB 满足）。配对键 `experiments/m31-rework/paired_keys.json`（46 键、sha256 `a7363eaa…`，commit `514c822`）。
- **30% 判定（G5）**：`stats_plan.py --judge` 预注册脚本（--validate 前置）；主判臂=Dev 两臂；判定=点估计≥30% 且任务级 Bootstrap 10k/seed 20261124 的 95% CI 下界>0；结果见 `reports/m3.1-report.md`（未出，占位）。
- **可靠性**：8 类故障注入 + expected-state 5+2 测试全绿（`a417992`/`f8a26b9`）；复核链 `docs/REVIEW.md` 复核 67–70。
- **可观测性**：same-clock 打点 `39fa231`/复现 `aba8700`；冷启动账本（假模型口径）**-73.9%**；七类 trace 完整性判据与 7→8 映射文档（Dev G5 交付）。
- **边界**：全程零付费、只用 Dev30+Reg16、Test50/Holdout 未碰、C1 `50bf8d1` 语义未动；与 30.5s 口径隔离（不同 profile 不可对账）。
