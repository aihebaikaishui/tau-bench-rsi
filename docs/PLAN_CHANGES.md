# PLAN_CHANGES — 计划调整提案与审批记录

规则：只记录对已批准计划的调整；每条必须有依据、影响分析、审批人。状态：PROPOSED → APPROVED / REJECTED。未批准前不改变研究设计与实验口径。

---

## PC-001 M0-3 拆为 M0-3a / M0-3b（流程）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/PM.md` MAJOR M1）
- 问题：原 M0-3「锁定上游版本」需要先 clone + `uv sync`（本身是环境工作），而环境又依赖锁定版本，形成依赖环。
- 改动：拆 M0-3a（最小可跑环境：clone + uv sync + 跑通 `--help`，无前置，阻塞全员）与 M0-3b（工程化：pyproject/uv.lock/.env.example/骨架/注册入口，依赖 M0-1）。
- 影响：只调整任务顺序，不改研究设计；关键路径变为 M0-3a → M0-1 → M0-3b。
- 状态：**APPROVED**（Chief，2026-11-24）—— 已在 `docs/TASKS.md` 落地（M0-3a / M0-3b）。

## PC-002 M0-5 拆为 M0-5a / M0-5b（流程）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/PM.md` B1、AGENTS §4「每个任务只有一个负责人」）
- 问题：原 M0-5 写「Evaluator（设计）+ Dev（实现）」、M1-2 写「Dev + Evaluator」，违反单一负责人。
- 改动：M0-5a 指标口径定义（Evaluator，产出 `docs/EXPERIMENTS.md`）→ M0-5b 实现（Dev，依赖 M0-4 + M0-5a）；M1-2 负责人只写 Dev，Evaluator 作为审核方。
- 影响：出问题责任明确；指标口径未定前 Dev 不写评测代码（按 `docs/reviews/Evaluator.md` 建议 1）。
- 状态：**APPROVED**（Chief，2026-11-24）—— 已在 `docs/TASKS.md` 落地（M0-5a / M0-5b；M1-2 负责人只写 Dev）。

## PC-003 数据划分口径冲突（研究口径，需用户批准）

- 日期：2026-11-24
- 提出人：PM 汇总（依据 `docs/reviews/Evaluator.md` B1、`docs/reviews/Reviewer.md` BLOCKER 1、`docs/reviews/Dev.md` B1；事实由 Evaluator 2026-11-24 实测）
- 冲突：已批准计划 §8.1 同时使用「官方 50 冻结任务」与「官方 test」，但两者不是同一集合。口径未定前不接受任何成功率数字。

### 实测事实（可复核）

- Retail 共 **114** 条任务；官方 split = **train 74 / test 40**，严格不相交。
- `retail_50.json` 是按 `write_profile` 分层 + `seed=42` 从 base 114 抽的 **50** 条：与官方 train 重叠 **28**、与官方 test 重叠 **22**（28+22=50）。所以「50 条冻结」≠「官方 test」。
- 官方 test 中 **task 5** 是上游 open issue（未认证即可查订单，工具本应报错）。Test 冻结**不剔除**，报告需单列含/不含该任务的 TSR。
- `retail_50.json` 的 `frame.digest = f05763b3…` 用当前代码无法复现，冻结只以**文件 sha256** 为准，digest 仅作记录。
- 版本锁定：`retail/tasks.json` 最后修改 commit `01e812d1d1c4df6d8d2299bf175e482527112244`（2026-03-18）；`tasks.json` sha256 `8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8`；官方 split sha256 `ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20`；`retail_50` sha256 `dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be`。

### 两个方案（均已生成 PROVISIONAL，两两不相交、并集 114，`verify_splits.py` → ALL CHECKS PASSED）

| 口径 | Test | Smoke | Dev | Regression | 合计 | 特点 |
|---|---|---|---|---|---|---|
| A `official40` | 官方 test，n=40（与 train 严格不相交） | 5（`46,63,67,76,99`） | 30 | 39 | 114 | 划分干净；n=40，功效更低；不可与官方榜单直接比；test 含 task 5 问题任务，需单列 |
| B `retail50` | `retail_50.json`，n=50（28 条原属官方 train） | 5（`3,46,67,76,99`） | 29 | 30 | 114 | 与公开榜单可比，n=50；最终评估成本 +25%；28 条 test 原属 train，需实验前声明且 Dev/Regression 完全不碰这 50 条 |

产物：`data/splits/official40/` 与 `data/splits/retail50/`，各含 `smoke/dev/regression/test.json` 与 `manifest.json`；生成入口 `data/splits/build_splits.py`，校验入口 `data/splits/verify_splits.py`；口径说明见 `data/splits/README.md`。

### 影响

- **Test 冻结口径**：决定最终评估用的是「官方 test 40」还是「榜单零售 50」；两者结论不能混算、不能互换。
- **最终样本量**：n=40 vs n=50，直接影响 TSR 的置信区间宽度与最小可检测效应（见 PC-006）。
- **成本**：B 方案最终评估成本高 25%，且要额外声明 28 条原 train 任务未用于调参。
- **可比性**：B 可与公开榜单对齐；A 只能内部横比。

### 决定（2026-11-24 用户批准，启动确认卡）

- **选定 B：Test = `retail50`（`retail_50.json`，n=50）**，与公开榜单可比。
- **A `official40` 作为备选保留**，不删除、不用于任何正式结果；仅当将来需要「与官方 train/test 严格不相交」的内部横比时启用，启用须另开 PLAN_CHANGES。

### 生效动作（待执行）

1. `data/splits/retail50/manifest.json` 的 `status` 由 `PROVISIONAL` 改 `FROZEN`（M0-6，Evaluator）。
2. `data/splits/official40/` 标为 `ARCHIVED-BACKUP`，README 注明「不得用于正式评估」；不删除目录。
3. 同步 `docs/QA.md` Q4（已完成）、`docs/TASKS.md` M0-6、`data/splits/README.md`、`docs/EXPERIMENTS.md`。
4. 任何 run 的 `frozen.json` 写死：commit `01e812d1…`、tasks.json sha256 `8e03ebce…`、split sha256 `ed0580ec…`、retail_50 sha256 `dc7490f0…`、显式 task_ids。

- 状态：**APPROVED**（用户，2026-11-24）—— 口径已定，冻结动作随 M0-6 完成。

## PC-004 实验规模表与预算口径（研究口径，需用户批准）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/Evaluator.md` M3、`docs/reviews/PM.md` M3）
- 问题：计划 §8.2「50 × 4 组 × 3 次 = 600 条」未含消融（B0–B4、C0–C2、D0–D3）与 D 组迭代重跑，实际量级为 3–5 倍；且一条轨迹含 agent + user simulator + judge 三次计费。
- 提议：M1 前出三张规模表（主实验 / 消融 / 迭代），每行给「配置数 × 任务数 × trials × 模型调用次数」；成本口径 = Σ(角色 token × 单价) + judge 调用，标定后乘 ≥1.3 安全系数，报 per scored task 与 per successful task 两栏。
- 影响：决定预算总额与分批节奏；不改变实验设计。
- 决定（2026-11-24 用户批准）：**口径批准**（三张规模表 + 成本口径 + 安全系数）；**M1 正式实验预算暂不批**——用户在预算项填 0，5 任务标定单任务成本后另行报批。
- 状态：**APPROVED（口径）/ 预算 PENDING**（用户，2026-11-24）

## PC-005 M0-2 不阻塞 M0/M1 关键路径（排期）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/PM.md` M4）
- 改动：M0-2 保留在 M0 范围，但标注「不阻塞 M1」，允许后置到 M1 期间；若后置，M0 验收以书面 go/no-go + 用户批准为条件。
- 影响：M0 不再为一个非关键路径的付费 spike 卡住；DESIGN 的 DSH 部分先标「待验证假设」。
- 状态：**APPROVED**（Chief，2026-11-24）—— 已在 `docs/TASKS.md` 标注（M0-2 依赖列「—（不阻塞 M1）」）。

## PC-006 「提升 5pp」降级为方向性期望（结论口径，需用户批准）

- 日期：2026-11-24
- 提出人：PM 汇总（依据 `docs/reviews/Evaluator.md` B3、`docs/reviews/Reviewer.md` MAJOR 7）
- 问题：n=50 时单比例 95% CI 半宽约 ±13.9pp，5pp 仅相当于 2.5 个任务；配对设计检测 5pp 需 300–800 任务级样本。
- 提议：不把 5pp 当验收目标，改为「效应量 + 任务级配对 Bootstrap CI（10k 次、固定 seed）+ 是否与 A 组噪声下限分离」。
- 影响：最终报告表述与 M6 结论方式；不影响实验执行。
- 状态：**APPROVED**（用户，2026-11-24）—— 主结论 = 效应量 + 任务级配对 Bootstrap CI（10k 次、固定 seed）+ 下界是否 >0；5pp 只作方向性期望。
