# QA — 问题与答复记录

格式：Q / A / 日期 / 提出人；未决问题标 OPEN。答复一律注明答复人与日期。

## Q1 模型与预算

- Q：四组实验统一的「基础模型 / User Simulator / Judge」分别用哪个？预算上限多少？（2026-11-24，Chief 提出）
- A（2026-11-24，用户启动确认卡）：
  - 模型后端：**Bedrock GLM-5 网关**，本地 `127.0.0.1:8787`，model `zai.glm-5`，region `us-west-2`。
  - Agent / User Simulator / Judge **三者统一用该网关**。
  - **M1 正式实验预算暂不批**：用户在预算项填 0。5 任务标定单任务成本后另行报批，未批不得跑 M1-2。
- 状态：ANSWERED（M1 预算部分另立报批）

## Q2 项目目录位置

- Q：项目放在 `/Users/ghhe/Projects/my_github/retail-agent-evolution-lab` 可以吗？（2026-11-24，Chief 提出）
- A：已按此路径执行；2026-11-24 启动确认卡未提出迁移，视为默认通过。需要迁移时另开 Q。
- 状态：ANSWERED（默认通过）

## Q3 M0 范围

- Q：M0 是否只做「调研 + 骨架 + 评估器骨架 + 数据划分」，不跑任何付费任务？（2026-11-24）
- A（2026-11-24，用户）：M0 不跑正式评测；允许 M0-2 的 DSH demo，额度见 Q5（≤¥20）。
- 状态：ANSWERED（修正原「零付费」表述）

## Q4 数据口径二选一（原阻塞 M0-6 与 M1 预算）

- Q：最终评估用哪套 Test？
- A（2026-11-24，用户启动确认卡）：**Test = `retail50`（`retail_50.json`，n=50）**；`official40` **作为备选保留**，不删除、不用于正式评估。
- 依据：`retail_50` 与公开榜单可比；两套划分均已生成并校验（`verify_splits.py` → ALL CHECKS PASSED，并集 114、两两不相交）。
- 定版口径（用户 2026-11-24 决定，写入 `data/splits/retail50/` 与 `docs/EXPERIMENTS.md`）：
  - Test = retail_50 冻结，n=50（与官方 train 重叠 28，实验前声明且 Dev/Regression/Holdout 不碰这 50 条）。
  - 剩余 64 条分 Dev 30 / Regression 16 / Holdout 18，ID 无交集；**Evaluator 核实可行性**（注：64 = 30+16+18，Smoke 5 必须落在 Dev 内或另作子集，否则总数超 114）。
  - Smoke 5 沿用 `3,46,67,76,99`（若无交集冲突，需在 M0-6 核实后落定）；冒烟只用 `--task-ids`，禁用 `--num-tasks`。
  - Holdout 18 任何阶段不得用于开发、调参或优化，只在最终报告启用（已写入 AGENTS §7）。
  - 已知 issue 任务 4/5/7 保留不剔除；`retail50` 口径下 task 5 不落在 Test。
- 状态：ANSWERED（用户批准 PC-003 / PC-007）

## Q5 M0 阶段的付费调用额度

- Q：M0-2 的 DSH demo 是否允许付费调用，上限多少？
- A（2026-11-24，用户）：**M0 demo 付费上限 ¥20**（按 Bedrock GLM-5 网关计）。超限先报批。
- 状态：ANSWERED（批准；M0-2 可做）

## Q6 5pp 目标是否降级

- Q：n=50 时 5pp 只相当于 2.5 个任务，检测 5pp（80% power）需约 300–800 任务级样本，是否降级？
- A（2026-11-24，用户）：**降为方向性期望**。主结论改「效应量 + 任务级配对 Bootstrap CI（10k 次、固定 seed）+ 下界是否 >0」，不把 5pp 当验收目标。
- 依据：`docs/reviews/Evaluator.md` B3、`docs/reviews/Reviewer.md` MAJOR 7。
- 状态：ANSWERED（批准 PC-006）

## Q7 消融实验是否必进最终报告

- Q：B0–B4、C0–C2、D0–D3 约 12 个配置，若全部进报告，轨迹量是主实验的 3–5 倍。是否必需？
- 用户 2026-11-24 决定未涉及消融范围；V2 §8.2 保留消融，规模表按 PC-004 口径另报。
- 状态：OPEN（决定 M1 之后预算量级；不阻塞 M0）

## Q8 `docs/reviews/` 归属与生命周期

- Q：四份计划审查放在 `docs/reviews/`，不在 AGENTS §3 所有权表。是否定为「一次性产物，Chief 汇总进启动报告后归档」？
- 建议：是；后续正式评审结论仍写 `docs/REVIEW.md`。
- 用户 2026-11-24 决定未涉及；按 Chief 现有处理执行（一次性产物，启动报告已汇总），待 Chief 正式确认。
- 状态：OPEN（PM 建议；不阻塞 M0）

## Q9 Holdout 集的来源与定义

- Q：`AGENTS.md` §7（2026-11-24 修订，commit 01bd00b）新增「Test 固定为 retail_50（FROZEN）；Holdout 集在任何阶段都不得用于开发、调参或优化，只在最终报告启用」。但当前**不存在任何 Holdout 划分**：114 条已被 `retail50` 的 Smoke 5 / Dev 29 / Regression 30 / Test 50 全部用尽，`data/splits/` 下无 holdout 目录，`docs/EXPERIMENTS.md` 也未定义。
- 需要用户/Chief 明确：① Holdout 从何而来（外部新数据？官方 train 剩余？第三方零售数据？）；② 是否与 Test 50 重叠；③ 若无法构造，AGENTS §7 该条应删除或改为「暂不设 Holdout」。
- 建议：M0 阶段不新造 Holdout，先明确「无 Holdout」；若要，须走 PLAN_CHANGES 并在 M1 前冻结。
- 状态：OPEN（提出人 PM，2026-11-24；不阻塞 M0-6 冻结动作，但阻塞 M6 结论口径）

## 定版指标口径（2026-11-24，随 Q4/Q6 一并生效）

- 结果主口径只用官方 Reward 及其分量，**不单列 DB Accuracy**（DB 是 reward 乘积因子，不是独立 accuracy）。
- **不报 Communication Accuracy**：Retail 114 条 `reward_basis` 只有 `(DB, NL_ASSERTION)` 112 条与 `(DB)` 2 条，COMMUNICATE 出现 0 次。
- `pass^k` **沿用官方 `pass_hat_k`**（`C(s,k)/C(n,k)`），不自定义「3 次全成功」。
- 基础设施错误不计入分母，单列 `error_trials`。
- 过程指标只做诊断，不 gate 官方 Reward。

## Q9 模型后端与公平对照

- Q：四组实验用哪个模型后端？两套 Runtime 的模型接入、工具调用、推理参数是否等价？
- A（2026-11-24，用户）：**优先验证 Bedrock GLM-5 网关**（本地网关 `127.0.0.1:8787`，model `zai.glm-5`，region `us-west-2`；前提：合法授权）。必须在 **τ²-bench 与 DSH 两套 Runtime** 上分别验证：模型接入、工具调用兼容性、推理参数一致性；**不满足公平对照就提替代模型方案**，不得静默换模型或混用。
- 影响：M0-2 与 M0-3b 都要覆盖后端连通性；M3 开工前需给出两套 Runtime 的参数对照表。
- 状态：ANSWERED（用户批准，见 PC-008）

## Q10 离线复算与官方指标口径

- Q：M1-3 的离线复算与指标口径怎么写才可判定？
- A（2026-11-24，用户）：**采纳离线复算与官方指标口径修订**，并区分三档：
  1. **确定性评估**（DB 状态、工具回执等无随机性分量）：必须逐任务完全一致；
  2. **缓存评分复算**（复用首轮 LLM judge 的已存 verdict）：差异必须为 0，只验证打分链路可重放；
  3. **LLM Judge 重评一致性**：重跑 judge 只报翻转率 + judge 模型/版本/prompt hash，不作为「复算一致」的证据。
- 指标：结果主口径只用官方 Reward 及其分量，不单列 DB Accuracy，不报 Communication Accuracy，`pass^k` 沿用官方 `pass_hat_k`，基础设施错误单列 `error_trials`。
- 状态：ANSWERED（用户批准，见 PC-009；落 `docs/EXPERIMENTS.md` M0-5a）

## Q11 成本分账

- Q：开发团队的模型消耗与客服 Agent 实验消耗如何统计？
- A（2026-11-24，用户）：**两者分开统计，不得混算**。
  - 实验侧：每条 trace 按角色（agent / user simulator / judge）记录 token 与 cost，汇总到配置与 run；
  - 团队侧：开发 Bot 自身消耗**不可测就如实标 N/A**，不许估算或编造数字；
  - 报告与预算只引用实验侧数字。
- 状态：ANSWERED（用户批准，见 PC-010）
