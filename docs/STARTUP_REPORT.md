# 启动报告 — Retail Agent Evolution Lab

日期：2026-11-25（v3，M0 验收与 M1 预算批准后终版）｜ 编制：Chief
状态：**M0 已验收（2026-11-25）**；M1 预算全额批准（≤$21≈¥152）；M1-2 可开工。
依据：`docs/DEVELOPMENT_PLAN.md`（542 行，原版保留）、`docs/DEVELOPMENT_PLAN_V2.md`、`AGENTS.md`、`docs/TASKS.md`、
`docs/reviews/{Dev,Reviewer,Evaluator,PM}.md`、`docs/PLAN_CHANGES.md`（PC-001…PC-012）、`docs/QA.md`（Q1–Q10）
上游核对：`sierra-research/tau2-bench` commit `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`（2026-11-20），
Chief 于 2026-11-24 在临时 clone 上独立复核任务数与 `retail_50`，未改动上游仓库。

## 一、结论

**M0 已验收，M1 Baseline 复现进行中**（原判「计划阶段不通过」已处置：P0-1/P0-3 关闭，P0-2 经用户同意后置，P0-4 的可复现框架已落地、待 M1-3 验证）。骨架是对的：四组对照 + 官方 Reward 冻结 + 单一冻结口径；M1-2 已于 2026-11-25 开跑。

**用户已于 2026-11-24 批准启动条件**（Q1–Q10，PC-003…PC-012）：模型后端 Bedrock GLM-5 网关、Test = `retail50`、
M0-2 付费上限 ¥20、5pp 降为方向性期望、三层复算、成本分账、V2 计划由 PM 生成并由 Reviewer/Evaluator 独立审核。

M0 不跑正式评测，用户已于 **2026-11-25 确认 M0 验收**（M0-2 按后置接受）。M1 预算同日**全额批准 ≤$21≈¥152**：A 组 150 条 $18.4≈¥133.4、M1-3 复算 ≤$0.54≈¥3.92、smoke 硬顶 ¥10；未超支不得突破，超出先报批。

三条共识（四份审查一致，未变）：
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
| NL 判定 | 40 题含 `nl_assertions`，由 LLM judge 判定（上游默认 gpt-5.4-mini-2026-03-17，改为 GLM-5 属 patch） | 未冻结 judge | 离线复算可能翻转 |
| 已知问题任务 | **id 5**（官方 test）未认证即可查订单；id 4/7 亦带 `issues` | 未写 | 保留不剔除；retail50 口径下 task 5 不在 Test，**Test 内无已知 issue → 不设「含/不含 issue」两套分母**（PC-012）；3 条 issue 留在 dev（失败分析基数 22、剔 issue 敏感性 27） |
| `retail_50` 的 frame.digest | 用当前代码无法复现 | — | 冻结只认**文件 sha256**，digest 仅记录 |

结论：§4.2 的命令与 §8.1 的「50 冻结」不是同一批任务，114 / 40 / 50 三套成功率不可比。
**Q4 已定（2026-11-24）**：Test = `retail50` FROZEN（n=50）；`official40` 保留为 `BACKUP-ALTERNATIVE`，不用于实验、不删除。
五集合 50 / 30 / 16 / 18 + smoke 5⊂dev，`verify_splits.py` → `ALL CHECKS PASSED`（并集 114、两两不交），冻结提交 `bc3134d`。

## 三、四个 BLOCKER（M0 处置结果）

P0-1/P0-3 已关闭；P0-2 用户接受后置；P0-4 已落地 trace/judge 冻结框架，M1-3 验证三档复算。

### P0-1 唯一冻结口径与数据划分（Owner：Evaluator，M0-6）— **已关闭**
- 口径：`--benchmark none` + `--task-ids`（禁 `--num-tasks`）+ commit `768f3d8` + 三份数据 sha256 + 显式 task_ids；
  Test = `retail50`（FROZEN 2026-11-24），Dev 30 / Regression 16 / Holdout 18，Smoke 5（`3,46,67,76,99`）⊂ Dev。
- 泄漏防线：28 条 Test 原属官方 train，但本项目不在 tau2 数据上训练；Dev/Regression/Holdout 不碰这 50 条（manifest 硬校验）。
  Holdout 18 任何阶段不得用于开发/调参/优化，只在最终报告启用。
- 证据：`data/splits/retail50/`（`status=FROZEN`）、`docs/EXPERIMENTS.md` 划分节、Reviewer PASS（`docs/REVIEW.md`「M0-6 数据划分冻结」）。
- 备选：`official40`（Test 40 / Dev 30 / Regression 39 / Smoke 5）仅存档，不与榜单直比。

### P0-2 工具执行归属（Owner：Dev，M0-2）— **后置，未关闭**
- 状态：2026-11-25 用户确认 M0 验收时接受「M0-2 后置、不进 M1」；C/D 组前最迟 M2-1 重新决策。
- 事实：τ²-bench orchestrator 执行 tool_calls；DSH `session.run()` 跑完整内部 loop，工具只能走 MCP。两边都执行 → 重复执行。
- 关闭标准：单任务 spike 给出 go/no-go + `file:line`；DESIGN 写死「唯一执行方」。
- 建议路径：DSH 经进程内 MCP 调**绑定当前 Task 的同一个 Environment**，Adapter 只回文本，工具由 DSH 侧执行一次；
  锁定 `--workers 0`（多进程会打断进程内 MCP/DB）；上游还要求 assistant `content` 与 `tool_calls` 互斥，adapter 需规范化。

### P0-3 指标口径（Owner：Evaluator，M0-5a）— **已关闭**
- 事实：`Communication Accuracy` 在零售 114 题出现 0 次；DB 是 reward 乘积因子；「有效执行」未定义；
  `pass^k` 官方是 `C(s,k)/C(n,k)`，仅 k=trials 时与「3 次全成功」等价；主指标 TSR = 官方 `pass_hat_1`（任务级 macro）。
- 落地：`docs/EXPERIMENTS.md` @ `f687764`（Reviewer 最终 0 BLOCKER / 0 MAJOR / 0 MINOR，M0-5a 置 DONE）。
- 关键约定：单臂 TSR 用 Wilson；单臂 pass^k(k≥2) 用任务级非配对 Bootstrap；Δ 用任务级配对 Bootstrap（10k，seed=20261124），不得混用；
  `INFRASTRUCTURE_ERROR` 不计入分母、单列 `error_trials`；DB 复算必须用金标 actions 回放 + `set_state` 重放，禁止读回 `db_check` 自证。

### P0-4 可复现（Owner：Reviewer 验 / Evaluator 落，M0-4、M1-3）
- 事实：金标 `tasks.json[*].evaluation_criteria.actions` 与 `nl_assertions` 与 Agent 同仓可读；目前只有禁令、无隔离。
- 关闭标准：judge 模型/参数/prompt 版本随 run 冻结并写入 `frozen.json`（含 `is_upstream_default=false`、patch sha256）；
  M1-3 拆三档（确定性逐条 diff=0 / 复用缓存 verdict diff=0 / judge 重评只报翻转率）；
  Agent 侧进程级不可读 `data/`，工具白名单入 trace；Optimizer 单独限权，校准集与优化集隔离。

## 四、计划结构问题（处理与状态）

| # | 问题 | 处理 | 状态 |
|---|---|---|---|
| 1 | M0-5、M1-2 双负责人，违反 AGENTS §4 | 拆 M0-5a（Evaluator）/ M0-5b（Dev）；M1-2 归 Dev，Evaluator 审核 | PC-002，APPROVED |
| 2 | M0-1 ↔ M0-3 依赖环 | 拆 M0-3a 最小环境 → M0-1 锁版本 → M0-3b 工程化 | PC-001，APPROVED |
| 3 | M0-2 要付费，与 Q3「M0 不付费」矛盾 | M0-2 标「不阻塞 M1」，额度 ¥20（Q5） | PC-005，APPROVED |
| 4 | 成本按 600 报批 | 按配置数重算，见第六节 | PC-004，口径 APPROVED；M1 全额 ≤$21 已批（2026-11-25） |
| 5 | 里程碑无 gate（谁签收、什么算过、不过退哪） | 增加 G0/G1/G2，见下 | 本报告新增 |
| 6 | 5pp 在 n=50 下测不出（CI ≈ ±13.4pp，5pp ≈ 2.5 个任务） | 降为方向性期望；主结论 = 效应量 + 任务级配对 Bootstrap CI + 下界是否 >0 | PC-006，APPROVED |
| 7 | Dev 独占 M0 五项且都在关键路径（R9） | M0-3a 先行；M0-5a/M0-6 由 Evaluator 并行；M0-2 后置 | 已在看板 |
| 8 | Test 口径未定（114/40/50 三套） | Test = retail50 FROZEN + Dev 30 / Regression 16 / Holdout 18 | PC-003 / PC-007，APPROVED 并落地 |
| 9 | 模型与 judge 未定，两套 Runtime 公平性无验证 | 统一 Bedrock GLM-5 网关；M0-2 出参数对照表，不满足就提替代方案 | PC-008，APPROVED |
| 10 | 离线复算「差异=0」不可达 | 三层指标 + 三档复算（确定性 / 缓存 verdict / judge 重评翻转率） | PC-009，APPROVED |
| 11 | 实验消耗与团队开发消耗混算 | 分开统计：实验逐条记账，团队侧不可测标 N/A、不估造 | PC-010，APPROVED |
| 12 | 原始计划需保留 | 保留原版，PM 生成 `DEVELOPMENT_PLAN_V2.md`，逐项记 PLAN_CHANGES，Reviewer/Evaluator 独立审核 | PC-011，APPROVED |

### 建议的 gate

- **G0（M0 出口，零付费）**：M0-1 锁 commit + M0-5a EVAL_SPEC + M0-6 splits 冻结 + M0-4 trace schema，Reviewer 复核通过。
- **G1（M1 入口，付费闸门）**：M0-2 已按用户确认后置（C/D 前重决）；5 任务标定完成（M1-1，实测 ¥3.2406 / 5 条 ≈ ¥0.648/条）；用户 2026-11-25 书面批准 M1 全额 ≤$21。
- **G2（M1 出口）**：Baseline 报告含 n 与 CI、M1-3 三档复算结论、judge 版本与 `frozen.json` 入库。

## 五、M0 状态与验收（2026-11-25）

| 任务 | 状态（2026-11-25） |
|---|---|
| M0-3a 最小环境 | **DONE**（Reviewer：help 300 行逐字节可复算、`--dry-run` exit 0） |
| M0-1 锁版本 + 假设核实表 | **DONE**（`3d29547`/`c55b4ef`，Reviewer 通过） |
| M0-6 数据划分 | **DONE**（Reviewer PASS，`bc3134d`） |
| M0-5a 指标口径 | **DONE**（`f687764`，0/0/0） |
| M0-4 trace + 统一入口 | **DONE**（Reviewer 全项通过，0/0/0） |
| M0-3b / M0-5b | **DONE** |
| M0-2 DSH spike | **NO-GO / 后置**（用户 2026-11-25 接受；C/D 前重决） |
| M0-7 架构与 ADR | **DONE** |
| M0-8 汇总审查（本报告） | **DONE**（v3 终版；用户 2026-11-25 确认 M0 验收） |
| **M0 里程碑** | **ACCEPTED（2026-11-25）** |

## 六、成本

口径：1 条 scored task = Agent + User Simulator（+ judge）三次计费；实验消耗与团队消耗分账（PC-010）。

| 项 | 数量 |
|---|---|
| 主实验 4 组 × Test n=50 × 3 trials | 600 |
| 消融 12 配置（B0–B4 5、C0–C2 3、D0–D3 4），1 trial | +600 |
| 同上若按 3 trials | +1,800 |
| D 组 3 轮进化重跑 | +150 ~ +450 |
| 合计 | **约 1,350 – 2,850 条**，即计划的 2–5 倍（PC-004） |

绝对金额已按 M1-1 标定；M1-2 沿用 M0 保守单价 $0.0941 × 1.3 = $0.1223/条（M1-1 实测更低），单价随 `configs/pricing.yaml` 版本冻结。
标定已完成：M1-1 5 任务实测 ¥3.2406（n=5，$0.4469794），per scored ≈ ¥0.648、per successful ≈ ¥0.810；M1-2 150 条按 $0.1223/条估 $18.4≈¥133.4。M1 总预算已于 2026-11-25 全额批准 ≤$21≈¥152。

## 七、已拍板决定（2026-11-24 / 2026-11-25，用户）

- **D1 模型与预算（Q1 / 2026-11-25）**：后端 = Bedrock GLM-5 网关（`127.0.0.1:8787`、`zai.glm-5`、`us-west-2`），Agent / User Simulator / Judge 三者统一；
  **M1 预算全额批准 ≤$21≈¥152**（A 组 150 条 $18.4、smoke 硬顶 ¥10、M1-3 复算 ≤$0.54）；未超支不得突破。若偏离官方 judge，报告不得与榜单数字比。
- **D2 Test 口径（Q4）**：B `retail50`（n=50）。`official40` 保留备选、不用于实验。
- **D3 M0-2 付费额度（Q5）**：≤ **¥20**，超限先报批；不做就如实标「未跑 demo」。
- **D4 5pp（Q6）**：降为方向性期望，主结论用效应量 + 任务级配对 Bootstrap CI + 下界是否 >0。
- **D5 消融范围（Q7，Owner：Evaluator）**：**仍开放**——是否全部进最终报告直接决定 600 还是 2,850，最迟 M1-3 前定。
- **D6 M0 验收（2026-11-25）**：用户确认 M0-1…M0-7 按现状通过；M0-2 后置、不进 M1；task46 金标算术偏差按上游数据问题登记、不改 reward；M0-8 收口，M0 = **ACCEPTED**。

仍未决（不阻塞 M1-2）：消融范围（Q7，最迟 M1-3 前定）、M0-2 spike（C/D 前重决）。

## 八、证据

- 四份审查：`docs/reviews/Dev.md`、`docs/reviews/Reviewer.md`、`docs/reviews/Evaluator.md`、`docs/reviews/PM.md`
- 口径与划分：`docs/PLAN_CHANGES.md`（PC-001…PC-012）、`docs/QA.md`（Q1–Q10）、`data/splits/README.md`、`verify_splits.py`
- 指标与复算：`docs/EXPERIMENTS.md`（`f687764`）、`docs/REVIEW.md`（M0-5a 复审节）
- 上游与 patch：`docs/M0-UPSTREAM.md`（`3d29547`/`c55b4ef`）、`configs/patches/0001-judge-glm5.patch`
- 上游复核：`/tmp/tau2probe` @ `768f3d8`（只读）
