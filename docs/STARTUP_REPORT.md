# 启动报告 — Retail Agent Evolution Lab

日期：2026-11-24 ｜ 编制：Chief ｜ 依据：`docs/DEVELOPMENT_PLAN.md`（542 行）、`AGENTS.md`、`docs/TASKS.md`、
`docs/reviews/{Dev,Reviewer,Evaluator,PM}.md`、`docs/PLAN_CHANGES.md` PC-001…PC-006、`docs/QA.md` Q1–Q8
上游核对：`sierra-research/tau2-bench` commit `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`（2026-11-20），
Chief 于 2026-11-24 在临时 clone 上独立复核任务数与 `retail_50`，未改动上游仓库。

## 一、结论

**方向通过，计划阶段不通过。** 四组对照 + 官方 Reward 冻结 + 单一冻结口径的骨架是对的；
但按现计划直接开工，会在数据划分、指标口径、工具执行归属、可复现性四处返工，且成本被低估 2–5 倍。

M0 期间不跑付费评测。用户确认「口径 + 预算 + M0-2 付费额度」后进 M1。

四份审查一致同意：
1. 任何成功率数字在「唯一冻结口径」定下来之前都不可比、不可引用。
2. 冒烟/开发集不能取自冻结测试集，必须用 `--task-ids` 显式钉死。
3. 600 条轨迹不是真实规模，预算不能按 600 报批。

## 二、已核实的上游事实（可复核）

| 事实 | 实测 | 计划中的写法 | 影响 |
|---|---|---|---|
| Retail 任务总数 | `tasks.json` = **114** | §8.1/§8.2 写「50 任务」 | 分母错误 |
| 官方划分 | train **74** / test **40** / base **114**，严格不相交 | 未指定 | 三套分母 |
| 官方 50 冻结集 | `task_subsets/retail_50.json`，n=50，sha256 `dc7490f023d1bf9c…`，stratified seed 42 | 「官方冻结 Retail 50」 | 仅 `--benchmark text` 时由 manifest 展开 |
| 50 与官方划分重叠 | ∩ test = **22/40**，∩ train = **28/50** | 未写 | 「50 冻结」≠「官方 test」 |
| 冒烟命令实际行为 | `--benchmark none --num-tasks 5` → base 前 5 条 **id 0–4** | §4.2 用 `--num-tasks 5` | 安全但无权威性；若改 `--benchmark text` 取冻结集前 5 条 id **6/8/11/13/14**，这 5 条属 retail_50 测试集、落在官方 train（official40 的 dev/regression），**不在官方 test** |
| Retail reward_basis | 112 条 `(DB, NL_ASSERTION)`，2 条 `(DB)`，**无 COMMUNICATE** | 设「Communication Accuracy」结果指标 | 零售域算不出来 |
| NL 判定 | 40 题含 `nl_assertions`，由 LLM judge 判定（默认 gpt-5.4-mini-2026-03-17，待锁版本复核） | 未冻结 judge | 离线复算可能翻转 |
| 已知问题任务 | **id 5**（官方 test）未认证即可查订单；id 4/7 亦带 `issues` | 未写 | 保留不剔除，报告需单列含/不含 task 5 的 TSR |
| `retail_50` 的 frame.digest | 用当前代码无法复现 | — | 冻结只认**文件 sha256**，digest 仅记录 |

结论：§4.2 的命令与 §8.1 的「50 冻结」不是同一批任务，114 / 40 / 50 三套成功率不可比。
两套划分已生成并校验通过（`data/splits/`，`verify_splits.py` → ALL CHECKS PASSED），等 Q4 拍板。

## 三、四个 BLOCKER（M0 内必须关闭）

### P0-1 唯一冻结口径与数据划分（Owner：Evaluator，M0-6）
- 关闭标准：选中一套由 PROVISIONAL 改 FROZEN，另一套删除并记录理由；报告头写死
  commit、`tasks.json` / `split_tasks.json` / subset 的 sha256、显式 task_ids；冒烟用 `--task-ids`，禁用 `--num-tasks 5`。
- 两套（均不相交、并集 114）：
  - **A `official40`**：Test = 官方 test 40；Smoke 5（`46,63,67,76,99`）/ Dev 30 / Regression 39。划分最干净，但与榜单不可直比，n 更小。
  - **B `retail50`**：Test = `retail_50` 50 条；Smoke 5（`3,46,67,76,99`）/ Dev 29 / Regression 30。可与公开榜单对齐，n=50，最终评估成本 +25%，需声明 28 条 test 原属官方 train。
- **Chief 建议 B（`retail50`）**：已批准计划 §8.1 的默认就是「官方冻结的 Retail 50 作为最终测试集」，选 B 是沿用计划、不构成口径变更；
  且只有 B 能与公开榜单对齐。B 的代价是 +25% 最终评估成本与「28 条 test 原属官方 train」的声明，但本项目不在 tau2 数据上训练，
  只要 Dev/Regression 完全不碰这 50 条，就没有实际泄漏。A 更干净，但不可与榜单比，n=40 与 n=50 都测不出 5pp。

### P0-2 工具执行归属（Owner：Dev，M0-2）
- 事实：τ²-bench orchestrator 执行 tool_calls；DSH `session.run()` 跑完整内部 loop，工具只能走 MCP。两边都执行 → 重复执行。
- 关闭标准：单任务 spike 给出 go/no-go + `file:line`；DESIGN 写死「唯一执行方」。
- 建议路径：DSH 经进程内 MCP 调**绑定当前 Task 的同一个 Environment**，Adapter 只回文本，工具由 DSH 侧执行一次；
  锁定 `--workers 0`（多进程会打断进程内 MCP/DB）；上游还要求 assistant `content` 与 `tool_calls` 互斥，adapter 需规范化。

### P0-3 指标口径（Owner：Evaluator，M0-5a）
- 事实：`Communication Accuracy` 在零售 114 题出现 0 次；DB 是 reward 乘积因子；「有效执行」未定义；
  `pass^k` 官方是 `C(s,k)/C(n,k)`，仅 k=trials 时与「3 次全成功」等价。
- 关闭标准：每个指标三列落表（官方字段名 / 分母 / 是否 gate reward）；主指标只留 TSR(官方 reward)、DB、NL_ASSERTION，
  其余标 diagnostic；`INFRASTRUCTURE_ERROR` 不计入分母、单列 `error_trials`。口径未定前 Dev 不写评测代码。

### P0-4 可复现（Owner：Reviewer 验 / Evaluator 落，M0-4、M1-3）
- 事实：金标 `tasks.json[*].evaluation_criteria.actions` 与 `nl_assertions` 与 Agent 同仓可读；目前只有禁令、无隔离。
- 关闭标准：judge 模型/参数/prompt 版本随 run 冻结并写入 `frozen.json`；M1-3 拆成「复用已存 verdict 差异=0」与「重跑只报翻转率」两档；
  Agent 侧进程级不可读 `data/`，工具白名单入 trace；Optimizer 单独限权，校准集与优化集隔离。

## 四、计划结构问题（PM 已提案，Chief 追认情况）

| # | 问题 | 处理 | 状态 |
|---|---|---|---|
| 1 | M0-5、M1-2 双负责人，违反 AGENTS §4 | 拆 M0-5a（Evaluator）/ M0-5b（Dev）；M1-2 归 Dev，Evaluator 审核 | PC-002，Chief 追认 |
| 2 | M0-1 ↔ M0-3 依赖环 | 拆 M0-3a 最小环境 → M0-1 锁版本 → M0-3b 工程化 | PC-001，Chief 追认 |
| 3 | M0-2 要付费，与 Q3「M0 不付费」矛盾 | M0-2 标「不阻塞 M1」，需 Q5 小额额度；否则只做静态核实 | PC-005，Chief 追认 |
| 4 | 成本按 600 报批 | 按配置数重算，见第六节 | PC-004，待用户 |
| 5 | 里程碑无 gate（谁签收、什么算过、不过退哪） | 增加 G0/G1/G2，见下 | 本报告新增 |
| 6 | 5pp 在 n=50 下测不出（95% CI ≈ ±13.9pp，5pp ≈ 2.5 个任务） | 5pp 降为方向性期望；主结论改「效应量 + 任务级配对 Bootstrap CI + 下界是否 >0」 | PC-006，待用户 |
| 7 | Dev 独占 M0 五项且都在关键路径（R9） | M0-3a 先行；M0-5a/M0-6 由 Evaluator 并行；M0-2 后置 | 已在看板 |

### 建议的 gate

- **G0（M0 出口，零付费）**：M0-1 锁 commit + M0-5a EVAL_SPEC + M0-6 splits 冻结，Reviewer 复核通过。
- **G1（M1 入口，付费闸门）**：M0-2 go/no-go + M0-4 trace schema + 5 任务标定出单任务成本 + 用户书面批准预算口径。
- **G2（M1 出口）**：Baseline 报告含 n 与 CI、M1-3 两档复算结论、judge 版本与 `frozen.json` 入库。

## 五、修订后的 M0 顺序（与 TASKS.md 一致）

1. **M0-3a 最小环境**（Dev，无前置）→ **M0-1 锁版本 + 假设核实表**（Dev）。
2. 并行：**M0-5a 指标口径**（Evaluator）、**M0-6 数据划分**（Evaluator，依赖 Q4）、**M0-2 spike**（Dev，依赖 Q5，可后置）。
3. **M0-3b 工程化** → **M0-4 trace + 入口** → **M0-5b 评测器实现**。
4. **M0-7 架构与 ADR**（DSH 部分若 M0-2 未完成，标「待验证假设」）。
5. **M0-8 汇总审查**（Chief + PM）→ 用户验收 → G1。

## 六、成本

口径：1 条 scored task = Agent + User Simulator（+ judge）三次计费。

| 项 | 数量 |
|---|---|
| 主实验 4 组 × Test n × 3 trials（n=50） | 600 |
| 消融 12 配置（B0–B4 5、C0–C2 3、D0–D3 4），1 trial | +600 |
| 同上若按 3 trials | +1,800 |
| D 组 3 轮进化重跑 | +150 ~ +450 |
| 合计 | **约 1,350 – 2,850 条**，即计划的 2–5 倍（PC-004） |

若 Q4 选 A（n=40），主实验降至 480，合计约 1,080 – 2,280；本表按计划默认口径（B，n=50）计。
绝对金额无法给：模型与单价未定（Q1）。流程：先 5 任务标定单轨迹 token/费用 × 配置数 × trials × ≥1.3 安全系数，
报「per scored task」与「per successful task」两栏。

## 七、需要用户拍板

- **D1（Q1）模型与预算**：Agent / User Simulator / Judge 用什么模型，M1 预算上限多少。备选：全部 DeepSeek；
  Agent 用 DeepSeek、Judge 用更强模型；走已有 Bedrock GLM-5 网关。Judge 必须冻结；若偏离官方 judge，报告不得与榜单数字比。
- **D2（Q4）Test 口径**：B `retail50`（**Chief 建议**，与计划 §8.1 一致、可与榜单比）或 A `official40`（更干净、不与榜单比）；拍板后删另一套并改 FROZEN。
- **D3（Q5）M0-2 付费额度**：是否允许单任务 DSH↔MCP↔Environment spike，上限多少（建议 ≤¥20 或 ≤50 次调用）。
- **D4（Q6）5pp 是否降级**为方向性期望，主结论改 CI + 效应量。
- **D5（Q7）消融范围**：B0–B4、C0–C2、D0–D3 是否全部进报告？直接决定第六节的 600 还是 2,850。

用户确认前不派 M0 执行任务（计划书要求「经用户确认后再开始执行」）。

## 八、证据

- 四份审查：`docs/reviews/Dev.md`、`docs/reviews/Reviewer.md`、`docs/reviews/Evaluator.md`、`docs/reviews/PM.md`
- 口径与划分：`docs/PLAN_CHANGES.md` PC-003、`docs/QA.md` Q4、`data/splits/README.md`、`data/splits/verify_splits.py`
- 上游复核：`/tmp/tau2probe` @ `768f3d8`（只读）
