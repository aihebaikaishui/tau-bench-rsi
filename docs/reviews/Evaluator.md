# 计划审查 · Evaluator（评测设计）

日期：2026-11-24 ｜ 审查对象：docs/DEVELOPMENT_PLAN.md（542 行）、AGENTS.md、docs/TASKS.md
上游事实来源：GitHub `sierra-research/tau2-bench` main 分支 raw 文件（2026-11-24 实取），**未锁定 commit**，须由 M0-1 复核。

## 结论一句话

实验骨架（四组对照 + 官方 Reward 冻结）方向正确，但**数据划分、指标口径、统计功效、成本基线四处不成立**，按现计划跑出来的 50 任务对比无法支撑「5 个百分点提升」类结论，必须先出评测规范再写代码。

## 关键发现

### BLOCKER

- **B1 数据划分自相矛盾（DEVELOPMENT_PLAN.md:387-401）。** 实测当前 main：Retail `tasks.json` 114 条；`split_tasks.json` = train 74 / test 40 / base 114；`task_subsets/retail_50.json` 是按 `write_profile` 分层、seed=42 从 base 抽的 **50 条样本**，与官方 test 重叠 22 条、与 train 重叠 28 条。即「50 冻结集」与「官方 test 40」是两套互不一致的权威，计划同时使用。另：计划给的冒烟命令 `--num-tasks 5` 取的是冻结子集**前 5 条**（id 6/8/11/13/14），直接落在 Test 里 → 冒烟即污染测试集。必须先二选一并在 `data/splits/` 冻结。
- **B2 指标口径与官方实现不符（:106-134）。** Retail 114 条任务 `reward_basis`：112 条 `(DB, NL_ASSERTION)`、2 条 `(DB)`，**没有 COMMUNICATE**；`communicate_checks` 为 null。故计划里的 `Communication Accuracy` 在零售域**算不出来**，DB 是哈希等价的二值分量而非"accuracy"，最终 Reward = 各 gated 分量**相乘**，不是并列指标。TASKS M0-5 的指标定义必须据此重写，否则实现的是不存在的量。
- **B3 统计功效不足，无法支撑计划目标（:203、:414-416、:435）。** n=50、p≈0.5 时单比例 95% CI 半宽 ≈ ±13.9pp（Wilson），5pp 只等于 2.5 个任务；配对设计下检测 5pp（80% power）需约 300–800 个任务级样本。50 任务 × 3 trials 只能看出 ≥15pp 量级的差异。建议把主结论改成「效应量 + 任务级配对 Bootstrap CI + 下界是否 >0」，并把 5pp 从验收目标降级为方向性期望。

### MAJOR

- **M1 官方 Reward 自身含随机性。** NL_ASSERTION 由 LLM judge 判定（默认 `gpt-5.4-mini-2026-03-17`），属于官方评分的一部分；judge 模型/参数/Prompt 必须冻结并随 run 保存，verdict 落 trace，M1-3 离线复算只复用已存 verdict，另做同轨迹重判 k 次的一致性报告。
- **M2 过程指标全部无操作定义。** Tool Semantic Accuracy / Policy Violation / False Promise / Over-refusal / Response Quality 在 Retail 域没有金标：分母、判定规则、uncertain 处理都缺。M0-5 验收只要求「3 条构造样本判定正确」，远不足以证明可信；建议 ≥30 条人工标注（覆盖正常退款/未确认即写/虚假承诺/违规泄露/过度拒绝）+ 2 人标注一致性（Cohen's κ）+ 每指标 precision/recall。
- **M3 成本估算漏算数倍。** 600 条 = 4 组×50×3，未含消融 B0–B4、C0–C2、D0–D3（约 12 个配置）与 D 组 3 轮进化重跑；实际量级 3–5 倍。且 1 条轨迹含 agent + user simulator（+ judge）三次计费。成本口径须为：Σ(各角色 token×单价) + judge 调用，5 任务标定后乘 ≥1.3 安全系数，报「per scored task」与「per successful task」两栏。
- **M4 控制变量不闭环。** 有 `--seed`（默认 300）但 LLM 采样不保证确定性；缺 max_steps/max_errors/token 预算/超时/并发/auto-resume 的冻结项。必须以 A 组 3 trials 的组内方差作为噪声下限，任何组间差异先与噪声比较。
- **M5 D 组发布门禁用未校准的过程指标 → Goodhart 风险。** Optimizer 若能看到 judge Prompt/校准集，等于对着评分器优化。需 judge 版本冻结、校准集与优化集隔离、门禁阈值预先写入配置。
- **M6 B vs C1 的「同等增强」不可验证。** 需 feature parity 清单 + 两配置 diff 存档，否则 C 组结论无法归因到 Harness。
- **M7 效率指标口径。** n=50 时 P95 无分辨力（≈最大值），应报 P50/P90 + Bootstrap CI；Latency 定义（wall-clock vs 累计模型时延）须写明。

### MINOR

- 计划 :104 冒烟命令用 `--benchmark none`，产出的是 sample，官方明示「无官方分数」，M1 报告只能标 partial/requested-scope。
- 2.0 与 1.0.1 **不可比**（50 条替换题、语义 judge vs 子串匹配）；版本一锁定，历史 leaderboard 数字不得引用。
- `pass^3` 官方实现是 `tau2 run-pass3` 的 `pass_hat_3`，不要与 crossed 模式混算；p=0.3 时 pass^3≈0.027，n=50 几乎无判别力，只能作辅助。
- 官方口径：基础设施错误**不计入分母**、单独报 `error_trials`，不是 0 分；我们的指标分母必须照此对齐。
- `experiments/<id>/` 增加 `frozen.json`（commit、模型、温度、judge 版本、task id 列表哈希、预算上限），跑前生成。
- 2 条 `(DB)` 任务无 NL assertion → 按 basis 分组报分母。

## 建议改动（按优先级）

1. 先出 `docs/EVAL_SPEC.md` 级的口径表（写入我负责的 `docs/EXPERIMENTS.md` + `data/splits/*.json`），再让 Dev 实现 M0-5；口径未定前不写评测代码。
2. 数据划分二选一并冻结：**Test = retail_50 冻结集**（可与榜单对齐，n=50），Dev/Regression/Smoke 全部取自剩余 64 条非冻结任务，冒烟用 `--task-ids` 显式指定，禁止 `--num-tasks 5`。
3. 报告模板固定为：点估计 + n + 任务级配对 Bootstrap 95% CI（10k 次、固定 seed）+ 与 A 组噪声下限的比较；主指标只留 TSR（官方 reward）、DB、NL_ASSERTION，其余标为 diagnostic。
4. M1 预算按「配置数 × 任务数 × trials」重算，先 5 任务标定单轨迹 token/成本再报批。

## 不确定项

- 上述上游数字取自 main 分支 raw 文件，非锁定 commit；以 M0-1 实测为准（含 `retail_50.json` 的 sha256 是否与 text-v1 manifest 一致）。
- 项目是否需要与官方榜单可比：若不需要，Test 可直接用官方 test 40 条（train/test 严格不相交），功效更低但划分更干净。
- Retail 是否有显式「强制评估 COMMUNICATE（忽略 basis）」的 CLI 开关，若存在可把沟通准确率作诊断指标；未核实。
- 「单任务成本」的目标单价（DeepSeek 或其他后端）尚未定，预算无法给出绝对金额。
