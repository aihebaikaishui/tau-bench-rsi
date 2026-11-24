# PLAN_CHANGES — 计划调整提案与审批记录

规则：只记录对已批准计划的调整；每条必须有依据、影响分析、审批人。状态：PROPOSED → APPROVED / REJECTED。未批准前不改变研究设计与实验口径。

---

## PC-001 M0-3 拆为 M0-3a / M0-3b（流程）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/PM.md` MAJOR M1）
- 问题：原 M0-3「锁定上游版本」需要先 clone + `uv sync`（本身是环境工作），而环境又依赖锁定版本，形成依赖环。
- 改动：拆 M0-3a（最小可跑环境：clone + uv sync + 跑通 `--help`，无前置，阻塞全员）与 M0-3b（工程化：pyproject/uv.lock/.env.example/骨架/注册入口，依赖 M0-1）。
- 影响：只调整任务顺序，不改研究设计；关键路径变为 M0-3a → M0-1 → M0-3b。
- 状态：PROPOSED（已在 TASKS.md 落地，待 Chief 追认）

## PC-002 M0-5 拆为 M0-5a / M0-5b（流程）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/PM.md` B1、AGENTS §4「每个任务只有一个负责人」）
- 问题：原 M0-5 写「Evaluator（设计）+ Dev（实现）」、M1-2 写「Dev + Evaluator」，违反单一负责人。
- 改动：M0-5a 指标口径定义（Evaluator，产出 `docs/EXPERIMENTS.md`）→ M0-5b 实现（Dev，依赖 M0-4 + M0-5a）；M1-2 负责人只写 Dev，Evaluator 作为审核方。
- 影响：出问题责任明确；指标口径未定前 Dev 不写评测代码（按 `docs/reviews/Evaluator.md` 建议 1）。
- 状态：PROPOSED（已在 TASKS.md 落地，待 Chief 追认）

## PC-003 数据划分口径：Test = retail_50 冻结集（研究口径，需用户批准）

- 日期：2026-11-24
- 提出人：PM 汇总（依据 `docs/reviews/Evaluator.md` B1、`docs/reviews/Reviewer.md` BLOCKER 1、`docs/reviews/Dev.md` B1）
- 现状：已批准计划 §8.1 同时使用「官方 50 冻结」与「官方 test」，实测两者是不同集合（retail_50 与 test 重叠 22/40，与 train 重叠 28/50），且冒烟命令 `--num-tasks 5` 取到的 5 条落在 test 内。
- 提议：Test = `retail_50.json`（n=50，与榜单可比，附 sha256 + revision 冻结）；Dev / Regression / Smoke 均取剩余 64 条非冻结任务；Smoke 用 `--task-ids` 显式指定；`data/splits/*.json` 记录互斥校验。
- 影响：样本量 n=50；成本按 50 计；与官方榜单可比；代价是 test 任务曾被用作 train 池来源，需在报告中声明划分依据。
- 备选：Test = 官方 test 40（train/test 严格不相交，但 n=40、功效更低、不可与榜单比）。
- 需要：用户拍板（QA Q4），之后由 Evaluator 落 `data/splits/` 并在 `docs/EXPERIMENTS.md` 写口径。
- 状态：PROPOSED

## PC-004 实验规模表与预算口径（研究口径，需用户批准）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/Evaluator.md` M3、`docs/reviews/PM.md` M3）
- 问题：计划 §8.2「50 × 4 组 × 3 次 = 600 条」未含消融（B0–B4、C0–C2、D0–D3）与 D 组迭代重跑，实际量级为 3–5 倍；且一条轨迹含 agent + user simulator + judge 三次计费。
- 提议：M1 前出三张规模表（主实验 / 消融 / 迭代），每行给「配置数 × 任务数 × trials × 模型调用次数」；成本口径 = Σ(角色 token × 单价) + judge 调用，标定后乘 ≥1.3 安全系数，报 per scored task 与 per successful task 两栏。
- 影响：决定预算总额与分批节奏；不改变实验设计。
- 状态：PROPOSED（依赖 PC-003 口径与 Q7 消融范围）

## PC-005 M0-2 不阻塞 M0/M1 关键路径（排期）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/PM.md` M4）
- 改动：M0-2 保留在 M0 范围，但标注「不阻塞 M1」，允许后置到 M1 期间；若后置，M0 验收以书面 go/no-go + 用户批准为条件。
- 影响：M0 不再为一个非关键路径的付费 spike 卡住；DESIGN 的 DSH 部分先标「待验证假设」。
- 状态：PROPOSED（已在 TASKS.md 标注，待 Chief 追认）

## PC-006 「提升 5pp」降级为方向性期望（结论口径，需用户批准）

- 日期：2026-11-24
- 提出人：PM 汇总（依据 `docs/reviews/Evaluator.md` B3、`docs/reviews/Reviewer.md` MAJOR 7）
- 问题：n=50 时单比例 95% CI 半宽约 ±13.9pp，5pp 仅相当于 2.5 个任务；配对设计检测 5pp 需 300–800 任务级样本。
- 提议：不把 5pp 当验收目标，改为「效应量 + 任务级配对 Bootstrap CI（10k 次、固定 seed）+ 是否与 A 组噪声下限分离」。
- 影响：最终报告表述与 M6 结论方式；不影响实验执行。
- 状态：PROPOSED
