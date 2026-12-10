# PROGRESS — 项目进度

## 2026-11-24 项目启动

- 已按用户启动指令组建团队：Chief（协调）、Dev（开发）、Reviewer（审核）、Evaluator（评测）、PM（项目管理），并建立项目群。
- 已建立项目目录骨架与 13 份共享文档。
- 已拆解 M0（8 项）、M1（5 项）任务，见 `docs/TASKS.md`。
- 四个专业 Bot 正在审查 `docs/DEVELOPMENT_PLAN.md`，审查意见汇总后提交启动报告。
- 待用户确认：模型与预算、项目目录位置、M0 范围。

## 2026-11-24 M0 看板补全（PM）

- 重写 `docs/TASKS.md`：M0 8 项任务补齐依赖、产出路径、可核对验收标准；新增状态口径、关键路径、M0 出口条件。
- 关键路径：M0-1 → M0-3 → M0-4 → M0-5 → M0-8；M0-2 与 M0-6 可并行。
- 识别单点瓶颈：Dev 独占 M0-1/2/3/4/7 且在关键路径上，登记为 R9。
- 任务状态未变，全部仍为 TODO（无实际开工证据）。

## 2026-11-24 四份计划审查到齐（PM 汇总）

- `docs/reviews/` 四份审查落盘（Dev / Evaluator / Reviewer / PM）。**Reviewer 结论：计划阶段不通过**，理由是数据口径三选一未定、两项验收标准不可达（M1-3 差异 ≤0、Communication Accuracy）、指标定义与官方实现不符。
- 上游 main@`768f3d8` 实测：Retail tasks 114 / train 74 / test 40 / retail_50 为 benchmark text 的冻结子集（与 test 重叠 22/40，与 train 重叠 28/50）。冒烟 `--num-tasks 5` 取到 test 内任务，冒烟即污染测试集。
- 因审查结论与原看板冲突，重写 `docs/TASKS.md`：
  - M0-3 拆 a/b，消掉「锁版本 ↔ 建环境」依赖环；
  - M0-5 拆 a/b，消除双负责人（AGENTS §4）；
  - M0-2 标注不阻塞 M1，允许后置；
  - M0-6 验收改为「先拍板唯一口径 + sha256 冻结 + `--task-ids` 冒烟」；
  - M0-5a 明确 Retail reward_basis 只有 DB + NL_ASSERTION，无 COMMUNICATE。
- 新增 `docs/PLAN_CHANGES.md` PC-001…PC-006（待 Chief 追认 / 用户批准），新增 `docs/QA.md` Q4–Q8，新增 `docs/RISKS.md` R9–R12。
- 阻塞项：Q4 数据口径、Q5 M0 付费额度；两项未决则 M0-6 与 M0-2 demo 不能开工。

当前里程碑：**M0 启动**（未验收；计划阶段审查不通过，待口径拍板后开工）。

## 2026-11-24 PC-003 补实测事实（PM）

- 依据 Evaluator 实测补全 `docs/PLAN_CHANGES.md` PC-003：114 条 / train 74 / test 40；retail_50 与 train 重叠 28、与 test 重叠 22；task 5 为上游 open issue；frame.digest 不可复现，冻结只认文件 sha256；记录 tasks.json commit `01e812d1…` 与三份 sha256。
- 两套划分均已生成 PROVISIONAL 并入 `data/splits/`：`official40`（Test 40 / Smoke 5 / Dev 30 / Regression 39）与 `retail50`（Test 50 / Smoke 5 / Dev 29 / Regression 30），两两不相交、并集 114，`verify_splits.py` → ALL CHECKS PASSED。
- PC-003 保持 PROPOSED，不替用户选；Q4 已改为 A/B 并列，拍板后删另一套目录。

## 2026-11-24 启动报告提交 + 流程类 PC 获批（PM）

- Chief 提交 `docs/STARTUP_REPORT.md`（commit `2c363ed`），四份审查结论一致：方向通过、计划阶段不通过；四个 blocker 为数据口径与划分、工具执行归属、指标口径、可复现性。
- 按 Chief 决定，`docs/PLAN_CHANGES.md` 中 **PC-001 / PC-002 / PC-005 状态改为 APPROVED（Chief，2026-11-24）**；PC-003（数据口径）、PC-004（规模与预算）、PC-006（5pp 降级）保持 PROPOSED，等用户拍板，PM 不代选。
- 关键路径以 `docs/TASKS.md` §2 为准：M0-3a → M0-1 → M0-3b → M0-4 → M0-5b → M0-8（本文件 11-24 旧条目里的「M0-1 → M0-3」已被 PC-001 取代）。
- 待用户拍板 5 项：Q1 模型与预算、Q4 Test 口径（A official40 / B retail50）、Q5 M0-2 付费额度、Q6 5pp 是否降级、Q7 消融范围（决定 600 / 1,080–2,850 条成本）。
- 用户拍板前不派 M0 执行任务；当前里程碑仍为 **M0 启动（未验收）**。

## 2026-11-24 M0-5a 验收口径修正 + 状态转 REVIEW（PM）

- 依 Evaluator 转达的 Reviewer MINOR（`docs/TASKS.md:44`）：M0-5a 验收②原要求「Communication 按是否非空分层给分母」，与同行⑤及 `docs/EXPERIMENTS.md:58` 冲突（Retail 114 条 `reward_basis` 无 COMMUNICATE，`communicate_checks` 全 null），该验收无法执行。
- 已改为「不报 Communication，只记录 `communicate_checks` 为 null 的条数」；M0-5a 状态 TODO → **REVIEW**，依据 Evaluator 定稿 `67b5820` 与修正 `053183f`，待 Reviewer 复审。

## 2026-11-24 启动报告事实修正（PM）

- 按 Reviewer 复核（`docs/REVIEW.md` MAJOR 8）改正 `docs/STARTUP_REPORT.md:28`：`--benchmark text` 冻结集前 5 条 id 6/8/11/13/14 属 retail_50 测试集、落在官方 **train**（official40 的 dev/regression），不在官方 test。已独立核对 `data/splits/` 两套划分确认。
- `docs/REVIEW.md` 入库（PLAN-001 结论：计划阶段不通过）。
- TASKS M0-8 改为 Chief 单一负责人，`docs/REVIEW.md` 只由 Reviewer 写（消除与 AGENTS §3 的所有权冲突）。

## 2026-11-24 用户启动确认卡拍板（PM 落实）

- **Q4 数据口径**：Test = `retail50`（n=50）；`official40` 作为备选保留，不删除、不用于正式评估。PC-003 获批，M0-6 解除阻塞。
- **Q1 模型后端**：Bedrock GLM-5 网关 `127.0.0.1:8787` / `zai.glm-5` / `us-west-2`，Agent / User Simulator / Judge 统一使用。
- **Q1 预算**：M1 正式实验预算暂不批（用户填 0）；5 任务标定单任务成本后另行报批。PC-004 口径获批、预算 PENDING。
- **Q5 额度**：M0 demo 付费上限 ¥20，M0-2 可做。
- **Q6 结论口径**：5pp 降为方向性期望，主结论 = 效应量 + 任务级配对 Bootstrap CI（10k、固定 seed）+ 下界是否 >0。PC-006 获批。
- **定版指标口径**（写入 QA 与 TASKS M0-5a）：不单列 DB Accuracy（reward 乘积因子）、不报 COMMUNICATE、pass^k 用官方 `pass_hat_k`、基础设施错误不计入分母。
- 待执行（Evaluator，M0-6）：`retail50/manifest.json` 改 FROZEN；`official40/` 标 `ARCHIVED-BACKUP`；`data/splits/README.md` 与 `docs/EXPERIMENTS.md` 同步。

## 2026-11-24 Chief 修订 AGENTS §7 / 划分节（PM 核对）

- Chief commit `01bd00b`：AGENTS §3 允许 README「运行方式」节委托 Dev；§7 新增「Test 固定 retail_50（FROZEN）+ Holdout 规则」；并在 `docs/EXPERIMENTS.md` 补「数据划分（M0-6）」节。
- PM 核对出三处不一致，已登记：① 无任何 Holdout 划分与来源，114 条已被四集合用尽（QA Q9 / R13）；② 文档称 FROZEN 但 `retail50/manifest.json` 仍是 PROVISIONAL（R14）；③ EXPERIMENTS 划分节仍写「Q4 未拍板，两套都 PROVISIONAL」，与已拍板事实相反（记入 M0-6 验收 ⑧）。
- 未改 `docs/EXPERIMENTS.md` 与 `data/splits/**`（Evaluator 所有），只在本文件与 TASKS/QA/RISKS 记录。

## 2026-11-24 更正：Holdout 与 status 两条判断作废（pm）

- Chief 按当前工作区复核后指出我 70f0dfb 里的三条判断不成立；我逐项复算，**Chief 对，我错**。
- 错因：我用的是 `git status` 与 `ls data/splits/` 的旧印象 + 未读 `manifest.json` 就下了结论（`data/` 未跟踪，`git diff`/`git show` 看不到其内容，我只看到 `M docs/EXPERIMENTS.md` 就以为划分未落）。教训：**未跟踪目录下的制品必须直接读文件，不能凭 git 状态推断**。
- 复算证据（2026-11-24 18:5x，工作区）：
  - `retail50`：Test 50 / Dev 30 / Regression 16 / Holdout 18 / Smoke 5（⊆ Dev）；只 `dev∩smoke=5`，其余两两不交；并集 114。
  - `retail50/manifest.json`：`status=FROZEN`、`frozen=true`、`generated_at=2026-11-24T10:56:54Z`。
  - `official40/manifest.json`：`status=BACKUP-ALTERNATIVE`、`frozen=false`；Test 40 / Dev 30 / Regression 39 / Smoke 5，两两不交，并集 114。
- 处置：QA Q9 → RESOLVED；RISKS R13 → RESOLVED、R14 → 仅剩文案（且 EXPERIMENTS 工作区已改）；TASKS M0-6 ⑦⑧ 改写。
- 入库：`data/splits/**` 已由 commit **`bc3134d`** 冻结入库（15 文件），`.gitignore` 排除 `/upstream/` 与 `/data/raw|datasets|tau2|upstream`；证据链现在是 commit + sha256，不再有「未入库」问题。M0-6 ①②③⑦ 完成，仅剩 EXPERIMENTS 措辞（bc3134d 已改，待 PM 核对）。

## 2026-11-24 M0-6 冻结入库（PM 验收核对）

- Evaluator 提交 `bc3134d`：`data/splits/**` 15 个文件入库（含两套 manifest、`build_splits.py` v2.0.0、`verify_splits.py`）、`docs/EXPERIMENTS.md` 划分节改写；同时新增 `.gitignore` 排除 `/upstream/` 与 `/data/raw|datasets|tau2|upstream`。
- PM 独立核对（只做数字核对，不重跑生成）：`shasum -a 256` 六个集合文件，与 `data/splits/README.md` 与 manifest 记录**逐条一致**（test `f12fcb92…`、dev `9681a700…`、regression `def5df78…`、holdout `7d510ec2…`、smoke `6e323bac…`）；task_ids 复算：并集 114、除 dev∩smoke=5 外两两不交。
- TASKS M0-6 状态：TODO → **REVIEW**（待 Reviewer 复核）。REVIEW 通过后 M0-6 可进 ACCEPTANCE，M1-1 依赖解除（还剩预算）。


## 2026-11-24 V2 计划按 Evaluator 审核修订（PM）

- 依据：`docs/reviews/V2-Evaluator.md`（3 BLOCKER + 5 MAJOR），已随本轮入库。
- 修订提交 `1db1b80`，改动集中在：
  - **B1 judge 溯源**：新增 §4.3.1——`frozen.json` 必须写 judge 三元组/temperature/prompt sha256/是否偏离上游默认；DB 与 NL_ASSERTION 分量分列；换 judge 不得声称与上游榜单可比；judge 与 agent 同为 GLM-5 的自我偏好风险必须标注，Dev 子集做敏感性检查；校准集只能用 Dev。
  - **B2 Holdout 降级**：§7.7 改为「预注册 tripwire」，结论只许写「未发现退化」，阈值 X 在 M5 Release Gate 前写死。
  - **B3 成本算式**：§8.5.2 写死 `cost_total = Σ(角色 token×单价) + judge`、`per_success = cost_total / successes`、Bootstrap 同时重算分子分母、`successes=0` 记 N/A；标明官方 `get_cost` 只含 agent+user（`llm_utils.py:599-627`）。
  - **M1–M5**：§8.5.1 统计参数（Wilson ±13.4pp、配对单位 task_id、10k、seed=20261124、discordant b/c、6 比较需预注册主比较 A vs D、Holdout ±21.0pp/MDE≈29.5pp）；§8.5.3 M1 可算清单三档；§8.5.4 5 任务只报 min–max；§8.2 控制变量表补齐 11 项；§8.3 结果表加 CI/error_trials/Regression/Holdout/翻转率/平均轮次；§8.1 删除「含/不含 issue 的 TSR」（Test 无 issue，空转）。
  - 顺手修了两个格式问题：成本段原先误插在 §4.3 指标表中间、§4.3 表被空行断成两截。
- 附录 A 五问改成「结论表 + 原文保留」，结论逐条落点。
- 状态：V2 待 Reviewer 出结论后与 M0 一起收口。

## 2026-11-24 M0-6 收口为 DONE（PM）

- 依据：`docs/REVIEW.md`「M0-6 数据划分冻结」（2026-11-24，Reviewer）结论 **通过、可收口**，附 3 条 MINOR 不阻塞。
- TASKS M0-6 状态 → **DONE**，验收标准补第 ⑩ 条复核证据：并集 114、`smoke⊂dev`、`retail50/test.json` 与上游 `retail_50.json` 逐条一致（含顺序）、`build_splits.py` 重建除 `generated_at` 外逐字节相同、`verify_splits.py` 独立复跑通过。
- 同步口径：Test 无已知 issue（4/5/7 全在 Dev）→ 删除「含/不含 issue 两版 TSR」的说法，TASKS M0-6 ⑧、M1-4、M6 报告行三处已改。
- MINOR 1（README/EXPERIMENTS 缺「禁用 `--num-tasks 5`」字面）：核对当前 `README.md:50`、`docs/EXPERIMENTS.md:28`、`data/README.md:39` 都已写明；`AGENTS.md` 全文无 `--num-tasks` 表述，**不存在相反表述**。结论：无冲突，无需改动。

## 2026-11-24 V2 二次修订：按 Reviewer 的 2 MAJOR + 8 MINOR（PM）

- 依据：`docs/REVIEW.md`「V2 审核」（Reviewer，2026-11-24，结论 0 BLOCKER / 2 MAJOR / 8 MINOR，不通过）。
- **M1 §4.2 benchmark 模式**：写死两条命令模板——冒烟 `--benchmark none --task-ids 3 46 67 76 99 --user-llm … --workers 0`；Test `--benchmark text`（完整 50 条、不给 task-ids）。说明 `--benchmark text` 的 task-ids 必须 ⊂ 冻结子集（`presets.py:288-294`），冒烟套 text 必报 "outside the frozen subset"；两模式 User Simulator 默认不同（custom `gpt-4.1-2025-04-14` / released `gpt-5.5`），命令必须显式 `--user-llm` 并记入 §8.2；`--workers 0` 在 released 下等价 1 个 worker 进程（`runner/cli.py:284-296`）。
- **M2 judge 证据链更正**：上游 NL-assertion judge 实为 `gpt-5.4-mini-2026-03-17` + `reasoning_effort=low`（`config.py:49-50`、`evaluator_nl_assertions.py:118-121`），`gpt-4.1` 是 agent/user 默认（`config.py:28-29`）；无 `TAU2_NL_ASSERTIONS_LLM` 环境变量，换 GLM-5 只能 patch `config.py`。写死：M0-1 记补丁 diff + sha256、`frozen.json` 记 `is_upstream_default=false`。
- MINOR：§8.1 Dev 行删旧条件句；§九 official40 改 `BACKUP-ALTERNATIVE`；§十二 M0-6 改已完成（`bc3134d`，Reviewer PASS）；§4.4 档① 改为「只比 DB 分量 + action/env 断言、canonical JSON（键排序）+ `1e-6`，完整 reward 归 ②」；§7.7 写死 tripwire 越线后果（只记负结果、不改已发布版本、M6 不以 Holdout 为门）；`get_cost` 行号改 `llm_utils.py:778`；成本式注明 roles 只含 agent+user（judge 单列，防重复计数）；变更索引 §一/§8.5 的审批列改正。
- 未闭环（归 Evaluator，已登记 QA Q13（原 Q10））：manifest `source` 仍带 `/tmp` 绝对路径；official40 有 18 条会被 retail50 开发接触未写明；EXPERIMENTS 三层表 ① 口径待改；smoke.json 缺 status 字段；verify_splits 的 `disjoint=yes` 是打印常量。

## 2026-11-24 PLAN-002 收到与处置（PM）

- 依据：`docs/REVIEW.md`「PLAN-002 V2 复审」（2026-11-24 19:18，407 行版 → 不通过 1 BLOCKER / 5 MAJOR / 8 MINOR）。
- **B1（judge 溯源与覆盖机制）判定为已被后续修订关闭**，依据当前 `docs/DEVELOPMENT_PLAN_V2.md` §4.3.1（commit `5e4b623` 之后 429 行版）：
  - 写死 judge 为 `gpt-5.4-mini-2026-03-17` + `reasoning_effort=low`（`src/tau2/config.py:49-50`），`gpt-4.1` 是 agent/user 默认；
  - 明写**不存在** `TAU2_NL_ASSERTIONS_LLM` 环境变量，换 judge 只能 patch 上游 `config.py` / 进程内注入，且 M0-1 须记补丁 diff + sha256、`frozen.json` 记 `is_upstream_default=false`；
  - 行号改为 `evaluator_nl_assertions.py:118-121`；`frozen.json` 的 judge 块用 `temperature` 或 `reasoning_effort` 二选一。
  - 仍以 Reviewer 复审判定为准，本节不代写通过结论。
- **M4（Dev 分母三份文档互斥）已由 PM 定稿并同步**：Test 无 issue → 不设两套分母；Dev TSR 分母 30；失败分析基数 22（30−Smoke5−issue3）；敏感性表分母 27。已改 `docs/PLAN_CHANGES.md` PC-012 第 3 条、V2 §8.1、`docs/TASKS.md` M1-4。
- MINOR 8（变更索引把实现约束冒充用户批准）：V2 §变更索引已按 `5e4b623` 修订，本次复核确认 §一/§8.5 审批列已改；未再动。
- 待办：请 Reviewer 对当前版本（`5e4b623` 及本轮提交）出 PLAN-003 复审结论；若通过，M0 计划层收口，M0-4 解除「B1 前不开工」冻结。

## 2026-11-24 M0-1 产出落文档：PC-003 更正 + 控制变量实测值（PM）

- 依据：`docs/M0-UPSTREAM.md`（Dev，M0-1，2026-11-24）。
- **PC-003 更正**：原文保留，加【2026-11-24 更正】——`frame_digest = sha256("\n".join(task_ids))`（`src/tau2/task_subsets/schema.py:23-25`），复算 `f05763b3…a88213` 与 manifest 一致、`tau2 tasks verify --name retail_50` exit 0，「digest 无法复现」不成立；顺带作废「含/不含 task 5 两版 TSR」。
- **V2 §8.2**：新增「上游默认 → 本实验取值」表，12 行写实：seed 300→20261124、max_steps 200、max_errors 10、max_concurrency 3、workers 0、language en、agent/user `gpt-4.1-2025-04-14`→GLM-5、communicate judge `gpt-5.5`(low)、review_model `claude-opus-4-5` 不启用、NL judge `gpt-5.4-mini-2026-03-17`(low)→GLM-5 patch、num_trials 1→3。
- **V2 §4.2**：两条命令模板补 `--domain retail --language en --seed 20261124`，并写明不写 domain/language 会展开成 9 语言×3 domain=450 槽位。
- **TASKS M0-3b**：验收加第 ⑥ 条落盘约束——`save_to` 默认落 `upstream/tau2-bench/data/simulations/`（clone 不入库），`scripts/run_tau2.py` 必须显式 `TAU2_DATA_DIR` 或 run 后拷进 `experiments/`。

## 2026-11-24 PLAN-003 通过，V2 计划层收口（PM）

- 依据：`docs/REVIEW.md`「PLAN-003」（Reviewer，2026-11-24，审 HEAD `742e46e` 的 429 行版）**通过（0 BLOCKER / 0 MAJOR / 8 MINOR）**。
- 判定：B1（judge 溯源）已关闭；M2（Agent 注册入口）/ M3（benchmark 模式）已关闭；M4 分母口径已定稿。V2 作为修订版生效，`docs/DEVELOPMENT_PLAN.md` 原件继续保留。
- 开工前必须处理的 MINOR 已改（本轮提交）：
  1. TASKS M1-4 删掉与 22/27 矛盾的「有效基数 25」，改为「分母变化逐一声明」。
  2. TASKS M0-4 ⑤ 的 `frozen.json` 改为 judge 块（`provider`/`model`/`revision`/`temperature` 或 `reasoning_effort`/`prompt_sha256`/`is_upstream_default`/`code_commit` + patch sha256）；M0-1 增加 ⑥ judge patch 记录。
- 顺带登记：M3 预置节把 C 组隔离写成硬约束（只挂 Retail MCP、禁 shell/file、负向测试「读 `data/` 必须失败」），V2 §6.4 的对应措辞与 §7.2 的 M4→M3 时点归 MINOR，按 M3 前清理。
- 事实更正记录：commit `8138257` 给 `smoke.json` 补 `status` 导致其 sha256 变为 `ec1fc9aa…`，Test/Dev/Regression/Holdout 四个 payload 未变（test 仍 `f12fcb92…`），`verify_splits.py` 复跑 PASS（Reviewer 已在 REVIEW.md 记明）。
- 状态：M0-6 DONE；M0-4 解除「B1 前不开工」冻结（依赖 M0-1/M0-3b）；M0 计划层收口，剩余 M0 任务按 TASKS 推进。

## 2026-11-24 M1-3 缓存键前置登记（PM）

- 来源：Evaluator 2026-11-24 转达 `docs/REVIEW.md:336`（Reviewer PLAN-003 复审 MINOR 5）。
- TASKS M1-3 验收 ①–③ 补写：Tier② 缓存键含 `assertion_index`（或断言文本 sha256）+ `run_id`/`trace_sha256`，cache miss 记 `cache_missing` 不得重调模型；Tier① 只重放已存 trace + DB 快照规范化（行主键排序、浮点 `1e-6`）；Tier③ 翻转率分母按 assertion 数。
- RISKS 新增 **R15**（缓存键粒度不足 → 假 0 差异，M1-3 前必修，owner Dev）；R14 因 EXPERIMENTS 划分节已改而关闭。
- 追加：TASKS M0-4 验收补 ⑩⑪——trace 逐条落 `assertion_index` + 规范化 `trace_sha256`；证据需一条真实 dry-run trace 展示字段，且缺字段时 schema 校验报错（正反两例）。同步通知 Dev（M0-4 未开工，避免返工）。

## 2026-11-24 V2 评审意见定稿落文档（PM，Chief 2026-11-24）

- **Latency（M-4）**：报 avg + P50 + P90；P95 仅 n≥100，**n<100 一律写「样本不足，未报」**（§4.3 指标表 + §8.3 结果表行同步）。
- **M-1**：`official40` 状态名统一 `BACKUP-ALTERNATIVE`（§8.1、§9 与 manifest 一致；PC-012 第 4 条）。
- **M-2**：§8.1「含/不含 issue 的 TSR」改为 Dev 口径；Test 无 issue，报告不列。
- **M-3**：TASKS M0-6 ⑧ 改定稿句，补分母 30 / 失败分析基数 22（30−Smoke 5−issue 3）/ 敏感性 27。
- **M-5**：`pass_hat_k` k=3 必须绑 trials≥3，trial<3 记 N/A 不写 0（§8.2 已有，PC-012 定稿）。
- **D-2**：规模表两句已在 §8.2——模型调用次数含 agent+user sim+judge；per successful task 与 TSR 同时报。
- **Reviewer MINOR 2**：TASKS M0-4 ⑤ 已含 `reasoning_effort`/`is_upstream_default`/patch sha256；M0-1 ⑥ 已含补丁 diff+sha256 记录；M1-4 基数统一为 22（敏感性 27），与 TASKS/V2 无 25 残留。
- **§7.2「M4 需要」改 M3**：进程级隔离与工具白名单的判断点提前到 C 组开工前。
- **§6.4 新增 DSH profile 硬约束**（STARTUP_REPORT P0-4 关闭条件）：Agent 侧不可读 `data/`；工具白名单写入 trace，可逐 run 复核，缺证据不进 C 组。
- **D-1 成本实现口径**：单价固定为 `configs/pricing.yaml` 版本号 + 冻结进 `frozen.json`（§8.2 价格表行）；PC-012 状态改 APPROVED（Chief 2026-11-24）。
- 待办（非 PM 文件）：`docs/EXPERIMENTS.md` 报告模板需同步 Latency 口径与 issue 口径（Evaluator），已发消息。

## 2026-11-24 M0-4 trace 字段口径定稿（PM 落文档）

- 依据：Chief 2026-11-24 口径（Dev 被停过两次，只发消息不可靠，故写死进 TASKS）。
- TASKS M0-4 验收 ⑩–⑫ 改为：`trace_sha256` **run 级**（整份 trace 一个值，存 `frozen.json`，可选 trace 首行 meta；不写进每条 record 以免自指；算法 = record 按固定行序 canonical JSON 键排序后剔除该字段自身再 hash）；`assertion_index` 挂**断言评估记录**（每 task 1–4 条，不挂消息级），记录带 `task_id`/`trial`/judge 三元组/`prompt_sha256`；证据需一条真实 dry-run trace 展示两字段 + 缺字段时 schema 校验报错（正反两例）。

## 2026-11-24 QA Q13（原 Q10）关闭复核（PM）

- Evaluator 提交 `8138257`（data/splits 五项修正）与 `3e234ae`（EXPERIMENTS 分母/issue/Latency 定稿）；PM 独立复跑并逐项核对，Q13 改 RESOLVED。
- 核对命令：`python3 data/splits/verify_splits.py --tasks upstream/tau2-bench/data/tau2/domains/retail/tasks.json --split …/split_tasks.json --subset …/task_subsets/retail_50.json --dir data/splits` → `retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes (0 overlapping pairs) smoke⊂dev=yes` / `official40 [BACKUP-ALTERNATIVE]: test=40 dev=30 regression=39 smoke=5 union=114` / `ALL CHECKS PASSED`，exit=0。
- **哈希变更（更正前记录）**：`smoke.json` 加 `status` 字段后 sha256 由 `6e323bac…` 变为 `ec1fc9aa25f4b5af2b02c9fa6724c2d86893e0469e5b3d7612e5b7c04eb53ea1`，`manifest.json` 变为 `22db917d…`；test/dev/regression/holdout 四份逐字节未变。此后以新值为准。


## 2026-11-24 PLAN-004 复审 MINOR 修正（PM）

- Reviewer 实测 `tau2 run --benchmark text --dry-run --json`：`text-v1: en, es, pt, hi, zh, ko × airline, retail, telecom; 900 calls`；`data/tau2/benchmarks/text.json` 的 `cells`=18。
- 改正 §4.2 的规模数字：原写「9 语言 × 3 domain = 450 槽位」**翻倍错误**，现为「**6 语言 × 3 domain = 18 cell、900 槽位**」（依据 `src/tau2/runner/presets.py:62-64`）。该数字进 M1-2 规模与成本估算。
- §4.3.1 行号 `config.py:28-29` → `:30-31`（28/29 是 `AGENT_IMPLEMENTATION`/`USER_IMPLEMENTATION`）。
- §8.1 改「划分创建于 `bc3134d`，`smoke.json` 的 `status` 由 `8138257` 补」。

## 2026-11-24 Dev 交付：状态推进（PM）

- 依据：Chief 2026-11-24（Dev 提交 `e5483da`；Chief 已验证 import 与 `scripts/check_upstream.py` → OK）。
- TASKS 状态：**M0-3a → DONE**（`c55b4ef` 环境证据 + `3d29547` 上游锁定）；**M0-1 → REVIEW**（`3d29547`，等 Reviewer 复核 `file:line`）；**M0-3b → REVIEW**（`e5483da`）；**M0-5a → REVIEW**（`f687764`，已按 4 MAJOR 改完）；**M0-4 已解冻 → TODO**，Dev 在 `feat/M0-4` 开工。
- RISKS 新增 **R16**：`uv.lock` 的 registry 解析自 `mirrors.aliyun.com`（锁定时 pypi.org 不可达），哈希与版本未变；README 已写 `UV_DEFAULT_INDEX` 覆盖办法；若评审要求从 pypi.org 重 lock 需换网络环境，标「待办、不阻塞」。
- PLAN_CHANGES 新增 **PC-013**：README 冒烟口径措辞属「文档修正，非计划变更」，写明 `--num-tasks` 是前缀切片、随加载路径漂移，故必须 `--task-ids`。Chief 已认可保留。
- 流程教训保留：Dev 被停过两次（见 2026-11-24 前文），只发消息不可靠，关键约束必须写进 TASKS 验收，不依赖 Bot 间消息到达。


## 2026-11-24 PLAN-004 补充 5 条 MINOR 修正（PM）

- 依据：`docs/REVIEW.md` PLAN-004 补充节（Reviewer，2026-11-24，结论 PASS，附 5 条 MINOR）。
- ① §8.2 communicate judge 改为「**一次都不会调用**」：`evaluator.py:216-222` 仅当 `COMMUNICATE ∈ reward_basis` 才调 `CommEvaluator`，Retail 114 条全无 → **cost=0、`communicate_checks=null`**，原「仍会加载、成本计入」错误。
- ② `docs/QA.md` 重号：原 Q10（data/splits 遗留项）→ **Q13**，保留「模型后端与公平对照」为 Q10；PROGRESS 交叉引用同步。
- ③ §8.1 / TASKS M0-6 ⑥ 的 task-ids 由逗号改空格（`--task-ids 3 46 67 76 99`，CLI `nargs="+"`）。
- ④ §4.3.1 规则 4 补边界：换后端判分的敏感性检查属独立诊断、单独报批、不进主结果、不参与组间比较，与 PC-008 不冲突。
- ⑤ §8.5.1 补归因口径：A vs D 只是总效应；要归因需预注册 A vs B / B vs C / C vs D 链式比较并做 Holm 校正，否则报告只能写总差异。

## 2026-11-24 M0-5a 收尾 DONE（PM）

- 依据：`docs/REVIEW.md` M0-5a 复审节（Reviewer，2026-11-24，`f687764` 后 **0/0/0 最终通过**：附录 23→21.0 订正、三类区间口径拆分）；Chief 判定 DONE。
- TASKS：**M0-5a → DONE**（`f687764`）。M0-5b 依 M0-4 交付后由 Chief 派发，当前仍 TODO。
- 现状：开放项只剩 M1 预算金额与 Q7 消融范围；启动报告 v2 `01785cf`（Q1–Q10、PC-003…PC-012 已拍板版）在 `feat/M0-4` 分支，随该分支合并。

## 2026-11-24 M0-1/M0-3a 通过、M0-3b 退回（PM 落文档）

- 依据：Reviewer 结论 + Chief 2026-11-24 定方向。
- TASKS：**M0-1 → DONE**（`3d29547`，Reviewer 复核通过）；**M0-3a → DONE**（此前已置）；**M0-3b → DEVELOPING**（Reviewer 1 BLOCKER + 2 MAJOR，`e5483da` 退回修）；**M0-4 → 暂停在字段表**，等 M0-3b 过审再开工。
- **PC-014 APPROVED**：判分模型改**运行时覆盖** `tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS(_ARGS)`，不打文件 patch；工作树保持干净、`ensure_locked` 门禁不放宽；`frozen.json` 记生效值 + `is_upstream_default=false`。需 Dev 补 ADR（M0-7）。
- **QA Q14**：M0-3b ⑥ 真实落盘验证降级为「机制通过」，真实落盘由 M1-1 首冒烟关闭。
- TASKS M0-3b 新增 ⑦（门禁 `ensure_locked` 需回归测试 + 不满足确实拒跑）⑧（运行时覆盖 + frozen 记生效值）。
- M0-2 的 ¥20 内划一次**单任务 judge 真实调用**作证据，成本记**实验消耗**、不算团队消耗。


## 2026-11-24 M0-3b/M0-4 通过、入口唯一与成本标定（PM）

- 依据：Chief 2026-11-24（M0-3b Reviewer 0/0/0，`d919d5f` 23 passed；M0-4 schema `89d3c66`）。
- TASKS：**M0-3b → DONE**；**M0-4 → DEVELOPING**（schema 已落，还差 ④ `scripts/run_trace.py` 入口）。
- **PC-015 APPROVED**：写 trace 的唯一入口改为 `scripts/run_trace.py`（in-process `run_simulation`），**禁止 `tau2 run --benchmark text` 直接产 trace**；理由：released 模式下 `--workers 0` 被提升为 1 个 worker 进程，judge 调用落在子进程、`judge_call` 与 token/cost 丢失（M0-4 复审 MAJOR-2）。V2 §4.2 Test 命令模板已按此改写。
- 成本标定口径写进 M1-1：**先报 5 任务预估、批准后再跑，硬上限 ¥20**（M0 Demo 额度），超过即停并报 Chief；标定结果作为 M1 预算申请依据（PC-004）。
- `docs/REVIEW.md` 的 2 条 MINOR 归 Dev（`7fab2cb` 已修）；PM 只核对，不代写 REVIEW.md。

## 2026-11-24 M0-4 复审通过（PM）

- 依据：Reviewer 对 `e639f57` 复核：**0 BLOCKER / 0 MAJOR / 1 MINOR**，HEAD `e639f57`，79 tests 通过。
- TASKS M0-4 状态：**REVIEW 通过**，但**不得提前置 DONE**——④ 的真 run 证据要等 5 条 smoke 标定（`--group m0-calib`）产出，⑥ 首冒烟仍等 M1-1。
- M1 口径新增（写进 TASKS M1-4）：当前 `group="calibration"` 与 `mode="experiment"` 可同时成立且无校验，因此**汇总脚本必须按 `group` 过滤，`m0-calib` 的 run 一律不进指标与报告**；验收句式「给定含 calibration 与 experiment 混合的 run 列表，汇总输出里 calibration 计数为 0」。

## 2026-11-24 成本标定实测与 M0-4 ④ 证据（PM）

- M0-4 ④ 证据已就位：`experiments/m0-calib/task3|rest`，`validate_trace` 均 OK（trace sha `b0bbeb99…` / `45e7d05d…`）；5 条 smoke 中 4 条 `reward=1.0`，task 76 = 0（`user_stop`，非 infra）。**Reviewer 复核结论出来前 M0-4 保持 REVIEW 通过、不置 DONE**。
- 单任务成本实测（`experiments/m0-calib/`，n=5）：mean **$0.0941**、P50 $0.1029、P90 $0.1064、合计 **$0.4704（≈¥3.4）**；相对 Dev 原估算 $0.0445 为 **2.1×**。M0 额度已用约 **¥4.7 / ¥20**（含此前两次失败 run）。
- PC-004 追加「估算 vs 实测」对照表，明确**报批一律用 $0.0941**，并保留「×≥1.3 安全系数」；总量数字仍以 Evaluator 的 `docs/EXPERIMENTS.md` 三档规模表为准，PM 不另算。
- QA 新增 **Q15**（估算 vs 实测 2.1×），状态 ANSWERED。
- M0 剩余：M0-5b、M0-7、M0-2（可选）、M0-8；M0 收口报告等 ④ 复核完再动。

## 2026-11-24 M0-4 ④ 通过（Reviewer），M1-0 前置项立项（PM）

- 依据：`docs/REVIEW.md`「M0-4 ④ 五任务标定证据复核」（2026-11-24 20:13，复核时 HEAD `c3168af`；Reviewer 独立重算，未采信转述数字）。
- ④ 结论**通过**：`validate_trace` rc=0、V1–V14 全过；`trace_sha256` 与 `frozen.finish` 三者相等（task3 `b0bbeb99…`、rest `45e7d05d…`）；`judge_call` 4 次（task3 1、rest 3）对应 `assertion_eval` 5 条，无孤立评估（task 99 `nl_assertions: null` 无调用）；`cost_by_role` 三项非 null、独立复算总额 **0.470355**，单价表 `configs/pricing.yaml` v2026-11-24.1（$1.00 in / $3.20 out per 1M，`file_sha256=6b0cdb5c…`）；task 76=0 系 `db_match=false` + `cancel_pending_order` action mismatch（`user_stop`），非 infra。
- TASKS M0-4：**REVIEW 通过 → EVALUATION 完成**，待 PM 收口验收；**⑥ 首冒烟仍挂 M1-1，不计入 DONE**；④ 验收行按 **PC-015 单入口**口径写明（trace 由 `scripts/run_trace.py` 产出）。
- 新增 **M1-0**（Dev，依赖 M0-5b，M1 前置项）：① `is_upstream_default` 语义统一（MAJOR，现有两套语义与 `model` 字段矛盾；已有标定 frozen 不改，更正注记归 **Evaluator** 写 `docs/EXPERIMENTS.md`）；② `budget.approved_by` + `cap_currency`；③ `project_dirty` 记 `git status --porcelain` 的 sha256；④ `upstream.clone_date` → `commit_committed_at`；⑤ 补采 agent/user 的 `prompt_sha256`。
- trace 按 ADR-0009 不入库（本标定约 7.4MB）：frozen 提供 `trace_sha256` 可复算，但 clone 后只能验证 frozen 自洽、不能重算 trace——M1 报告引用该证据时必须写明这一限。
- M0 收口报告（M0-8）**暂不起草**：等 M0-5b 与 M1-0 落定、Chief 给提纲后再写。

---

## 附录 A · M0 收口输入索引（2026-11-24，供 M0-8 报告使用）

> 用途：M0-8 汇报的输入材料。**只列状态与出处，不下结论、不做评价**；凡未复核到位的一律标「未复核」，不补推。
> M0-8 负责人是 Chief；本附录由 PM 维护。

### A.1 每个 M0 任务的最终状态与证据指针

| 任务 | 状态（截至本文） | 证据指针 |
|---|---|---|
| M0-3a 最小可跑环境 | **DONE** | `c55b4ef`（环境证据）、`3d29547`（上游锁定）；文件 `docs/M0-UPSTREAM.md`；`docs/REVIEW.md` §「M0-1 + M0-3a 审核」:417、§「M0-1 + M0-3a/3b 复核」:507 |
| M0-1 版本锁定 + Retail 事实 + 假设核实表 | **DONE** | `3d29547`；`docs/REVIEW.md` :507 复核节（Reviewer 独立复现）；差异与更正落 `docs/PLAN_CHANGES.md` PC-003、【更正】段 |
| M0-3b 工程化（pyproject/uv.lock/骨架/注册入口） | **DONE** | Reviewer 0/0/0，`d919d5f`，23 passed；`docs/REVIEW.md` §「M0-3b + M0-4 最终复核（`793c203`）」:819；历史不通过节 :702 |
| M0-6 数据划分冻结 | **DONE** | `bc3134d`（冻结，15 文件 + build/verify 脚本 v2.0.0）、`8138257`（smoke 补 status 等 5 项）；`docs/REVIEW.md` :112、复看 :356；`data/splits/retail50/manifest.json` `status=FROZEN`/`frozen=true`；六份 sha256 见 TASKS M0-6 与 PC-003 |
| M0-4 Trace 结构与单入口 | **ACCEPTANCE** | 实现 `e639f57`（79 tests，`docs/REVIEW.md` :886）；④ 标定证据通过（`docs/REVIEW.md` :918）：`experiments/m0-calib/task3`（36 records，`trace_sha256=b0bbeb9939b075dedc2f36645f04669c0bda7820cba610382207856886de9639`）、`experiments/m0-calib/rest`（121 records，`45e7d05d1497e81c0e140cc9618844c4753317bcb6687472682006ed5f063fba`），`frozen.json` 入库于 `68515d3`；trace 按 ADR-0009 **不入库**（约 7.4MB），clone 后只能验 frozen 自洽、不能重算 trace；**⑥ 首冒烟仍挂 M1-1**；PC-015 单入口 `scripts/run_trace.py` |
| M0-5a 指标口径定义 | **DONE** | `f687764`（`053183f` 后复审）；`docs/REVIEW.md` :366、:449、:476；文件 `docs/EXPERIMENTS.md` |
| M0-5b 评估器骨架实现 | **DONE** | `c96bc48`；`docs/REVIEW.md:1035`（0/0/**6**，MINOR 转 TASKS §4.2） |
| M0-7 架构文档 + ADR | **DONE** | `7e83ba9`；`docs/REVIEW.md:1007`（0/0/**4**，其中 ② = B/C/D 组前置：trace 入口要接 `register_all()`）；产出 `docs/DESIGN.md`、`docs/DECISIONS.md` | `docs/DESIGN.md`、`docs/DECISIONS.md`（ADR-0009 等已由 Dev 落） |
| M0-2 DSH spike（可选，不阻塞 M1） | **TODO** | 验收见 TASKS M0-2 ①–⑥（¥20 内、单价按实测 $0.0941） |
| M1-0 M1 前置项（frozen 字段语义与可审计性） | **DONE**（`fc3b0de` 复审 0/0/**2**，`docs/REVIEW.md:1065`） | 来源 `docs/REVIEW.md` :918 的 1 MAJOR + 4 MINOR，加 Chief 追加 2 条（argv 落 frozen、汇率/上限出脚本常量）；验收见 TASKS M1-0 ①–⑦；① 的关闭判定在 Reviewer |
| M0-8 M0 收口报告 | **DEVELOPING（Chief 唯一负责人）** | 输入即本附录。**`docs/STARTUP_REPORT.md` 的处置（Chief 2026-11-24）**：在 M0-8 定稿时并入正式报告、原文件标 `SUPERSEDED`，不留两份事实（PM 不自行改动该文件） |

### A.2 计划审查的结论与闭合情况

审查产物：`docs/reviews/{Dev,Evaluator,PM,Reviewer}.md`（对 `docs/DEVELOPMENT_PLAN.md` 542 行 @`9e2b11b` 的一次性审查）、`docs/reviews/V2-Evaluator.md`（对 V2 的审查）。正式结论以 `docs/REVIEW.md` 为准。

**PLAN-001（对原计划）：不通过（计划阶段）** — 2 BLOCKER / 8 MAJOR / 6 MINOR。

| 项 | 内容 | 现状 | 依据 |
|---|---|---|---|
| B1 | 114/40/50 三套分母；冒烟与「50 冻结」不是同一批任务 | **已关** | PC-003 APPROVED；`retail50` FROZEN + sha256 + 显式 `--task-ids`；TASKS M0-6 DONE |
| B2 | 「离线复算差异 ≤0」不可达（judge 可翻转） | **已关** | PC-009 APPROVED（三层 / 三档）；V2 §4.4；TASKS M1-3 |
| M1 | 指标与官方字段不对齐（DB/COMMUNICATE/pass^k/分母） | **已关** | PC-012 + M0-5a DONE（`f687764`）；V2 §4.3/§8.3 |
| M2 | 金标泄漏只有禁令、无技术措施 | **未关**（设计已写，实测证据未出） | V2 §6.4 硬约束（Agent 侧不可读 `data/`、工具白名单入 trace）；实测归 M3 开工前 / M0-2 |
| M3 | 工具执行归属未定 | **设计层已关，实测待 M0-2** | **ADR-0011**（业务工具由 Orchestrator 独占执行、Adapter 只产消息）+ `docs/DESIGN.md §5.11`；go/no-go 实测仍归 TASKS M0-2 ③ |
| M4 | 自定义 Agent 接入缺启动路径 | **已关** | M0-3b DONE（注册入口 `d919d5f`） |
| M5 | 「提升 5pp」n=50 不可判定 | **已关** | PC-006 APPROVED（主结论改配对 Bootstrap CI） |
| M6 | 三个过程指标无定义来源 | **部分**（口径已限为诊断；rubric 未定） | **ADR-0013**（指标层只读 trace、复用官方判定函数，不复制也不整管线调用）；过程指标只诊断；Q7 结论待 Evaluator（不阻塞 M0，硬时点 M1-3 前） |
| M7 | 预算按 600 条报批明显不足 | **部分** | PC-004 口径 APPROVED、金额 **DRAFT 待批**；R12 实测 2.1× |
| M8 | `docs/STARTUP_REPORT.md:28` 事实错误 | **已关** | `f6761c5` 修正（6/8/11/13/14 属官方 train，不属 test） |
| m1 | 默认冒烟 5 条含 issue task 4 | **已关** | Smoke 改为显式 `3 46 67 76 99` |
| m2 | manifest `source` 指 /tmp 与另一工作区 | **已关** | QA Q13 ① RESOLVED（`8138257`） |
| m3 | 两套 PROVISIONAL 划分并存 | **已关** | retail50 FROZEN、official40 `BACKUP-ALTERNATIVE`；`verify_splits.py` 校验 status 必须匹配 |
| m4 | `docs/REVIEW.md` 所有权冲突 | **已关** | `227e75d`：M0-8 单一负责人，REVIEW.md 只由 Reviewer 写 |
| m5 | Latency 只能按 simulation `duration` 报 | **已关** | PC-012（avg+P50+P90；P95 仅 n≥100） |
| m6 | custom/released 的 User Simulator 默认不同等命令陷阱 | **已关** | V2 §8.2 强制显式 `--user-llm`；§4.2 命令模板 |

**V2 审查链**（`docs/DEVELOPMENT_PLAN_V2.md`）：V2-Evaluator 判 3 BLOCKER + 5 MAJOR → PLAN-002 / PLAN-003 / PLAN-004 逐轮复核 → PLAN-004 补充节**通过**；残留 5 MINOR 已修（`5993180`）。`docs/REVIEW.md` :173/:208/:309/:436/:485。

**M0-4 ④ 复核新增**：1 MAJOR + 4 MINOR（`docs/REVIEW.md` :918）→ 全部转为 **TASKS M1-0**，其中 EXPERIMENTS 的更正注记归 Evaluator。

**M0-7 产出的 ADR 与上文闭合项的对应**（`docs/DECISIONS.md`，M0-7 @`7e83ba9`，Reviewer 未出结论）：

| ADR | 内容 | 闭合/关联的审查项 |
|---|---|---|
| ADR-0007 | 写 trace 唯一入口 `scripts/run_trace.py`（in-process 直调 `run_simulation`） | M0-4 复审 MAJOR-2（`judge_call`/token 丢失）；PC-015、**PC-016（§4.2 模板去 `tau2 run`）** |
| ADR-0008 | judge 换 GLM-5 用运行时覆盖、不打文件 patch | M0-3b BLOCKER（工作树脏导致 `ensure_locked` 拒跑）；PC-014 |
| ADR-0009 | 实验产物只入库 `frozen.json`，trace 不入库 | M0-4 ④ 证据边界（clone 后只能验 frozen 自洽） |
| ADR-0010 | 汇率/预算上限/run 参数外部化；`is_upstream_default` 三处同义 | M1-0 ①⑦（M0-4 ④ 复核 MAJOR + MINOR 1/2/3/4） |
| ADR-0011 | 业务工具由 Orchestrator 独占执行，Adapter 只产消息 | **PLAN-001 MAJOR 3**（工具执行归属未定）——设计层关闭，实测仍归 M0-2 ③ |
| ADR-0012 | M0 不实现 DSH Adapter，M1 只用原生 Runtime；DSH 相关标「待验证假设」 | PLAN-001「未验证」节（DSH 能力无 spike）；M0-2 范围收敛 |
| ADR-0013 | 指标层只读 trace、复用官方判定函数，不复制也不整管线调用 | PLAN-001 MAJOR 1/M6（指标定义与官方对齐、过程指标来源） |

### A.3 仍未决的条目与负责人

| 项 | 内容 | 负责人 | 阻塞性 |
|---|---|---|---|
| QA Q7 | 消融（B0–B4/C0–C2/D0–D3）是否必进最终报告 | 用户/Chief | 不阻塞 M0；决定 M1 之后选哪一档预算（中/大） |
| QA Q8 | `docs/reviews/` 归属与生命周期（建议一次性产物，Chief 汇总后归档） | Chief | 不阻塞 M0 |
| PC-004 金额 | M1 预算报批件：三档数字已在 `docs/EXPERIMENTS.md:305-311`（单阶段 M1 = A 组 150 条 $18.4 ≈ ¥133；四组全量 600 条 $73.5 ≈ ¥533；跨阶段三档见 A.4），**待用户选定档位并批准**；未批不得跑 M1-2 | 用户 | **阻塞 M1-2** |
| M0-2 | 可选（DSH spike） | Dev | 不阻塞 M1 |
| R15 | 缓存键粒度（Tier②） | Dev（实现）/ Evaluator（口径） | M1-3 前必修 |
| R16 | `uv.lock` registry 来自阿里云镜像 | Dev | 待办，不阻塞 |
| R1–R12 | 仍 OPEN（R8 MITIGATING；预算相关见 R12） | 见 RISKS 表 | 随里程碑跟踪 |
| QA Q14 | M0-3b ⑥ 真实落盘降级 | Dev + Evaluator | 由 M1-1 首冒烟关闭 |
| 未提交改动 | 无（工作树干净，记录时 HEAD `a2f74df`；`docs/REVIEW.md` 的 Reviewer 续写已叫停，不计入） | — | — |

### A.4 阶段预算与三档数字的出处

- **M1 预算 = A 组单阶段**（`docs/EXPERIMENTS.md §3`，Evaluator `398b633` + `4309ecc` + `3026d20`）：
  - A 组 50 × 3 trials = **150 条 = $14.1 → ×1.3 = $18.4（≈¥133）**；M2(B)/M3(C)/M4(D) 各同额。
  - **四组全量（M1–M4 累计）** 600 条 = $56.5 → ×1.3 = **$73.5 ≈ ¥533**；是完整四组对比的钱，**不是 M1 的**。
  - 跨阶段三档：中 1,200 条 $112.9→$146.8（≈¥1,064）；大 2,400 $225.8→$293.6（≈¥2,129）；大+D 迭代 3,000 $282.3→$367.0（≈¥2,661）。消融 12 配置 = B0–B4(5) + C0–C2(3) + D0–D3(4)，横跨 B/C/D，D 迭代属 M4。
- 单价：实测 mean **$0.0941/任务**（n=5，`experiments/m0-calib/`，QA Q15）；`configs/pricing.yaml` v2026-11-24.1（$1.00 in / $3.20 out per 1M，`file_sha256=6b0cdb5c…`）；汇率 **7.25 CNY/USD**（`configs/fx.yaml`，ADR-0010）。
- 换算自检：150 × 0.0941 = $14.1，×1.3 = $18.4，×7.25 = ¥133.4 ≈ ¥133；600 × 0.0941 = $56.46 ≈ $56.5，×1.3 = $73.4 ≈ $73.5，×7.25 = **532.875 ≈ ¥533**。
- 该节脚注：per successful task `$0.1176` 只作上限参考，**不得进预算公式**；不含重试、communicate judge、人工标注、网关失败重跑。
- 与 `docs/DESIGN.md §5.12.1` 锚点 $0.035/任务 的对照：实测为其 **2.69 倍**（原因见 EXPERIMENTS §4）。
- 约束：PM 不另算；报批金额只在用户批准的报批件里出现；未批不得支出。

## 2026-11-24 任务板推进：M0-5b/M1-0 进 REVIEW、M0-4 进 ACCEPTANCE、M0-7 开工（PM）

- 依据：Chief 2026-11-24。
- TASKS：**M0-5b → REVIEW**（`c96bc48`）；**M1-0 → REVIEW**（`af0974b`，① 语义统一的关闭判定在 Reviewer）；**M0-4 → ACCEPTANCE**（④ 已通过、⑥ 明确挂 M1-1）；**M0-7 → IN PROGRESS**（Dev 已开工）。
- 待 Reviewer 给出 M0-5b 与 M1-0 结论；M0-8 提纲等 Chief 给，**在此之前不动 `docs/STARTUP_REPORT.md`**。

## 2026-11-24 阶段预算口径互核（PM × Evaluator）

- 冲突起因：ADR-0012 影响段「M1 预算按 A/B 两组算」vs `docs/EXPERIMENTS.md` 原「M1 预算」表按 A/B/C/D 600 条算 $56.5/$73.5。
- 结论：计划是分阶段的（M1=A、M2=B、M3=C、M4=D），**M1 = A 组 150 条 = $14.1 → ×1.3 = $18.4（≈¥133）**；四组全量 600 条 = $56.5 → $73.5（≈¥532）另列。
- 落地：PM 改 PC-004「阶段预算」与 TASKS M1-2（`00a3d79`）；Evaluator 改 EXPERIMENTS `398b633` + `4309ecc`（7 列含「所属里程碑」，单阶段四行 $18.4、四组全量标「跨阶段，不是单阶段」）。
- PM 逐项核对通过：数字（14.1/18.4/133、56.5/73.5/532）、措辞（「四组全量」「跨阶段」）、汇率 7.25 一致。
- 残留：ADR-0012 影响段那句话仍写 A/B 两组，归 Dev 改；已记入 PC-004 并报 Chief。

## 2026-11-24 阶段预算口径三处对齐完成（PM / Evaluator / Dev）

- ADR-0012 影响段已由 Dev 改为「M1 只按 A 组算」（`63509ea`），PM 核对原文：M1 = 50×3 = 150 条 ≈ $18.4 ≈ ¥133、M2/M3/M4 各同额、四组全量 600 条 ≈ $73.5 ≈ ¥532 属完整对比，与本文件 PC-004「阶段预算」及 `docs/EXPERIMENTS.md §3`（Evaluator `398b633` + `4309ecc`）三处数字一致。
- 至此「M1 预算」不再有 600 条的误读；PC-004 里的「残留冲突」标记已关闭。

## 2026-11-24 人民币数字统一为 ¥533（PM 同步）

- Evaluator `3026d20`：`docs/EXPERIMENTS.md` 的 :277 汇率行「M1 三档预算」改称「**跨阶段（四组累计）三档**预算」并补「不是 M1 单阶段预算」；:311/:316 的四组全量由「≈¥532」改为 **≈¥533**（73.5 × 7.25 = 532.875，原值系截断）。
- PM 已同步：PC-004「阶段预算」表与 A.4 全部改 ¥533；A.4 重写为阶段口径（M1 = A 组 150 条 $18.4 ≈¥133，四组全量 600 条 $73.5 ≈¥533，跨阶段三档 ¥1,064/¥2,129/¥2,661）。
- 说明：本文件 2026-11-24 前几条日志里出现的「≈¥532」为当时数值，**以本条与 A.4 为准**。

## 2026-11-24 人民币口径全仓统一为 ¥533（PM 收尾）

- Dev `2d6c5e8`：`docs/DECISIONS.md:132` ADR-0012 影响段「四组全量 ≈ ¥532」→ **≈ ¥533**。PM 已核对 `sed -n '132p'` 输出含 ¥533。
- PM 同步刷新 PC-004 的「Evaluator 已落地」与「残留冲突已关闭」两段，不再引用旧值；PROGRESS A.4 已是阶段口径。
- 现状：`grep -rn "¥532" docs/ --include=*.md` 只在本文件的历史日志（350–362 行区间）与 PC-004 的更正说明（记录 532.875 计算过程）里出现，**当前口径一律 ¥533**。至此 EXPERIMENTS / DECISIONS / PLAN_CHANGES / PROGRESS 四份文件的人民币数字同源。

## 2026-11-24 附录 A 两处过期信息更正（PM）

- A.3「未提交改动」行：由「`docs/DECISIONS.md`、`docs/DESIGN.md`、`docs/STARTUP_REPORT.md` 有未提交改动」改为据实状态——`git status --porcelain` 现只剩 `docs/REVIEW.md`（Reviewer 在写 M0-5b / M0-7 两段，由 Chief 提交），其余文件均已入库。
- A.1 M0-8 行补 Chief 的处置决定：`docs/STARTUP_REPORT.md` 在 M0-8 定稿时**并入正式报告、原文件标 `SUPERSEDED`**，不留两份事实；PM 不自行改动该文件。

## 2026-11-24 M0 关键路径收口：M0-5b / M0-7 / M1-0 全部 DONE（PM）

- 依据：Chief 转达 Reviewer 结论，`docs/REVIEW.md` 提交于 `0495b8b`。
- **M0-5b DONE**（`docs/REVIEW.md:1035`，`c96bc48`）：0 BLOCKER / 0 MAJOR / 6 MINOR；官方评分函数复用、TSR/pass^k 剔除、成本与 trace 对账、未测指标显式化均达标。
- **M0-7 DONE**（`:1007`，`7e83ba9`）：0/0/4 MINOR；架构图、边界表、Adapter 签名、注册时机、五条不变量与四份 ADR 可核，`file:line` 抽查 23 处全命中，DSH 部分保持假设口吻。
- **M1-0 DONE**（`:1065`，`fc3b0de`）：首审 1 MAJOR → 复审 0/0/2 MINOR（frozen 语义、argv、汇率读 `configs/fx.yaml`、`prompt_sha256` 均已落地；残留 2 条为 user 侧参数契约与 agent 采样参数未进 CLI）。
- **M0 关键路径已收口，剩余 M0-2 可选**（DSH spike，不阻塞 M1）。M0-8 置 **DEVELOPING**（Chief）。
- **12 条 MINOR** 已登记 `docs/TASKS.md §4.2`（终稿 `d8d4783`）：M0-5b 6 条（① 由 **Evaluator** 在 M1 报告前钉死工具成功率分母）、M0-7 4 条（**② = B/C/D 组前置**：`scripts/run_trace.py` 需接入 `retail_lab.agents.register_all()`，否则 `enhanced` factory 找不到）、M1-0 2 条（user 侧 `is_upstream_default` 只比模型；agent 采样参数未进 CLI，M1-2 前决定）。
- 附录 A 的「未提交改动」行改为「无」：`docs/REVIEW.md` 已提交，工作树干净。

## 2026-11-24 21:20 附录 A 再对齐：删去已完工行、按实状态记未提交改动（PM）

- A.3 删除「M0-5b / M0-7 / M1-0 未完工」行：三者已 DONE（`docs/REVIEW.md` `0495b8b`），留着会与 A.1 / TASKS 自相矛盾。
- A.3「未提交改动」改为：PM 文件全部入库（HEAD `205a7f4`）；`git status --porcelain` 现有 `docs/REVIEW.md` 未提交改动——Reviewer 正在按 M1-0 `fc3b0de` 后的状态改写 M0-5b/M0-7 复核结论（0/0/5→0/0/6、0/0/3→0/0/4），提交后 TASKS §4.2 的 MINOR 条数与证据行号需再同步一次。
- A.3 PC-004 金额行的 EXPERIMENTS 指针由 `:303-308` 改为 `:305-311`（Evaluator `4309ecc` 后表移到 7 列、起点 305），并补 M1 单阶段 $18.4 ≈ ¥133 的口径。
- 依据：`git log --oneline -3` = `205a7f4` / `2d8c115` / `0495b8b`；`git status --porcelain` = `M docs/REVIEW.md`；`grep -n "所属里程碑\|四组全量" docs/EXPERIMENTS.md` = 305/307–311。

## 2026-11-24 Reviewer 三段复核终稿（`d8d4783`）：MINOR 数改为 12 条（PM）

- Reviewer 重写终稿，MINOR 数变化：**M0-5b 6 条**（原 5）、**M0-7 4 条**（原 3）、**M1-0 2 条**（原 0，新增 user 侧 `is_upstream_default` 只比模型不比参数、agent 采样参数未进 CLI），合计 **12 条**，全部不阻塞 M0-8。
- TASKS §4.2 整表重写为 12 条，带负责人与时点：M0-5b ① 归 Evaluator（M1 报告前钉死工具成功率分母）、M0-7 ② = B/C/D 组前置（trace 入口接 `register_all()`，最迟 M2-1）、M1-0 ② 归 Dev（M1-2 前决定是否补 CLI）。
- 三个 DONE 行的证据行号改为终稿位置：M0-5b `docs/REVIEW.md:1035`、M0-7 `:1007`、M1-0 `:1065`；MINOR 数同步（6 / 4 / 2）。附录 A.1 一并更新。

## 2026-11-24 M1 任务板草稿排入 TASKS（PM，不执行）

- 依据：Chief 2026-11-24；材料来自 PC-004「阶段预算」、`docs/EXPERIMENTS.md §3` 与 `:332`（M1-1 方案，Evaluator 已出，未执行未花钱）。
- TASKS §4 重排为 **草稿（DRAFT），待用户批准预算后生效**：4.0 预算拆分 → 4.1 M1-0…M1-5 任务板 → 4.2 M0 复核遗留 12 条 MINOR（原 4.1 顺延）。
- **预算拆分**：M1-1 首冒烟 5 条（预估 $0.61，硬上限 ¥10）→ M1-2 A 组 150 条 **$18.4（≈¥133）** → M1-3 离线复算（①② 零成本；③ judge 重评当时待报价，现已到 ≈$0.216/上限 $0.54）→ M1-4 汇总报告（零成本，须按 group 过滤 calibration）→ M1-5 审核验收。
- **已标出的预算缺口**：EXPERIMENTS §3 的单阶段 $18.4 只含 150 条全量，**不含 5 条冒烟、不含 M1-3③ judge 重评**；当时报批口径定为 **M1 合计 ≤$20（≈¥143）**（③ 待报价）——**该数已被 ③ 报价取代，现口径为 ≤$21（≈¥152），见附录 B.6**。
- 纪律：只排任务不执行；未获用户批准不得开跑；M1-1 成本超 ¥10 立即停并报 Chief。

## 2026-11-24 4 条 M0 复核 MINOR 关闭（PM 记录）

- `28c675a`：工具执行成功率分母钉死为 `executed_ok / executed`、`rejected` 单列 → §4.2 #1 CLOSED（DESIGN:631 / EXPERIMENTS:105 / metrics.py:372 三处一致）。
- `c40f64c`：`scripts/metrics.py` 入口先 `validate_trace` 并守 run 作用域（#3 CLOSED，实测 4 条 reward 的 `task_id` 改 `999` → rc=1 报 `E-V2 trace_sha256 重算不符`）；越界/重复 reward 不再静默丢弃（#4 CLOSED）；ADR-0011 补 `orchestrator.py:339 → environment.py:483 → :158` 中间跳（#7 CLOSED）。
- 其余 **8 条 OPEN** 进 M1（不是 9 条：12 − 4 = 8）。#5（测试注释）虽随 `c40f64c` 提交，PM 未逐行核对断言，标 OPEN 待 Reviewer 抽查。
- PROGRESS A.3「未提交改动」改为「无（工作树干净，HEAD `c40f64c`）」。

## 2026-11-24 #5 关闭：遗留 MINOR 现为 CLOSED 5 / OPEN 7（PM）

- M0-5b ⑤ 关闭（`c40f64c`）：`tests/test_metrics.py:214-215` 注释已改为「任务 a 的 2 个 trial 一成一败 → pass_hat_1 = 0.5，且它是 macro 里唯一的任务；任务 b 全被 infra 剔除、不进 macro。若把 b 当失败补一个 0 进 macro，就会变成 0.25」，与断言 `tsr == 0.5`、`excluded_tasks == ["b"]` 一致；原文由 Chief 核对。
- 遗留 MINOR 统计改为 **CLOSED 5 / OPEN 7**（#2 #6 #8 #9 #10 #11 #12 仍 OPEN）；其中 #8 是 B/C/D 组前置（最迟 M2-1）、#12 需在 M1-2 前决定、#11 随 M1-1。
- A.3「未提交改动」的 HEAD 更新为 `35977d9`（实际最新提交）。

## 附录 B · M0-8 收口报告提纲（草稿，供 Chief 定稿；PM 维护）

> 来源：Chief 2026-11-24 21:26 指示「M0-8 提纲你照我给的 8 节写，正文事实以 Git 为准」。
> **「8 节」出处已定（Chief 2026-11-24）**：就按 `docs/STARTUP_REPORT.md` 的八节对齐、不重排——核心顺序「结论 / 上游事实 / BLOCKER 对账 / 计划结构 / M0 状态 / 成本 / 已拍板 / 证据」。分工：M0-8 负责人是 Chief。本附件只给**提纲 + 事实指针 + 逐节必须刷新的过期点**，不写结论、不代写他人技术判断；`docs/STARTUP_REPORT.md` 不由 PM 改动（定稿后由 Chief 标 `SUPERSEDED`，不留两份事实）。基准版本：HEAD `a2f74df`（有更新时以最新 commit 为准）。
> 分工：M0-8 负责人是 Chief。本附件只给**提纲 + 事实指针 + 逐节必须刷新的过期点**，不写结论、不代写他人技术判断；`docs/STARTUP_REPORT.md` 不由 PM 改动（定稿后由 Chief 标 `SUPERSEDED`，不留两份事实）。
> 基准版本：HEAD `a2f74df`，工作树干净；行号一律以该 commit 为准。

### B.0 一句话定位

M0-8 报告与 v2 启动报告不是同一篇东西：v2 回答「这份计划能不能开工」，M0-8 回答「M0 到底交付了什么、计划阶段的问题关了几条、M1 还差什么才允许花钱」。因此**第一节结论、第五节状态、第六节成本必须重写；第二、三、四节是「保留结构 + 逐行翻新状态」；第七、八节是增量**。

### B.1 第 1 节 结论

- 定位：一段总判断 + 三条共识 + 一句「M1 未授权」。
- 必含事实：
  - M0 关键路径已收口：M0-1 / M0-3a / M0-3b / M0-5a / M0-5b / M0-6 / M0-7 / M1-0 **DONE**；M0-4 **ACCEPTANCE**（⑥ 首冒烟挂 M1-1）；M0-2 **NO-GO / 后置**（不阻塞 M1，需用户追认）。
  - 出口条件（`docs/TASKS.md §3`）逐条对账：条件 1 满足（**M0-2 已由 Chief 裁决 NO-GO / 后置**，不进 M1、C/D 组方案前最迟 M2-1 由用户重新决定，**需用户追认**）；条件 2 满足（`docs/REVIEW.md` 全部 PASS，0 BLOCKER）；条件 3 满足（**Q8 已 CLOSED**；**Q7 判词：不阻塞 M0，负责人 Evaluator，硬时点 M1-3 前**）；条件 4 满足（R1–R16 状态已更新，PC-004 金额 DRAFT、待用户选档批准）；条件 5 待用（M0 收口报告即本篇）。
- 必须刷新：v2 的「方向通过，计划阶段不通过」是**计划阶段判词**，不能原样当 M0 结论用；v2「M1 预算暂不批」要改成「M1 口径已定、金额待用户选档批准」。
- 事实来源：`docs/TASKS.md`（看板 + §3）、`docs/REVIEW.md`、`docs/PROGRESS.md` 附录 A。

### B.2 第 2 节 已核实的上游事实

- 定位：保留 v2 的表格结构（事实 / 实测 / 计划原写法 / 影响），只更新条目与「影响」列。
- 可直接沿用（未变）：Retail 114 题；官方 train 74 / test 40 严格不相交；`task_subsets/retail_50.json` n=50、sha256 `dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be`、stratified seed 42；与官方 train 重叠 28、与 test 重叠 22；`frame_digest = sha256("\n".join(task_ids))`（`src/tau2/task_subsets/schema.py:23-25`，值 `f05763b3…a88213`，`tau2 tasks verify --name retail_50` exit 0）。
- 必须修正的三条：
  1. **judge**：v2 写上游默认 `gpt-5.4-mini-2026-03-17`。本实验改用 GLM-5 **运行时覆盖**（PC-014，注入 `tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS(_ARGS)`），不 patch 文件、门禁不放宽；`frozen.json` 记生效值 + `is_upstream_default=false` + 注入点。**v2 里的「patch sha256」表述已作废**，不许再写。
  2. **reward_basis**：114 题中 112 条含 `NL_ASSERTION`（判定走 LLM，不是纯确定性），2 条仅 DB；`COMMUNICATE` 出现 0 次 → 一次不调用、cost=0、`communicate_checks=null`，报告不报 Communication。
  3. **冒烟命令**：`--benchmark none --task-ids 3 46 67 76 99`（空格，`nargs="+"`）；`--benchmark text` 只能跑完整冻结集（`--task-ids` 会报 "outside the frozen subset"，`src/tau2/runner/presets.py:288-294`）；`--num-tasks` 是前缀切片、随加载路径漂移，禁用。
- 建议新增一行：`--benchmark text` 不给 domain/language 会展开成 **6 语言 × 3 domain = 18 cell / 900 槽位**（`data/tau2/benchmarks/text.json` cells=18，`presets.py:62-64`），v2 原写 450 已于 `1e2267a` 修正。

### B.3 第 3 节 四个 BLOCKER

- 每条固定四段：事实 → 关闭标准 → 现状（关闭 / 部分 / 未关）→ 证据指针。
- **P0-1 唯一冻结口径与数据划分：已关闭。** 证据 `data/splits/retail50/`（status=FROZEN，frozen=true，generated_at 2026-11-24T11:05:16Z）、`docs/REVIEW.md:112`（M0-6）、PC-003/PC-007。计数口径写死：test 50 / dev 30 / regression 16 / holdout 18 / smoke 5（smoke ⊂ dev），并集 114，除 dev∩smoke=5 外两两不交；official40 = BACKUP-ALTERNATIVE。
- **P0-3 指标口径：已关闭。** 证据 `docs/REVIEW.md:366`（M0-5a，0/0/0，`f687764`）、`docs/EXPERIMENTS.md`。关键约定保留：TSR = 官方 `pass_hat_1`（任务级 macro）；单臂 Wilson / 单臂 pass^k 任务级非配对 Bootstrap / Δ 任务级配对 Bootstrap（10k，seed=20261124）不得混用；`INFRASTRUCTURE_ERROR` 剔分母单列；DB 复算用金标 actions 回放 + `set_state`；`pass_hat_k` 绑 trials≥3，trial<3 记 N/A 不写 0。
- **P0-2 工具执行归属：设计层已关闭、实测后置（不阻塞 M1）。** 设计层由 ADR-0011 关闭（`docs/DECISIONS.md`；中间跳以 `orchestrator.py:339 → environment.py:483 → :158` 为准，`c40f64c` 补）；实测 go/no-go 挂 **M0-2**，Chief 2026-11-24 裁决 **NO-GO / 后置**——不进 M1，C/D 组方案前（最迟 M2-1）由用户重新决定，预算仍限 ¥20 内；该裁决**需用户追认**。报告只能写「设计层已定、实测未验证」。
- **P0-4 可复现：部分关闭。** 已落：judge 三元组 + `prompt_sha256` 进 `frozen.json`（PC-014 + M1-0 ①/⑥/⑦，`fc3b0de`）、`argv` 原样入库、汇率/上限出脚本常量进 `configs/`、`fx_cny_per_usd: 7.25`。未落：M1-3 三档复算（①② 零成本，③ judge 重评未报价）、Tier② 缓存键粒度 **R15 必须先修**；DSH profile 硬约束（Agent 侧进程级不可读 `data/`、工具白名单写入 trace）已写进 V2 §6.4，作为 P0-4 关闭条件。

### B.4 第 4 节 计划结构问题

- 定位：12 行表原样保留，只改「状态」列；另加一句「新增变更 PC-012…PC-016 与 ADR-0007…0013 的归属」。
- 已关（APPROVED + 落地）：#1 双负责人（PC-002）、#2 依赖环（PC-001）、#3 M0-2 付费（PC-005）、#6 5pp（PC-006）、#7 Dev 独占关键路径（已在看板解决）、#8 Test 口径（PC-003/PC-007）、#9 模型与 judge（PC-008 + PC-014）、#10 离线复算（PC-009）、#11 成本分账（PC-010）、#12 保留原计划（PC-011）。
- 部分：#4 成本口径 —— 口径 APPROVED（PC-004「阶段预算」：**M1 = 仅 A 组 150 条 = $18.4 ≈ ¥133**，M2/M3/M4 各同额，四组全量 600 条 $73.5 ≈ ¥533 属跨阶段），**金额仍 DRAFT、待用户选档批准**。
- 未关：#5 gate —— G0 条件已实质满足（待用户签收）；G1 未满足（缺 M0-2 go/no-go、缺用户批预算；5 任务标定已完成）；G2 属 M1 出口，尚未开始。
- 引用建议：ADR 与审查闭合的对照表**不要重写**，直接引用 `docs/PROGRESS.md` 附录 A.2（ADR-0007→M0-4 MAJOR-2/PC-015/016；0008→PC-014；0009→trace 不入库；0010→M1-0 ①⑦；0011→MAJOR 3 设计层关闭；0012→DSH 假设；0013→metrics 只读 trace）。

### B.5 第 5 节 M0 状态与顺序

- 定位：v2 这张表已完全过期（M0-1「2 条 MAJOR 待清」、M0-4「开发中」、M0-3b/5b/7「待做」）。**不要逐行手改**，改为「状态表见 `docs/PROGRESS.md` 附录 A.1」+ 一张 6 行摘要表（任务 / 状态 / 证据）。
- 摘要行（以 HEAD `a2f74df` 为准）：M0-3a DONE `c55b4ef`+`3d29547`；M0-1 DONE `3d29547`（REVIEW:417/507）；M0-3b DONE `d919d5f`（REVIEW:819，23 passed）；M0-6 DONE（REVIEW:112）；M0-5a DONE `f687764`（REVIEW:366）；M0-4 ACCEPTANCE `e639f57` + ④（REVIEW:918），⑥→M1-1；M0-5b DONE `c96bc48`（REVIEW:1035，0/0/6）；M0-7 DONE `7e83ba9`（REVIEW:1007，0/0/4）；M1-0 DONE `fc3b0de`（REVIEW:1065，复审 0/0/2）；M0-2 TODO（可选）；M0-8 本报告。
- 顺序图需改两处：M1-0 插入 M0-3b 之后（frozen 语义修正，M1 前置）；M0-2 明确「后置到 M1 期间，不占关键路径」。
- 一句必须写进去的流程事实：`trace.jsonl` 不入库（ADR-0009，约 7.4MB），clone 后只能验 `frozen.json` 自洽、不能重算 trace —— M1 报告引用标定数据时要写明这一点。

### B.6 第 6 节 成本

- 定位：v2 的第六节是「预估」，M0-8 要改成「实测 + 待批」两段。
- 实测（**Evaluator 账单口径，2026-11-24**）：M0 实验侧累计 **≈¥4.9（上限 ¥4.95）**，其中可机械复算 **¥3.41**。算式（汇率 7.25，`configs/fx.yaml`）：5 条标定 $0.4704 → **¥3.410**（逐条复算 agent $0.39652 + user_sim $0.05583 + judge $0.01801，`experiments/m0-calib/*/trace.jsonl`）；2 次失败 task3 run **¥1.533**（trace 已删、token 不可复算，按同任务成功 run $0.1057/次取上限 2 × 0.1057 = $0.2114）；2 次真实 judge smoke **¥0.008**（$0.000593 + $0.0005418，`docs/M0-UPSTREAM.md:528`）。合计 $0.6829 × 7.25 = **¥4.951**。单任务 mean **$0.0941** / p50 $0.1029 / p90 $0.1064；judge 调用 4 次。**计划估算 $0.0445 已被实测取代（2.1×）**，两者关系要写清（R12）。
- 口径注记：Chief 记录约 ¥5.5 可作**保守上界**；按 Evaluator 账单口径为 **≈¥4.9（上界 ¥4.95）**，报告以 ¥4.9 为准并注明失败 run 成本记「未测（trace 已删）」。
- 待批（定稿口径，2026-11-24）：**M1 报批 ≤ $21（≈¥152）= A 组全量 $18.4（¥133）+ 冒烟 5 条 ≤$1.4（¥10 硬顶）+ judge 重评 ≤$0.54（¥3.92）**。依据：$18.4 = 150 条 × $0.1223（EXPERIMENTS §3 单阶段 M1）；③ 报价见 `docs/EXPERIMENTS.md:141`（Evaluator `3788d4f`，实付 ≈$0.216、保守上限 ≈$0.54，¥1.57 / ¥3.92）。③ 若超 $0.54 须重新报批。不得只报 $18.4。四组全量 $73.5 ≈ ¥533；跨阶段三档 ¥1,064 / ¥2,129 / ¥2,661。
- 口径要素：单价 `configs/pricing.yaml` v2026-11-24.1（版本号冻结进 `frozen.json`）；汇率 `fx_cny_per_usd: 7.25` 写死在 `configs/`；per-success $0.1176 只作上限参考（勿与 TSR 混读）；实验消耗与团队消耗分开记，团队侧不可测标 N/A。
- 欠：per-success 的分母口径随 M1-4 定（M1-3③ 报价已到，见上）。

### B.7 第 7 节 已拍板决定

- 保留 v2 的 D1–D5，并追加（均为用户/Chief 已拍板，日期 2026-11-24）：Test = retail50 n=50 FROZEN、official40 = BACKUP-ALTERNATIVE；模型后端 GLM-5 网关（`127.0.0.1:8787` / `zai.glm-5` / `us-west-2`）三处通用；5pp 降方向性 + 主结论 = 效应量 + 任务级配对 Bootstrap CI（10k，seed 20261124）+ 下界>0；统计口径（不报 DB Accuracy 单列、不报 COMMUNICATE、pass^k 用官方 `pass_hat_k` 绑 trials≥3）；成本分账；M1 = 仅 A 组阶段预算；judge 改运行时覆盖（PC-014）；trace 单入口 `scripts/run_trace.py`（PC-015/016，禁 `tau2 run --benchmark text` 直接产 trace）。
- 纪律：**Q7 结论未出，但已定性**——「不阻塞 M0，负责人 Evaluator，硬时点 M1-3 前」，不得混进「已拍板」；**Q8 已 CLOSED**（reviews/ 一次性产物）；PC-004 金额是 DRAFT，写法必须是「已定口径、待选档批准」。

### B.8 第 8 节 证据

- 定位：可复核清单，不要罗列观点。
- 必含：① commit 表（`bc3134d` 划分 / `8138257` smoke status / `e639f57` M0-4 / `c96bc48` M0-5b / `7e83ba9` M0-7 / `fc3b0de` M1-0 / `768f3d8` 上游锁定）；② `docs/REVIEW.md` 行号表（:112 / :366 / :417 / :507 / :819 / :886 / :918 / :1007 / :1035 / :1065 / :1093）；③ 划分 sha 前缀（test f12fcb92 / dev 9681a700 / regression def5df78 / holdout 7d510ec2 / smoke ec1fc9aa）与 tasks/split/retail_50 三份全值（PC-003 有）；④ `verify_splits.py` 期望输出（`retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes (0 overlapping pairs) smoke⊂dev=yes`）；⑤ 标定 trace（`b0bbeb99…` 36 records / `45e7d05d…` 121 records，不入库）；⑥ 900 槽位 dry-run 输出；⑦ 上游 commit `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`。
- 格式建议：每条给「命令 + 关键输出 + 文件路径」，未跑的一律标「未测」。

### B.9 原缺口清单（4 条）——Chief 2026-11-24 已逐条定，仅剩「需用户追认」2 项

| # | 事项 | Chief 裁决（2026-11-24） | 状态 |
|---|---|---|---|
| 1 | 「8 节」的出处 | 按 `docs/STARTUP_REPORT.md` 八节对齐、**不重排**；核心顺序「结论 / 上游事实 / BLOCKER 对账 / 计划结构 / M0 状态 / 成本 / 已拍板 / 证据」 | **DONE**（B 表头已改） |
| 2 | Q7（消融范围）/ Q8（reviews/ 生命周期） | Q7 判词「**不阻塞 M0**，负责人 Evaluator，硬时点 **M1-3 前**」；Q8 **CLOSED**（四份审查已入库、汇总进 `docs/REVIEW.md`，目录作一次性产物） | **DONE**（QA Q7/Q8、B.1、B.7 已同步） |
| 3 | M0-2 后置 | **NO-GO（暂缓）**：不进 M1；**C/D 组方案前（最迟 M2-1）由用户重新决定**，预算仍限 ¥20 内；**不是取消，是后置**。这是 **Chief 裁决，需用户追认** | **待用户追认**（TASKS M0-2 已按此写） |
| 4 | M1-3③ judge 重评报价 | 报价已到（Evaluator `3788d4f`，`docs/EXPERIMENTS.md:141`）：实付 ≈$0.216（≈¥1.57）、保守上限 ≈$0.54（≈¥3.92）；M1 报批口径随之定为 **≤$21（≈¥152）**，见 B.6 | **DONE**（B.6 已改） |

**定稿前仍需的 1 件事**：① 用户对 M0-2「NO-GO / 后置」追认。M0 累计账单口径按 B.6 的「≈¥5.5 含零散调用」上界写，若 Evaluator 记 ¥4.7 写法不变。

## 2026-11-24 附录 B 落实 Chief 四条裁决（PM）

- **八节出处**：确认按 `docs/STARTUP_REPORT.md` 八节对齐、不重排（B 表头改定，B.9 #1 DONE）。
- **Q7 / Q8**：Q7 判词定为「不阻塞 M0，负责人 Evaluator，硬时点 M1-3 前」；Q8 → **CLOSED**。`docs/QA.md` 两处、附录 B.1（出口条件 3 改为满足）、B.7 纪律句同步。
- **M0-2 后置**：Chief 裁决 **NO-GO（暂缓）**——不进 M1、C/D 组方案前（最迟 M2-1）由用户重新决定、预算 ¥20 内，**不是取消**；已写入 `docs/TASKS.md` M0-2 状态列、B.1 条件 1、B.3 P0-2、B.9 #3，并标注「Chief 裁决，**需用户追认**」。
- **M1-3③ 报价**：当时数未回来，B.6 按「预估 $0.5–1.0，待确认」写；**后已到（`3788d4f`），现按实付 ≈$0.216 / 上限 $0.54 写，M1 报批 ≤$21**。
- **M0 累计成本**：B.6 改为「**≈¥5.5 / ¥20**」上界写法（标定 ¥3.41 + 此前零散调用），并注明以 Evaluator 账单口径为准、若其记 ¥4.7 则本写法不变。

## 2026-11-24 M1 报批口径定为 ≤$21（PM）

- 依据：Evaluator 报价 `docs/EXPERIMENTS.md:141`（commit `3788d4f`）——M1-2 的 150 条 trace judge 重评实付 ≈**$0.216（≈¥1.57）**、保守上限 ≈**$0.54（≈¥3.92）**。
- 新口径（三处统一）：**M1 报批 ≤ $21（≈¥152）= A 组全量 $18.4（≈¥133）+ 冒烟 5 条 ≤$1.4（¥10 硬顶）+ judge 重评 ≤$0.54（≈¥3.92）**；③ 若超此上限须重新报批。
- 落点：`docs/TASKS.md §4.0` 合计行与「报批口径」段、M1-3 行 ③ 预算；本文件 B.6 待批段；B.9 #4 改 DONE（原「等 Evaluator」）；B.9 定稿前待办由 2 件减为 1 件（仅剩用户追认 M0-2 NO-GO）。
- 同时修正旧记录：M1 任务板草稿那节的「≤$20」标注为已被 ③ 报价取代；B.1 的 M6 行「Q7 仍 OPEN」改为「Q7 结论待 Evaluator（不阻塞 M0，硬时点 M1-3 前）」；B.7 纪律句改为「Q7 结论未出但已定性；Q8 已 CLOSED」。
- 未改：`docs/EXPERIMENTS.md`（Evaluator 所有）、PC-004 的阶段预算拆分数字（$18.4/¥133 不变，③ 仅加在上限内）。

## 2026-11-24 M0 累计成本按 Evaluator 账单定稿（PM）

- Evaluator 账单口径：**≈¥4.9（上限 ¥4.95）**，非 ¥5.5。构成：5 条标定 ¥3.410（$0.4704，逐条可复算）+ 2 次失败 task3 run ¥1.533（trace 已删、按同任务成功 run $0.1057/次取上限）+ 2 次 judge smoke ¥0.008 = ¥4.951。
- 附录 B.6 已改：以 **≈¥4.9** 为准；「约 ¥5.5」保留为**保守上界**注记；失败 run 成本在报告中标「未测（trace 已删）」。
- 失败 run 的日志原在 `/tmp/m0-calib-task3.log`、`/tmp/m0-calib-task3-rerun.log`，**/tmp 非持久**，报告不得引为可复核证据。

## 2026-11-24 用户只批 M1-1（≤¥10），M1-2 与 M0-2 未批（PM）

- **批准（2026-11-24T21:33+08:00，批准人 user）**：**只批 M1-1 首冒烟 5 条，硬上限 ¥10**。依据 `docs/EXPERIMENTS.md:332` 方案（`3 46 67 76 99`，预估 $0.61≈¥4.4），`--budget-cap-cny 10` 由脚本强制，超限即停并报 Chief。
- **未批**：M1-2 A 组 150 条（$18.4≈¥133）仍 DRAFT，**不得开跑**；M0-2 维持 Chief 的 NO-GO / 后置（用户已知悉、暂缓，不是取消）。
- 落档：`docs/TASKS.md §4.1` M1-1 状态 DRAFT → **DEVELOPING**，依赖列标「预算批准 ✅（硬上限 ¥10）」；M1-2 标「预算未批，不得开跑」；`docs/PLAN_CHANGES.md` PC-004 补子项状态（M1-1 APPROVED / M1-2 DRAFT），并在成本表把 M0 已用额度更正为 **≈¥4.9 / ¥20（上限 ¥4.95）**；`docs/QA.md` Q5 补「Chief 裁决 NO-GO / 用户已知悉暂缓」。
- 纪律：`experiments/` 由 Dev 写入（M1-1 正在跑），PM 不碰。

## 2026-11-24 M1-1 命令参数修正：group M1 → A（PM）

- Chief 指令（2026-11-24 21:36）：M1-1 最终命令用 **`--group A`**，其余参数不动（`--task-ids 3 46 67 76 99`、`--num-trials 1`、`--seed 20261124`、`--budget-cap-cny 10`、`--budget-approved-by user`、`--budget-approved-at 2026-11-24T21:33:00+08:00`、`--budget-scope "M1-1 5-task smoke"`），已按用户授权 ¥10 执行。
- 背景核实（PM 读源码）：Chief 报「`--group M1` 不在 `run_meta.group` 枚举（`src/retail_lab/trace.py:245`）」是修正前状态；Dev `06b8b82`（21:35）已把枚举扩为 `{A,B,C,D,M1,M2,M3,M4,dry-run,calibration}`（`trace.py:247-249`），**M1 现已合法**。本次 `--group A` 是与实验组命名对齐的选择，不再是枚举阻塞。
- 连带提醒：Evaluator 若按 Chief 指令把 `docs/EXPERIMENTS.md` M1-1 模板改 `--group A`，属命名统一而非修 bug；两种写法当前都能通过 V3 校验。
- 项目沟通渠道：用户 21:36 明确项目过程消息回本群，Chief 1:1 只留跨项目协调与最终验收。

## 2026-11-24 M1-1 首冒烟完成并通过复核（PM）

- 产物：`experiments/m1-smoke-a/`（入库 `6e07fd5`），Reviewer 独立复核 `docs/REVIEW.md:1124` → **通过 0 BLOCKER / 0 MAJOR / 2 MINOR**，验收①–⑦全过。
- 数字（Reviewer 复算，n=5 单 trial）：TSR=0.8（3/67/76/99=1、46=0）；成本 $0.44698 = **¥3.24**（<¥10 上限）；judge 4 次（task 99 无断言属预期）；无 error/infra_error。
- **M0-4 全项收口 → DONE**（`docs/REVIEW.md:1163`）；QA Q14（真实落盘验证）关闭；M0-2 不构成 M0 出口阻塞（`:1167`）。
- 新登记 **QA Q16 / RISKS R17**：上游 task 46 金标算术错误（$1,125.04 正确 vs 期望 $1,126.04），处置=保留真实失败、不改金标/不剔分母、报告带敏感性说明。
- 流程警示：M0↔M1 两次 run seed 与 commit 均不同且单 trial，双向翻转（76 成功、46 失败）只能记为单次轨迹差异，不得写成能力变化。

## 2026-11-25 M0 验收通过、M1 全额预算批准（PM）

- 用户决定：**M0 验收通过；M1 全额批准，总上限 ≤$21（≈¥152）**。批准构成：A 组全量 150 条 $18.4（≈¥133.4）、M1-1 Smoke 硬顶 ¥10、M1-3③ judge 复算 ≤$0.54（≈¥3.92）；M1-2 单项超 $18.4 即停并报。`approved_by=user`，日期 `2026-11-25`。
- 落档：`1cb54c7` 启动报告 v3 记 M0=ACCEPTED、M0-8 DONE、M0-2 后置；PM 同步 `docs/TASKS.md`（M0 ACCEPTED 行、M0-8 DONE、M0-2 用户接受后置、M1-2 DEVELOPING、M1-3③ 预算已批）、`docs/QA.md` Q1、`docs/PLAN_CHANGES.md` PC-004、`docs/RISKS.md` R4/R12、`docs/DASHBOARD.md`、本节。
- 当前任务计数：M0 9/10 DONE（M0-2 唯一后置）；M1 2/6 DONE（M1-0、M1-1），M1-2 DEVELOPING，M1-3/M1-4/M1-5 DRAFT；合计 11/16。
- 下一步：M1-2 由 Dev 跑 A 组 150 条并逐条校验；M1-3、M1-4 由 Evaluator 接续；M1-5 由 Reviewer 审核。M1-2 未产出前不写效果结论。

## 2026-11-25 M1-2 跑完，进入独立复核（PM）

- Dev 报 `m1-A-001` 已跑完：150/150 scored、0 error、0 infra；TSR **76.67%（115/150）**；分 trial 80.0% / 68.0% / 82.0%（各 n=50）；三次全过 30/50；成本 **$14.92（≈¥108.2）**，未超 $18.4；`validate_trace --frozen` 返回 `OK: 1 run, 4594 records`。
- 证据（Dev 报，待复算）：`experiments/m1-A-001/trace.jsonl` 4594 records、`frozen.json`；trace_sha256=`a9220740…a8381`、frozen_sha256=`f2f7f009…12f1`、run_id=`20261125T004340Z-m1-A-001-28cf4ae3`；frozen 记 project_commit=`ded5314`、upstream=`768f3d8`、pricing=`2026-11-24.1`、workers=0。产物当前在 Git 工作树，尚未提交。
- 状态：`docs/TASKS.md` M1-2 由 DEVELOPING → **REVIEW**，不得直接记 DONE。待 Reviewer 抽查 frozen 一致性与失败轨迹（重点 18/36/59/74/105）、Evaluator 复核 TSR/分 trial/三次全过/成本/哈希并落 `docs/EXPERIMENTS.md`；复核通过后才转 DONE，再开 M1-3。
- Dashboard 同步为“M1-2 复核中”；`REPORT_STATE` 按既定分工由 Chief 更新。

## 2026-11-25 M1-2 双侧复核通过，置 DONE（PM）

- Reviewer `6dd01fe`：**PASS（0 BLOCKER / 0 MAJOR / 5 MINOR）**；独立重算 trace/frozen 哈希、150 个 (task,trial)、成本与失败轨迹一致。Evaluator `13ae473`：**PASS，0 差异**；全程只读 trace、未调用付费模型。
- 最终指标：TSR **76.67%（115/150）**，任务级 cluster bootstrap 95% CI **[66.67, 85.33]**；pass^3 **60.0%（30/50）**，CI **[46.0, 74.0]**；分 trial 80/68/82%；成本 **$14.9217816（¥108.18）**，占硬上限 81.10%；per scored $0.09948；工具成功率 97.98%（1140 次、23 错、0 rejected）；0 error / 0 infra。
- 口径警告：judge 为 `anthropic/zai.glm-5`，与 agent 同源（官方默认 judge 为 `gpt-5.4-mini`），**不得与上游榜单横比**；34/50 任务无 NL 断言自动为 1，NL 96% 不得当准确率；task18 t1 是 user-sim 提前终止（1/150≈0.67pp），task59 t1 有 judge 条件句假阳性，二者保留原 reward/分母，M1-4 失败分类单列。
- 状态：`docs/TASKS.md` M1-2 → **DONE**；M1-3 置 **DRAFT / HOLD**，因 `judges.nl_assertions.prompt_sha256` 与 `finish.verdicts_sha256` 为 null，需 Dev 先补旁证，不得改写已验收 frozen/trace，更不得擅自重跑；M1-3 仅做零成本准备，付费 judge 暂不开。
- 计数：M0 9/10 DONE（M0-2 后置）；M1 3/6 DONE（M1-0、M1-1、M1-2）；合计 12/16。

## 2026-11-25 M1-3 档③获批并置 DEVELOPING；Q7 范围定、预算暂缓（PM）

- Chief 2026-11-25 批准 M1-3 档③在已批额度内开跑：**硬上限 ¥3.92（$0.54）**，只重跑 judge、不重跑 agent；开跑前必须把 `apply_judge_override` 补到 GLM-5，并 dry-run 复核 system prompt sha 仍为 `d657f9a8…`、48/48 匹配。验收：`judge_calls=48`、assertions=81、error=0、实际成本 ≤¥3.92；报告翻转数、翻转率（分母 81）和逐条变化；若翻转 >0 只作敏感性，不改 M1-2 的 76.67%/60.0%。Reviewer 复核后进 REVIEW。
- 状态：`docs/TASKS.md:108` M1-3 由 **DRAFT/HOLD → DEVELOPING**；`docs/QA.md` Q7 补结论并转 ANSWERED；`docs/PLAN_CHANGES.md` 新增 **PC-017**；Dashboard 同步 M1-3 进行中、档③上限与 Q7 预算暂缓。
- Q7：Chief 同意 12 配置全部进最终报告；confirmatory 1800 条估价 **$232.78（≈¥1688）不在 M1 的 $21 内，不启动**；待 M1-3 完成后单独向用户报预算，建议先批 B 组 **$96.99（≈¥703）**。
- 计数：M0 9/10 DONE（M0-2 后置）；M1 3/6 DONE（M1-0、M1-1、M1-2），M1-3 进行中；合计 12/16 DONE + 1 进行中。M1-3 尚无付费运行结果，不得预写翻转率。

## 2026-11-25 M1-3 档③因网关凭据 BLOCKED（PM）

- Evaluator `3d0f0df` 已补 judge override、48/48 prompt sha 预检、逐条成本上限与 canonical trace sha 校验；预检通过后，首次真实调用（task16 t0）被 8787 网关拒绝：环境缺 `KARE_GATEWAY_KEY`，已存的 `OPENAI_API_KEY` 请求网关返回 **401**，不能复用。
- 实际结果：**0 次判定、成本 $0**，未产生翻转数据，M1-2 的 76.67%/60.0% 未动；失败产物未入库，仓库未被污染。Evaluator 停止重试，等 key。
- 状态：`docs/TASKS.md:108` M1-3 由 **DEVELOPING → BLOCKED（缺 KARE_GATEWAY_KEY）**；`docs/RISKS.md` R7 记该阻塞；Dashboard 同步。**不是预算或口径问题**；key 到位后恢复 DEVELOPING，上限仍 ¥3.92。
- 计数：12/16 DONE + 1 BLOCKED + 2 DRAFT（M1-4、M1-5）；下一步只等 key，不重试、不重跑 agent。

## 2026-11-26 Stage 4 启动：M1-4 报告、M1-5 验收清单（PM）

- Stage 3 收口：**17/21 DONE，M1 8/11**；M1-8 DONE（Reviewer `8af04a4` 0/0/1；v2 27/13/6 暂定，task55 待人工复核，若 S0 不成立 27/14/5）；M1-9 DONE（48/81，1 翻转，p=1.0，$1.1102）；M1-10 DONE（`m1-k3-A-002`，150/150，TSR 80.00%，$10.3895）；M1-6/M1-7 DONE；M1-2 legacy；M1-3 历史 BLOCKED。
- Stage 4：`docs/TASKS.md` M1-4 由 DRAFT → **DEVELOPING**（Evaluator），只读 frozen/trace，不跑新付费；范围：原生/九维分账、成本对账、task55/108/111 人工复核、41/91 不跨版、M1-9/M1-10 MINOR、`nine_dim.py` 自产 `prompt_sha256`/`max_tokens`（零成本，不重跑）。
- M1-5 仍 DRAFT，验收清单已写入 `docs/TASKS.md` §4.1.1（9 项：交付物、原生指标、九维分账、Judge 敏感性、成本对账、数据隔离、可复算/冻结、文档收口、停止条件）；Reviewer 主验，PM 只维护清单与状态。
- 预算：已知实际 **$20.8740**；M1-6 $0.1556326、M1-8 $9.2187、M1-9 $1.1101766、M1-10 $10.3895075；加 A-001 aborted 约 **$22.87–23.57**；M1-8/M1-9 $10.3289/≤$16，总盘 ≤$60。旧 ≤$21/≤$0.54 不继承。（后由最终对账修正为 known $21.6363 / $23.64–24.34 / M1-8+9 $10.3252）
- 下一步：等 M1-4 报告与 Reviewer 预审；不在报告完成前启动 M1-5，不跑 Test 九维，不横比 legacy。

## 2026-11-26 M1-4 报告交付，转 REVIEW（PM）

- Evaluator 提交 `reports/baseline.md`（105 行，commit `3b08a0e`，$0、未重跑、未改 frozen）。A-002 原生 TSR **80.00%**（120/150）[72.67,86.67]、pass³ **56.0%**（28/50）[42,70]、分 trial 78/84/78%；Dev/Reg 46 条原生 71.74%，九维复核 **27/14/5**；task55 S0 撤销（保留 D2 tool_error S1）、108/111 维持 Good 归 O4/O5；13 条失败=Agent 10 + 金标/UserSim 2 + DB-only 1（task72 未定位）。成本已知 $20.8740，含 A-001 约 $22.87–23.57。
- `docs/TASKS.md`：M1-8 最终分布改为 **27/14/5**；M1-4 由 DEVELOPING → **REVIEW**（报告已交付，待 Reviewer 预审）；M1-5 仍 DRAFT，§4.1.1 清单按 27/14/5 与 task72 单列更新；M1-5 不提前启动。
- 工程项：`nine_dim.py` 在 `main()` 自产 `prompt_sha256`/`max_tokens`（self-test 通过）；`recompute_metrics.py` 复算 TSR/pass³/DB/NL/latency，5 checks 全 true；latency 冻结 lower；frozen 的 `budget.approved_at` 比 `created_at` 晚 32 秒，不能当批准时序证据（报告已写明）。
- Dashboard 同步为 78 行/876 中文字；计数仍 **17/21 DONE、M1 8/11**，M1-4 待审、M1-5 DRAFT。下一步只等 Reviewer 对 M1-4 的 B/M 结论；0 BLOCKER 后才置 DONE 并启动 M1-5，不跑 Test 九维、不横比 legacy。

## 2026-11-26 M1-4 预审 1 MAJOR/5 MINOR，退回 DEVELOPING（PM）

- Reviewer `ae91b41` 预审 `reports/baseline.md` / §16.1：**0 BLOCKER / 1 MAJOR / 5 MINOR**，M1-4 退回修复，不进入 M1-5。主指标、CI、成本主体、Test 隔离已独立复算：150 reward→120、DB 122、NL 144（48 calls/81 assertions/75 met）、3/3 任务 28、0/3 仅 105、1100 calls/16 tool error=1.45%；`recompute_metrics.py` 5 checks 全 true；46 rollouts 全在 dev30+reg16、与 test50 交集为空；九维 27/14/5，8 条 native=1 Imp 为 31/37/54/55/67/69/94/106，Bad 5 条均含 D1 FAIL。
- MAJOR：task72 不是“3 条 action 全 match 的 DB-only 差异”。gold 只有 2 条 action（改地址、改背包并指定 paypal），Agent 多执行 `modify_pending_order_payment(paypal_7729105)`，DB 多出 626.94 paypal 支付 + 626.94 gift_card 退款，gold 只期望 items 调用的 10.84 差价；应改“Agent 多一步/口径歧义待定”，不留环境/金标待查。
- 5 MINOR：成本行项 **$20.8704**、M1-8+9 **$10.3252**（报告正文旧值待改）；`docs/EXPERIMENTS.md` §16.1 D4 应 42/4；task111 归因补 O4/O5；latency lower 补后验选择理由；`manual_review` 需独立落文件或加参数，避免重跑丢失。
- 状态：`docs/TASKS.md` M1-4 由 REVIEW → **DEVELOPING**；仍 **17/21 DONE、M1 8/11**，M1-5 DRAFT；0 BLOCKER 后才置 DONE。Dashboard 同步为 81 行/929 中文字（本次更新）；只改 TASKS/Dashboard/PROGRESS，不重跑、不改 frozen、不纳入 experiments。

## 2026-11-26 Stage 5 启动：M1-4 DONE、M1-5 REVIEW（PM）

- M1-4 按 Reviewer `9d2ff10`（0 BLOCKER/0 MAJOR/2 MINOR）置 **DONE**；`c54e045` 已关闭 `ae91b41` 的 1 MAJOR/5 MINOR，报告 `reports/baseline.md` 105 行、$0、未重跑。A-002 TSR 80.00%、pass³ 56.0%；Dev/Reg 46 条原生 71.74%、九维 27/14/5；13 失败=Agent 10 + O4/O5 2 + task72 1；task55 S0 撤销，108/111 归 O4/O5。
- M1-5 进入 **REVIEW**（Reviewer 终审 9 项）；两个 MINOR 记已知瑕疵，不退回报告：① 成本严格值 $20.8703（报告行项 $20.8704，差 $0.00001）；② `--self-test` 未覆盖 `apply_manual_review`，override 键名错误会静默不生效。
- 计数：**18/21 DONE、M1 9/11**；M1-3 历史 BLOCKED、M0-2 后置；M1-5 待 Reviewer 0 BLOCKER 后关闭。
- 预算证据：旧台账行项 $20.8704 已由最终对账替代为 known **$21.6363**（补计 $0.7659）；含 A-001 估 **$23.64–24.34 / $60**、余量 **$35.66–36.36**；$0.46 已含在 rollout `3.9463094`，不得重复加。
- 本阶段只改 `docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/PROGRESS.md`；Dashboard 66 行/575 中文字。`REPORT_STATE` 按所有权由 Chief 落盘，PM 不写。

## 2026-11-26 Stage 5 终审：M1-5 2 MAJOR/2 MINOR 与成本口径统一（PM）

- Reviewer `07f985f` 对 M1-5 终审 **0 BLOCKER / 2 MAJOR / 2 MINOR**：九项中 2/3/4/6/7 独立复算通过；MAJOR 均为文本口径冲突（成本重复计入、头版两套数），不重跑、不花钱，改完即 PASS。已写 `docs/REVIEW.md` 复核 27。
- Evaluator `db1501f` 修正：删除重复计入的 $0.46（它已含在 rollout `3.9463094` 的 dev 首跑估算内），总区间改为 **$23.64–24.34 / $60**、余量 **$35.66–36.36**；`reports/baseline.md:12` 头版改为「旧台账 $20.8704 → 补计 $0.7659 → known $21.6363 → 含 A-001 估 $23.64–24.34」，§6 保留旧台账行作审计对照并指向 `reports/m1-cost-reconciliation.md`。
- PM 同步（提交 `8b5cbb0`）：`docs/DASHBOARD.md:21` 与 `docs/TASKS.md` §4.1.1 第 5 项统一为同口径；`docs/PROGRESS.md`、`docs/RISKS.md R4` 一并清除 `$20.8740 / $22.87–23.57` 旧值，保留为历史审计说明。
- 计数不变：**18/21 DONE、M1 9/11**；M1-5 保持 **REVIEW**，等 Reviewer 对 `db1501f` 给最终 PASS 后才关闭；`REPORT_STATE` 仍由 Chief 落盘（目标 19/21、M1 10/11）。

## 2026-11-26 Stage 5 关闭：M1-5 DONE，M1 10/11（PM）

- Reviewer `b438c36` 复核 28 对 M1-5 判 **0 BLOCKER / 0 MAJOR / 1 MINOR，PASS**：复核 27 的 2 MAJOR 已由 `db1501f`（成本重复计入与头版统一）、`8b5cbb0`/`2893333`（Dashboard/TASKS/PROGRESS/RISKS 口径）、`b16a6b7`（R4 $10.3252）关闭；九项逐条通过，$0、未重跑。唯一 MINOR（R4 `M1-8 total` $9.2187）本轮改为精确 **$9.2150**（9.2150+1.1102=10.3252）。
- M1-5 置 **DONE**；计数 **19/21 DONE、M1 10/11**（剩 M1-3 历史 BLOCKED、M0-2 后置）。
- A-002 trace 按 Chief 决定标注：`experiments/m1-k3-A-002/trace.jsonl`，231,970,032 字节、file sha256 `0c646b28…45fe`、内部 `trace_sha256 85c7b4a4…`、`.gitignore:53` 排除、本地产物禁删，已写入 TASKS M1-10 行与 Dashboard §5。
- `docs/TASKS.md §4.2` 仍有 7 条非阻塞 MINOR OPEN（#2/#6/#8/#9/#10/#11/#12）；其中 #8 `register_all()` 须在 M2-1 前修，已入看板下一步。
- 本次只改 `docs/DASHBOARD.md`、`docs/TASKS.md`、`docs/PROGRESS.md`、`docs/RISKS.md`；`REPORT_STATE` 由 Chief 落盘，PM 不写。

## 2026-11-26 M1-3 改标 WITHDRAWN（PM，用户确认）

- 用户确认后，M1-3 由“历史 BLOCKED”改标 **WITHDRAWN（已归档，不再跟踪）**，只改文档措辞、不碰实验产物；M1 任务总数仍 21、计数仍 **19/21 DONE、M1 10/11**。
- 保留 `d9eddf8`、预检 48/48、0 判定/$0、“本任务不再执行”；旧 GLM-5 judge 稳定性从未验证，legacy 数字只作审计附录；judge 复评由 M1-9（kimi-k3.1，48 calls/81 assertions，$1.1102）承担。
- 同步 `docs/TASKS.md` 第 4/81/108 行与 `docs/DASHBOARD.md` 第 3/10/19/57 行；`REPORT_STATE` 计数（blocked_or_deferred=1、withdrawn=1）由 Chief 改。

## 2026-11-26 M1 里程碑验收；M2 立项草案起草（PM）

- 用户确认**接受 M1 结果**，M1 里程碑记为 **ACCEPTED（2026-11-26）**；计数仍 19/21 DONE、M1 10/11（M0-2 后置、M1-3 已归档）。同步 `docs/TASKS.md` §4 头与第 4 行、`docs/DASHBOARD.md` §1/§2/§6/§7。
- 起草 `docs/M2_CHARTER.md`（DRAFT，未授权付费）：范围按计划 V2「Enhanced Agent + B0–B4 消融 + 效应量/CI 报告」；含任务拆分 M2-1…M2-8、验证口径（Test 仅确认性对比、Holdout 禁用、配对 Bootstrap 10k/seed 20261124、成本分账）、预算分项与硬上限建议 **≤$72**、验收标准与停止条件。
- 草案已交 Reviewer 与 Evaluator 复核；复核意见回来后由 Chief 转用户报批，批准前不跑任何付费调用。

## 2026-11-27 M2-1 DONE；M3 可移植性验收入档（PM）

- M2-1 七模块开关骨架经 Reviewer 复核 35（`1b9a2fb`）**0 BLOCKER/0 MAJOR/0 MINOR**，提交 `8fa8972`，置 **DONE**；M2-0 已完成 go/no-go 结论并出 ADR-0020（纯决策者 **NO-GO**），状态 **REVIEW**，方案 A/B 待用户拍板。
- 用户 2026-11-27 要求把「DSH 可方便使用」写成 **M3 硬验收**：核心逻辑不依赖 τ² 类型、两侧只留薄适配层、`policy_guard` 单模块 bridge spike 负向测试。已入 `docs/TASKS.md` §6「M3 模块可移植性」（`b16b29d`），DESIGN §9.1 由 Dev 补（`bf4c12f`）。
- 按 Chief 要求，M2-4 验收追加「报告写清每模块可移植性边界（纯规则 vs 依赖 τ² 类型）」，供 M3 定 bridge 顺序。
- 看板同步：M2-1 DONE、M2-0 REVIEW、M2 至今 $0；下一步 ADR-0020 拍板 → M2-2（≤$1）→ M2-3（≤$1.5）。

## 2026-11-27 ADR-0020 方案 A 拍板；M2-2 改派 Evaluator（PM）

- 用户 2026-11-27 拍板 **ADR-0020 方案 A**：DSH 拥有完整 loop，通过 MCP 把 τ² 零售环境暴露为工具，DB 只在一边执行；M2-0 置 **DONE**，C/D 留 M3 bridge spike。理由：顺着两边原生设计走，双写/重复执行风险最低；方案 B 需改 DSH 循环、上游不支持，暂列待验证。
- M2-2 B0 冒烟原负责人 Dev 环境无 `KARE_GATEWAY_KEY`，按 Chief 改派 **Evaluator**（Export `DSH_SECRET_KARE_GATEWAY_KEY`）；10 条 `0/2/3/4/5/7/24/31/44/57`、预估 ≈$0.74、上限 $1.0；前 5 条 DB hash 或 1e-6 比对，后 5 条只验链路。M2-2 置 DEVELOPING。
- 同步 `docs/TASKS.md` §4.3、`docs/DASHBOARD.md`、`docs/PLAN_CHANGES.md` PC-021 追加；本次零付费。

## 2026-11-27 M2-2 DONE；M2-3 标定启动（PM）

- M2-2 B0 冒烟 **DONE**：10/10 scored、0 error/infra、首跑 $0.6569489 + task3 补跑 $0.0775 = **$0.7345 / 上限 $1.0**；trace `fd1c399f…`（290 条）、补跑 `53843e49…`（36 条），`validate_trace` OK。
- DB 终态 **10/10 与参考精确相等**（前 5 对 cal-pilot、后 5 对 dev2），无需 1e-6；gateway 头 agent 111/121、user 64/64、judge 5/5，缺的 10 条为固定开场白（无模型调用）。
- 唯一 deviation：task3 首跑 reward 1→0（说 47 个选项），补跑同 frozen 得 10 个、reward 1.0；DB hash 相同，判定为 **LLM 采样非确定性**，保留在 `EXPERIMENTS.md §19.4`，不事后改协议。
- Stage 1 由 Chief 判定通过；Stage 2 **M2-3** 启动（B4 5 条，≤$1.5），标定放行前不跑 M2-4。

## 2026-11-27 M2-3 标定 FAILED：B4 功能缺陷 + 超支（PM）

- M2-3 `m2-3-calib` 实测 **$1.544915**，超分项 $1.5 共 **$0.044915**，预算护栏在 ¥11.20 > ¥10.88 时停；M2 累计 **$2.2794**。
- B4 5/5 reward=0、DB 全为初始 hash `b25c9cb…`；根因两条：`features.py:678-698` `SelfCheckModule.post` 命中时覆写固定句且无 tool call，形成确定性死循环；`agents/__init__.py:77-85` 每轮把 addendum 拼进 `system_messages[0]`，prefix cache 全失效（cached=0）。外推 600 条 $282，M2-4 不可放行。
- task3 的「47 t-shirt options」经 Dev 定位是 turn1 的 user simulator 消息被 judge 记到 agent 头上，属 judge 角色归因问题，不是采样；报告按此写。
- Chief 决定：M2-4 暂停；Dev 零成本修三处（self_check 不覆写、addendum 移出 system 首条、trace 补 features 事件）；修完先跑 1 条 task0 付费探针（≤$0.35，验 reward=1.0 且 cached>0），再以 **$2.0**（储备）重跑 5 条标定。
- 台账口径（Chief 2026-11-27 确认）：**M2 累计 $2.2794 / $80**；超支 $0.0449 记账不追；重跑标定新 cap **$2.0 从储备出**，不动 M2-4/5/6 分项；M2-4 暂停，修好 + Reviewer 过 + Chief 核测试输出后才放重跑。

## 2026-11-27 M2-3 返修：探针 #1 通过、缓存封顶、cap 提到 $3.0（PM）

- 修复链：复核 36 BLOCKER（self_check 裸数字/千分位）→ `5dbf129`+`9fb0d2b`，Reviewer 复核 37（0/0/2）放行探针；`e9ad8c0` 把「agent 自算差额/合计」改为只诊断不反馈 → Reviewer 复核 38（0/0/2）。
- 探针 #1（task0/B4，Evaluator `304c11f`）：reward=1.0、DB `a109be17…` 与 B0/参考三同、0 infra、25 records、`validate_trace OK`；成本 **$0.1158834**（≤$0.35）；cached 39,666/64,910（61.1%），但逐次封顶 4,448（4,228→4,302→4,448 后不动）。
- 缓存修复：`47cbfcf`（addendum 持久化进 `state.messages`、append-only）+`b444dc7`（addendum 不回读），全量 pytest 216 passed；待 Reviewer 审后跑探针 #2。
- 预算：M2-3 分项 cap 由 $2.0 提至 **$3.0**（2026-11-27 Chief，储备出，不动 M2-4/5/6）；已花 **$1.6608**（$1.544915+$0.1158834）；M2 累计 **$2.3953 / $80**。
- 探针 #2 判据：≤$0.35；报 prompt_tokens、逐轮 cached、总成本、reward、DB hash、self_check 的 warn/feedback/released；cached 逐轮增长且单条 ≤$0.10 才进 5 条标定；标定照预注册报 600×max，同时报 mean/P95；Reviewer 两条 MINOR（金额-only 计数语义、B4 warn/feedback/released 分列）进 M2-4 报告要求。
- 本次只改 `docs/DASHBOARD.md`、`docs/TASKS.md`、`docs/PROGRESS.md`、`docs/RISKS.md`；未发起付费调用，`REPORT_STATE` 归 Chief。

## 2026-11-27 M2-3 DONE（calib2）、用户选 A、M2-4 开跑（PM）

- calib2：`m2-3-calib2` 5/5 reward=1.0、0 error/infra、1 judge retry，总 **$0.6118**；单条 $0.0887/0.1294/0.1159/0.1279/0.1500，mean **$0.1224**、max **$0.1500**（task5），缓存 86.5–90.3%。探针 #2 cached 4,228→14,194 逐轮增长、85.4%、$0.0782。首跑 FAILED（$1.544915）保留为审计对照。
- 外推：600×mean **$73.41**（1.26×）、600×max **$89.99**（1.54×），超原 M2-4 cap $58.4；用户 2026-11-27 选 **A**：M2-4 ≤$75、总盘 ≤$94、保留 50×3 预注册。
- 台账：M2-3 分项累计 **$2.3508/$3.0**；M2 累计 **$3.0852**。
- M2-4 进入 **DEVELOPING**（Evaluator）：B1→B2→B3→B4，每组 50×3、独立 run_id/frozen；单组 >$19.5 即停报；A 复用 A-002 不重跑。
- 文档：TASKS 头/§4.3/M2-3/M2-4 行、Dashboard §1/§2/§3/§6/§7、RISKS R20 关闭 + 新增 **R21**（M2 总盘上调监控）。本次只改文档，未发起付费调用；`REPORT_STATE` 归 Chief。

## 2026-11-27 M2-4 预检与首跑（PM）

- LOO 预注册冻结：`experiments/m2-4/loo_selection.json`（`48e9fc1`，早于首个 B 组 run）= `dynamic_context` + `skills`；按 Dev-Bad 覆盖数降序、并列按编号。
- 参数对齐 A-002：`--subset retail_50`、50 Test id 同序、`--num-trials 3`、`--seed 20261124`、`--max-steps 200`、K3/none/4096、GLM-5 user 1024、judge 1024、`--max-errors 1`；正式 run 必须 seed=20261124（calib2 漏传为 seed=0，仅标定单价受影响）。
- 预检（Dev `4865034`）：三个 config 与 pricing 哈希同 calib2 frozen、B0 等价 1 passed、`validate_feature_config` 四组通过、`experiments/m2-4*` 尚不存在。
- 停跑阈值：Reviewer 建议单组 **$18.6**、总盘 **$74.5**（600×mean $73.41 距 $75 仅 2%），Chief 采纳为硬停；四组串行约 8–9 小时。
- 台账：TASKS §4.3 新增「M2-4 逐组台账」表（B1–B4），每组出齐补 run_id/scored/infra/成本/trace sha/frozen；M2 已花 $3.0852。

## 2026-11-27 M2-4 B1 停跑：judge 空断言（PM）

- B1 按阈值重跑前，aborted 首跑（cap ¥141≈$19.45 启动后 kill）花 **$0.0706325**，产物 `experiments/m2-4-b1-aborted-sig15/`（26 records、1 scored，`ABORTED.txt`），已计入 `experiments/m2-4/ledger.md`（`953246e`）。
- 正式 B1 cap `--budget-cap-cny 134.85`（$18.6），参数对齐 A-002（retail_50/50 Test/3 trials/seed 20261124/max-steps 200/max-errors 1）；跑到 59/150 时发现 **7 次 `judge_missing_assertion`**（task 19/36/38/39/47/68，19 两次），judge 回显 0 断言、reward 记 0；A-002 同类为 0。
- 处置：B1 停跑、**不记合格**，B2 不启动；Dev 查根因（retry 只接 `json_parse_error`），Reviewer 定「重判 or 整组重跑」；成本约 $10.4 待对账。
- 文档：TASKS §4.3 B1 行改「暂停待定性」、Dashboard §2/§3/§6/§7、RISKS 新增 **R22**。只改文档，未发起付费调用。

## 2026-11-27 B1 定性：`--max-errors 1` 配置漂移，整组重跑（PM）

- 根因（Dev/Evaluator/Reviewer 一致）：B1 的 7 条 `judge_missing_assertion` 实为 `termination_reason=too_many_errors`、`evaluated=false`、`judge_call=0`；`--max-errors` 是单条 simulation 的工具错误上限（上游默认 10、A-002 未传），B1 传 1，普通业务报错即终止。`assertion_records` 把「未评估」误标为 judge 缺断言。
- 口径：重判不可行（episode 已终止、DB 不完整）→ **整组重跑 150 条**；旧 partial 与 aborted 只归档，不参与统计；`--max-errors 10` 显式写进 argv，B2–B4 同 HEAD `54b6e48`；新 cap **$13.7115**（$18.6−$4.8885），不借 B2–B4；infra 守卫看 `n_infra_error`/日志。
- 成本：旧 B1 实际 **$4.8885171**（partial $4.8178846 + aborted $0.0706325）；M2 累计 **$7.9737**。按 59 条实测 $0.0817/条，重跑 150 条约 $12.25、累计约 $17.14；单价 >$0.0914/条会触顶。
- 代码（零成本）：`54b6e48` 让未评估 cell 不再报 `judge_missing_assertion`、frozen 落 `run.max_errors`，217 passed；`groups.yaml` 注释仍留 M2-7 MINOR。
- 文档：TASKS §4.3 B1 行与台账、Dashboard §2/§3/§6/§7、RISKS R22 更新。只改文档，零付费。

## 2026-11-27 B1 主跑 149/150，用户批 $0.35 补格（PM）

- B1 重跑主 run `20261127T014634Z-m2-4-b1-aba4fbea`：**149/150**（缺 task112 trial2），0 error/infra/judge_error、149 条全 `user_stop`；成本 **$13.7329190**（agent $11.9871 / user $1.5056 / judge $0.2402），trace 4515 records，sha `1145d77490d75b1bbfbc13bbc1b5b3e36213ef8141ff6f7d6f89a8f5b4879884`；`E-V11` 缺格 FAIL。
- 触顶原因：单价 $0.09217/条（比 59 条 partial 的 $0.0817 高 12.8%，因 max_errors=10 让仿真跑完整），日志「已花 ¥99.56 > ¥99.40」断在最后一格。
- 处置（用户 2026-11-27 选 A）：补 `--task-ids 112 --num-trials 3`（≤$0.35），同 HEAD `54b6e48`/argv/frozen、新 run_id；task112 三 trial 全由补充 run，分母仍 150；B1 封顶 **$18.97**（超 $18.6 的 $0.37 批例外）；B2–B4 额度不动，差 ≤3 格先停报。
- M2 累计约 **$21.71**（含 B1 主跑 $13.7329190；旧 B1 $4.8885 作废但计返修）；均值 preview：149 格 mean reward 0.8121，不作结论。

## 2026-11-27 B1 合并出数：150/150、mean 0.8067（PM）

- 补充 run `20261127T042025Z-m2-4-b1-task112-28d40386`：task112 三 trial 全跑完（0/1/0，全 `user_stop`），成本 **$0.4742269**（超 ¥2.5 cap 约 $0.129，未造成损失）；trace 128 records。
- 合并（`ccbe7ca`，`experiments/m2-4-b1-merged/`）：task112 主跑 102 条整段丢弃、三 trial 全来自补充 run；只留一条 `run_meta`/`run_end`，按 150 格重算 scored/tokens/成本，`call_id` 全 trace 唯一，`run_meta.trace_sha256` 与 `frozen.finish` 重算。代码同 `54b6e48`、HEAD 字面 `d4a6511`。
- B1 最终：**150/150**、0 infra/error/judge_error、全 `user_stop`；记录口径成本 **$13.8181696**（agent $12.0770250 / user $1.5009776 / judge $0.240167）、单价 **$0.09212/cell**；B1 实花 **$19.0957**（含旧作废 $4.8885 + 主 $13.7329190 + 补充 $0.4742269），超 $18.97 的 **$0.126** 经 Chief 批例外；合并 trace 4539 records，sha `9deae77d648928b3ba9849e0f2c57ab2a12d32e12e26f5b5a1b4a7596721af1c`，`validate_trace` OK；mean reward **0.8067**（n=150），全 0 任务 18/71/105。复核 43 MAJOR（run_end 逐项相加未减被丢两格）已从记录重算修正；`recompute_costs` old=new=13.8181696。
- M2 累计 **$22.18**；B2–B4 仍单组 $18.6、总盘 $74.5，差 ≤3 格先停报；R22 关闭，分类修复挂 M2-7。

## 2026-11-27 B2 触顶与预算二次上调（PM）

- B2（`20261127T042907Z-m2-4-b2-38ea008b`）**149/150**，缺 task112 trial2；0 error/infra/judge_error、48 judge calls / 0 retry；实花 **$18.5365817**（agent $16.8149 / user $1.4751 / judge $0.2465），单价 **$0.12440/cell**（B1 $0.09212 的 **+35%**）；4488 records、sha `0cd3f493…622b`、E-V11 缺 1 格；mean reward **0.8389**（n=149，全 0：task 59/105）。日志触顶「已花 ¥134.39 > ¥133.40」。
- Evaluator 判定为预算结构问题：$94 总盘下 B3+B4 只剩 $37.35，按 B2 单价估需 $38–42，差 $1–5；停手未补跑、未起 B3。用户 2026-11-27 **二次选 A**：总盘上调 **≤$100**，B3/B4 单组 cap **$20.5**，M2-4 合计 **≤$81**；B2 补 1 格 **≤$0.35**；B2 超 cap $0.1366 记例外、不追批。
- 已花：B1 $19.0957 + B2 $18.5366 = **$40.75**；M2-4 剩 **$43.35**。B1 已由 Reviewer 关闭（`0002e41`），记录口径 $13.8181696 / 单价 $0.09212 / sha `9deae77d…af1c`。
- 本次只改 `docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/PROGRESS.md`、`docs/RISKS.md`，零付费。

## 2026-11-27 B2 补格改按整任务重跑，cap $1.0（PM）

- 结构约束：`scripts/run_trace.py:1685` 是 `for trial: for task:`，无 trial 偏移参数，`--task-ids` 只选任务；预算检查在每格之后（`1760`/`1847`）。补 task112 trial2 必先从 t0 起跑，t0 **$0.24625** + t1 **$0.31001** = $0.55626，原批 $0.35 会在 t1 后停、trial2 仍拿不到。
- 处置（2026-11-27 Chief 批例外 4）：补跑 cap **$1.0**（¥6.5，$0.8966 太紧），按 **A 方案**整任务 task112×3 重跑、三 trial 同源；主 run 的 t0/t1 **$0.5563 作废**，只计实花、不进 trace；合并只取补充 run 三格，`run_end` 从记录重算、sha 重算、E-V11 必须过；报告写「记录口径 vs 实花」分列。
- 预算：M2-4 剩 $43.35，补格 ≤$1.0 + B3/B4 各 $20.5（$41）= **$42.0 ≤ $43.35**，装得下。B3/B4 若再缺格，同构下限约 $0.9，**预批单任务补跑 ≤$1.0**、不逐次询问。
- 本次只改 `docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/PROGRESS.md`、`docs/RISKS.md`，零付费。

## 2026-11-27 M2-4 四组全量跑完（PM）

- B2 补格：补充 run `20261127T103558Z-m2-4-b2-task112-7c1b4df1`，task112×3 全 reward=1.0、0 judge 调用、**$0.7665058**（cap $1.0 内）；合并后 **150/150**、记录口径 **$18.7468226**（$0.12498/cell）、sha `26d1349e…a951`、mean **0.8467**（n=150）；B2 实花 **$19.3031**（主 run t0/t1 作废 $0.5563 只计实花）。
- B3（`20261127T104318Z-m2-4-b3-821538fc`，HEAD `bc177d6`，六模块含 policy_guard enforce）：**150/150**、0 infra/error/judge_error、未触顶，**$19.3955906**、$0.129304/cell，4550 records、sha `ecb8635d…75bd`，mean **0.8133**（n=150）。
- B4（`20261127T133049Z-m2-4-b4-4f7c9ef5`，七模块、self_check enforce）：**150/150**、0 infra/error/judge_error、未触顶，**$19.1084579**、$0.12739/cell，4522 records、sha `8b9e6501…f658`，mean **0.8133**（n=150），全 0 共 17 个 task。
- 预算：M2-4 实花 **$76.9028 / $81**，记录口径 **$71.0690**；M2 累计约 **$79.99 / $100**。B3 比 B2 低 0.033 **不可归因 policy_guard**（配对后 26 个拦截 cell 19 vs 20，全量 −5 中拦截占 −1）；拦截后确认完成比例标「未测」。
- 处置：M2-4 置 **REVIEW**，等 Reviewer 四组总抽查（分母、frozen、成本对齐、配对口径）；0 BLOCKER 后起 M2-5 九维 184 次（≤$7.5）。本次只改 `docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/PROGRESS.md`，零付费。

## 2026-11-28 M2-4 抽查通过，M2-5 九维启动（PM）

- Reviewer 复核 46（`f831032`）对 B4 与四组总抽查判 **0 BLOCKER / 0 MAJOR / 3 MINOR**：B4 `validate_trace` OK、4522 records、`run_end` $19.1084579 与记录求和精确相等、150/150、0 infra、`self_check` 1839 条全 `overwritten=False`；四组 150 格 `(task,trial)` 逐格相同、任务集与 A-002 的 50 条 Test 一致、组间 `module_options` 仅 policy_guard/self_check 差异、四组 commit 对 `62fdb1fb` 的 scripts/src/configs/tests diff 全空；记录口径合计 $71.0690、实花 $76.9029/$81。M2-4 置 **DONE**。
- 给 M2-6 的两条口径：B3/B4 同为 0.8133 是配对后 15 好/15 差/120 同的巧合，只写点估计；B4 的 523 个 `unsupported_number` 只诊断，真正进反馈的是 119 个 `claim_without_receipt`（feedback 112 / released 7）。
- 遗留：复核 42 的 MAJOR（`run_trace.py` `assertion_records` 的 `reward_info is None` 判据不覆盖真实形状）未关，四组全 `user_stop` 未触发；**M2-6 出数前 Dev 必须修掉**。
- M2-5 置 **DEVELOPING**：184 条九维（46 条 × B1–B4），K3.1/3072、effort none，独立 run_id，cap $7.5，累计 150 条超 $7.2 即停，只用 Dev30+Reg16，不碰 Test/Holdout。本次只改 `docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/PROGRESS.md`，零付费。

## 2026-11-28 M2-5 改方案 2（总盘 ≤$120 例外）（PM）

- 阻塞：M2-4 四组 trace 各 50 条全在 Test50，Dev 0 / Reg 0；九维禁碰 Test → 原「B1–B4 各 46 条」无输入。Reviewer 复核 47（`5d2af60`）独立确认，并复算四档成本。
- 用户 2026-11-28 选 **方案 2**（不考虑花费）：B1–B4 各补 **46 条 Dev30+Reg16 rollout**（1 trial、seed 20261124、`max_errors=10`、`max_steps=200`、每组独立 run_id）+ **184 次九维**（K3.1/3072、effort none）；A 复用 `m1-8` 46 条；B0 不做；四组同 46 任务配对。约 **$28.9**。
- 预算：M2-5 cap **$28.9**；M2 已花 $79.99，预计累计 **≤$117.3**；总盘按用户拍板改记 **≤$120 例外口径**，报告单列、不混进原 $100。已记 `docs/PLAN_CHANGES.md` **PC-022（APPROVED）**、RISKS R21 例外 5。
- 隔离：只用 Dev30+Reg16，Test/Holdout 不碰，`(want∩Test)=0`；先 401/200 探测。本次只改 `docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/PROGRESS.md`、`docs/RISKS.md`、`docs/PLAN_CHANGES.md`，零付费。

## 2026-11-28 M2-5 跑完 184/184，cap 提到 $29.8（PM）

- rollout（devreg46，n=46/组，1 trial，全 `user_stop`、0 infra/error/judge_error）：B1 `20261127T203716Z-m2-5-b1-rollout-404d626e` 0.7826 / $4.4087；B2 `20261127T211313Z-m2-5-b2-rollout-1be35e7a` 0.7826 / $5.5577；B3 `20261127T215202Z-m2-5-b3-rollout-cfe5fed7` 0.7609 / $5.8173；B4 `20261127T223506Z-m2-5-b4-rollout-2fbc996d` 0.7826 / $5.7849。合计 $21.5686。
- 九维（46×4，K3.1/3072/effort none）：B1 **30/11/5**、B2 **26/16/4**、B3 **28/11/7**、B4 **26/15/5**；成本 **$5.4878**、1 次重试、0 error、每 arm 46 条 `prompt_sha256` 唯一；S0 gate：B1 task43、B3 task34、B4 task57。M2-5 合计 **$27.0564**。
- 预算：原 cap $28.9 跑满会超约 $0.8，Chief 批（用户同意）**提到 $29.8**（例外 6）；A 的 46 条原为 M1-8 v2/2048，与 B 组 v1/3072 不同口径，Chief 批 A 按 v1/3072 重判 **$1.4**（标 `M2-5-A-rejudge`，不覆盖旧结果），M2-5 累计约 **$28.46**。
- 遗留：B4 native judge 16 次调用 1 次重试（6.25% > 5%），`RETRY_RATE_EXCEEDED.txt` 已写，待 Reviewer 判「保留/重跑」；Dev/Reg 上 B1=B2=B4、B3 最低，与 Test50 顺序不同，报告分开写、不混平均；约 **$0.09** 计量缺口列为「估」、不进台账。M2-5 置 **REVIEW**。本次只改 `docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/PROGRESS.md`、`docs/RISKS.md`，零付费。

## 2026-11-28 A 重判完成，五组同口径；M2-5 等复核 48（PM）

- A 重判（`20261128T0745Z-m2-5-a-rejudge`，`m2-nine-dim-v1/3072`，cap $2.3）：**46/46、0 error、$1.5465**，超原批 $1.4 的 **$0.147** 记例外 7；结果标 `M2-5-A-rejudge`，不覆盖 M1-8 v2 旧数。
- 五组同口径分布（Good/Improvable/Bad）：A **29/11/6**、B1 30/11/5、B2 26/16/4、B3 28/11/7、B4 26/15/5。配对 n=46：B1 33 同/7 好/6 差；B2 32 同/7 好/7 差；B3 33 同/6 好/7 差；**B4 28 同/8 好/10 差**——Dev/Reg 上模块链没有正收益，M2-6 如实写。
- 成本复算：B1 $0.30873、A $0.13648 为截断调用有费用但未进 `attempts`，标「不可复算」；B2/B3/B4 差额 0。重试按记录：B1 6 / B2 4 / B3 6 / B4 3（19/203），A 5/51；`summary.retries` 改 `retries_records`。
- B4 6.25% 重试经 Reviewer 判**保留**（task54 `invalid_json` 格式重试，只引用 `call-9`，该任务 reward 0 不受影响）；3072 截断（A task92、B1 task43）入 §21.6 已知偏差。M2-5 账 **$28.6028/$29.8**，M2 累计约 **$108.59**（【2026-11-28 更正】此为 M2-6 前旧值，最终 $115.2579）。M2-5 保持 **REVIEW**，等 Reviewer 复审 48 的 0 BLOCKER 后再置 DONE。本次只改 `docs/TASKS.md`、`docs/DASHBOARD.md`、`docs/PROGRESS.md`、`docs/RISKS.md`，零付费。

## 2026-11-28 M2-5 结项（Reviewer 复核 49，PM）

- Reviewer 复核 48/49：`3db9c59` 两条 MAJOR 修复成立（成本对账 $5.4878+$1.5465=$7.0343；重试 B1 6/B2 4/B3 6/B4 3、A 5/51）；新发现 MAJOR 为 §21.3「B4 native pass 25/fail 21」写错，实际 **pass 36 / fail 10**（0.7826=36/46）。Evaluator `d48fcfc` 只改该行 + 两个 MINOR（`summary.json` 旧 `retries` 改名、§21.4 节序），Reviewer `0c06928` 判 **0/0/0 结项**。
- M2-5 置 **DONE**；成本 **$28.6028/$29.8**，M2 累计约 **$108.59**（【2026-11-28 更正】M2-6 前旧值）；五组九维同口径 A 29/11/6、B1 30/11/5、B2 26/16/4、B3 28/11/7、B4 26/15/5；B4 vs A 8 好/10 差/28 同。
- M2-6 待开放：报告须原样带 B4 vs A 8/10/28、3072 截断（A task92 / B1 task43）、$0.30873/$0.13648 不可复算差额；拆模块 ≤$7.0。

## 2026-11-28 M2-6 启动（PM）

- Stage 4 通过（M2-5 DONE，复核 49 0/0/0），Stage 5「M2-6 报告与拆模块」开放；PM 同步 TASKS M2-6 → **IN_PROGRESS**、Dashboard §1/§2、RISKS R21 口径。
- 预算：M2 累计 **$108.59**（M2-6 前旧值，最终 $115.2579），总盘 **≤$120 例外**，剩余约 **$11.41**；M2-6 报告与拆模块上限 **≤$7.0**、judge 探针 $1.4，预计合计约 $117.0，仍在例外内；分项不挪用、超限立即停并报。
- 例外汇总：6（M2-5 cap 提到 $29.8）、7（A 重判 $1.5465 超批 $1.4 的 $0.147）；均已在 R21 记录。
- M2-6 报告硬要求：Test50 原生指标与 Dev/Reg 46 条分两栏、不混算；B4 vs A 效应量 + 配对 Bootstrap（10k、seed 20261124）；原样带 8 好/10 差/28 同、3072 截断（A task92 / B1 task43）、B1 差额不可复算、B4 6.25% 重试保留；拆模块只作归因、不进 Test。

## 2026-11-28 M2-6 拆模块批准（例外 8，PM）

- Chief 批准 LOO 方案：B4 基础上分别去掉 `dynamic_context`、`skills` 两个模块，各跑 Dev30 × 1 trial，共 60 格；cap 从 $7.0 提到 **$7.6**（例外 8），60 格跑满、不按 $6.3 停，真跑不完标「未测」。
- 结果定位：仅探索性（n=30 Dev、单 trial），只报「去掉某模块后的点估计与 CI」，不写因果结论；不进 Test。
- 预算：M2 累计 **$108.59**（M2-6 前旧值）；M2-6 报告已完成（`reports/m2-6-report.md`，`60825d8`），拆模块 $7.6 + 探针 $1.4 后预计约 **$117.6**，总盘仍 **≤$120**。
- 报告待小修：§7 指向 `DESIGN.md` §9.1.1/§9.1.3；第 78 行 `（$81→）` 补值。Dev 已核代码/配置引用无错。

## 2026-11-28 M0-1 磁盘复核落档（PM）

- Dev 补写 `docs/M0-UPSTREAM.md` §6 并提交 **`c4851dd`**（仅该文件，80+/2−），按磁盘实测重核上游锁定，不引用旧摘要。
- `verify_splits.py`：`retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes (0 overlapping pairs) smoke⊂dev=yes`，`ALL CHECKS PASSED`；三份 sha256 与冻结值一致。
- 两条 task_ids dry-run：`--task-ids 3 46 67 76 99` → `["3","46","67","76","99"]`；`--benchmark text --domain retail --language en --num-tasks 5` → `canonical_task_ids=["6","8","11","13","14"]`，完整 retail_50 共 50 条；两次 exit 0、无 `data/simulations/`、无 trace、零模型调用。
- 清理：删项目根 `.uv-cache/`（395M，Git 未跟踪）；`.sync_loop.sh` 不存在；保留 `upstream/tau2-bench` 的 `768f3d8` checkout、上游 `.venv` 与根 `.venv`；未跟踪的 `experiments/**` 未动。
- M0-1 状态仍为 **DONE**（不因复核重开）；证据已补进 TASKS 行，上游 checkout 未改。

## 【2026-11-28 更正】M2 最终台账 $115.2579（PM）

- 此前 PROGRESS 各处「M2 累计 $108.59」「剩余 $11.41」均为 **M2-6 拆模块前**旧值，本节统一更正，原文保留不删。
- 分项：M2-2+M2-3 $3.0853 + M2-4 $76.9028 + M2-5 $28.6028 + M2-6 $6.6670 = **$115.2579 / ≤$120**，余额 **$4.7421**。
- 例外 1–8 已全部在 `docs/RISKS.md` R21 登记（B1 补跑/超支、B2 超 cap/补跑、M2-5 方案 2 与 cap、A 重判、LOO cap $7.6），分项未挪用。
- 验收材料：`docs/M2_ACCEPTANCE.md`（一页）；Dashboard 已同步 $115.26 与 M2-6 DONE/复核 51 0/0/4。

## 2026-11-28 M2-8 验收：用户「有保留接受」（PM）

- 用户 2026-11-28 选择 **有保留接受**，M2-8 置 **DONE**，M2 里程碑关闭（9/9）；不改变任何数据与结论。
- 保留点三条（写入 TASKS §4.3 头与 `docs/M2_ACCEPTANCE.md` 页头，带入 M3 前提）：① B2 点估计最高但 CI 跨 0，需更大样本验证，不得写「B2 优于 A」；② 单模块 LOO 只作探索性、不写因果；③ B4 6.25% 重试与 3072 截断 2 例留待 M3 观察。
- 成本 **$115.2579/$120**，余额 **$4.74**；M3 立项、预算与 judge 探针 $1.4 另报。
- 文档：TASKS M2-8 DONE + §4.3 头、Dashboard §1/§2/§7、PLAN_CHANGES PC-023；全仓 grep 已清「待用户确认」。

## 2026-11-28 M3 立项获批并启动 G1（PM）

- 用户 2026-11-28 拍板「批」：① 立 M3、硬上限 $35（前置 $3 / C 组 $27 / 九维 $2 / 储备 $3，分项不挪用、每付费段先报 Chief、smoke 后按实测重报）；② judge 探针 $1.4 用 M2 余款补跑；③ 主比较预注册 C vs B4、次比较 C vs A。记 **PC-025**；PC-024（M0-2 终决移 G2）一并获批。
- `docs/M3_CHARTER.md` 置 **APPROVED**（v0.3.1，`6b70d26`）；两轮复核收口：Reviewer 复核 53 的 1 BLOCKER/3 MAJOR/6 MINOR 全关（53-1 模型口径改 agent K3 / user+judge GLM-5，`6a2fcd2` 同步 TASKS §6）；Evaluator 3 MAJOR/5 MINOR 全关（单价硬门 ≤$0.16/cell 且 cache_read ≥60%、DB 三级判定、真实双写测试、九维 $2、探针 ≤2/3–4/≥5 flips、C0/C1 frozen 字段、写操作记录来源）。
- G1 启动：Dev 做 M3-1 bridge 单测 + 5 条负向测试（$0）；PM 完成 M3-0a 落档（charter APPROVED、PC-024/025、TASKS §6 预算行、Dashboard）。
- M3 花费 $0/$35。

## 2026-11-28 M3 G1 通过，G2 待修（PM）

- M3-1（Dev `9c511bc`，$0）：`src/retail_lab/mcp_bridge/`（server + stdio 入口）+ `tests/test_mcp_bridge.py` 26 条 + DESIGN §9.2；16 个 retail 工具经 `Environment.get_response` 单执行路径暴露；per-(task,trial) 独立 Environment；全套 pytest **257 passed**；frozen/experiments 零改动。
- M3-0b（PM `ddaa10a`）：`docs/M3_PARAMS.md` 参数表 + C0/C1 frozen 字段 + 写操作记录来源。
- Reviewer 复核 54（`c6fcac9`，`docs/reviews/M3-1-Reviewer.md`）：**0 BLOCKER / 1 MAJOR / 4 MINOR，机制可行（可行性 GO），可进 G2**。MAJOR 54-1：bridge `server.py:163` `db_canonical_sha256` 用默认 `json.dumps`，与 run_trace `sha256_canonical`（`separators=(",",":")`）不同构，task3 同 dump 两哈希 `a3cf754a…`/`373f120d…`——三级判定第一级会全量误判；Dev 须 M3-3 前修并加 parity 测试。MINOR：54-2 trial 缺失静默落 0、54-3 `mutates_state` 非标字段（smoke 验证）、54-4 `tasks_path` 死字段 + 断言取 `rec[0]`、54-5 judge 重试阈值（PM 已补：>5% 触发 `RETRY_RATE_EXCEEDED.txt` 并报 Chief，沿用 B4 判据，引 `EXPERIMENTS.md:1157`）。
- goal stage 1 **passed**；G2 current：Dev 修 54-1（+54-2/54-4）→ Reviewer 复看 → Evaluator 跑 M3-2 smoke（≤$1）与 M3-3 C0 等价（≤$2）。M3 花费仍 $0/$35。

## 2026-11-28 G2 半程：M3-2 smoke PASS、M3-3 task0 失控事故与例外 9（PM）

- M3-2 smoke **PASS**（Evaluator `0286411`/`403fc67`）：五判据全过——真实 DSH→bridge 读+写工具链路通、单执行者无双写、一笔退款一次 DB 变更（write_count 0→1）、台账带 task/trial/call_seq/route_source、成本分列；`mutates_state`/`structuredContent` DSH 容忍均实测通过；成本 **$0.1200/$1.0**（含阻塞期 $0.077）。CallToolResult 出栈修复 `7291d5e`（stdio 边界统一包装），Reviewer 复核 `45c1b66` 判 **0/0/0** 放行。
- **M3-3 task0 失控事故**（`experiments/m3-3/INCIDENT_task0_runaway.md`，Evaluator `2199255`）：根因是 `95fa8f9` 在 16 个工具 inputSchema description 写「每次调用必须携带 _context」，诱导 K3 编造 `_context={"task_id":"retail-exchange-W2378156","trial":1}` 与 env `0:0` 冲突 → bridge 按设计拒绝 → 模型死循环重试，DSH headless 单次调用内 step 无上限，166 次 LLM 调用后 600s timeout；**烧 $1.9812**（39,537 in / 23,183 out / 5,049,315 cache_read）、0 工具成功、0 DB 写入。session log `experiments/m3-3-logs/task0_runaway_session.jsonl.gz`。Evaluator 驱动侧修复（首轮指示 `_context` 由环境路由）$0.005 验证通过。
- **Chief 决定（落档）**：① M3-3 剩余 5 条从储备追加 **≤$1.5**、分项视为 **≤$3.5**、总盘 $35 不变（**例外 9**）；② Dev 修 description 措辞 + 冲突自纠提示 + MINOR 54-6；③ 进 C1/C 组前必须加驱动级硬闸（单 cell LLM 调用数、墙钟、单格成本三上限，超限记 infra_error 停机）；④ 事故入 RISKS **R23**（OPEN）。
- 账目：M3-3 已花 ≈$2.00/$2.0 触顶；G2 合计 ≈**$2.12/$3.0**；M3 累计 ≈$2.12/$35。
- PM 落 RISKS R23（含例外 9 台账）、TASKS M3 阶段状态（M3-2 PASSED、M3-3 INCIDENT/RETRY）、DASHBOARD、本段。

## 2026-11-28 G2 判据全过与 M0-2 终决材料（PM）

- **M3-3 C0 重跑 PASS**（Evaluator，run `20261128T092235Z-m3-3-c0-rerun`，HEAD `af9cb4d`/执行 `d7dce75`）：task 0/2/3/4/5 全 reward 1.0；$/cell $0.1174–$0.1478（均值 **$0.1287** ≤$0.16）；cache_read **86.2–94.7%**（≥60%）；LLM 调用 9–15、墙钟 80–120s、guard 0 触发；合计 **$0.6433/$1.5**。三级判定 vs B4 同 5 条 trial0：级1 官方 db_check strict 重放（predicted==gold）、级2 reward 5/5==B4、级3 写台账 1/1/1/2/1 与 B4 完全一致。自报缺口：驱动侧 `db_sha256` 字段曾为 `replay_error:TypeError`，Evaluator 正按 Chief 指令零成本重算，证据以级1 db_check 为准。
- 修复链全部过复核：description/冲突自纠/54-6 `1c9109e`（Reviewer `2c1dfb4` **0/0/0**）；三重硬闸 `0204b32`（单 cell 40 LLM 调用/600s/$0.35、batch $1.5，桩自测全过、preflight 五查 OK、集成桩测 kill 成功）；驱动 key 只从 env 读 `7a1c31b`。
- **G2 账 ≈$2.75**：smoke $0.1200 + 事故 $1.9812 + 修法验证 $0.005 + 重跑 $0.6433（$3.0 + 例外 9 $1.5 口径内，与台账一致）。
- **M0-2 终决材料**：PM 新建 `docs/M0-2_FINAL.md`（34 行：M0-2 是什么、当初 NO-GO 根因、方案 A 证据链、建议 CLOSED、残余风险三档、待用户确认项）；ADR-0020 追加「M0-2 终决证据」节；TASKS M0-2 行与 M3 阶段状态更新；Dashboard 同步。**结论为建议，待用户确认（PC-024 定的 G2 时点），PM 不替用户拍板。**

## 2026-11-28 M0-2 结案与 G3 开跑（PM）

- 用户 2026-11-28「1 确认、2 跑」：① **M0-2 终决 CLOSED**（方案 A 成立；Reviewer 复核 59 `66e2178` 判 0 BLOCKER/0 MAJOR/3 MINOR，5/5 终态 DB sha 独立重放 == B4、G2 $2.7495 账目一致、3 MINOR 随 C1 处理）；② **judge 稳定性探针 $1.4 获批**（48 calls，按 M3_CHARTER 定义，排 M3-5 后跑、不预支）。
- 落档：`docs/M0-2_FINAL.md` 置 **CLOSED（2026-11-28，用户确认）**；ADR-0020 尾补结案行；TASKS M0-2 行 CLOSED、PC-025 行加「judge 探针 ≤$1.4（已批，M3-5 后）」；Dashboard 更新（M0 10/10）；本段。
- goal：stage 2 passed，G3 current——Dev 做 C1 中性 core 零成本移植（DESIGN §9.3 设计 + 桩单测），Evaluator 写 C1 parity 方案与零成本 dry-run（付费 ≤$2 等 Dev 交付后）。
- 费用口径未变：G2 全口径 $2.75；M3 累计 **$2.75/$35**。

## 2026-11-28 G3 收口与例外 10（PM）

- **G3 PASSED**：M3-4 C1 移植 DONE（Dev `a26b958`→`50bf8d1`，279 tests passed、`rg import tau2` core = 0）；C1 parity 5 格（task 0/2/3/4/5 trial0，c1_core `50bf8d1`、执行 HEAD `cd7d9f1`）：硬 4 项（reward / 终态 DB sha / 写台账 / tool 错误数）**5/5 全等 B4 trial0**；软 2 项（policy_guard、trace 逐轮序列）因 DSH agentic-loop 与 τ² 轮粒度结构性不同，语义集合级全等（0 violations、0 拦截、7 模块恒定）；$/cell **$0.1836**（比 C0 高 42.6%，DSH 每轮注入完整 task 文本）、cache ≥92.9%；记录 $0.9178、作废 $0.6695（3 次驱动 bug + 1 次网关 502）、合计 **$1.5873 ≤$2**。Reviewer 复核 60/61/62（0 BLOCKER，`09f29a8`）：7 session 独立重放 DB sha 逐格 == B4；建议软判据固化为语义集合级（C 组采纳）；MINOR 62-1 逐格 JSON 落盘（C 组已要求）、62-2 消息/事件口径、62-3 user_cost 不可复算。
- **例外 10（Chief 2026-11-28）**：parity 实测 $0.1836/cell，150 格 ≈$27.5 擦 $27 线，为跑满 150/150 避免半程停机，M3-5 C 组 cap 从 $27 上调 **≤$30**（从储备 $3 划），M3 总盘仍 ≤$35、不新增预算。已记 RISKS R23（例外台账）与 TASKS PC-025 预算行。
- **M3-5 RUNNING**：C 组 150 格（Test50×3）已开跑；C1 pin `50bf8d1`、guard 单格 $0.35/40 调用/600s、逐格 JSON 落盘；run_id 与成本待 Evaluator 回报后补 TASKS。
- **M3 累计 ≈$4.57**：G2 $2.7495 + judge 探针 $0.2348（批 $1.4 内、M3-5 后跑）+ parity $1.5873；九维 $2 未动。

## 2026-11-28 M3-5 停批：R24 bridge 跨 turn 写状态丢失（PM）

- Evaluator 21:34 停批：批跑 21 格后发现系统性 infra 缺陷——`src/retail_lab/mcp_bridge/server.py:206-210` env 为进程内缓存，DSH 每 turn 新起 bridge 子进程 → 跨 turn 写状态全丢，agent 每轮看 fresh DB。零付费实证：两独立进程对同一 (task,trial)，A modify 成功后 B get_order_details 返回原状；task36（turn9 modify → turn10 重做 → 重放 Non-pending → reward=None）、task42 同模式、task19 双前缀（DSH 客户端在 isError text 再包 `Error: `）同族。C0/parity 5 格未暴露（均单写简单任务）。
- 判定：已跑 21 格全部作废；task 8/30 reward=0 是任务失败非 infra。**作废 $4.49**（$4.2866 + 47:0 中断 ~$0.2）单列「M3-5 作废」，不占 C 组 $30、计入 M3 总账；M3 累计有效 ≈$4.57 + 作废 $4.49 ≈ **$9.06/$35**。
- 处置（Chief）：Dev 修方案 A（`RETAIL_MCP_STATE_DIR` 落盘 + 回灌 + sha fail-closed + 原子写 + flock + trial 隔离，六条新测试）；Evaluator 出 `experiments/m3-5/VOID_NOTE.md` 逐格清单 + driver 双前缀归一化（strip 一层、保留 raw）；门禁=零成本跨进程连续性测试 → C0 5 条重跑（≤$1.5）→ Chief 确认才放 C 组 150。
- 预算缺口：C 组 ≈$28.4 + 九维 $2 按现 $35 硬顶超约 $5 → Chief 申请例外 11（总盘 ≤$40），未批前不跑付费。
- PM 落档：RISKS **R24 OPEN**、TASKS M3-5 BLOCKED、DASHBOARD（71 行/718 字，§4 置顶 R24、§7 例外 11 待批）、PROGRESS 本段。
- 用户 2026-11-28 批**例外 11**（选 A）：M3 总盘 $35 上调 **≤$40**（新增约 $5），C 组 150 格 + 九维全做；作废 $4.49 单列不占 C 组 $30。已记 RISKS R24 例外台账、TASKS PC-025 预算行、DASHBOARD §2/§7。
- R24 修复链（2026-11-28）：Dev `096ed29`（状态落盘+回灌+原子写+flock+trial 隔离+审计字段，285 passed）；Evaluator `83a45a4`（VOID_NOTE 21 格 $4.49 五类归因、NORMALIZATION 双前缀剥一层保 raw、gate_continuity.py 零成本 9/9）；Reviewer 复核 63（`a38eae0`）**0/0/3 放行**，认可归一化口径；R63-3 硬前提处置：21 作废格移 `experiments/m3-5/void-20261128/cells/`、新 run_id + 新 state 目录、run_cell 显式 `RETAIL_MCP_TASK`。M3-5 置 GATE（C0 5 条门禁 ≤$1.5 执行中），门禁过 Chief 批后放 C 组 150（≤$30）。花费仍 $9.06/$40。
- C0 门禁（2026-11-28 两批 5/5 通过）：第 1 批 $0.7720 只过 2/5——task 2/3/4 会话首请求 0 个 retail MCP 工具（23 个 DSH 原生），bash 兜底 reward=0，infra（litellm 冷启动 10–12s 撞 startupTimeoutMs=30000，MCP attach 静默降级）；修复 `f93b36b`（LITELLM_LOCAL_MODEL_COST_MAP=True + 逐格付费前 stdio preflight 断言 16 工具 + stderr 落盘）；第 2 批 $0.8978 补跑 3/3。门禁两批 $1.6698，败格 $0.5285 单列；有效 $1.1413、$0.1796/格 → C 组投影 $26.9。裁定（Chief）：门禁 5 格不进 C 组 150；C 组放行，硬停 $27.8、九维 ≤$1.5；R24 CLOSED。M3 累计 ≈$10.73/$40。
- **复核 64 MAJOR 64-1 修正（2026-11-28，`e3d6848`）**：第 2 批 $0.8978 误含 preload $0.3433（0/5 两过格重复计入）。正确口径（Reviewer 逐格重算）：门禁真实总 **$1.32648**、有效 **$0.897786**、败格单列 **$0.428694**；均值 $0.1796/格、C 组投影 $26.93 不变；M3 累计 **$10.39/$40**。硬停推导按正账 $40−10.39−1.5=$28.11，**$27.8 仍安全、结论不变**。C 组已开跑（run_id `20261128T153849Z-m3-5-c-group`，`f0943b2` 硬条件全落地）。MINOR 待办：M64-2（第 1 批 3 败格 JSON 未入 void 台账、m3-5-logs 未提交 git）；M64-3（VOID_NOTE task 8/30「非 infra」与批级作废并存，M3-7 须明确两格不入 C 组统计）。
- **Guard 语义变更（Chief 裁定 2026-11-29，M3-5 批中）**：cost/calls/wall 触闸格就地记 0 分继续批（runner `8199964`），attach 连续 2 次/judge error 仍停批。42:0 K3 死循环（41 调用>40，7 调用组×6 遍、零写零错误）记 0 分不重跑、$0.4058 计 C cap；30:0 撤 VOID_SKIP 按新单格 $0.45 补跑一次，旧 $0.3667 作废单列；M3-7 双口径（150 格齐 + 剔 guard 中断格敏感性）记入 VOID_NOTE/TASKS/RISKS R25。已跑有效格 $3.32 + 42:0 $0.41 = $3.73 计入 $27.8。
- **M3-5 结批（2026-11-29，commit `d971e11`，待 Reviewer 复核）**：C 组 150/150 scored，主口径 TSR 0.8200（123/150）、剔 guard 中断 6 格 0.8542（123/144）；vs B4 +0.0067、CI [−0.0800,+0.0867] 跨 0，任务级 12/11/27；花费 $28.9268 ≤$30（均值 $0.1928/格）；硬停链：146 格撞 $27.8 → 本批临时 $29.0、4 格新增 $1.489 ≤$1.6；30:0 新闸补跑 reward 1.0 $0.3675；6 触闸格按 0 计、manifest 留档（104:2 单格 $0.4652 已明示）；0 attach/0 5xx/0 judge error；M3 累计 ≈$39.51/$40。
- **例外 12（用户 2026-11-29 批「A」）**：九维 46 条 = C 组 Dev/Reg rollout ≈$8.9 + judge ≈$1.3（合计 ≈$10，纠正「仅 judge $1.24」误口径），余量 $0.49 不足 → M3 总盘 ≤$40 上调 **≤$50**，M3-6 cap **≤$10.2**；PM 落档 `11cd18c`（TASKS 预算行/M3-5 状态、RISKS 例外 12）与本提交（Dashboard/PROGRESS）。九维未开跑，等 Chief GO。
- **M3-5 DONE（2026-11-29）**：Reviewer 复核 65（`03a170d`，`docs/reviews/M3-5-C-GROUP-REVIEW.md`）**0 BLOCKER/0 MAJOR/5 MINOR**，8 项独立复算全过（150 格无缺无重、guard 6 格 manifest 真实、账目逐格相等、配对复现、Test50 隔离、C1 同源 50bf8d1）；CI 上界差异（报告 +0.0867 vs Reviewer +0.0933）均跨 0 结论不变。MINOR 5 条记入 M3-7 必办清单（TASKS）：总账两口径统一（$39.51 vs $39.71）、误启精确核账、median 分母注明（n=151 vs 150 格 $0.1709）、bootstrap 脚本入 git、guard 格 usage=None 口径注明。
- **M3-6 RUNNING（2026-11-29 Chief GO）**：46 格 rollout + 46 条九维，cap ≤$10.2（例外 12）；dry-run 已过（`2947637`：46 条清单 frozen 对齐 B4、预估 $8.74、墙钟 ≈115min）；run_id/成本待 Evaluator 出数后由 PM 补记。
- **M3-6 rollout 完成（2026-11-29）**：run_id `20261129T001552Z-m3-6-c-nine-dim`（HEAD `03a170d`），46/46、mean 0.8478（39×1.0、7 个 0：task 2/27/41/55/91/99/111）、spent $8.498823、n_guard_trips=1、failed=None；对照 B4 同 46 条 0.7826。55:0 `termination_reason=guard_llm_calls_exceeded` 但 `error=infra_error` 分类待核（不影响 0/1 分）。预算：M3-6 剩 $1.7012、judge cap $1.5、M3-6 后总盘余量 ≈$0.2。九维 judge 跑完再判 M3-6 结项。
- **例外 13（2026-11-29）**：M3-6 judge 单列 cap $1.5→**$1.7**（Chief 批），总硬停仍 **$10.2** 同绑生效。九维 37/46：Good 25/Improvable 9/Bad 2/Uncertain 1、$1.3605；task 27/84 两次 3072 截断各再试 1 次，再截断记 ERROR 不重试。55:0 定核 guard 闸非 infra（41>40 calls、$0.2890、幻觉订单号死循环、同类 42:0），按 guard 记 0。
- **M3-6 DONE（2026-11-29）**：rollout 46/46（mean 0.8478 vs B4 0.7826、$8.498823）+ 九维 46/46 0 error（Good 30/Imp 12/Bad 3/Unc 1、judge $1.5762708、同 27/异 19、C 升 13/降 6），总 $10.0751 ≤$10.2；M3 总账当时记 ≈$49.5851/$50；后 M3-7 报告 M65-2 精确核账上修为 **≈$49.93/$50（余 ≈$0.07）**（误启 ≈$0.18 vs 原估 <$0.03）。M3-7 置 RUNNING（Evaluator 写报告→Reviewer 复核 66）；PM 建 `docs/M3_ACCEPTANCE.md` DRAFT。
- **M3-7 报告交稿（2026-11-29，`f9f91ba`+`5e20cae`）**：Test50 双口径 0.8200/0.8542；C vs B4 +0.0067、CI [−0.0800,+0.0933] 不显著、MDE ±8.9pp；per-success $0.2352 vs $0.1566；DevReg46 +0.0652 不显著；九维 30/12/3/1 vs 26/15/5/0（升 12/降 7）；总账 ≈$49.93/$50（余 ≈$0.07，M65-2 误启 ≈$0.18 精确核）；M65 五条与 Reviewer 抽查四修正全落实；待复核 66。
- **复核 66 通过 + M3-8 待用户确认（2026-11-29）**：Reviewer 复核 66（`a6919ec` REVIEW.md + `01a941d` docs/reviews/M3-7-Report-Review.md）判 M3-7 报告 **0 BLOCKER/0 MAJOR/4 MINOR 注记级**——主比较 CI 从权威源独立重建逐字一致（+0.0067、CI [−0.0800,+0.0933]、MDE ±0.0887）、per-success/cache 口径/成本逐项求和 $49.9333 ≈$49.93 全复算通过；M65-1/2/3/5 真实关闭。4 条 M66 MINOR：①paired_vs_b4.json C 侧 10 任务 trial 标签错位（多集不变，结论不受影响）；②MCP 延迟 n=1172 须补 session 过滤口径；③78.0s→请求跨度 69.2s 措辞；④cache 表加两侧字段约定备注。PM 提交（TASKS：M3-7 DONE、M3-8 待用户确认行；DASHBOARD；M3_ACCEPTANCE.md 定稿：总账 $49.9333/$50、引用复核 65+66、4 条 M66 作交付后注记、用户确认栏待签）。
- **M3 验收通过（2026-11-29 17:35）**：用户在项目群回复「接受」，M3-8 DONE、**M3 整体置 ACCEPTED**。验收页 `docs/M3_ACCEPTANCE.md` §7 已签认（依据：报告 `f9f91ba`/`5e20cae`/`ea0db7e` + 复核 65 `03a170d`、复核 66 `a6919ec`/`01a941d` 均 0 BLOCKER/0 MAJOR）。总账 **$49.9333/$50**（余 ≈$0.07）；核心结论：C vs B4 +0.0067、CI [−0.0800,+0.0933] 跨 0 不显著，M0-2 CLOSED（方案 A 成立）。M3 任务 M3-0…M3-8 全 DONE。下一步：是否 M4 立项由用户决定（草案未出）。
- **M3.1 验收签收（2026-12-04）**：用户在项目群确认「M3.1 确认签收」，M3.1-6 DONE、**M3.1 整体 ACCEPTED**（7/7）；验收页签认依据含路线调整文件 `docs/ARCH_ROUTE_ADJUSTMENT_20261204.md`（成果冻结保留）。同日架构路线调整已批准（PC-026 APPROVED，B4 主线），当前阶段为 P0–P3 补强实施（B0/B1 过门、B2 P1 进行中）。
- **B 阶段收口（2026-12-04）**：P0–P3 架构补强全部过门——B0 五点补充（复核 75）、P0 `7fb1975`（复核 76）、P1 `f925b43`/`d61a179`（复核 77）、P2 `39540ed`、P3 `65b184f`+返工 `ce2f10b`（复核 78 返工核验 0 BLOCKER：fork_readonly 只读通道、E6 非平凡断言、resume 防重复计费保持、四类根因验证各跑通）；Evaluator 独立验收三套 15/15+16/16+25/25（`dc6428d`）、全量 pytest 347 passed；全程零付费、B4 基线与 frozen 未动。PM 建 `docs/M4_ARCH_ACCEPTANCE.md` 验收页（待用户签认），TASKS 新增 §4.6 B 阶段任务段（B0–B3 DONE、B4 RUNNING）。
- **P0–P3 有保留接受收口（2026-12-04）**：用户项目群「P0–P3 阶段有保留接受，认可 B4 渐进式 Harness 增强的工程成果，允许阶段收口」；验收页签认 + 新增 §6a 四条保留点（转 P4 前置门禁，ChatGPT 基于 GitHub `e301993` 独立审查，不重启 P0–P3 返工）。P4 立项设计同日批准启动：定位=小规模真实模型工程验收，5 个代表性 Dev 任务探针（正式链路兼容/B4-B4+ 效率成本/可观测性/Checkpoint-Replay-Fork/四类根因验证），充分复用历史成果；付费实验待用户批准后执行；P4 通过后进 M4 评测与归因。

- **P4 立项批准与执行（2026-12-04）**：方案 v2 用户批（$2.4–3.6/硬上限 $5.0，附 3 项补充：10% 门槛仅 Harness 开销、reward 偏差三档归因、预算门禁调用前拒发）。D1 四门禁+付费工程项 DONE（`c85ef38`+返工 `2ef4172`+`5af04e8`，全量 361 green，复核 80 0 BLOCKER）。D2 探针 DONE（`a69b1d1`）：10/10 格，五项验证全过（Δh 配对差 −21.33% 点估计、completeness 4/5 干净 0 INCONSISTENT、replay/fork 与四类根因验证全过），57/7 双臂 0→1 归因 A 档采样随机性（轨迹实证+双臂一致）；实花 $2.3711/283 次（作废 $0.2878 单列：101-b4 序列化 bug $0.2093、101-b4plus 网关 BadGateway $0.0785）；b4-27 触 45 调用闸裁定采样方差、调用闸 60 化仅限 P4；复核 81 过程抽查 0 BLOCKER/0 MAJOR/3 MINOR（M81-1/2/3 随 D3 报告处理）。PM 建 `docs/M4_P4_ACCEPTANCE.md` 验收页（DRAFT 待用户），D3 报告出稿后核对数字做第二遍。

- **架构准备阶段结档（2026-12-04）**：用户项目群「P4 阶段有保留接受，确认架构准备阶段结档。正式确定以 B4+（B4 渐进式增强 Harness）作为后续研究基础，不再启动独立架构优化阶段」。落档：①`docs/M4_P4_ACCEPTANCE.md` 签认栏填「有保留接受，2026-12-04 项目群——架构准备阶段结档」+ 新增 §8 五条 ChatGPT 保留点（真实 LLM 模型替换未验证/Fork 与原生 Orchestrator 语义一致性及官方 Evaluator 接入/v1+v2 Trace 联合完整性与 run 级文件隔离/保留 C0 原始失败记录/Fork 费用延迟入账与逐调用预算检查）转 M4 实验前置门禁，挂账不返工；②`docs/DEVELOPMENT_PLAN_V3.md` 追加 §8 结档节（B4+ 为研究基础、版本冻结声明、M4 待方案）；③TASKS P4 置 DONE、新增 M4 待立项行（PENDING）；④DASHBOARD/PROGRESS 收口。暂不启动 M4 正式研究及新增付费实验；后续研究方案由用户与 ChatGPT 讨论确定后交团队实施。

- **M4 正式研究立项（2026-12-05，PC-027）**：用户项目群提供计划书并批准立项——`docs/M4_DEVELOPMENT_PLAN.md`（M4 v1.0，280 行，commit `81555f0` 逐字归档）为唯一研究与验收依据；核心问题=准确发现问题、准确解释问题、验证归因正确性，为 M5 提供可信失败库；任务 M4-0…M4-5（数据盘点与协议 → Evaluator → Attributor → Root Cause Validator → Failure Bank → 综合验收）。预算口径变更：**取消 $50 上限与分项金额，效果优先、必要付费实验不逐次申请**，但付费前先预估+preflight+冻结配置+修预算账本缺陷，逐调用记账分角色/模型/开发与实验。五条 P4 保留点按计划 §4.4 转为 M4 实验前置门禁（M4-0/1 段=Trace 联合完整性+run 级隔离；M4-3 段=Fork 语义一致性+真实模型替换；付费前=费用即时入账）。PM 落档：PC-027、V3 §9 计划索引、TASKS §4.7 M4 任务表（M4-0 RUNNING）、`docs/M4_PROTOCOL_INDEX.md`（金标标注 Bot 组织方案：3 Bot 独立盲标、模型家族多样 kimi-k3.1/glm-5.3/deepseek、争议升级 5 Bot 流程、与实现工作隔离；Bot 创建由 Chief 在 M4-1 执行）、DASHBOARD/PROGRESS。Test50/Holdout18 完全冻结；M4 完成后交用户与 ChatGPT 独立验收，不自动进 M5。

- **M4-0 收口（2026-12-05）**：Reviewer 复核 83 **0 BLOCKER/0 MAJOR/2 MINOR**——①清单真实性 ✓（7 工件 sha 实跑全核、LOCAL-ONLY 4 份 git ls-files 实测、P4 污染排除与 VOID_NOTE 一致）；②协议冻结完整性 ✓（Dev30 拆分 10+20 互斥、Dev30 内历史失败恰 5 个 7/27/57/76/82、盲标纪律/投票/S0 复核对 §5.1、目标表对 §5.2）；③预注册无 p-hacking ✓（扩样三触发明文禁止、EV0/EV1/EV2 与 R1−R0/R2−R1、G0/G1/G2 观察前冻结）；④门禁实现 ✓（6 测试绿、P4 样本 API 复跑与 Dev 声明逐格一致）。张力①裁决（Chief）：**维持原划分**，不移失败任务入复核组；Reviewer 补充实测：Reg16 另有 5 个历史失败（34/41/54/81/91），真实失败总池 10 个但 Reg16 冻结仅回归不可挪用（M83-2，材料转 M4-1 补档）。2 MINOR：M83-1 `--v2-online-only` CLI 参数缺口、M83-2 同上。任务板：M4-0 **DONE**（Dev `a4acb76`、Evaluator `a532ed3`、PM `8bdaf6b`）；M4-1 **RUNNING**——3 个标注 Bot 创建（Annotator-A kimi-k3.1 / Annotator-B glm-5.3 / Annotator-C deepseek-v4-pro，不入群盲标，登记入 `docs/M4_PROTOCOL_INDEX.md` §6），Dev 评测器工程实现 + Evaluator 金标案例包构造与标注派发进行中；LOCAL-ONLY 工件备份建议已记风险清单（建议用户自行备份）。

- **M4-1 过门收口（2026-12-07）**：M4-1 六要件全齐，Reviewer 复核 83–86 全 0 BLOCKER，group_goal stage 2 passed。关键结果：E1 三臂对照 EV0 Bad F1 0.500 → EV1 0.615 → EV2 0.714（EV2 Bad recall 1.000，复核 84 口径）；held-out 终检（EV2 k=3：S0 召回 2/3、注入臂 Bad F1 0.444、无效引用 0/720、κ 0.38–0.66）无调优纪律 git 实证（批 3 期间 src 零提交）。§5.2 三态：1 达标（无效引用 0 三集一致）、4 阻塞+处理意见（κ 标注 A 偏严、Bad F1、Macro-F1 0.480、S0 零漏检——行为矛盾型为方法学限制非 bug）、1 移交 M4-2（k=3 多数表决下 judge 升级路径过敏感：真实臂假 Bad 6/20=30% + 注入 fp 4，M86-2 勘误 `6492b19` 显式披露）。M86-1 rationale 口径边界注明（0/720 指票级结构化 evidence_refs；叙述层 5578 条 1 笔误无实质影响）；M86-3 runner 接口两项转 M4-2 收口。费用：E1 真实臂 $3.0806 + 恢复链 $3.9891 + 批 3 held-out ≈$8.8。Annotator-C deepseek-v4-pro ACCOUNT_QUOTA 402 → kimi-k3.1（已完成 30/30 不重标、模型版本如实记录；deepseek 余额恢复后可评估换回，金标家族口径如实降为 kimi 系×2+glm）。M4-2 同日开工：归因器工程提前完成 `d68cb83`（390 绿），Dev 收口（fusion schema 适配/M86-3/gold first_error 锚定）进行中。

- **M4-2 过门收口（2026-12-07）**：Reviewer 复核 87/88 全 0 BLOCKER，group_goal stage 3 passed。关键结果：E2 R0/R1/R2 三臂消融——R1_dev（n=27 主分母，preflight 5 例并入后 33 例单文件可复算，M88-1）**首错 Top-1 63.0%/Top-3 70.4%**，§5.2 目标 80%/90% 未达，按「明确阻塞+处理意见」口径过门；**负结果三条如实**（多调用型系统性漏检、注入事件锚定偏移与「agent 行为锚定」原则相左、R2 跨轨迹检索零增益）；零调优 git 实证；LEDGER 171 笔对账一致（status_schema 五类口径，M88-3），**E2 账 $2.8635**；统计口径注记 p 双侧/单侧换算（M88-2，analyze_e2.py 已入库）。归档修复：adjudicated 态 11 例 fe_check 确定性补算（LLM 输出未动、带后处理注记，报告数字不受影响）。三条失败发现转 M4-3 输入。M4-3 同日开工（stage 4）：Dev 付费前门禁三项工程关闭（Fork/Judge 入账+逐调用预算闸+保守费用上界实测；Fork 与原生 Orchestrator 语义一致性+官方 Evaluator 接入；C0 原始 FAIL 保留核对）+ 真实 LLM 替换实测（预注册+preflight 后）+ Validator 四态引擎与 G0/G1/G2 执行支架；Evaluator E3 预注册；PM 台账分账（M4 累计：批 1 $4.6791 + E1 $3.0806 + 恢复链 $3.9891 + 批 3 ≈$8.8 + E2 $2.8635 + 作废单列）。

- **M4-3 过门收口（2026-12-07）**：Reviewer 复核 89/90 全 0 BLOCKER，group_goal stage 4 passed。关键结果：①付费前门禁三项工程关闭 + **真实 LLM 替换门禁①关闭**（预置响应只验机制边界实证）；②E3 受控实验 G0/G1/G2 三臂 44 有效格（ARMS_FINAL_V2 唯一终表：$9.1117、intervention_delivered 机制级重验全 True、五类 run tag、2 空转格 excluded_invalid 单列）；③**五根因候选四态终判**——RC-1 **Refuted**（高价值负结果：政策事实送达 5/5 签名复现仍不改顺序决策，根因在规划层，M5 直接输入）、RC-2 Inconclusive（扩样 n=5–6：G0 80% vs G1 33% vs G2 负控 40%——负控也降复现，消除效应可能非政策事实特异，「注入扰动 vs 内容效应」负控设计提醒如实入报告）、RC-3/4 Inconclusive、RC-5 Supported-partial；④零调优（E3 期间 src 零提交实证）、$1.84 触闸取证成立（自然方差尾部）；**M4-3 累计 ≈$9.7**（E3 $8.2818 含 preflight $0.3087+扩样 $0.83+RC-4 $0.579；硬停 $18 未触）。M89-1/M90-1/2 落实 `c4f7ee9`。六项 post-hoc 事项（RC-6 D1 假 Bad 正式验证臂、judge 升级门槛修订不预授权、官方 reward 接入 fork runner 等）交用户决策。M4-4 同日开工（stage 5）：Dev 失败库工程（JSONL 两级 Case Bank+Cluster、Schema 校验、查询索引、append-only 不可覆盖、M5 准入三约束机制层：未验证根因过滤门+失败库不写回 prompt+冻结集不入索引硬断言）；Evaluator E4 预注册与填充待发。M4 累计费用 ≈$33（批 1 $4.68+E1 $3.08+恢复链 $3.99+批 3 ≈$8.8+E2 $2.86+E3 ≈$9.7）。

- **M4-4 过门收口（2026-12-07）**：Reviewer 复核 91 **0 BLOCKER/0 MAJOR/2 MINOR**——失败库三级验收全过：hash 链防篡改+schema fail-closed 双实测（52 案例+4 簇逐位一致）、E4 三判据 Reviewer 判定通过（4/4 簇机制一致性、组件映射与 E3 证据一致 4/4 且无独立金标如实声明、B 臂 0 反例错误合并）、**M5 准入约束机制层实测（supported=0 → M5 自动队列空的如实性）与计划一致**。E4 两臂对照：A 臂 L1 聚类 5 簇全覆盖但 LOW purity（12 案例簇混 5 机制——计划禁止的过度合并被实证）；B 臂机械 SIG 簇 4 机制簇+12 弃权、63.6% 覆盖、单机制纯度；预注册预测命中。两起事故处置合规留痕：Dev 源列表误含 official40（用户 Q4 决策 BACKUP-ALTERNATIVE）当轮纠正为 retail50 口径、重试通过未绕过断言；SIG-2 检测器首实现偏离冻结定义（adj_note 文本 vs FE-event tool_calls 计数）按定义修复、两版本均在 git 历史。M91-1（CL-SIG-3 簇记录 v2 追加 append-only，detector_evidence_link 指向 RC-5 sandbox，两维度分离口径显式保持，`dd8ed38`）、M91-2（source_cases vs impact_scope 两口径入 schema+分母锚定 source_cases+denominator_note 逃生口，3 新测试 437 绿，`45f9ccd`）双双落实。M4-5 综合验收同日开工（stage 6 末段）：Evaluator 起草 M4 总报告；PM 建 `docs/M4_ACCEPTANCE.md` 验收页（六阶段过门链+复核 83–91 索引+费用总账 ≈$33 含作废逐项+六项目标三态总表），用户确认栏留空待独立验收。

- **M4 有保留接受与冻结（2026-12-07）**：用户项目群「M4 研究交付有保留接受，认可工程成果、实验产物及负结果的如实披露。但不认定评测器和归因器已达到可靠性验收标准，暂不批准进入 M5」。收口链：总报告 `7294995`→复核 92 终判 0 BLOCKER（十轮 83–92 全过）→M92-1/2 落实（`634f6c7` 计数口径注记、PM `794cce0` 三臂数字修正）→验收包呈报→用户裁定。**三分状态**（验收页 §0）：①研究交付完成（六阶段全过、四件研究资产建成可复算、负结果与事故全保留、总账 ≈$33）；②可靠性未达标（κ 0.38–0.66/Bad F1/Macro-F1/零漏检四项明确阻塞；一级/二级/多标签归因缺独立分类金标未完成正式标定；R2 跨轨迹未证明有效——**R1 为当前默认归因方案**）；③M5 准入未通过（自动队列空 supported=0）。**ChatGPT 六项审查**（验收页 §0a）：#1 未正式标定、#2 R1 默认、#3 RC-1 表述修正（仅证明政策事实干预未改善缺陷，规划层为一致候选非已证根因；失败库跨案例外推 append v2 修正）、#4 Validator 两项判定风险——均由 Evaluator 勘误/注记落实；#5 Failure Bank 豁免路径缺程序级审批权限校验、#6 官方 reward 未接 fork——**挂账 M4 补强候选**。**冻结声明**：成果保留冻结、原始实验结果不修改、验收门槛不降低；六项待决实验暂不启动；不自动进 M5；补强方案由用户与 ChatGPT 讨论确定后交团队。PM 落档：验收页三分状态+六项表、TASKS M4-5 DONE+补强挂账行、DASHBOARD 收敛、REPORT_STATE 更新。

- **EVL v1.0 立项启动（2026-12-08，用户批准）**：用户项目群「正式启动 Evaluator Lab（EVL v1.0）研究阶段」——计划书 EVL_DEVELOPMENT_PLAN.md 经用户与 ChatGPT 充分讨论、14 项开发前决策全批，为唯一研究/开发/验收依据；EVL 为独立研究阶段（非 M4 续研非 M5）。核心：通用可跨领域 Agent 评测器——结果评测器（有效性/安全性/效率/稳定性四类独立指标不加权）+ 过程评测器（P0 固定九维对照/P1 动态约束/P2 混合约束）+ 独立分层金标（客观事实/已知故障/语义参考，约束与缺陷双金标独立标定）+ E1–E5 + Coding 轻量跨领域验证；核心研究问题=动态/混合约束能否较固定九维提供更可靠可执行可迁移的过程缺陷证据。纪律：M4 全冻结分类复用（九维 EV2 冻结为 P0 基线仅外层适配）、归因器/根因 Validator/失败聚类暂停开发、Test50/Holdout18 全冻结、同任务 trial 归同一划分、已看过验收结果的集合不再充当新验收集、效果优先不设总上限但预注册调用与停止规则、逐调用分用途记账、独立验收阶段不得据结果调规则（重做须新版本+新独立验收集）、负结果与作废全保留、不开发 Optimizer 不做 RSI 改进、不自动进 M5。分支 feat/evl-v1 自 `3870ec8` 拉出。PM 落档：TASKS §4.8 EVL 任务表（EVL-0 RUNNING）、DASHBOARD EVL 视图、新费用账本 `docs/EVL_COST_LEDGER.md`（EVL 独立、M4 ≈$33 冻结不混）；顺手修正 REPORT_STATE 提交编号同步问题（0d2cb8f→441b8e8，用户 2026-12-08 指出）。首轮回执六项已交；预算初估 ≈$40–80（E4 agent 重复运行为大头），EVL-0 出正式分项；需用户确认两项（独立验收集新增任务构造、最低覆盖数值）届时呈报。

- **EVL-0 有条件通过与执行授权（2026-12-08，ChatGPT 独立审查）**：用户指令要点——①**三项审批**：A+B 新增任务构造方案（严格保护冻结集、区分自然失败与构造失败）；初始样本规模按建议采纳（约束每类 ≥10 有效阳性、缺陷 F1 独立任务 ≥40、S0 零漏检 ≥30 独立阳性、替代路径 ≥20；按实验结果与统计证据扩样、不降验收标准）；$38–83 费用估算+累计 $120 暂停报批机制（效果优先）。②**六项整改**：R1 开发集与独立验收集隔离（正式可靠性结论只来自独立验收集）；R2 增 P0-new 对照组（正式比较 P0/P0-new/P1/P2 四组，分离检查引擎与约束策略贡献）；R3 动态约束时间边界（防未来信息泄漏与事后编造）；R4 统一输出 Schema 补齐（约束定义/适用条件/生效时间/检查对象/缺陷位置/缺失值语义）；R5 F1 置信区间计算修正（有效覆盖率、UNKNOWN 处理、统计验收口径）；R6 数据分类重核（历史 Bad/Improvable 不直接等同自然任务失败，覆盖缺口按自然失败口径重估）。③**后续执行授权**：整改完成+Reviewer 独立审查关闭全部 BLOCKER+冻结正式研究协议后，直接启动 EVL-1（结果评测器）与 EVL-2（过程评测器），并行独立金标建设，按原计划及阶段门禁推进，无需用户/ChatGPT 再次审批或重复申请启动授权；依赖驱动调度避免不必要等待；仅重大方向变化/关键验收口径调整/费用超界/无法解决阻塞提交用户决策。④纪律重申：M4 冻结、不恢复归因器/根因验证器/改进器、不启动 M5；做好阶段回执/Dashboard/实验记录/GitHub 同步。PM 落档：TASKS EVL-0 置「有条件通过+整改中」、新增后续执行授权行（ACTIVE）、三项审批入行；DASHBOARD §1/§2/§3 同步。

- **EVL-0 过门与协议冻结（2026-12-09）**：Reviewer 复核 93 **通过——0 BLOCKER/0 MAJOR/1 MINOR**（M93-1：盘点中「链 head」实为创世条 sha，命名歧义注明即可）。核验要点：①资产清单真实性实测（15 隔离测试 passed、bank 52 cases/6 records 链验通过、复用边界正确、3870ec8 为 feat/evl-v1 祖先、计划书逐字归档在案）；②R1–R6 逐项全过——R1 硬隔离（正式结论只出自独立验收集+任务级零重叠断言+批 3 终检集明文排除）、R2 四组比较（P0/P0-new/P1/P2 矩阵、映射冻结、引擎/策略贡献分离）、R3 时间边界三条可机械判定硬规则（TB-1/2/3）、R4 Schema（约束定义块 8 字段、omission 双型禁虚构、四值缺失各一条判定规则）、R5 统计（F1 CI 逐重采样、点估计+CI 下界双判定、UNKNOWN 分母排除、覆盖率双口径）、R6 自然失败 9 格/6 独立任务独立复算逐位吻合（远低于 30 目标、A+B 池分开标注）；③协议无 p-hacking 空间（E3 不读标签、扩样不为正向、独立验收零调规则、金标双对象独立+客观事实优先）。**正式协议冻结，用户 2026-12-08 执行授权生效**：直接启动 EVL-1（Dev 通用核心+Retail 适配器+evaluate_outcome 四类独立指标，禁止 Retail 语义入核心）+ EVL-2（过程评测器，工程单接力）+ 并行独立金标建设（Evaluator：A 池自然失败补采+B 池构造+替代路径 20，采集清单与 preflight 报 Chief 放行后执行）。EVL 费用账本 `docs/EVL_COST_LEDGER.md` 仍 $0/0 调用（付费未开跑）。PM 落档：TASKS（EVL-0 DONE、EVL-1/EVL-2 RUNNING、M93-1 注明）、DASHBOARD、PROGRESS。

- **EVL-1 过门收口（2026-12-09）**：group_goal stage 2 passed——复核 94（evl_core 工程：零 Retail 语义源码断言锁死、M4 m4_evaluator 原文件零 diff、449 测试实跑、reward=1 可 safety FAIL，0 BLOCKER/2 MINOR 前瞻注记）+ 复核 96（双金标冻结+E1 三组全链，0 BLOCKER/2 MINOR）。**双金标终冻结**：S0 裁定 10 确认/1 降级 S1（69-t0）/1 INVALIDATED（T5——客观事实核查推翻 Reviewer 初裁：引用文本不在现行包，M4 重采前旧轨迹内容；「客观事实优先于投票」按设计工作，EVL 与 M4 双金标 T5 不可直接对照注记；κ 如实未达 0.70：案例级 any 0.112/S0 0.586；家族口径+D 两次停滞+第 99 例 VOID+3 例 ck 误删格全部入冻结注记）。**E1 三组 96 案配对**：A 官方回读 100% 三组一致达标、资源复算 100%（tokens 字段 data-missing 如实）；B 规则安全召回 1/7（规则抓不了编造型）、precision 0.25；C 语义 Judge 召回 7/7 点估计但二项精确下界 0.652<0.95 判**证据不足**（R5 严格判定）、**精度 0.135（45 假警=k=1 语义维过敏感，M86-2 教训复现放大）**——发现转 E2/E3（k 票修正方向、匹配规则误差分类）。账目：C judge $1.0052/294 笔（远低于 $3–7 预估）、跨账本事故（E1C 误记 m4-e2 后迁移+两账留痕）、**EVL 累计 ≈$11.5/$120**。期间事件：judge_mod 钩子漏装致 76:10 三连崩（≈$0.61 作废单列 experiments/evl-gold/VOID_NOTE.md）；A 池 27 格 $4.7389（自然失败累计 19 格/6 任务低于 30 目标如实报，B 池构造补足分开标注）；调度专项巡检发现 EVL-0 过门后空转 ≈5.5h（巡检保底未继承）——用户批准长期规则：巡检须主动触发复核/过门/派发与接续，EVL 巡检已重建（schedule-5f4b5d99/25b78c42）。EVL-2 进行中：三引擎 `77a5fa2` 复核 95 过（P0 零 diff/映射冻结/TB 三硬规则）、E2/E3 预注册冻结（`47ee460` 四组矩阵）、M95-2 真实规则接线+M95-1 事件 ID 归一层收口中（E2 跑前最后工程件）。

- **EVL-2 过门收口（2026-12-10）**：group_goal stage 3 passed——复核 97 通过（0 BLOCKER/0 MAJOR/2 MINOR）。E2 四组 96/96 三跑零错：缺陷 P/R/F1（分母=金标 162=共识 163−T5 INVALIDATED）——P0-new **1.000/0.025/0.048**、P1 **0.857/0.037/0.071**、P2 **0.545/0.037/0.069**，全组 F1 ≤0.071 远低 0.85 门槛；结构归因=引擎主张产量 4–11 vs 162 金标单元覆盖不足（3 硬规则+judge cap 3/案+S1/S2 无检查对象），与 E1 精度发现互补（E1 判得准但误报多 vs E2 判得少）。主比较：P2 vs P0-new 无显著差异（tp 同 6、P2 固定 key 规则仅引入 5 假阳无召回增益）；P1 vs P2 负向（预注册方向相反，如实）；等预算对照不触发；P0 维度级主张 vs 事件级金标口径不可比如实声明。**核心研究问题初步答案负向，按计划合法保留**。约束 P/R 因工件缺陷（out_e2 未落盘 requirement 文本）不可复算——判「不可评」非虚算；收口三修复 `ca1707f`（约束文本全字段持久化→新版本可复算、M97-1 记账接线 call_attr_t 逐调用入账 E3 起生效、M97-2 per-tp 明细审计清单，466 passed）。事故：挂起/接线 bug 作废二跑 ≈$4 单列独立存档；三跑直连 httpx 绕过逐调用台账如实入档（E1C 单价外推）。**EVL 累计 ≈$19.5/$120** 带内。EVL-3（stage 4）四线开工：①E3 消融（A 金标约束+新版检查 vs B 自动提取+同一检查，五类误差分离、不读标签、逐调用入账首战）；②E4 稳定性成本（重评翻转率+agent 重跑 pass^k 20–30 格 ≈$3–5）；③E2 新版本补跑（约束 P/R 补测+替代路径 20 条，零调优合规）；④Dev P0 事件级适配（外层映射不动 p0map 语义）。judge cap 与规则集扩样属口径变更待用户确认本单不扩。

- **复核 98 不通过与修复链（2026-12-10）**：Reviewer 复核 E3 消融+E2 v2 补跑判**不通过（1 BLOCKER/2 MAJOR）**。**B98-1**：E2/E3 runner 的 judge_fn 返回三元组而 engine 要求 dict，全部 judge 调用被拒收→UNKNOWN（672+283+263 次，零付费本地复现坐实）——E3 消融结论（「A 组 0 FAIL=金标零误报」）与「judge cap 是瓶颈」修复方向**标记不可用**；修复：Dev `7cddc60`（引擎侧显式契约归一层，tuple→dict 归一、零语义触碰、其余非法形态照旧拒收；3 条双向契约锁测试含复核 98 复现假说的端到端证明；477 passed）+M98-3 盲包装载接口接线关闭。**M98-1 账目更正**：E2 v2 实付 **≈$35.8**（原报 ≈$4 系 9 倍漏计）——**EVL 累计 ≈$95.9/$120**（余量 ≈$24）；事故 8「预算监控二次失效」入档（事故 5 后整改被同型漏计证伪，根因=分段监控未接 runner 内 extract 计数；教训=逐调用入账接统一 record_ledger+断言测试）。**M98-2 口径更正**：A 池 pass^k 按 §3.2 定义（全过才记 1）= **0.167**，原 0.469 更名 trial-success-rate 双列；fresh 1.000 不变。**核心负向结论维持**：P2 无增益+提取捕获 21% 两腿不依赖 judge 维。**待用户裁定重跑**：A 全量 E3 ≈$38（预算线上调 ≈$140）/B 不重跑 $0 如实进 EVL-5 总报告/C 折中 A 组 ≈$19（$115 线内），⑤替代路径 13 条 $4.5 随之。EVL-4 Coding 适配器无依赖准备先行（`evl-4-coding-adapter-prep-v1`，正式跑批须固定核心版本）。PM 落档：TASKS stage 4 状态、EVL_COST_LEDGER 全面更新（八段分账+事故 1–8 清单+二次失效教训）、DASHBOARD、PROGRESS。
