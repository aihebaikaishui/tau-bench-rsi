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

**【2026-11-24 更正（保留原文不删）】** Dev 在 M0-1 实测推翻了「digest 无法复现」的判断：

- `frame_digest` 的算法是 `sha256("\n".join(task_ids))`（`src/tau2/task_subsets/schema.py:23-25`），不是对整份 JSON 做哈希。
- 复算得 `f05763b3…a88213`，与 `retail_50.json` 里记录的值**一致**；`tau2 tasks verify --name retail_50` 退出码 0。
- 因此该条判断**不成立**：digest 可复现，冻结仍以文件 sha256 为准（两层校验同时成立，digest 可作二级校验）。
- 同段「报告需单列含/不含 task 5 的 TSR」也已作废：task 5 在官方 test，不在 retail50 的 Test 50 内；issue 任务 4/5/7 全在 Dev，只作失败分析标注（见 TASKS M0-6 ⑧）。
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
2. 剩余 64 条按用户决定重划为 Dev 30 / Regression 16 / **Holdout 18**（见 PC-007），Evaluator 核实可行性并重建，保留确定性（同 seed 重跑同结果）。
3. `data/splits/official40/` 标为 `ARCHIVED-BACKUP`，README 注明「不得用于正式评估」；不删除目录。
4. 同步 `docs/QA.md` Q4（已完成）、`docs/TASKS.md` M0-6、`data/splits/README.md`、`docs/EXPERIMENTS.md`。
5. 任何 run 的 `frozen.json` 写死：commit `01e812d1…`、tasks.json sha256 `8e03ebce…`、split sha256 `ed0580ec…`、retail_50 sha256 `dc7490f0…`、显式 task_ids。

- 状态：**APPROVED**（用户，2026-11-24）—— 口径已定，冻结动作随 M0-6 完成。

## PC-004 实验规模表与预算口径（研究口径，需用户批准）

- 日期：2026-11-24
- 提出人：PM（依据 `docs/reviews/Evaluator.md` M3、`docs/reviews/PM.md` M3）
- 问题：计划 §8.2「50 × 4 组 × 3 次 = 600 条」未含消融（B0–B4、C0–C2、D0–D3）与 D 组迭代重跑，实际量级为 3–5 倍；且一条轨迹含 agent + user simulator + judge 三次计费。
- 提议：M1 前出三张规模表（主实验 / 消融 / 迭代），每行给「配置数 × 任务数 × trials × 模型调用次数」；成本口径 = Σ(角色 token × 单价) + judge 调用，标定后乘 ≥1.3 安全系数，报 per scored task 与 per successful task 两栏。
- 影响：决定预算总额与分批节奏；不改变实验设计。**M1 预算口径更正（2026-11-24）**：M1 = A 组 150 条 = $18.4（≈¥133），600 条 $73.5 是四组全量，见下方「阶段预算」。
- 决定（2026-11-24 用户）：**口径采纳**（三张规模表 + 成本口径 + 安全系数）；当时 M1 预算未授权，等 M0 成本标定完成后另报。
- **决定（2026-11-25 用户）：M1 全额预算批准，总上限 ≤$21（≈¥152）**——A 组全量 $18.4、M1-1 冒烟硬顶 ¥10、M1-3③ 复算 ≤$0.54；M1-2 单项超 $18.4 即停并报。
- 本文件中的预算金额均引自用户批准件或 `docs/EXPERIMENTS.md`，不另立口径。
- 状态：**APPROVED（口径 + M1 金额）**；**M1-1 子项 APPROVED（2026-11-24，硬上限 ¥10）**；**M1-2 子项 APPROVED（2026-11-25，$18.4）**；**M1-3③ APPROVED（2026-11-25，≤$0.54）**。
- 2026-11-24 21:33 历史批件：当时只批 M1-1 首冒烟 5 条、硬上限 ¥10，A 组 150 条与 M0-2 均未批；2026-11-25 已补批 A 组全量。

### 单任务成本：计划估算 vs 实测（2026-11-24 校准，替换原计划值）

| 项 | 值 | 来源 |
|---|---|---|
| Dev 原计划估算 | **$0.0445 / 任务** | M0-1 前的粗估（已作废，仅留痕） |
| 实测 mean | **$0.0941 / 任务** | `experiments/m0-calib/`（5 条 smoke，2026-11-24） |
| 实测 P50 / P90 | $0.1029 / $0.1064 | 同上，`numpy.percentile` 线性插值 |
| 5 条合计 | **$0.4704**（≈¥3.4） | 同上 |
| 与估算比 | **2.1×**（$0.0941 / $0.0445 = 2.11） | — |
| M0 已用额度 | **≈¥4.9 / ¥20（上限 ¥4.95）** | Evaluator 账单口径（2026-11-24）：标定 ¥3.410 + 2 次失败 run ¥1.533（trace 已删、按上限估）+ judge smoke ¥0.008 |

- 结论：**按预算报批一律用实测 $0.0941，不得再引用 $0.0445**；PC-004 的「标定后乘 ≥1.3 安全系数」仍要在实测值上再加。
- 本表是 M1 预算申请（PC-004 金额部分）的输入；**具体总量以 Evaluator 在 `docs/EXPERIMENTS.md` 的三档规模表为准**，PM 不另算一套数字。

### 阶段预算：M1 只算 A 组（2026-11-24 更正口径）

**口径冲突（已修）**：ADR-0012 写「M1 的规模与预算按 A/B 两组算，C/D 组不占 M1 预算」，而 `docs/EXPERIMENTS.md:303-308` 的「M1 预算」表按 **A/B/C/D × 50 × 3 = 600 条** 算 $56.5/$73.5。计划本身是 M1=Baseline(A) / M2=Enhanced(B) / M3=DSH(C) / M4=自动评估(D)，四组**分阶段**，所以 600 条是「完整四组对比」的钱，**不是 M1 的钱**。本表按阶段拆开定义（单价 $0.0941 × 1.3 = $0.1223/任务，汇率 7.25）：

| 阶段 | 组 | 轨迹数（50 × 3 trials） | ×1.3（USD） | ≈ CNY |
|---|---|---|---|---|
| **M1** | A 组 Baseline | **150** | **$18.4** | **≈¥133** |
| M2 | B 组 Enhanced | 150 | $18.4 | ≈¥133 |
| M3 | C 组 DSH | 150 | $18.4 | ≈¥133 |
| M4 | D 组（自动评估/进化） | 150 | $18.4 | ≈¥133 |
| 四组全量 | A+B+C+D | 600 | $73.5（未乘 1.3 为 $56.5） | ≈¥533 |

- **M1 预算 = A 组 150 条 = $14.1（未乘系数）→ ×1.3 = $18.4（≈¥133）**；不得再用 600 条的 $73.5 当 M1 报批额。
- **M1 报批总额（2026-11-24 定，含 A 组外的必要项）= ≤ $21（≈¥152）**：A 组全量 $18.4 + M1-1 冒烟 5 条 ≤$1.4（¥10 硬顶）+ M1-3③ judge 重评 ≤$0.54（≈¥3.92，Evaluator `3788d4f` 报价 `docs/EXPERIMENTS.md:141`）。阶段预算 $18.4 只指 A 组 150 条本身；报批时按 ≤$21 说，③ 超 $0.54 须重新报批。
- 消融档（中 / 大 / 大+D 迭代）是**跨阶段**的全量口径（D 迭代属 M4），仍照 `docs/EXPERIMENTS.md` 的规模表；「所属里程碑」列由 Evaluator 补。
- **Evaluator 已落地**：`398b633`（拆阶段）+ `4309ecc`（按本节对齐措辞），`docs/EXPERIMENTS.md §3` 现为 7 列 `| 范围 | 所属里程碑 | 组成 | 轨迹数 | 估算（USD） | ×1.3（USD） | ×1.3（CNY） |`；「四组全量（M1–M4 累计）」标「跨阶段，不是单阶段」= $73.5 ≈ **¥533**；单阶段四行各 $18.4 ≈ ¥133。PM 已逐项核对：数字与本节一致，措辞用「四组全量」「跨阶段」，人民币统一为 ¥533。
- **人民币换算更正（Evaluator `3026d20`）**：73.5 × 7.25 = **532.875 ≈ ¥533**（原写 ¥532 为截断）；`docs/EXPERIMENTS.md` 已统一为 ¥533，本文件同步。单阶段 18.4 × 7.25 = 133.4 ≈ ¥133 不变。:277 汇率行的「M1 三档预算」已改称「**跨阶段（四组累计）三档**预算」，不再与 M1 单阶段混淆。
- **残留冲突已关闭**（Dev `63509ea`，2026-11-24）：ADR-0012 影响段改为「M1 的规模与预算只按 **A 组**算（M1=A、M2=B、M3=C、M4=D；M1 = 50×3 = 150 条 ≈ $18.4 ≈ ¥133，M2/M3/M4 各同额，四组全量 600 条 ≈ $73.5 ≈ ¥533 属完整对比、不是 M1 的数），B/C/D 不占 M1 预算」；PM 已核对原文，金额与本节一致（Dev `2d6c5e8` 把原 ¥532 改为 **¥533**，73.5×7.25=532.875）。ADR-0012 正文决策未动。
- 状态：**APPROVED（2026-11-25，用户，口径 + M1 金额）**——M1 全额 ≤$21；M1-2 ≤$18.4、M1-3③ ≤$0.54 可执行。超限即停并重新报批。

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

## PC-007 数据划分改为 Test 50 / Dev 30 / Regression 16 / Holdout 18（研究口径）

- 日期：2026-11-24
- 提出人：PM 记录用户决定（启动报告 8 项决定之①）
- 决定：Test = retail_50 FROZEN，n=50；剩余 64 条分 **Dev 30 / Regression 16 / Holdout 18**，ID 无交集；Evaluator 核实可行性后重建 `data/splits/retail50/`。
- 与 PC-003 原方案差异：原为 Dev 29 / Regression 30，无 Holdout；现新增 Holdout 18，Regression 缩至 16。
- 可行性待核（PM 提示，不预设结论）：64 = 30 + 16 + 18 已占满，原 Smoke 5（`3,46,67,76,99`）必须落在 Dev 内或另作 Dev 子集，否则并集会超过 114；`official40` 作为 backup 不受影响。
- 影响：Dev 缩小后失败分析样本减少（30 条中扣掉 Smoke）；Holdout 提供「从未参与开发」的独立检验集，代价是它与 Regression 一起不得用于调参；M6 增加 Holdout 报告口径。
- Holdout 规则（已同步 AGENTS §7）：任何阶段不得用于开发、调参或优化，只在最终报告启用。
- 可行性核实结果（2026-11-24，Evaluator 执行 + PM 复算）：**成立**。`smoke_from_dev=true`（Smoke 5 是 Dev 的子集）；实际计数 test 50 / dev 30 / regression 16 / holdout 18 / smoke 5，并集 114、除 dev∩smoke=5 外两两不交；manifest `status=FROZEN`、`frozen=true`，collective commit `bc3134d`（`feat(M0-6): freeze retail_50 splits (50/30/16/18), smoke⊂dev, three-layer eval caliber`）。各集合 sha256 记在 `data/splits/retail50/manifest.json` 的 `sets.*.sha256`；官方 test 40 口径的 `official40/` 为 `BACKUP-ALTERNATIVE`。
- 状态：**APPROVED + 已落地**（用户，2026-11-24）

## PC-008 模型后端定为 Bedrock GLM-5 网关，并要求两套 Runtime 公平性验证（技术选型）

- 日期：2026-11-24
- 提出人：PM 记录用户决定（决定之③）
- 决定：优先验证 **Bedrock GLM-5 网关**（本地 `127.0.0.1:8787`，model `zai.glm-5`，region `us-west-2`；前提：合法授权）。Agent / User Simulator / Judge 统一走该网关。
- 必须验证（两套 Runtime 各一遍）：① 模型接入可用；② 工具调用兼容性；③ 推理参数一致性（温度/top_p/max_tokens/停止条件等）。**不满足公平对照就提替代模型方案**，不得静默换模型或混用后端。
- 影响：M0-3b 增加网关连通性与参数探测；M3 开工前需产出「两套 Runtime 参数对照表」；若验证不通过，C 组结论不可归因到 Harness。
- 备选（需报批）：DeepSeek 官方 API；其他经用户批准的单一后端。
- 状态：**APPROVED**（用户，2026-11-24）

## PC-009 指标三层与离线复算三档（评测口径）

- 日期：2026-11-24
- 提出人：PM 记录用户决定（决定之⑤）+ 汇总 Evaluator/Reviewer 口径
- 决定：
  - 指标三层：结果层（官方 Reward 及其分量）、过程层（可从 trace 机械计算的子集）、质量层（LLM Judge，标 M4 前未测或单列）。
  - 结果主口径：官方 Reward；不单列 DB Accuracy（它是 reward 乘积因子）；不报 Communication Accuracy（Retail 114 条 COMMUNICATE 出现 0 次）；`pass^k` 沿用官方 `pass_hat_k`；基础设施错误单列 `error_trials`，不计入分母。
  - 离线复算三档：**确定性评估**逐任务全等；**缓存评分复算**（复用已存 judge verdict）差异 = 0；**LLM Judge 重评**只报翻转率 + judge 模型/版本/prompt hash，不作为一致证据。
- 影响：M1-3 验收改为三档（原「差异 ≤0」单一要求作废）；报告模板固定；M0-5a 据此写 `docs/EXPERIMENTS.md`。
- 状态：**APPROVED**（用户，2026-11-24）

## PC-010 成本分账：实验消耗与团队消耗分开统计（统计口径）

- 日期：2026-11-24
- 提出人：PM 记录用户决定（决定之⑧）
- 决定：
  - 实验侧：每条 trace 按角色记录 token 与 cost（agent / user simulator / judge），汇总到 run 与配置；报告与预算只引用实验侧数字。
  - 团队侧（开发 Bot 自身消耗）：不可测就如实标 **N/A**，不许估算或编造。
- 影响：M0-4 trace schema 增加分角色 token/cost 字段；M1-1 成本标定与 M1-4 报告按此出表；`frozen.json` 记录价格表版本。
- 状态：**APPROVED**（用户，2026-11-24）

## PC-011 生成 DEVELOPMENT_PLAN_V2.md（流程）

- 日期：2026-11-24
- 提出人：PM 记录用户决定（决定之⑦）
- 决定：**保留原始 `docs/DEVELOPMENT_PLAN.md` 一字不改**；新增 `docs/DEVELOPMENT_PLAN_V2.md`，逐节写明「改了什么 / 为什么 / 影响」，`docs/PLAN_CHANGES.md` 为每项变更的来源与审批记录；由 Reviewer 与 Evaluator 独立审核，PM 不代写审核意见。
- 影响：V2 在审核通过前不替代原计划的法律效力；已批准的用户决定（PC-003/006/007/008/009/010）先按 V2 生效。
- 状态：**APPROVED**（用户，2026-11-24）—— V2 已生成，待 Reviewer / Evaluator 审核结论。

## PC-012 评测报告口径细化（Latency / pass_hat_k / issue / 官方40 命名 / 规模表）

- 日期：2026-11-24
- 提出人：PM 汇总 Evaluator 对 V2 的审核（`docs/EXPERIMENTS.md`「V2 计划审核」节，commit `89384e2`）
- 改动：
  1. **Latency**：报 avg + P50 + P90；P95 只在 n≥100 时报告（n=50 不给 P95）。
  2. **`pass_hat_k`**：k=3 必须绑 trials≥3；官方实现在 trial<3 时直接 `raise ValueError`，报告写「N/A」，不写 0。
  3. **issue 任务**（2026-11-24 复审后定稿，Reviewer PLAN-002 M4 闭环）：4/5/7 全在 Dev、Test 无 issue，故**不设「含/不含 issue」两套分母**（retail50 下是空转）。Dev 报告 TSR 分母 = 30；**失败分析基数 = 22**（30 − Smoke 5 − issue 3）；另报一张剔 issue 的敏感性表，分母 27；任何分母变化必须在报告中声明。
  4. **`official40` 命名**：统一用 manifest 的 `BACKUP-ALTERNATIVE`（原计划文称 ARCHIVED-BACKUP），语义一致。
  5. **规模表**：「模型调用次数」含 agent + user simulator + judge 三类；per successful task 与 TSR 同时报。
  6. **judge 成本记账**：官方 `SimulationRun` 不落 judge token/调用字段，M0-4 trace schema 必须补 judge 调用级记账（模型/prompt hash/tokens/单价版本）——列为 M0-4 硬依赖。
- 依据：Evaluator 审核 M-1…M-5、D-1、D-2；PM 采纳全部措辞项与 D-1/D-2；Latency 选择 avg+P50+P90（不采纳 P50/P95 or P50/P90 单项，避免 n=50 报无分辨力的 P95）。
- 影响：V2 §4.3/§4.4/§8.1/§8.2/§9/§十二、TASKS M0-4/M1-3/M1-4、EXPERIMENTS.md 报告模板。
- 状态：**APPROVED**（Chief，2026-11-24）——六条全部采纳，已落 V2 §4.3/§8.1/§8.2/§8.3 与 TASKS。
- 追加（Chief 2026-11-24）：单价口径固定为 `configs/pricing.yaml` 的版本号 + 冻结进 `frozen.json`（Dev 已按此落 PC-012 的成本实现）。

## PC-013 README 冒烟口径措辞修正（文档修正，非计划变更）

- 日期：2026-11-24
- 性质：**文档修正，不是计划变更**，不需要批准；登记在此避免日后被误读成口径变更。
- 内容：`README.md:50` 关于冒烟的措辞——禁止 `--num-tasks 5`、必须用 `--task-ids` 显式指定（当前 `3,46,67,76,99`）。
- 依据：`--num-tasks` 是**前缀切片**，取哪些任务随加载路径（base / text / 自定义）漂移，不是一个稳定的任务集合；只有显式 task_ids 可审计。
- 状态：Chief 2026-11-24 认可，保留现措辞。

## PC-014 判分模型改用运行时覆盖，替代文件 patch（工程口径）

- 日期：2026-11-24
- 提出人：Chief；依据 M0-3b 复审 BLOCKER（Reviewer）：judge 改 GLM-5 若 patch 上游 `config.py`，工作树变脏 → 上游 `ensure_locked` 门禁直接拒跑，M1 无法启动。
- 原方案（作废）：patch `src/tau2/config.py` 的 `DEFAULT_LLM_NL_ASSERTIONS`/`_ARGS`，M0-1 记 patch diff + sha256。
- 新方案：**运行时覆盖模块全局**——`import tau2.evaluator.evaluator_nl_assertions as m; m.DEFAULT_LLM_NL_ASSERTIONS = <网关模型>; m.DEFAULT_LLM_NL_ASSERTIONS_ARGS = {...}`。该名字虽按值导入，但调用时查模块全局，因此覆盖生效；上游工作树保持干净，门禁「commit 一致 + 工作树干净」**不放宽**。
- 记录要求：`frozen.json` 写**实际生效值**（模型/参数）+ `is_upstream_default=false` + 覆盖代码的位置（模块/行/注入点）；不再需要 patch sha256（无 patch）。
- 理由：放宽门禁等于给「证据不可信」开口子；打补丁会污染上游树，二者都不能接受。
- 影响：V2 §4.3.1、TASKS M0-3b ⑧ / M0-4 ⑤、M0-1 judge 记录方式；`docs/DECISIONS.md` 需补一条 ADR（Dev 写，归 M0-7 验收）。
- 状态：**APPROVED**（Chief，2026-11-24）

## PC-015 写 trace 的唯一入口改为 `scripts/run_trace.py`（工程口径）

- 日期：2026-11-24
- 提出人：PM 按 Chief 2026-11-24 指示登记；依据 `docs/DESIGN.md` §5.11「入口唯一性」与 M0-4 复审 MAJOR-2（judge_call 多进程丢失）。
- 原口径（作废）：V2 §4.2 的 Test 命令写作 `tau2 run --benchmark text --domain retail --language en`。
- 新口径：**正式 run 一律经 `scripts/run_trace.py`**（in-process 包装，内部直调 `run_simulation`），**禁止用 `tau2 run --benchmark text` 直接产 trace**。
- 理由：`--benchmark text` 在 released 模式下 `--workers 0` 会被提升为 1 个 worker 进程，子进程里 judge 调用无法回落到父进程的 trace 记账，judge token/cost 与 `judge_call` 记录会丢失；单入口 in-process 才能保证「每条 judge 调用都进 trace」。这与 V2 §8.2「`--workers 0`」和 PC-010 成本分账互为前提。
- 保留：冒烟仍可用 `tau2 run --benchmark none --task-ids 3 46 67 76 99` 做连通性验证，但**凡是要进报告或冻结的数字，必须由 `run_trace.py` 产出**。
- 影响：V2 §4.2 命令模板、§9 目录（`scripts/run_trace.py`）、TASKS M0-4 ④ 与 M1-1/M1-2 入口；`run_trace.py` 启动自校验 `task_ids ⊆ retail_50` 且 trace 字段完整（DESIGN §5.11）。
- 状态：**APPROVED**（Chief，2026-11-24）

## PC-016 §4.2 命令模板彻底去掉 `tau2 run`（落实 ADR-0007 影响段）

- 日期：2026-11-24
- 提出人：Chief（指示 PM 改自己的文件）；依据 `docs/DECISIONS.md` **ADR-0007** 影响段「§4.2 的 Test 命令需由 PM 走 PC 改成 `scripts/run_trace.py`（跨文件，Dev 不改）」与 **ADR-0010**（run 参数外部化）、PC-015。
- 现状问题：PC-015 只改了 Test 一行，冒烟模板仍是 `tau2 run --benchmark none …`；而 M1-1 的 5 条冒烟**要求落 trace**（TASKS M1-1），与「Trace 只能由 `run_trace.py` 产出」矛盾——照抄模板就会产出无 `judge_call` 记账的轨迹。
- 新口径：§4.2 命令模板**两行都走 `scripts/run_trace.py`**（冒烟加 `--benchmark none`，Test 用 `--benchmark text`）；`tau2 run` 只保留给「不动账的连通性/参数探索」，其输出不得进 `experiments/`、不得当报告证据。
- 影响：V2 §4.2；TASKS M1-1（已写死单入口）；`docs/M0-UPSTREAM.md` 里的 `tau2 run` 示例只作上游行为记录，不是本实验入口。
- 状态：**APPROVED**（Chief 指示，2026-11-24）

## PC-017 Q7 消融范围与预算分期（范围批准，预算暂缓）

- 日期：2026-11-25
- 提出人：PM（记录 Chief 2026-11-25 决定；依据 Evaluator `c5e2b1b` 的 Q7 结论）
- 范围决定：B0–B4 / C0–C2 / D0–D3 共 **12 个配置全部进最终报告**；否则 B/C/D 组主结论无法归因到具体设计。confirmatory 规模 12 × Test 50 × 3 trials = **1800 条**，按 M1-2 实测单价 $0.0995/条 = $179.06，×1.3 安全系数 = **$232.78（≈¥1688）**；D 组 3 轮进化成本另计，须先做 5 任务标定。
- 预算决定：**$232.78 不在 M1 已批 ≤$21 内，不启动**。M1-3 完成后单独向用户报预算；可按 B → C → D 分档，建议先批 B 组 **$96.99（≈¥703）**，再 C 组 $58.19（≈¥422）、D 组 $77.59（≈¥563）。
- 统计口径：预注册 4 个主对照（B4-B0、C1-C0、C2-C1、D3-D0），其余比较标 exploratory 并用 BH-FDR；5pp 不作成功线，报效应量 + 配对 CI 下界。
- 影响：`docs/TASKS.md` M1-3 状态与 Q7 跟踪、`docs/QA.md` Q7、`docs/DASHBOARD.md`；不改 `docs/DEVELOPMENT_PLAN.md`，不触发 M1 预算外的实验。
- 状态：**范围 APPROVED（Chief，2026-11-25）；预算 DEFERRED（需用户单独批准，未启动）**

## PC-018 V2.1 变更批准：legacy 基线、网关扩展与预算不继承

- 日期：2026-11-25
- 提出人：PM（记录 Chief 2026-11-25 V2 变更报告；依据 `docs/V2_CHANGE_REPORT.md` `b358e7c`、四份 `docs/reviews/V2-*.md`）
- 版本：保留已过 PLAN-004 的 `docs/DEVELOPMENT_PLAN_V2.md` 原件，变更升 **V2.1**，只修改变更节并做定向复核；用户 2026-11-25 已确认，不覆盖计划原件。
- 基线：M1-1/M1-2 保留 DONE，冻结为 `legacy-glm5`，只作历史、不重验收、不横比；M1-3 保留 BLOCKED 历史（0 判定/$0），不再恢复 GLM-5 judge 重跑；新 K3 栈另立 run_id，见 M1-10。
- 任务：M1-4 改为“新基线报告+基础失败分类”，M1-5 改为“M1 V2 审核与验收”；新增 M1-6 Model Profile/兼容性、M1-7 Trace v2/九维契约、M1-8 九维协议/标定、M1-9 Judge 配对复评、M1-10 K3 新 Baseline。M1-6 已转 **DEVELOPING**，其余 DRAFT。关键路径 M1-6→M1-7→M1-10→M1-4→M1-5；M1-8/9 可并行。
- D7：用户 2026-11-25 确认只 B 组计分；A/D 记 N/A，C 到 M3 再核，写入 M1-8 协议。
- 预算：旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**；用户已批 **≤$2 wire 探针 + 5 条 smoke**；M1-9 Judge 复评、M1-10 Baseline、M1-8 人工标定分别报批。Q7 12 配置保留但按新模型重估价、本轮不启动。
- 探针：K3 三次尝试（1×400 temperature；2×200 但 text 空，含 effort=none）不能写可用；K3.1 单次 200/PROBE_OK 仅文本通过；Kimi 单价未确认，成本 `null`；证据 `experiments/m1-model-probe/` `4514280`、`453e22c`。
- 影响：`docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/QA.md`、`docs/RISKS.md`、`docs/EXPERIMENTS.md`；不改 `docs/DEVELOPMENT_PLAN.md`/V2 原件，不启动付费实验。
- 状态：**APPROVED（用户，2026-11-25）**；M1-6 零成本排查中，K3 未过。

## PC-019 M1-6 改走 OpenAI-compatible A1 路由

- 日期：2026-11-25
- 提出人：PM（记录用户选 A、Chief 设计复核与 Dev 零成本实测）
- 背景：K3 512-token 探针返回 200/`PROBE_OK`，但 `reasoning_effort=none` 未抑制 thinking；Converse 不校验/执行该参数，且多轮 reasoning content 有 `InternalServerException` 风险，不适合正式多轮 Agent。
- 决定：用户 2026-11-25 选 **A1**——网关新增 OpenAI-compatible `/v1/chat/completions`，透传 Bedrock `POST /openai/v1/chat/completions`；保留 `/v1/messages` 给 GLM-5/K3.1；不做 schema 翻译。
- 客户端约束：litellm 必须显式 `allowed_openai_params=["reasoning_effort"]`，禁用 `drop_params`，请求 body 可见 `reasoning_effort`；K3/K3.1 省略 `temperature`，网关防御性剥离并回显。
- 实施边界：Kare 先做路由 + 8 条 mock 单测，复核前不重启、不付费；通过后仅 1 次 K3/512-token 探针；不跑 Baseline，不动 frozen/M1-2/M1-3。
- 证据：`docs/M1-6-OPENAI-ROUTE.md`（`8320191`/`9736bd4`）；`docs/EXPERIMENTS.md` 512 诊断（`f6d02f8`）；`experiments/m1-model-probe/k3-none-512.json`。
- 影响：`docs/TASKS.md` M1-6 验收加第⑥条；`docs/DASHBOARD.md`；`docs/RISKS.md` R7；不改 V2 原件，不改 `docs/DEVELOPMENT_PLAN.md`。
- 状态：**APPROVED（用户，2026-11-25）**；M1-6 保持 DEVELOPING，等 Kare diff + 8 条单测再改状态。

## PC-020 M1-8 九维子项 cap 由 $3.5 调至 $4.0（补 7 条）

- 日期：2026-11-26
- 提出人：PM（记录 Chief 2026-11-26 批准；依据 Evaluator 第二轮 39/46 结果）
- 背景：九维首轮 29/46 主动停止，失败成本 $1.5301；第二轮 39/46 落盘，$1.8854，cap 保护在 task 108 后触发；缺的 7 条（5/35/41/43/91/109/111）是 `max_tokens=1024` 截断，不是网络故障。
- 决定：M1-8 九维子项 cap 由 **$3.5 调至 $4.0**；追加批 **$0.40**，只补 7 条，不重跑 39 条；M1-8+M1-9 总上限仍 **$16**，M1-9 **$1.06 不动**。九维实际已花 **$3.7454**（首轮 1.5301 + 主跑 1.8854 + 补跑 0.3299），在 $4.0 内。
- 口径：39 条用 `max_tokens=1024`；7 条改用 `max_tokens=2048` + “no preamble, no analysis, JSON only” system prompt。两套设置不同，必须在 `docs/EXPERIMENTS.md` 记录，报告中分栏/标注，**不得合并成同一口径**。
- 追加（2026-11-26）：Reviewer `3146f72` 判 task 31 预检 D2 FAIL 属 S1、不回 Good；旧 46 条 judge prompt 无 S1/S2 定义、severity 未校准。Chief 批新 prompt 重跑 46 条，独立 run_id、cap **$2.4**、逐条落盘；旧结果标 `superseded`，不作结论；M1-8+M1-9 总上限仍 $16。v2 `nine-dim-v2-20261126` 已完成：46/46、0 error、$1.5233252、27/13/6；九维累计 **$5.2687**（旧 $3.7454 + v2 $1.5233），超旧子项 $4.0 但属本次批准重跑；M1-8+M1-9 约 **$10.33/≤$16**。
- 影响：`docs/TASKS.md` M1-8、`docs/DASHBOARD.md`、`docs/RISKS.md` R4；`docs/EXPERIMENTS.md` 由 Evaluator 补记；不改 V2 原件。本变更不启动 M1-9；M1-9 后续已另行执行，预算 $1.1102/上限 $1.5。
- 状态：**APPROVED（Chief，2026-11-26）**；M1-8 旧 46 条已 `superseded`，v2 27/13/6 暂定，Reviewer `8af04a4` 0 BLOCKER/0 MAJOR/1 MINOR，M1-8 已 **DONE**；task55 待人工复核（若 S0 不成立 27/14/5）；唯一 MINOR：`prompt_sha256`/`max_tokens` 手写、脚本重跑会覆盖，M1-4 用已核值，后续 `main()` 自产；M1-9 已 DONE。

## PC-021 M2 立项批准：V2.1 生效、预算 ≤$80、7 项拍板

- 日期：2026-11-26
- 提出人：PM（记录用户 2026-11-26「全部同意推荐」、Chief 落档 `41d2961`；`docs/DEVELOPMENT_PLAN_V2_1.md` 状态 APPROVED）
- 背景：M2 草案 v0.5 经 Evaluator `6f1deca`（0/0/2）与 Reviewer `a41b7db`（0/0/4）复审通过；用户要求通俗翻译后逐项确认，7 项全部按推荐。
- 决定（7 项）：
  1. 预算上限 **≤$80** = M1 余量 $35.66 + 新增 **$44.34**；分项 B1–B4 $58.4、九维 $8.6、B0/标定 $1.5、judge 探针 $1.4、LOO $6.0、储备 $4.1；备选 **$74**（不做 LOO）不启用。
  2. 原生评分 judge 继续 **GLM-5**（与 A-002 同款 1024）；**K3.1 只做诊断**（九维 2048、M1-9 复评 1024），双通道互不替换。
  3. 7 个模块框架全做，按 Dev 30 + Regression 16 的 Bad Case 启用，不全开。
  4. **M2-0 批准后立即做**（零成本）。
  5. 保留 judge 稳定性探针 **≤$1.4**。
  6. A-002 重跑 **$10.39 不预批**，仅 frozen/环境漂移或 M2-3 离线重评 DB 差异≠0 时单独报批，不占 $80。
  7. 版本号记 **V2.1**，不升 V3；`docs/DEVELOPMENT_PLAN_V2.md` 原件不动。
- 任务：M2-0…M2-8 写入 `docs/TASKS.md` §5；**M2-0/M2-1 READY**，其余 TODO；M2-0/M2-1 零成本，付费从 M2-2 起按分项放行，M2-3 标定通过才允许全量。
- 口径：Test 只报原生指标；九维 184 次 = B1–B4 各 46；Holdout 禁用；B0 10 条不作等价证明；LOO 限 2 模块且只生成假设。
- 影响：`docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/M2_CHARTER.md`、`docs/REPORT_STATE.json`（Chief）；不改 `docs/DEVELOPMENT_PLAN_V2.md` 原件。
- 状态：**APPROVED（用户，2026-11-26）**；M2 执行中，批准前未跑任何付费。
- 追加（2026-11-27）：用户拍板 **ADR-0020 方案 A**（DSH 拥有 loop、MCP 暴露 τ² 零售工具），M2-0 置 DONE；M2-2 B0 冒烟由 **Dev 改派 Evaluator**（Dev 无 `KARE_GATEWAY_KEY`），10 条 `0/2/3/4/5/7/24/31/44/57`、上限 $1.0；M2-3 标定通过前不放 M2-4 全量。

## PC-022 M2-5 改方案 2：四组补 46 条 Dev/Reg rollout + 184 次九维，总盘 ≤$120 例外

- 日期：2026-11-28
- 提出人：PM（记录用户 2026-11-28 回复「2」、Chief 改 goal；依据 Reviewer 复核 47 `5d2af60` 与 Evaluator 阻塞报告）
- 问题：M2-5 原协议假设 B1–B4 在 Dev30+Reg16 上已有 46 条 trace；实际 M2-4 四组 canonical trace 各 50 条**全在 Test**，Dev 0 / Reg 0，而九维禁碰 Test → 184 次调用无法执行。现有非 Test trace 只有 B0 10 条、calib2 5 条、`m1-8-rollout-reg` 16 条 A 组。
- 可选（Reviewer 按实测单价重算）：1) 只补 B4 46 条 ≈$7.63；3+) 四组 Reg16 + A 补判 ≈$10.65（judge 未测，最坏 ~$11.3）；3-) B1+B4 Reg16 ≈$5.36；2) 四组各 46 条 + 184 次九维 ≈**$28.86**；4) 九维全标未测 $0。
- 决定（用户 2026-11-28「2」，明确不考虑花费）：**方案 2**——B1–B4 各补 46 条 Dev30+Reg16 rollout（1 trial、seed 20261124、`--max-errors 10`、`--max-steps 200`）+ 184 次九维（K3.1/3072、effort none）；A 复用 `m1-8` 46 条不重跑；B0 不做；四组同 46 任务配对，B1→B4 模块链与 B4 vs A 可算。
- 预算：M2-5 cap **$28.9**；M2 已花 $79.99，预计累计 ≤$117.3；**总盘改记 ≤$120 例外口径**，报告单列、不混进原 $100。
- 隔离：只用 Dev30+Regression16，Test50/Holdout18 一律不碰，`want` 与 Test 交集须为 0；先做 401/200 探测，key 不落盘。
- 影响：`docs/TASKS.md` M2-5/§4.3、`docs/DASHBOARD.md`、`docs/RISKS.md` R21；`docs/EXPERIMENTS.md` 由 Evaluator 补记；`REPORT_STATE` 由 Chief 更新。
- 状态：**APPROVED（用户，2026-11-28）**；付费前已冻结清单与 frozen，未产生调用。

## PC-023 M2 验收方式：用户「有保留接受」

- 日期：2026-11-28
- 提出人：PM（记录用户 2026-11-28 选择「有保留接受」、Chief 指令）
- 变更：M2-8 验收结论由「待用户确认」改为 **ACCEPTED_WITH_RESERVATIONS**；M2 里程碑关闭（9/9），M2-1 至 M2-7 状态与数据不变。
- 保留点：① B2 在 Test50/Dev-Reg 点估计最高但配对 CI 均跨 0，**需更大样本验证**，报告与后续文档不得写「B2 优于 A」；② 单模块 LOO（`dynamic_context`/`skills`）单 trial、n=30，**只作探索性**、不写因果；③ B4 judge 重试 6.25%（1/16）与 3072 截断 2 例（A task92、B1 task43）**留待 M3 观察**。
- 预算不变：M2 实花 **$115.2579/$120**，余额 $4.74；M3 范围/预算、judge 稳定性探针 $1.4 是否补跑，另在 M3 立项时报批。
- 影响：`docs/TASKS.md` §4.3、`docs/DASHBOARD.md` §1/§2/§7、`docs/M2_ACCEPTANCE.md`、`docs/PROGRESS.md`；`REPORT_STATE` 由 Chief 更新。
- 状态：**APPROVED（用户，2026-11-28）**。

## PC-024 M0-2 最终结论时点：M3 G2（复核 53-2）

- 日期：2026-11-28
- 提出人：PM（按 Reviewer 复核 53-2 改正 M3 草案）
- 原计划：`docs/DEVELOPMENT_PLAN_V2_1.md` §9 要求「M0-2 在 M2-1 前重决」，原定时点为 M2 内。
- 变更：M0-2 的 mechanism 层在 **M3-1** 收口（5 条负向测试、fake executor，判「机制可行（可行性 GO）」）；**最终 GO/NO-GO 移到 M3 G2（M3-3 之后）由用户确认**，理由是 M3-1 不能证明真实 MCP 传输、schema 保真、延迟与评估器对齐。若 G2 判 NO-GO，C 组缺席，报告只给 A/B。
- 影响：`docs/M3_CHARTER.md` §6/§9、`docs/TASKS.md` §6 M3 工具归属行、`docs/DASHBOARD.md`；不改变 M2 已完成产物。
- 状态：**APPROVED（用户 2026-11-28「批」，随 M3 立项一并确认）**。

## PC-025 M3 立项获批

- 日期：2026-11-28
- 提出人：PM（记录用户拍板）
- 内容：用户批准 M3 立项三项：① 立 M3，总付费硬上限 **$35.00**（前置 smoke/等价/parity $3、C 组 150 格 $27、九维 $2、储备 $3；分项不挪用、每付费段先报 Chief、超限即停、smoke 后按实测单价重报）；② **judge 稳定性探针 $1.4** 用 M2 余款（$4.74 内）补跑，判据 ≤2 / 3–4 / ≥5 flips；③ 主比较预注册 **C vs B4**、次比较 **C vs A**。
- 口径：C 组模型以 B4 frozen 为准（agent K3/effort none/4096，user+judge GLM-5/1024，judge effort low）；B4 不重跑，C 复用相同 (task,trial)；Test50 只作评估集；九维只用 Dev30+Reg16；Holdout 不碰；C 组正式跑必须用 C1 中性 core。
- 影响：`docs/M3_CHARTER.md`（APPROVED）、`docs/TASKS.md` §6/§4.4、`docs/DASHBOARD.md`；PC-024 一并生效（M0-2 终决在 G2）。
- 状态：**APPROVED（用户，2026-11-28）**。

## PC-026 架构路线调整：B4 渐进式增强为主线，DSH 退出主线

- 日期：2026-12-04
- 提出人：PM（记录用户 2026-12-04 路线调整文件；A1 差距清单 `docs/M4_ARCH_GAP.md`/`M4_ARCH_GAP_EVAL.md`、A2 方案 `docs/M4_ARCH_PLAN.md` `a8f0d30`；复核 72/73 全 0 BLOCKER）
- 变更内容（五条决策）：
  1. 后续主线改为 **B4 原生架构渐进式增强**（最小补强聚焦七项能力：效率/可靠性/可观测性/上下文干预/工具结果干预/执行流程干预/实验状态管理，服务 M4 首错定位与根因验证）；
  2. **DSH 不再为主线**：M2/M3/M3.1 全部成果冻结保留为历史与对照，不删除不覆盖；
  3. **B4 原始基线保持可复现**（A-002/B4 frozen 不动）；未启用干预时增强版须**保持 B4 原执行语义**（硬要求）；
  4. **τ²-bench 原生 Retail 环境与评估机制不变**（任务/工具/数据库/评估标准不改）；
  5. **LangGraph 按需引入不做整体迁移**：A2 结论一期不引入（固定 pipeline 无图需求、checkpoint+fork 自建 3–5 人日更低、图框架接管 loop 与「不改上游」冲突）；预注册再评估触发=M5 多 Agent 编排。
- 理由：M2/M3 公平对照下 C vs B4 不显著（C 82.00% vs B4 81.33%，CI 跨 0）而 DSH 跨进程开销与状态复杂度结构性偏高（冷启动 30.5s/格、R24）；M3.1 常驻化 -76.9% 为假模型口径不外推真实模型。
- 影响：新增 `docs/DEVELOPMENT_PLAN_V3.md`（历史版本 V/V2/V2_1 原样保留）；M4=评测与归因、M5=归因驱动持续进化定位不变；实施计划 P0–P3 零付费约 10 人日、P4 付费另立项；**暂不启动 M4 正式研究与付费实验**；方案确认前不写实现代码。
- 证据：用户路线调整文件（2026-12-04）；A1 复核 72（0/0/2）、A2 复核 73（0/0/3，3 MINOR 已入 V3 实施计划处理）；M3 报告 `reports/m3-7-report.md`、M3.1 报告 `reports/m3.1-report.md`。
- 追加（2026-12-04，用户批准 + ChatGPT 五点补充）：用户原则批准（「认可 B4 渐进式增强路线，认可一期不引入 LangGraph，认可 P0–P3 零付费实施计划」）；ChatGPT 基于 GitHub `2742203` 完成独立审查并提五点补充——①checkpoint 真实状态恢复机制（哈希只校验不恢复，四要素恢复 + replay 依赖）；②模型替换能力覆盖四类根因验证（V2.1:218/397 锚）；③P0 修复 trace 完整性三缺陷（verification 一一对应/orphan_result/后向可达）+ 在线离线共有字段一致性 + 新证据独立验收；④假模型测试矩阵扩展（工具读写/失败/多轮/状态恢复/干预前后对照）；⑤V3 §1 成功率顺序笔误——**五点已全部纳入 V3 §5/§6 与 M4_ARCH_PLAN（本次提交）**。
- 状态：**APPROVED（用户 2026-12-04 原则批准 + ChatGPT 独立审查五点补充已纳入；由 Chief 组织团队自主开展 P0–P3 实施，P4 付费与 M4 正式实验暂不启动）**。

## PC-027 M4 正式研究立项：计划书 M4 v1.0 生效

- 日期：2026-12-05
- 提出人：PM（记录用户 2026-12-05 立项批准）
- 内容：用户批准 M4 正式研究立项，计划书 **`docs/M4_DEVELOPMENT_PLAN.md`（M4 v1.0，280 行，commit `81555f0` 逐字归档）为唯一研究与验收依据**；核心问题=准确发现问题、准确解释问题、验证归因正确性，为 M5 提供可信失败库。任务 M4-0…M4-5（数据盘点与协议 → Evaluator → Attributor → Root Cause Validator → Failure Bank → 综合验收，验收标准见计划 §8）。
- 与 V3 的关系：V3 §8 结档后 **M4 v1.0 为当前唯一有效计划段**，历史计划（V/V2/V2_1/V3）不覆盖、原样保留；B4+（B4 渐进式增强 Harness）为研究底座，τ² 原生环境/官方 Evaluator/B4 基线不变。
- 预算口径变更（用户 2026-12-05）：**取消 $50 预算上限与分项金额，效果优先、必要付费实验不逐次申请**；但付费前先预估+preflight+冻结配置+修预算账本缺陷，逐调用记账（分角色/模型/开发与实验）；禁止无意义重复与无限返工。
- 五条 P4 保留点 → M4 实验前置门禁（`docs/M4_P4_ACCEPTANCE.md` §8 → 计划 §4.4 映射）：M4-0/1 段=v1/v2 联合完整性+run 级隔离+污染样本排除；M4-3 段=Fork 语义一致性+官方 Evaluator 接入+C0 记录保留+真实模型替换；任何付费实验前=Fork/Judge 费用即时入账+逐调用预算检查+保守费用上界。
- 金标口径：多 Bot 共识参考金标（≥3 Bot 独立盲标、模型家族多样、争议升级 5 Bot、Reviewer 复核）；不称人工专家金标，不宣称多数等同客观真值；组织方案见 `docs/M4_PROTOCOL_INDEX.md`。
- 影响：`docs/TASKS.md` §4.7（M4 任务表）、`docs/DEVELOPMENT_PLAN_V3.md` §9 计划索引、`docs/DASHBOARD.md`、`docs/M4_PROTOCOL_INDEX.md`。
- 状态：**APPROVED（用户 2026-12-05）**。
