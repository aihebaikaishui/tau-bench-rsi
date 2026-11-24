# Reviewer — 开发计划审查（验证缺口）

对象：`docs/DEVELOPMENT_PLAN.md`、`AGENTS.md`、`docs/TASKS.md`。方式：对照真实源码，不信计划自述。证据（路径已按 2026-11-24 复核修正）：临时 clone
`sierra-research/tau2-bench` commit `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`（2026-11-20）；本仓 `upstream/`、`data/` 均为空。日期：2026-11-24。

## 结论

**不通过（计划阶段）**：任务集口径三选一未定、两项验收标准在官方实现下不可达、指标定义与官方口径不符。
问题集中在"钉死版本 + 写清定义"，方向不否定，改完可复审。

## 关键发现

### BLOCKER

1. **"官方 50 冻结任务"与计划给的命令不是一批任务，存在三套分母。**
   - 事实：`data/tau2/domains/retail/tasks.json`=114；`split_tasks.json`= train 74 / test 40 / base 114。
   - "50 冻结"存在但只在 benchmark manifest 里：`data/tau2/benchmarks/text.json`(text-v1) → `data/tau2/task_subsets/retail_50.json`
     （sha256 `dc7490f023d1bf9c…`，stratified seed 42，frame=base 114），仅 `--benchmark text` 时由 `load_manifest`
     展开并校验 digest（`src/tau2/runner/presets.py:429-453`）；`--task-ids` 超出冻结集会被拒（`presets.py:292`）。
   - 计划 4.2 冒烟命令用 `--benchmark none` 且未给 `--task-split-name` → 默认 `base` 114 题（`cli.py:130-135`、
     `retail/environment.py:35-52`）。与 8.1 的"官方 50 作测试集"不同批；114/40/50 三套分母的 SR 不可比。
   - 泄漏交叉验证：`retail_50` ∩ 官方 test = **22/40**，∩ train = **28/50**。8.1 说"从剩余任务构造开发/回归集"方向对，
     但若按官方 `train` 抽 Dev 集，会把 28 个测试任务放进开发池。
   - 要求：M0-1 定唯一口径，写死 benchmark/revision/subset sha256/commit/显式 task_ids，`data/splits/*.json` 列出互斥集合；
     口径未定前不接受任何成功率数字。

2. **M1-3 "离线复算差异 ≤ 0" 不可达。** Retail `reward_basis` = `[DB, NL_ASSERTION]`（112/114，另 2 个 `[DB]`），
   不是 `[DB, COMMUNICATE]`；40 个任务含 1–4 条 LLM 判定的 `nl_assertions`（`docs/evaluation.md:40-54`）。`tau2 evaluate-trajs`
   默认对 results 内嵌任务重评（`cli.py:1027-1046`），judge 会重跑 → 可能翻转；零售下 `communicate_checks` 为 null。
   改为：(a) 复用首轮判定时差异=0；(b) 重跑 judge 只报翻转率+judge 版本，DB 分量必须逐任务全等。

### MAJOR

3. **指标定义与官方口径不符，数字不可核对。**
   - `Task Success Rate = 成功/有效执行`："有效"未定义；官方 `get_metrics_df` 先剔 `INFRASTRUCTURE_ERROR` 再算
     （`agent_metrics.py:128-150`）。
   - `DB Accuracy` / `Communication Accuracy` 被列为"结果"指标，实为 reward 乘积因子：DB 是 `db_check.db_reward`；
     COMMUNICATE 在零售 114 题出现 **0 次**，`communicate_info` 非空的 36 题也只是诊断。须标"诊断"并按是否非空分层给分母。
   - `pass^3 = 3 次全成功比例` 仅 k=trials 时等价；官方 `pass_hat_k = C(s,k)/C(n,k)`（`agent_metrics.py:113-131`），
     max_k 受最小 trial 数截断。写"沿用官方 pass_hat_k, k=3"，不自定义。

4. **泄漏只有禁令、无技术措施。** 金标就在同仓：`tasks.json[*].evaluation_criteria.actions`（示例任务 0 有 5 条参考轨迹）
   与 `nl_assertions`。C/D 组（尤其自进化 Optimizer）只要能读文件系统即可取答案。要求进程级隔离、Agent 侧不可读 `data/`，
   工具白名单写入 trace，Optimizer 单独限权。

5. **"工具只执行一次"没有机制。** orchestrator 自己执行 tool_calls（`src/tau2/orchestrator/orchestrator.py:327,931`），DSH 内部 loop 也会执行。
   DESIGN 必须二选一：(a) 自定义 Agent 内部跑 DSH loop、自己用 `tools` 执行、返回无 tool_calls 消息（则官方 trace 无 tool 消息，
   过程指标只能取自研 trace，max_steps/超时不再约束内部步数）；(b) 拦截 DSH 工具执行交 orchestrator（需 DSH SDK 支持
   外部工具执行器的证据）。计划 6.4 只有约束没取舍。

6. **自定义 Agent 注册缺启动路径。** `--agent` 的 choices 在 `add_run_args` 时由 `get_options()` 固化（`src/tau2/cli.py:78-83`），
   registry 是模块级单例，入口只有 `tau2 = tau2.cli:main`（`pyproject.toml:96`）；5.3 的"通过注册机制接入"必须配自建入口
   （先 import 扩展再调 `main`）。另上游硬约束：assistant 消息 `content` 与 `tool_calls` 互斥（`src/tau2/agent/AGENTS.md:37`），
   DSH 常两者并存，adapter 需规范化否则 `validate_message_format` 失败；工厂签名须 `factory(tools, domain_policy, **kwargs)`（`src/tau2/registry.py:112-136`）。

7. **5pp 目标当前样本量测不出来。** n=50 任务级配对比较，检测 5pp 通常需数百任务量级；8.3 有 Bootstrap CI 但没写
   "CI 跨 0 即判无差异"。建议把 5pp 降为研究假设，可判定结论写成"CI + 效应量 + 按任务类别分层"。

8. **三个过程指标无定义来源。** `Tool Semantic Accuracy` / `Policy Violation Rate` / `False Promise Rate` 无出处。
   官方已有 `src/tau2/judges/tool_use.py` `ToolUseJudge`（`production_judges.json` 的 "Tool use v7 / rubric v4"）可优先复用；
   自研 judge 必须记录模型、rubric 版本、prompt hash 与人工一致性抽检，否则不可复现。

### MINOR

9. 冒烟 5 题实际取 `tasks[:5]`（`runner/helpers.py:96-97`），当前落 id `0-4`（不属 test、不属 retail_50，安全），但依赖文件顺序，
   上游换序会静默换题 → 用 `--task-ids` 钉死。
10. Latency 只能按 simulation `duration` 报（`simulation.py:1111-1113` 无单次调用时延）；`agent_cost` 可为 null
    （`data/tau2/domains/retail/task_issues/*.json`），成本须 token × 固定价格表自算。DSH 侧零代码证据（`upstream/` 空），
    M0-2 拿不出 file:line 时，6.2 的"DSH 上下文管理/Skills/Hook"须降级为待验证假设。

## 建议改动

- 8.1 增"唯一冻结口径"：manifest 名+revision+subset sha256+commit+显式 task_ids，附 Dev/Regression 互斥构造规则。
- 4.3 每个指标补三列：官方字段名 / 分母 / 是否 gate reward；4.4 与 M1-3 改成可判定表述（BLOCKER 2）。
- 6.4 增"Runtime 边界取舍"决策项，M3 开工前最小 demo 证明单一执行方；8.3 补"CI 跨 0 判无差异"与最小可检测效应量。

## 不确定项

- 走 `--benchmark text`（官方 binding revision + 语言包校验）还是自管 task_ids 做 custom run：对"官方可比"含义不同，需拍板。
- 40 个含 `nl_assertions` 任务的 judge 翻转率需 5 任务标定时实测；DSH 是否支持"外部工具执行器 / 不自行执行工具的 loop"未验证。
