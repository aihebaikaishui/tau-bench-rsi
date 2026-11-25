# QA — 问题与答复记录

格式：Q / A / 日期 / 提出人；未决问题标 OPEN。答复一律注明答复人与日期。

## Q1 模型与预算

- Q：四组实验统一的「基础模型 / User Simulator / Judge」分别用哪个？预算上限多少？（2026-11-24，Chief 提出）
- A（2026-11-24，用户启动确认卡）：
  - 模型后端：**Bedrock GLM-5 网关**，本地 `127.0.0.1:8787`，model `zai.glm-5`，region `us-west-2`。
  - Agent / User Simulator / Judge **三者统一用该网关**。
  - 2026-11-24 当时 **M1 正式实验预算暂不批**（用户填 0）；M1-1 5 任务标定完成后另行报批。
  - **2026-11-25 用户批准 M1 全额 ≤$21（≈¥152）**：A 组全量 150 条 $18.4（≈¥133.4）、M1-1 Smoke 硬顶 ¥10、M1-3③ judge 复算上限 ≤$0.54（≈¥3.92）；M1-2 单项超 $18.4 即停并报。
- 状态：ANSWERED（2026-11-25，M1 全额预算已批准）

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
- 状态：ANSWERED（额度批准 ≤¥20，但**是否执行**另见下条）：Chief 2026-11-24 裁决 **M0-2 NO-GO / 后置**（不进 M1，C/D 组方案前最迟 M2-1 由用户重新决定，预算仍限 ¥20 内）；**用户 2026-11-24 已知悉，暂缓**——不是取消，不再等追认。

## Q6 5pp 目标是否降级

- Q：n=50 时 5pp 只相当于 2.5 个任务，检测 5pp（80% power）需约 300–800 任务级样本，是否降级？
- A（2026-11-24，用户）：**降为方向性期望**。主结论改「效应量 + 任务级配对 Bootstrap CI（10k 次、固定 seed）+ 下界是否 >0」，不把 5pp 当验收目标。
- 依据：`docs/reviews/Evaluator.md` B3、`docs/reviews/Reviewer.md` MAJOR 7。
- 状态：ANSWERED（批准 PC-006）

## Q7 消融实验是否必进最终报告

- Q：B0–B4、C0–C2、D0–D3 约 12 个配置，若全部进报告，轨迹量是主实验的 3–5 倍。是否必需？
- 用户 2026-11-24 决定未涉及消融范围；V2 §8.2 保留消融，规模表按 PC-004 口径另报。
- **判词（Chief 2026-11-24 定）**：**不阻塞 M0**；负责人 **Evaluator**；硬时点 **M1-3 前**给出结论（进/不进最终报告、若进则规模与预算）。
- **结论（Evaluator `c5e2b1b`，2026-11-25）**：B0–B4 / C0–C2 / D0–D3 共 12 个配置全部进最终报告，否则 B/C/D 主结论无法归因；confirmatory 规模 12 × 50 × 3 = 1800 条，按 M1-2 实测 $0.0995/条 = $179.06，×1.3 安全系数 = **$232.78（≈¥1688）**；D 组 3 轮进化成本另计、先做 5 任务标定。建议分档 B0–B4 $96.99/¥703 → C0–C2 $58.19/¥422 → D0–D3 $77.59/¥563。预注册 4 个对照（B4-B0、C1-C0、C2-C1、D3-D0），其余 exploratory + BH-FDR；5pp 不作成功线。
- **决定（Chief 2026-11-25）**：同意 12 配置作为**最终报告范围**；**$232.78 不在 M1 的 $21 预算内，不启动**。待 M1-3 完成后单独向用户报预算，可先批 B 组 $96.99。详见 PC-017。
- 状态：**ANSWERED（范围 APPROVED；预算 DEFERRED，未启动）**

## Q8 `docs/reviews/` 归属与生命周期

- Q：四份计划审查放在 `docs/reviews/`，不在 AGENTS §3 所有权表。是否定为「一次性产物，Chief 汇总进启动报告后归档」？
- 建议：是；后续正式评审结论仍写 `docs/REVIEW.md`。
- **定论（Chief 2026-11-24）**：`docs/reviews/` 为**一次性产物**——四份计划审查已入库、结论已汇总进 `docs/REVIEW.md` 与启动报告，之后按目录归档；后续正式评审结论一律写 `docs/REVIEW.md`，不再往该目录新增。
- 状态：**CLOSED**（2026-11-24）

## Q9 Holdout 集的来源与定义（RESOLVED）

- Q（2026-11-24 PM 提出）：`AGENTS.md` §7 新增「Test 固定 retail_50（FROZEN）；Holdout 不得用于开发/调参/优化，只在最终报告启用」，当时在工作区快照里没找到 holdout 划分。
- **A（2026-11-24，Chief 复核当前工作区；PM 逐项复算确认）**：holdout 已存在，出自 `retail50` 口径内部划分。
  - `data/splits/retail50/manifest.json`：`status=FROZEN`、`frozen=true`、`status_note`「Q4 decided: Test = retail_50 (n=50). Frozen 2026-11-24; any change requires docs/PLAN_CHANGES.md.」，`generated_at=2026-11-24T10:56:54Z`。
  - 五集合计数：**test 50 / dev 30 / regression 16 / holdout 18 / smoke 5**；`smoke` 是 **dev 的子集**（`rules.smoke_from_dev=true`、`tile_check.smoke_subset_of_dev=true`），不是独立分区。
  - 互斥性（PM 用 `task_ids` 实际复算）：除 `dev∩smoke=5` 外两两不交；并集 114 = 50+30+16+18。
  - holdout 18 来自 test 之外那 64 条池子（`rules.holdout`：dev、regression 之后的剩余，never used for dev/tuning）。
  - `data/splits/official40/manifest.json`：`status=BACKUP-ALTERNATIVE`、`frozen=false`、note「Kept as alternative caliber only; not used in experiments. Do not delete.」；其四集合 test 40 / dev 30 / regression 39 / smoke 5，两两不交、并集 114（smoke 不在 dev 内）。
- 结论：**「holdout 缺口」不成立，R13 撤销**；AGENTS §7 的 Holdout 条款有对应制品，可执行。
- 入库状态：`data/splits/**` 已入库，冻结提交 **`bc3134d`「feat(M0-6): freeze retail_50 splits (50/30/16/18), smoke⊂dev, three-layer eval caliber」**（15 个文件，含两套 manifest 与生成/校验脚本）；同时新增 `.gitignore` 排除 `/upstream/` 与 `/data/raw|datasets|tau2|upstream`。证据 = commit `bc3134d` + 各集合文件 sha256（manifest 内）。
- 状态：**RESOLVED**（2026-11-24）

## Q10 模型后端与公平对照

- Q：四组实验用哪个模型后端？两套 Runtime 的模型接入、工具调用、推理参数是否等价？
- A（2026-11-24，用户）：**优先验证 Bedrock GLM-5 网关**（本地网关 `127.0.0.1:8787`，model `zai.glm-5`，region `us-west-2`；前提：合法授权）。必须在 **τ²-bench 与 DSH 两套 Runtime** 上分别验证：模型接入、工具调用兼容性、推理参数一致性；**不满足公平对照就提替代模型方案**，不得静默换模型或混用。
- 影响：M0-2 与 M0-3b 都要覆盖后端连通性；M3 开工前需给出两套 Runtime 的参数对照表。
- 状态：ANSWERED（用户批准，见 PC-008）

## Q11 离线复算与官方指标口径

- Q：M1-3 的离线复算与指标口径怎么写才可判定？
- A（2026-11-24，用户）：**采纳离线复算与官方指标口径修订**，并区分三档：
  1. **确定性评估**（DB 状态、工具回执等无随机性分量）：必须逐任务完全一致；
  2. **缓存评分复算**（复用首轮 LLM judge 的已存 verdict）：差异必须为 0，只验证打分链路可重放；
  3. **LLM Judge 重评一致性**：重跑 judge 只报翻转率 + judge 模型/版本/prompt hash，不作为「复算一致」的证据。
- 指标：结果主口径只用官方 Reward 及其分量，不单列 DB Accuracy，不报 Communication Accuracy，`pass^k` 沿用官方 `pass_hat_k`，基础设施错误单列 `error_trials`。
- 状态：ANSWERED（用户批准，见 PC-009；落 `docs/EXPERIMENTS.md` M0-5a）

## Q12 成本分账

- Q：开发团队的模型消耗与客服 Agent 实验消耗如何统计？
- A（2026-11-24，用户）：**两者分开统计，不得混算**。
  - 实验侧：每条 trace 按角色（agent / user simulator / judge）记录 token 与 cost，汇总到配置与 run；
  - 团队侧：开发 Bot 自身消耗**不可测就如实标 N/A**，不许估算或编造数字；
  - 报告与预算只引用实验侧数字。
- 状态：ANSWERED（用户批准，见 PC-010）

## Q13 Reviewer 对 data/splits 与 EXPERIMENTS 的遗留项（归 Evaluator；原编号 Q10，因与「模型后端」重号而改）

- 来源：`docs/REVIEW.md`「V2 审核」MINOR 4 与「独立复核补充」（2026-11-24）。
- 状态：**RESOLVED**（2026-11-24，Evaluator 提交 `8138257` + `3e234ae`；PM 独立复跑复核）。
- 五项处置与 PM 核对结果：
  1. manifest `source` 绝对路径 → `data/README.md:41`、`data/splits/README.md:90` 已写「路径不构成校验契约，契约是 sha256」（文件内绝对路径仍在，属历史记录，不再作校验依据）。✅
  2. official40 被开发接触 → 备份规则已写（64 条非 test 禁开发、读取留痕）。✅
  3. EXPERIMENTS 三层表① → `docs/EXPERIMENTS.md:113` 现为「只比对 DB 终态 / action_checks / 非 LLM env_assertions，差异必须 = 0；不在此层复算完整 reward」，NL 归档②。✅
  4. `smoke.json` 补 `status=FROZEN`；**内容随之变化**：sha256 由 `6e323bac…` 变为 `ec1fc9aa25f4b5af2b02c9fa6724c2d86893e0469e5b3d7612e5b7c04eb53ea1`，manifest sha256 变为 `22db917d1d3018bf2e6f3a9c399991447f50cf66f6380254fb074d2b552ac682`；其余四集合（test/dev/regression/holdout）逐字节未变。✅
  5. `verify_splits.py` 的 `disjoint` 已实算，负向测试 exit=1。✅
- PM 复核命令与输出（2026-11-24）：`python3 data/splits/verify_splits.py --tasks upstream/tau2-bench/data/tau2/domains/retail/tasks.json --split …/split_tasks.json --subset …/task_subsets/retail_50.json --dir data/splits` → `retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes (0 overlapping pairs) smoke⊂dev=yes`；`ALL CHECKS PASSED`，exit=0。
- 影响：M1-3 前必须关闭的第 1、3 项已关闭。

## Q14 M0-3b ⑥「真实路径验证」降级

- 日期：2026-11-24｜答复人：Chief
- 原验收：`scripts/run_tau2.py` 必须验证一次真实落盘路径。
- 改为：**机制通过**即算达标（代码路径 + 干跑或单测证明 `TAU2_DATA_DIR`/拷贝逻辑生效）；**真实落盘由 M1-1 首次冒烟关闭**。
- 理由：M0 阶段尚无获批的模型调用预算，真实跑一次要么花钱要么动 Test 边界，机制验证已足；M1-1 本来就要跑 5 条冒烟，天然覆盖。
- 影响：TASKS M0-3b ⑥ 已改；M1-1 验收需明确包含「落盘路径真实可用」这一条。

- **关闭（2026-11-24 22:27）**：M1-1 真实落盘路径经 Reviewer 独立验证（validate/哈希/成本复算均通过，`docs/REVIEW.md:1124` ⑦）。
## Q15 单任务成本：估算与实测差 2.1 倍

- 日期：2026-11-24｜状态：ANSWERED（实测已出，M1 报批改用实测值）
- 问题：Dev 早期估算 $0.0445/任务，是否仍可用作 M1 预算依据？
- 答：**不可**。`experiments/m0-calib/` 5 条 smoke 实测 mean **$0.0941/任务**（P50 $0.1029、P90 $0.1064），5 条合计 **$0.4704（≈¥3.4）**，是估算的 **2.1×**；M0 额度已用约 **¥4.7 / ¥20**（含两次失败 run）。
- 影响：PC-004 的三档规模表金额必须以 $0.0941 为单价基础再乘 ≥1.3 安全系数；报批件不得再出现 $0.0445。总量以 `docs/EXPERIMENTS.md` 的规模表为准。

## 定版指标口径（2026-11-24，随 Q4/Q6 一并生效）

- 结果主口径只用官方 Reward 及其分量，**不单列 DB Accuracy**（DB 是 reward 乘积因子，不是独立 accuracy）。
- **不报 Communication Accuracy**：Retail 114 条 `reward_basis` 只有 `(DB, NL_ASSERTION)` 112 条与 `(DB)` 2 条，COMMUNICATE 出现 0 次。
- `pass^k` **沿用官方 `pass_hat_k`**（`C(s,k)/C(n,k)`），不自定义「3 次全成功」。
- 基础设施错误不计入分母，单列 `error_trials`。
- 过程指标只做诊断，不 gate 官方 Reward。

## Q16 上游 task 46 金标算术错误

- Q（2026-11-24，Reviewer 在 M1-1 复核中发现）：retail task 46 的金标金额有算术错误——judge justification 明写 agent 算的 `$1,125.04`（$473.43+$652.61）数学正确、期望 `$1,126.04` 错 $1；第二断言 `$1,497.65` 按明细应为 `$1,498.65`。
- 处置（已定）：**保留真实失败，不改金标、不改 reward、不从分母剔除、不另造第二套主分母**；报告须带该敏感性说明；实验备注由 Evaluator 落 `docs/EXPERIMENTS.md`。
- 影响：M1-1 task 46 reward=0 部分源于金标问题；n=5 时不外推；M1-2 全量报告时单列敏感性。
- 状态：OPEN（登记完成；随 M1-4 报告关闭）
