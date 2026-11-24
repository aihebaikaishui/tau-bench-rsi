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
| Smoke | 5 | 3,46,67,76,99（⊂ Dev） | `6e323bac…` | 冒烟 + 单任务成本标定 |
| Regression | 16 | 1,9,12,20,34,35,37,41,54,55,73,75,81,84,91,92 | `def5df78…` | 候选版本回归门禁 |
| Holdout | 18 | 10,15,28,29,33,45,48,51,60,62,77,88,95,98,100,103,110,113 | `7d510ec2…` | 可选，只在最终报告启用 |

- 互斥规则：Test / Dev / Regression / Holdout 两两不相交，并集 = 114。Smoke 是 Dev 的 5 条子集（用户指定），分析时若剔除 Smoke 必须在报告中声明。
- Test 封存：不做任何优化、不用于调参；Dev/Regression/Holdout 均不得包含 Test 任务。
- Holdout 定义：**可选、任何开发/调参/优化不得使用，只在最终报告启用（若启用）**。启用时在报告中写明「启用了 Holdout」。
- Smoke 必须 `--task-ids` 显式指定（`--num-tasks` 会落到 Test）；`retail50` 的 Smoke 含 12 个金标动作的高复杂度任务 `3`，成本标定偏保守。
- 已知 issue 任务 `4/5/7` 全部落在 Dev，失败分析时人工标注、不剔除、不改金标。
- `official40`（Test=官方 test 40，Smoke 5/Dev 30/Regression 39）保留目录，标 **BACKUP-ALTERNATIVE**，不参与任何实验、不得删除。
- `build_splits.py` v2.0.0 是唯一生成入口，`verify_splits.py` 是唯一校验入口；冻结后改动只能走 `docs/PLAN_CHANGES.md`。重跑必须逐字节复现（`generated_at` 除外）。

冻结依据（`data/splits/retail50/manifest.json`）：`status=FROZEN`、`frozen=true`、`decision={decision: Q4, approver: user, decided_at: 2026-11-24}`、五份 `<set>.json` 的 sha256 记在 `sets[*].sha256`；`generator.script_version=2.0.0` + 脚本 sha256。校验实际输出（2026-11-24）：

```text
retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes smoke⊂dev=yes
official40 [BACKUP-ALTERNATIVE]: test=40 dev=30 regression=39 smoke=5 union=114 disjoint=yes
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
| ① | 确定性评估（deterministic） | `trace.jsonl` + 金标 + 冻结 commit 的代码 | 从 trace 离线重放 DB 终态断言、动作检查（action_checks）；复算 reward 与在线逐条比对，**差异必须 = 0** | `deterministic_mismatch`、逐条 diff 文件 |
| ② | 缓存评分复算（cached replay） | 首轮 judge verdict 缓存（不重新调模型） | 用同一缓存重跑聚合与评分管线，**差异必须 = 0**；出现非 0 视为管线 bug | `replay_mismatch`、缓存 sha256 |
| ③ | LLM Judge 重评一致性 | 冻结 judge 版本重新判分 | 只报**翻转率** = 翻转条数 / 重评条数（分 direction：对→错、错→对）；不进入官方 reward | `judge_flip_rate`、`judge_n`、judge 版本三元组 |

- ③ 的 judge 版本必须冻结并记录：模型名、temperature、system prompt sha256、采样日期。judge 换版本后旧口径的翻转率不可与新口径混算。
- ① 无法复算的项（缺失字段、trace 截断）记为 `unrecomputable`，单列不计入 mismatch。
- ② 缓存缺失时不得临时重调模型来「补齐再比」，记 `cache_missing` 并单独报告。
- ③ 需要付费调用，计入实验预算；未获批准时该层写「未测」。
- 过程指标（工具成功率、违规、虚假承诺、过度拒绝等）属诊断层，定义见 M0-5a；不 gate 官方 reward。

## 记录规则

- 实验前冻结：commit、模型名、温度、种子、任务 ID 列表、预算上限。
- 指标必须可从 `trace.jsonl` 离线复算（M1-3 验证）。
- 失败实验也保留，不删目录；结论写进 `reports/`。
- 命名：`<milestone>-<group>-<seq>`，例如 `m1-A-001`。
