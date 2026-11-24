# EXPERIMENTS — 实验索引

一次实验 = 一个目录 `experiments/<exp-id>/`，内含 `config.yaml`、`tasks.json`、`trace.jsonl`、`metrics.json`、`README.md`。

## 索引

| exp-id | 日期 | 组 | 配置摘要 | 任务集 | n | 状态 | 报告 |
|---|---|---|---|---|---|---|---|
| （待 M1 填写） | | A | | Smoke 5 | 5 | | |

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
- **禁用 `--num-tasks 5`；冒烟必须 `--task-ids` 从非冻结任务取（当前 `3,46,67,76,99`）。** 用 `--num-tasks` 会静默落到 Test。`retail50` 的 Smoke 含 12 个金标动作的高复杂度任务 `3`，成本标定偏保守。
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
| Task Success Rate（TSR） | `is_successful(reward)`：`1-1e-6 ≤ reward ≤ 1+1e-6` 记成功；TSR = 成功轨迹数 / 有效轨迹数 | 分母剔除 `termination_reason=INFRASTRUCTURE_ERROR`，剔除条数单列 `error_trials` |
| Reward（avg_reward） | 官方 `AgentMetrics.avg_reward` = 轨迹 `reward` 算术平均 | 同上；`reward` = `reward_basis` 各分量**相乘**（Retail 112 条 `[DB, NL_ASSERTION]`、2 条 `[DB]`） |
| NL_ASSERTION 通过 | judge 判定取与后作为 reward 分量；单列通过率仅作诊断 | judge 模型/版本/temperature/system prompt sha256 必须写进实验配置 |

**不单列 DB Accuracy**：DB 是 reward 的乘积因子（哈希等价二值分量），只可作诊断（`db_check` 通过/失败条数）。
**不报 Communication Accuracy**：Retail 114 条 `reward_basis` 中 COMMUNICATE 出现 0 次。

### pass^k

沿用官方 `pass_hat_k(num_trials, success_count, k) = C(success, k) / C(trials, k)`（`math.comb`；`trials < k` 官方直接报错，不返回 0）。先按任务算、再对任务取平均；只报 k ≤ 每任务实际 trial 数。基础设施错误在 `get_metrics_df` 阶段先剔除，不进入 trials 计数。

### 统计与结论形式（5pp 已降级）

- 主结论 = **效应量（ΔTSR 及其 95% CI）+ 任务级配对 Bootstrap（10,000 次、固定 seed=20261124、按 task_id 配对）+ 下界是否 > 0**。
- 5pp 只作方向性期望、**不作验收目标**；n=50、p≈0.5 时单比例 95% CI 半宽约 ±13.9pp（Wilson）。
- 每个数字必须带 n、剔除的 `error_trials`、集合名、是否含已知 issue 任务、是否剔除 Smoke。

### 过程指标（只做诊断，不 gate Reward）

| 指标 | 可否机械计算 | 现状 |
|---|---|---|
| Tool Calls | 可：trace 中 `tool_calls` 计数（含失败），按任务/轨迹汇总 | M1 可算 |
| Token Usage | 可：`get_token_usage` 同口径；按角色（agent / user simulator / judge）分开记 | M1 可算 |
| Latency | 可：`SimulationRun.duration`（秒）逐轨迹，报 avg / P50 / P95，百分位用线性插值（`numpy.percentile` 默认）；judge 时延单列 | M1 可算 |
| Cost | 部分：`SimulationRun.agent_cost` / `user_cost`（`get_cost` 汇总 assistant/user 消息 `cost`）；任一消息无 cost 则该侧为 `None`，不得补 0 | judge 成本官方**未单列字段**，需按 judge 调用次数×单价另记；缺失写「未测」 |
| Tool Execution Success / Tool Semantic Accuracy | 语义判定依赖官方 `judges/tool_use.py`，非确定性 | M4 前「未测」，记录 judge 版本 |
| Policy Violation / False Promise / Over-refusal Rate | 无官方定义，需自建 judge + 人工校准 | M4 前「未测」 |
| Response Quality | 无官方标量，仅 NL_ASSERTION / communicate_info 诊断信号 | M4 前「未测」 |

未实跑的一律写「未测」，不得用估算值冒充测量值。

## 评估口径：三层可复算性（用户第 5 条）

官方 Reward 与官方评估逻辑**不改**。下列三层只用于审计「在线结果能不能被独立复算」，不替换官方评分：

| 层 | 名称 | 输入 | 判定标准 | 报告字段 |
|---|---|---|---|---|
| ① | 确定性评估（deterministic，不含 LLM 调用；与 V2 §4.4 档①一致） | `trace.jsonl` + 金标 + 冻结 commit 的代码 | 只对**可机械判定子集**复算：DB 终态断言、动作检查（action_checks）、非 LLM 的 env_assertions。与在线结果的 DB 分量/逐条检查**差异必须 = 0**。**不在此层复算完整 reward**（`reward = DB × NL_ASSERTION`，NL_ASSERTION 需 judge） | `deterministic_mismatch`、`unrecomputable`、逐条 diff 文件 |
| ② | 缓存评分复算（cached replay） | 首轮 judge verdict 缓存（不重新调模型）+ trace + 金标 | 用同一缓存复算**完整官方 reward**（DB × NL_ASSERTION 等 gated 分量相乘）及聚合管线，与在线逐条比对，**差异必须 = 0**；非 0 视为管线 bug | `replay_mismatch`、`cache_sha256` |
| ③ | LLM Judge 重评一致性 | 冻结 judge 版本重新判分 | 只报**翻转率** = 翻转条数 / 重评条数（分 direction：对→错、错→对）；不进入官方 reward | `judge_flip_rate`、`judge_n`、judge 版本三元组 |

- ① 只做诊断、不 gate；它是「不调模型就能证明的那部分」，完整官方 reward 的复算由 ② 负责。① 无法复算的项（缺失字段、trace 截断、需 judge 的断言）记为 `unrecomputable`，单列不计入 mismatch。
- ② 缓存缺失时不得临时重调模型来「补齐再比」，记 `cache_missing` 并单独报告。
- ③ 的 judge 版本必须冻结并记录：模型名、temperature、system prompt sha256、采样日期。judge 换版本后旧口径的翻转率不可与新口径混算。
- ③ 需要付费调用，计入实验预算；未获批准时该层写「未测」。
- 三层都只做审计，均不替换官方评分；过程指标（工具成功率、违规、虚假承诺、过度拒绝等）属诊断层，定义见 M0-5a，不 gate 官方 reward。

## 记录规则

- 实验前冻结：commit、模型名、温度、种子、任务 ID 列表、预算上限。
- 指标必须可从 `trace.jsonl` 离线复算（M1-3 验证）。
- 失败实验也保留，不删目录；结论写进 `reports/`。
- 命名：`<milestone>-<group>-<seq>`，例如 `m1-A-001`。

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
- **M-4 §4.3 Latency 与已定稿口径冲突**：计划写 P50/P90，`docs/EXPERIMENTS.md` 定稿写 P50/P95（此前首席口径也是 P95）。建议统一为 **avg + P50 + P90**，P95 只在 n≥100 时报（n=50 的 P95 落在第 48/49 位，接近最大值、无分辨力）。两处改一处即可，我按最终决定同步 EXPERIMENTS。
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
2. **Q2（Holdout 18 功效）**：n=18 只能作**方向一致性**判断：TSR 的 95% CI 半宽约 ±23pp（Wilson，p≈0.5），检出 10pp 差异的把握度极低。规则（只在最终报告启用一次、不参与门禁）已写清；缺一句「Holdout 结果不做显著性检验，只报点估计 + CI + 是否与 Test 方向一致」。建议补进 §7.7/§8.4。
3. **Q3（过程层哪些机械可算）**：见上表——机械可算：tool call 次数、调用是否报错、token、duration、cost、DB/action/env 断言；必须等 M4 judge：工具语义正确性、违规、虚假承诺、过度拒绝、响应质量。M1 报告只出前者，后者写「未测」。
4. **Q4（Bedrock 网关工具调用等价性）**：不是我职责范围，交 Reviewer / Dev，证据应是 M0-2 spike 的两套 Runtime 参数对照表 + 至少 1 条工具调用往返的真实 trace；我只看评测侧：C 组若工具执行归属不同，过程指标口径必须提前在 `frozen.json` 标注，否则 C 组过程数字不可比。
5. **Q5（缓存 verdict 的 0 差异如何证明）**：三步可证：① `frozen.json` 记录首轮 verdict 缓存文件的 sha256；② 重放脚本进入「禁网/stub LLM」模式，任何模型调用即 fail；③ 逐任务 diff 重放结果与首轮，差异必须 0，cache miss 记 `cache_missing` 单列。另：确定性档要证明 0 差异，还需冻结 τ²-bench commit + DB 初始快照 + 随机种子，三者缺一都只能算「未验证」。

### 六、审核结论

- **通过**（实验设计、划分、指标分层、三档复算方向均正确，§8.1 与 manifest 完全一致）。
- 放行条件：M-1…M-5 为文档必改（不改代码、不改划分）；D-1 必须在 M0-4 落地（judge 记账入 trace schema），D-2 补两句话。M-4 需 PM/Chief 给出 P90 或 P95 的最终选择，我同步 EXPERIMENTS。
- 审核位置：本文件本节；未改动 `docs/DEVELOPMENT_PLAN_V2.md`。
