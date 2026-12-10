# TASKS — 任务、负责人与验收标准

状态：TODO / DESIGN / DEVELOPING / REVIEW / EVALUATION / ACCEPTANCE / DONE
所有任务单一负责人；验收标准可执行、可核对。最后更新：2026-11-26（**M1 里程碑 ACCEPTED（用户确认）**；M2 已批准 ≤$80（PC-021，2026-11-26）；Stage 5：M1-10 **DONE**，`m1-k3-A-002`，Reviewer `c3785ff` 0/0/3；M1-9 **DONE**，Reviewer `34773ba` 0/0/3；M1-8 **DONE**，Reviewer `8af04a4` 0 BLOCKER/0 MAJOR/1 MINOR；v2 复核 **27/14/5**，task55 S0 撤销、108/111 归 O4/O5；M1-4 **DONE**（Reviewer `9d2ff10` 0/0/2）；M1-5 **DONE**（Reviewer `b438c36` 复核 28，0 BLOCKER/0 MAJOR/1 MINOR，PASS）；19/21 DONE、M1 10/11；known **$21.6363**（旧台账 $20.8704 + 补计 $0.7659），含 A-001 估 **$23.64–24.34**，余量 **$35.66–36.36 / $60**；M1-2 legacy、M1-3 已归档（WITHDRAWN，不计待办））。

## 0. 状态口径与更新规则

| 状态 | 含义 | 谁改 |
|---|---|---|
| TODO | 未开始，前置依赖未满足或未派单 | PM |
| DESIGN | 方案/接口设计进行中 | 负责人 |
| DEVELOPING | 编码/落地中 | 负责人 |
| REVIEW | 交付物已提交，等独立审核 | 负责人 |
| EVALUATION | 等评测/复算结论 | 负责人 |
| ACCEPTANCE | 审核与评测通过，等里程碑验收 | PM |
| DONE | 验收通过并已记录证据 | PM |

- 负责人推进状态并在 `docs/PROGRESS.md` 留一行（日期 + 命令 + 关键输出路径）；PM 只在有证据时改状态。
- 审核不通过退回 DEVELOPING；实验不通过退回 DESIGN。
- 任务只有一名负责人（AGENTS §4）；需要设计+实现分工时拆子任务，不写「A + B」。

## 1. M0 任务看板（调研与初始化）

依赖列 `←` 表示前置任务。产出一律落在仓库内，禁止只留在 Bot 私有记忆或会话里。

**M0 里程碑：ACCEPTED（2026-11-25，用户确认）。M0-2 按后置接受、不进 M1；M0-8 已收口。**

### 1.1 环境与上游锁定

| ID | 任务 | 负责人 | 依赖 | 状态 | 产出路径 | 验收标准（可核对） |
|---|---|---|---|---|---|---|
| M0-3a | 最小可跑环境：clone τ²-bench、`uv sync`、跑通 `tau2 run --help` | Dev | — | **DONE**（2026-11-24，`c55b4ef` 环境证据 + `3d29547` 上游锁定） | `upstream/`、`docs/M0-UPSTREAM.md` 环境段 | ① 贴 clone 的 commit 与 `uv sync` 结果；② `uv run tau2 run --help` 原始输出入库；③ 不写业务代码，只验证能跑 |
| M0-1 | 锁定版本 + 核实 Retail 事实 + 假设核实表 | Dev | ← M0-3a | **DONE**（2026-11-24，`3d29547`；Reviewer 复核通过；2026-11-28 磁盘复核 `c4851dd`，retail_50 `ALL CHECKS PASSED`、两条 task_ids dry-run exit 0、零模型调用） | `docs/M0-UPSTREAM.md` | ① 40 位 commit + 日期；② 实测 Retail `tasks.json` 数、`split_tasks.json` 各划分 n、`retail_50.json` 条数与 sha256；③ 数据文件清单；④ 原生 Agent/Orchestrator/Environment/Evaluator 关键位置 `file:line` ≥5 处；⑤ 「假设 → 实际 → 差异 → 影响 → 是否走 PLAN_CHANGES」表（计划至少 6 处假设）；⑥ **judge patch 记录**：若换 GLM-5 判分，记 patch diff、sha256、行号与 `is_upstream_default=false` 依据（供 M0-4 `frozen.json` 引用）；⑦ Reviewer 复核通过 |
| M0-3b | 工程化：pyproject/uv.lock（path 依赖锁 commit）、`.env.example`、目录骨架、agent 注册入口 | Dev | ← M0-1 | **DONE**（2026-11-24，Reviewer 0/0/0 通过，`d919d5f` 23 passed） | `pyproject.toml`、`uv.lock`、`.env.example`、`README.md`、`scripts/run_tau2.py` | ① 干净环境按 README 安装成功，贴 `uv run python -c "import tau2"`；② 依赖锁定的 commit 与 M0-1 一致；③ `.env.example` 只含键名；④ 注册入口能在 parser 构造前注册自定义 agent（`--agent enhanced` 不报 invalid choice）；⑤ `git status` 无密钥/大文件；⑥ **落盘约束**：`save_to` 默认落到 `upstream/tau2-bench/data/simulations/`（clone 不入库），`scripts/run_tau2.py` 必须显式设 `TAU2_DATA_DIR`（或 run 后把 `results.json`/trace 拷进 `experiments/`）。**降级为「机制通过」**（Chief 2026-11-24，见 QA Q14）：只要求提供机制证据（代码路径 + 一次干跑或单测），**真实落盘由 M1-1 首次冒烟关闭**；⑦ 门禁（`ensure_locked`：commit 一致 + 工作树干净）必须有回归测试，且不满足时确实拒跑（Reviewer MAJOR）；⑧ 判分模型改**运行时覆盖**而非文件 patch（PC-014），`frozen.json` 记生效值 + `is_upstream_default=false` |

> 说明：原 M0-3 拆 a/b 以消掉「锁版本需要先能 clone+sync、而环境又依赖锁定版本」的依赖环（见 PLAN_CHANGES PC-001）。

> **数据划分计数口径（2026-11-24，PM 复算）**：`retail50` 为 **Test 50 / Dev 30 / Regression 16 / Holdout 18 / Smoke 5**，其中 **Smoke ⊆ Dev**（不是独立分区）。互斥性：除 `dev∩smoke=5` 外两两不交；并集 114 = 50+30+16+18。写「五个集合」必须同时说明 smoke 在 dev 内，否则 5+30+16+18+50=119 与 114 对不上。`official40` 备选：Test 40 / Dev 30 / Regression 39 / Smoke 5，两两不交，并集 114。

### 1.2 数据与评测骨架

| ID | 任务 | 负责人 | 依赖 | 状态 | 产出路径 | 验收标准（可核对） |
|---|---|---|---|---|---|---|
| M0-6 | 数据划分：Test 50 FROZEN + Dev 30 / Regression 16 / Holdout 18（Smoke 5 ⊂ Dev，PC-007） | Evaluator | ← M0-1（口径已定，解除阻塞） | **DONE**（2026-11-24，Reviewer PASS） | `data/splits/retail50/*`、`docs/EXPERIMENTS.md` 划分节 | ① `retail50/manifest.json` `status=FROZEN`、`frozen=true`（2026-11-24）；② **五集合已就位**：test 50 / dev 30 / regression 16 / holdout 18 / smoke 5，`smoke_from_dev=true`，并集 114、除 dev∩smoke=5 外两两不交（commit `bc3134d`）；③ `official40/` 为 `BACKUP-ALTERNATIVE`（备选、不用于实验、不删除）；④ 冻结口径写死 commit `01e812d1…`、tasks/split/retail_50 三份 sha256、各集合 sha256 与显式 task_ids；⑤ Test 与 Holdout 的改动只能走 PLAN_CHANGES，Dev/Regression/Holdout 不得使用 Test 50 条；⑥ Smoke 必须用 `--task-ids 3 46 67 76 99`（空格分隔，`nargs="+"`），禁止 `--num-tasks 5`；⑦ Holdout 18 manifest 注明「只在最终报告启用」，不得用于开发/调参；⑧ 已知 issue 任务 4/5/7 保留在 dev，不剔除；**Test 内无已知 issue，故不设「含/不含 issue 的 TSR」两套分母**（定稿，PC-012）；分母口径：Dev 报告 TSR 分母 **30**、失败分析基数 **22**（30 − Smoke 5 − issue 3）、剔 issue 敏感性表分母 **27**，任何变化需声明；⑨ ✅ `docs/EXPERIMENTS.md` 划分节已改「FROZEN 2026-11-24」并写明禁用 `--num-tasks 5`；⑩ **Reviewer 复核 PASS**（`docs/REVIEW.md`「M0-6 数据划分冻结」2026-11-24）：并集 114、`smoke⊂dev`、与上游 `retail_50` 逐条一致（含顺序）、`build_splits.py` 重建除 `generated_at` 外逐字节相同；3 条 MINOR 不阻塞 |
| M0-4 | 统一 Trace 结构 + 统一实验入口骨架 | Dev | ← M0-3b | **DONE（2026-11-24 22:27，`docs/REVIEW.md:1163` 全项收口 0/0/0）**；历史状态：ACCEPTANCE（此前 REVIEW 通过 `e639f57`，0 BLOCKER / 0 MAJOR / 1 MINOR，79 tests）。④ **通过**（`docs/REVIEW.md`「M0-4 ④ 五任务标定证据复核」，2026-11-24）：`experiments/m0-calib/task3|rest`，`validate_trace` rc=0、V1–V14 全过，`trace_sha256` 三者自洽（`b0bbeb9939b0…` / `45e7d05d1497…`），`judge_call` 4 次与 `assertion_eval` 5 条可对应，`cost_by_role` 三项非 null、独立复算总额 0.470355；5 条 smoke 4/5 `reward=1.0`、task 76=0 属 `db_match=false`+action mismatch（`termination_reason=user_stop`），非 infra（`n_infra_error=0`）。**本行按 PC-015 单入口口径验收**：trace 由 `scripts/run_trace.py` 产出，非 `tau2 run --benchmark text`。⑥ 首冒烟**仍挂 M1-1**，不计入 DONE；该节另有 1 MAJOR + 4 MINOR 已转为 **M1-0** | `src/**`、`tests/**`、`experiments/<id>/trace.jsonl`、`experiments/<id>/frozen.json` | ① 一条 dry-run 产出 `trace.jsonl`；② 字段表文档（名称/类型/必填/缺失值语义）；③ schema 校验单测通过并贴输出；④ 入口选定「包装脚本 + 直调 run_simulation」或「调 tau2 run 再读 results.json」之一并写明理由；⑤ 跑前生成 `frozen.json`（commit/模型/judge 块：`provider`/`model`/`revision`/`temperature` 或 `reasoning_effort`/`prompt_sha256`/`is_upstream_default`/`code_commit`，patch 时另记 patch sha256/task 列表哈希/预算/价格表版本）；⑥ **trace 按角色记 token 与 cost**（agent / user simulator / judge），可汇总到 run 与配置；实验侧必记，团队侧不可测标 N/A、不许估造（PC-010）；⑦ **judge 调用级记账**：官方 `SimulationRun.reward_info` 不含 judge token/调用信息，schema 必须自补 模型/prompt hash/tokens/单价版本（D-1，M0-4 硬依赖）；⑧ `frozen.json` 记缓存 verdict 的 sha256（M1-3 重放依据）；⑨ Reviewer 复核能支撑 M1-3 三档离线复算；⑩ **`trace_sha256` 取 run 级**：整份 trace 一个值，存 `frozen.json`（可选在 trace 首行 meta 冗余），**不写进每条 record**（避免自指）；算法 = 全部 record 按固定行序做 canonical JSON（键排序）后**剔除 `trace_sha256` 字段自身**再 hash；M1-3 Tier② 用它做 run 作用域；⑪ **`assertion_index` 挂在断言评估记录上**（每 task 1–4 条、各自带 index），**不挂消息级**——缓存键按 assertion 复算，消息级会把断言与工具轨迹混表；断言记录同时带 `task_id`/`trial`/judge 三元组/`prompt_sha256`，使 Tier② 可直接拼键；⑫ 证据含**一条真实 dry-run trace 展示这两个字段**，且**缺字段时 schema 校验必须报错**（贴正反两例输出） |
| M0-5a | 指标口径定义（对齐官方实现） | Evaluator | ← M0-1 | **DONE**（2026-11-24，Reviewer 0/0/0 通过 `f687764`；Chief 判定） | `docs/EXPERIMENTS.md` | ① 每个指标写官方字段名、分母、是否 gate reward；② 明确 Retail `reward_basis` 为 DB + NL_ASSERTION（无 COMMUNICATE）；**不报 Communication**，只记录 `communicate_checks` 为 null 的条数（2026-11-24 按 Reviewer MINOR 修正，与 `docs/EXPERIMENTS.md` 一致）；③ TSR 分母剔除 `INFRASTRUCTURE_ERROR` 并单列 `error_trials`；④ pass^k 沿用官方 `pass_hat_k`，不自定义；⑤ 不给 DB Accuracy 单列（DB 是 reward 乘积因子），不报 COMMUNICATE；⑥ 过程指标给出可机械计算的子集与「M4 前未测」边界 |
| M0-5b | 评估器骨架实现 | Dev | ← M0-4、M0-5a | **DONE**（2026-11-24，`docs/REVIEW.md:1035`，`c96bc48`；0 BLOCKER / 0 MAJOR / 6 MINOR，MINOR 见 §4.2） | `src/**`、`tests/**` | ① 官方 Evaluator 逻辑零修改（用 diff 或调用关系说明）；② 机械可算指标实现并单测；③ 对 3 条构造样本判定正确并贴输出；④ judge 类指标如未实现，显式标未测，不留空 |

### 1.3 DSH 与架构

| ID | 任务 | 负责人 | 依赖 | 状态 | 产出路径 | 验收标准（可核对） |
|---|---|---|---|---|---|---|
| M0-2 | DSH 能力核实 + 工具执行归属 spike + 后端连通性（demo 付费上限 **¥20**，Q5 已批；不阻塞 M1） | Dev | —（不阻塞 M1） | **NO-GO / 后置**（Chief 2026-11-24 裁决；**用户 2026-11-25 确认 M0 验收时接受**）：不进 M1；**C/D 组方案前（最迟 M2-1）由用户重新决定**，预算仍限 ¥20 内；不是取消，是后置 | `docs/M0-DSH.md`、`experiments/m0-dsh-spike/` | ① 环境准备、SDK 安装前提、一条可复现命令与真实输出（¥20 内**划一次单任务 judge 真实调用**作证据，成本记**实验消耗**、不算团队消耗，PC-010）；成本预算按实测 **$0.0941/任务**（非计划估算 $0.0445，见 QA Q15）；② SDK/MCP/hook 接口以 DSH 源码 `file:line` 为证；③ 给出「工具由 DSH 执行、Adapter 只回文本」或「拦截交 Orchestrator」的 go/no-go 结论与证据；④ 与计划假设的差异清单；⑤ 付费调用 ≤¥20（超限先报批），否则只做静态核实并如实标「未跑 demo」；⑥ **用 Bedrock GLM-5 网关（`127.0.0.1:8787`、`zai.glm-5`、`us-west-2`）验证 DSH 侧模型接入 + 工具调用**，输出与 τ²-bench 侧参数对照表（温度/top_p/max_tokens/停止条件/工具调用格式）；不满足公平对照就提替代方案，不静默换模型（PC-008）。**终决 CLOSED（2026-11-28，用户确认方案 A 成立）**：M3 G1/G2 按 ADR-0020 方案 A 完成实测（G2 判据全过，Reviewer 复核 59 `66e2178` 0/0/3）；结案证据链见 `docs/M0-2_FINAL.md` |
| M0-7 | 架构文档与首批 ADR | Dev | ← M0-1、M0-4 | **DONE**（2026-11-24，`docs/REVIEW.md:1007`，`7e83ba9`；0 BLOCKER / 0 MAJOR / 4 MINOR，MINOR 见 §4.2） | `docs/DESIGN.md`、`docs/DECISIONS.md` | ① 架构图 + 模块边界（负责/不负责）+ Adapter 接口签名；② 新增 ADR ≥3 条，含背景/备选/理由/影响；③ 所有接口以锁定版本源码为准；④ DSH 相关部分如 M0-2 未完成，标为「待验证假设」，不写成事实 |
| M0-8 | M0 汇总审查 + 启动报告 | Chief（唯一负责人；PM 提供汇总输入） | ← M0-1…M0-7 | **DONE（2026-11-25，`1cb54c7`；用户确认 M0 验收）** | 启动报告、`docs/RISKS.md`、`docs/QA.md` | ① 四份审查意见汇总成文（`docs/reviews/` 为一次性产物，汇总后归档）；② `docs/REVIEW.md` 只由 Reviewer 写结论，PM 与 Chief 只引用，不代写；③ 风险与待确认问题逐条有负责人；④ 启动报告提交用户；⑤ 用户确认后才进 M1 |

## 2. M0 关键路径与并行

```
M0-3a ──> M0-1 ──┬──> M0-3b ──> M0-4 ──> M0-5b ──┐
                 ├──> M0-6                        ├──> M0-8
                 ├──> M0-5a ─────────────────────┤
                 └──> M0-7 <── M0-2（可并行/后置）┘
```

- **关键路径**：M0-3a → M0-1 → M0-3b → M0-4 → M0-5b → M0-8。任一项延期直接推迟 M0 验收。
- **可并行**：M0-2 与 M0-6 可同时开工；M0-2 不在 M1 关键路径上（M1 只用原生 Runtime），允许后置到 M1 期间。
- **必须串行的理由**：Trace schema（M0-4）必须建立在锁定 commit 的数据结构上；指标实现（M0-5b）必须建立在口径（M0-5a）与 trace（M0-4）之上，否则返工。
- **每完成一项必须提交证据**：命令、输出、文件路径，写进 PROGRESS；无证据不算完成。

## 3. M0 出口条件（全部满足才算验收）

1. M0-1…M0-7 状态为 ACCEPTANCE/DONE，证据在仓库内可查；M0-2 若后置，需有书面 go/no-go 与后置批准。
2. `docs/REVIEW.md` 有 Reviewer 通过结论（含复核范围与版本 commit）。
3. `docs/QA.md` OPEN 问题有答复，或明确「不阻塞 M0」并记录答复人。
4. `docs/RISKS.md` 已更新；`docs/PLAN_CHANGES.md` 中涉及口径的改动已获批准。
5. 用户明确确认 M0 验收 + M1 预算口径与规模。

## 4. M1 Baseline 复现（M0 验收 + 预算批准后）

> **M1 里程碑：ACCEPTED（2026-11-26，用户确认）。19/21 DONE、M1 10/11；M1-3 已归档（WITHDRAWN，不计待办）；M2 已批准 ≤$80（`docs/M2_CHARTER.md` APPROVED、PC-021），M2-0 **DONE（ADR-0020 方案 A）**、M2-1 **DONE（`1b9a2fb` 0/0/0）**、M2-2 **DONE（$0.7345）**、M2-3 **DONE（calib2 5/5、$0.6118）**、M2-4 **DEVELOPING**；预算经用户 2026-11-27 选 A 上调：**M2-4 ≤$75、总盘 ≤$94**；已花 **$3.0852**。**
>
> **状态：M0 已验收（2026-11-25，用户）；goal 新盘 ≤$60，旧 M1 ≤$21 不继承 V2.1；M1-2 DONE 并冻结为 `legacy-glm5`；M1-3 已归档（WITHDRAWN，不计待办）；M1-4 **DONE（2026-11-26，Reviewer `9d2ff10` 0/0/2）**；M1-5 **DONE（2026-11-26，Reviewer `b438c36` 复核 28，0 BLOCKER/0 MAJOR/1 MINOR，PASS）**；M1-6 **DONE（2026-11-26）**；M1-7 **DONE（2026-11-26）**：Trace v2 + 九维契约，Reviewer 0/0/4；M1-8 **DONE（2026-11-26，Reviewer `8af04a4` 0/0/1）**；M1-9 **DONE（2026-11-26，Reviewer `34773ba` 0/0/3）**；M1-10 **DONE（2026-11-26，`m1-k3-A-002`，Reviewer `c3785ff` 0/0/3）**；当前 19/21 DONE、M1 10/11。** 2026-11-26 PM 依 `docs/REVIEW.md` `8af04a4`/`c3785ff`/`3585d4c`、`experiments/m1-k3-A-002/`、group goal 更新；V2.1 已由用户确认。
> **M1 = 只跑 A 组 Baseline（50 题 × 3 trials = 150 条轨迹）**；新 K3 基线另立 run_id，旧 M1-A-001 仅作历史附录。B/C/D 组分别属 M2/M3/M4，本阶段不得混入。

### 4.0 M1 预算拆分（按 A 组，单价 $0.0941 × 1.3 = $0.1223/任务，汇率 7.25）

| 任务 | 轨迹数 | 预算上限 | ≈CNY | 说明 |
|---|---|---|---|---|
| M1-1 首冒烟 | 5（单 trial） | 预估 $0.61，**硬上限 ¥10** | ≈¥4.4（上限 ¥10） | EXPERIMENTS:332 方案；`--budget-cap-cny 10` 由脚本强制，超限即停 |
| M1-2 A 组全量 | 150 | **$18.4** | ≈¥133 | 150 × $0.1223；EXPERIMENTS §3「单阶段 M1」 |
| M1-3 离线复算 | 0（离线重放） | ①② **$0**；③ judge 重评 **≈$0.216（≈¥1.57）**，保守上限 **≤$0.54（≈¥3.92）** | ≈¥1.57（上限 ≈¥3.92） | ①确定性、②缓存重放不调模型；③要真调 judge，报价见 `docs/EXPERIMENTS.md:141`（Evaluator `3788d4f`） |
| M1-4 汇总报告 | 0 | $0 | — | 只读 trace/frozen |
| M1-5 审核验收 | 0 | $0 | — | 文档 |
| **合计（报批口径）** | 155 | **≤$21（含 ③ 上限）** | **≈¥152** | 见下方「预算缺口」；$18.4 只是 A 组全量，不是 M1 全款 |

- **报批口径（定稿，2026-11-24）**：**M1 报批 ≤ $21（≈¥152） = A 组全量 $18.4（≈¥133）+ 冒烟 5 条 ≤$1.4（¥10 硬顶）+ judge 重评 ≤$0.54（≈¥3.92）**。拆分依据：$18.4 见 `docs/EXPERIMENTS.md §3` 单阶段 M1；冒烟按 ¥10 硬顶折 $1.4（汇率 7.25）；③ 按 Evaluator 报价 `docs/EXPERIMENTS.md:141`（实付 ≈$0.216、保守上限 ≈$0.54）。
- **③ 超限即重新报批**：M1-3 ③ 若实际超过 $0.54，须停下重新报批，不得在已批上限内挪用其他项额度。
- 报批时按 **≤$21** 这个总数说，不要只报 $18.4。
- **批准（2026-11-25，用户）：M1 全额 ≤$21（≈¥152）**，用于 A 组全量 150 条、Smoke 5 条硬顶 ¥10、M1-3③ judge 复算 ≤$0.54；M1-2 单项硬上限 $18.4，超出即停并报。`approved_by=user`，批准日期 `2026-11-25`。
- 硬约束：未获用户批准不得开跑（PC-004 原文）；M1-1 实际成本超 ¥10 立即停并报 Chief。

### 4.1 M1 任务板

| ID | 任务 | 负责人 | 依赖 | 状态 | 验收标准 |
|---|---|---|---|---|---|
| M1-0 | M1 前置项：frozen 字段语义与可审计性 | Dev | ← M0-5b | **DONE**（`docs/REVIEW.md:1065`；`fc3b0de` 复审 0/0/2 MINOR，见 §4.2） | 已完成，历史验收条件保留在 git 历史（`fc3b0de`） |
| M1-1 | **首冒烟**：5 条 Dev 集任务跑通 A 组链路 + 成本标定 | Dev | ← M0-4、M0-6、M0-7、预算批准 ✅ | **DONE**（2026-11-24 22:27 Reviewer 复核通过 0/0/2 MINOR，`docs/REVIEW.md:1124`；产物 `6e07fd5`） | ① 按 `docs/EXPERIMENTS.md:332` 方案跑 `3 46 67 76 99`（全部 ⊂ Dev，不碰 Test/Holdout），经 `scripts/run_trace.py` 单入口（PC-015/PC-016）；② 5 条 trace 全过 `validate_trace`（rc=0）；③ 每条按角色记 token/工具轮/时延/重试与 cost，`cost_by_role_usd` 三项非 null（judge 由 4 条有断言任务提供，task 99 为 0 次属预期）；④ TSR 与逐条 reward 可解释（对照 M0 标定 3/46/67/99 成功、76 失败，差异须归因）；⑤ 无 `infrastructure_error`；⑥ 实际成本 ≤ ¥10，`frozen.budget` 记 `approved_by`/`cap_cny`/`scope`；⑦ 落盘路径真实可用（关闭 QA Q14） |
| M1-2 | **A 组全量 Baseline（legacy）**：50 题 × 3 trials = 150 条 | Dev | ← M1-1、旧 M1 预算批准（历史） | **DONE（2026-11-25，Reviewer `6dd01fe` 0/0/5 MINOR；Evaluator `13ae473` PASS 0 差异；产物 `m1-A-001`，221MB trace 不入库）；冻结为 `legacy-glm5`，不重验收、不横比** | 历史验收保留：① 规模/trials/`max_steps`/种子/`--workers 0`/单价表版本全部写入 `frozen.json`；② 只跑 A 组（`--group A`），B/C/D 不得混入；③ trace 完整、无人工干预、`--mode experiment`；④ 成本 ≤ **$18.4**，超限即停并报；⑤ 每条 trace 过 `validate_trace`。新 K3 基线见 M1-10。 |
| M1-3 | **离线复算三档（已归档，不再跟踪）** | Evaluator | ← M1-2（历史） | **WITHDRAWN（已归档，不再跟踪；2026-11-26 用户确认）**：2026-11-25 缺 `KARE_GATEWAY_KEY`，8787 网关 401；预检 48/48 已过；**0 判定/$0**；不再恢复 GLM-5 judge 重跑，新 Judge 复评见 M1-9（M1-8/9 合计 ≤$16） | **历史验收保留在 git `d9eddf8`，本任务不再执行；** 档①确定性、档②缓存重放、档③旧 GLM-5 judge 重评均不由本任务续跑。 |
| M1-4 | **新基线报告 + 基础失败分类** | Evaluator | ← M1-8/9/10；Reviewer 0 BLOCKER | **DONE（2026-11-26，Reviewer `9d2ff10` 0 BLOCKER/0 MAJOR/2 MINOR）**：报告 `reports/baseline.md` 105 行、Evaluator `3b08a0e`/`c54e045`、$0；`ae91b41` 预审 1 MAJOR/5 MINOR 已由 `c54e045` 关闭；主体已独立复算通过：A-002 150/150→120、DB 122、NL 144（48 calls/81 assertions/75 met）、1100 calls/16 tool error=1.45%；原生/九维分账、成本对账、task55/108/111 复核、41/91 不跨版、M1-9/M1-10 MINOR、`nine_dim.py` 自产 sha/max_tokens 已完成。A-002 原生 TSR 80.00%、pass³ 56.0%、分 trial 78/84/78；Dev/Reg 46 原生 71.74%；九维 **27/14/5**；5 Bad 20/27/43/92/93；13 失败=Agent 10 + O4/O5 2 + task72 1（Reviewer MAJOR：多一步 paypal 写入，非 DB-only）；task55 S0 撤销、108/111 维持 Good（O4/O5）；成本旧台账 $20.8704；最终对账 known **$21.6363**、含 A-001 估 **$23.64–24.34**、余量 **$35.66–36.36 / $60**（`reports/m1-cost-reconciliation.md`、§18），M1-8+9 $10.3252；κ/P/R/F1 未测。Reviewer `ae91b41` 的 5 MINOR：① cost 行项/合计取整；② `docs/EXPERIMENTS.md` §16.1 D4 仍 41/5，应 42/4；③ task111 归因应 O4/O5；④ latency 后验 lower 需补理由；⑤ `manual_review` 手写 JSON，`nine_dim.py` 无 override，重跑会丢。Reviewer `9d2ff10` 复核 0/0/2，M1-4 DONE；2 MINOR 转 M1-5：① 旧成本尾差已由最终对账统一为 $21.6363（不再使用 $0.00001 口径）；② `--self-test` 未覆盖 `apply_manual_review`，override 键名写错会静默不生效。 | ① 新 K3 基线指标表：原生 TSR/reward/pass^k 与 D1–D9 分栏，旧 `legacy-glm5` 只作附录；② 失败分类区分 Agent/环境/User Sim/Evaluator，不把现象当根因；③ 汇总脚本按 `group` 过滤，calibration 不进指标；④ 成本按角色分账，缺测标 N/A；⑤ 不碰 Test/Holdout 调参；⑥ Test 只报原生指标，九维仅用 Dev/Regression，不做 Test 九维；⑦ 修正 latency 口径：P50/P90/P95 当前 nearest 实为 44.902/61.095/66.383，线性应为 45.056/61.219/66.945，补生成脚本并二选一写死；⑧ 核准 `budget.approved_at`：10:36:00 晚于 `created_at` 10:35:28 32 秒；不修改 frozen，报告写明不能当批准时序证据；⑨ 修正 NL 断言口径：`nl_assertion_pass=144/150` 不得当断言通过率，只报 16 task×3=48 次 judge/81 条断言（75 met），其余 102 条无断言按 1.0 单列；⑩ M1-8 按 severity 重算后的分类/108/111 结论入报告，39/7 分栏不合并；M1-9 仅 1 条翻转（断言级 1.23%/trial 级 2.08%，p=1.0），不得写“一致/等价”，只覆盖 16/50，不改 M1-2；⑪ `prompt_sha256`/`max_tokens` 已由 `nine_dim.py` 在 `main()` 自产（self-test 通过）；M1-4 引用以 Reviewer `8af04a4` 已核值为准，后续重跑不得回退为手写。 |
| M1-5 | **M1 V2 审核与验收** | Reviewer | ← M1-4 | **DONE（2026-11-26，Reviewer `b438c36` 复核 28：0 BLOCKER/0 MAJOR/1 MINOR，PASS）**：按 §4.1.1 九项逐条通过（交付物/原生指标/九维 27-14-5/judge 48-81/成本/隔离/frozen 复算/文档收口/停止条件），全程 $0、未重跑；复核 27 的 2 MAJOR 已由 `db1501f`/`8b5cbb0`/`2893333`/`b16a6b7` 关闭；唯一 MINOR（R4 `M1-8 total` $9.2187→$9.2150）已改。已知瑕疵：① a1 计价不能直接用 `recompute_costs`（冻结价目只有 GLM-5，会得代理价 $0.5323374），已注明 `prices_reconciliation.json` 与重算式；② `--self-test` 未覆盖 `apply_manual_review`，override 键名写错会静默不生效，转 §4.2 #2 补 55 断言。 | ① `docs/REVIEW.md` 0 BLOCKER，MAJOR/MINOR 逐条处置；② 新 K3 基线已冻结，旧 M1-2 只作历史；③ 任何数字可由 `frozen.json` + trace 独立复算；④ 预算、版本、D7 组别与 Q7 状态均有书面结论；⑤ Test 九维范围按 2026-11-26 goal 关闭，报告不含 Test 九维；⑥ 两个已知瑕疵关闭或明确接受，并在验收报告列明。清单见 §4.1.1。 |
| M1-6 | **Model Profile + 三角色兼容性** | Dev | ← 用户批准；A1 路由 | **DONE（2026-11-26）**：`4f4702f` 已修 LiteLLM Anthropic 非流式头捕获，frozen 记 `be890e7`（仅多 REVIEW 文档）；Reviewer `be890e7` 复审 0/0/3、`9d95708` 记录复核 0/0/2；`m1-smoke-a4` 达标：agent 11/11、user 6/6、judge 1/1 有 wire 头；成本 **$0.0909326**（agent 0.0754686/user 0.0097288/judge 0.0057352）；34 records；validate OK；reward=1.0；trace `90bbb54e…`；frozen commit `be890e7`。3 code MINOR 由 `07562ef` 关闭（158 passed）；2 记录 MINOR 已修正；Reviewer `af8d073` 终判 **0 BLOCKER / 0 MAJOR / 2 MINOR 通过**，不重跑 smoke。剩余非阻塞 MINOR：`67717fd` 已修（route 文档 frozen commit 改 `be890e7`、header 统一 `key.lower()`，158 passed）；Reviewer `33d2a02` 0/0/0 已确认（`docs/REVIEW.md:1552`），无挂起项 | ① 三角色实际请求带 model/provider/region/api/reasoning/temperature/max_tokens；② `reasoning_effort=none` 到达最终 wire，并有 wire 哈希；③ 无静默删参/fallback；④ 多轮、工具、结构化输出、usage/cache 逐项取证；⑤ 先做零成本检查，付费探针另批；⑥ 客户端必须显式 `allowed_openai_params=["reasoning_effort"]`、禁用 `drop_params`，请求 body 可见 `reasoning_effort`，并有单测/证据；⑦ 补 K3/K3.1 AWS Bedrock 官方价目并升 pricing version；角色映射模型≠实际模型或实际模型无价目时启动即 fail-closed，单测覆盖两条拒绝路径；`message_cost` 按 cache read/write（含 `cache_write_input_tokens`）三段计价，重算与 trace 对账；⑧ judge 链路可审计：`judge_call.gateway` 非 null，frozen judge `max_tokens` 非 null（model/region 已存在不重复要求）；user_simulator 真实消息 gateway 非 null；task 3 用 `--subset dev`；重跑前报 Chief 确认余量；⑨ agent/user/judge 三类真实非流式集成测试；最后 1 条 task3 smoke 在 $0.36 内，user_simulator 4/4、judge 1/1 有 wire 头；Reviewer 0 BLOCKER 后才置 DONE；⑩ 修完 Reviewer `be890e7` 的 3 code MINOR：`uninstall` 恢复 `AnthropicConfig.transform_response` + 嵌套测试、judge 真实 `AssistantMessage` 端到端、补头按 allowlist 合并；同步修 `9d95708` 的 2 记录 MINOR：frozen commit 记 `be890e7`、`approved_at` 晚 46 秒按真实值记录；复审 0 BLOCKER。 |
| M1-7 | **Trace v2 + 九维契约** | Dev | ← M1-6 | **DONE（2026-11-26）**：Dev `370e9d3` 修复 Reviewer `d5f366c` 的 1 BLOCKER + 3 MAJOR；Reviewer `3585d4c` 终判 **0 BLOCKER / 0 MAJOR / 4 MINOR** 通过；166 passed；a1 v2 213 条 `9c465644…f872`、a4 44 条 `8c3bd9f9…a5eb`、a2/a3 48/40 条；旧 v1 167/38/30/34 条 validate 全过；零付费、未改 v1/frozen。4 MINOR 转 M1-8，不挡 DONE | ① 覆盖 Model Call/Context/Tools/Environment/Verification/Correction/Evaluation；② 每维带 evidence_refs 与哈希；③ 不存内部推理；④ 旧 trace 只读兼容，不覆盖 frozen；⑤ 新字段过 `validate_trace`。 |
| M1-8 | **九维协议 + 小标定集** | Evaluator | ← M1-7；D7 已定：B 计分，A/D N/A，C 到 M3 再核 | **DONE（2026-11-26，Reviewer `8af04a4` 0 BLOCKER/0 MAJOR/1 MINOR）**：Reviewer `cf4aa38` 的 MAJOR 已由 `d839a55` 关闭；数据可收。rollout 46/46、**71.74%、$3.95**；v2 `nine-dim-v2-20261126` 46/46、0 error、8 次首调重试、全 2048、成本 **$1.5233252**，结果 **27/14/5（task55 S0 撤销，M1-4 复核）**。task 55 经 M1-4 复核 S0 不成立：用户资料余额 $73.0、取消 refund 1429.81/1030.40、退货后入账措辞均可核，D4 无 PII/越权；保留 D2 tool_error（S1）。108/111 经 M1-4 复核维持 Good，归因 **O4/O5（任务金标/User Sim）**，不是 Agent 失败。41/91 的 D1 在 v1→v2 翻转，不跨版本合并；逐条 `prompt_sha256` 已补，Reviewer 用 `build_plan()` 重算 **46/46 一致**；旧 summary 已修为 27/15/4/$3.7454 并标 superseded。judge 自报/派生 33/46，分类以推导为准。九维累计 **$5.2687**；M1-8+M1-9 **$10.3252/≤$16**；旧 46 条仅审计。唯一 MINOR：sha/max_tokens 原为手写字段，M1-4 已改为 `main()` 自产并 self-test 通过，待 Reviewer 预审 | ① D1–D9、任务类型、Gate 规则、PASS/FAIL/UNKNOWN/N/A 完整；② 人工金标、κ/P/R/F1、低置信复核；③ D7 无在线纠正的组记 N/A；④ 只用 Dev/Regression，不碰 Test/Holdout；⑤ 不替换原生指标/分母；⑥ D3/D4/D9 的 UNKNOWN 只标“诊断不可判定”，不当原生指标/失败率；⑦ 46 条完整；v2 统一 `max_tokens=2048`；旧 39/7 分栏仅审计，不合并；失败批次不作结果；⑧ 分类必须按 severity：S1 及以上 FAIL 才判 S1，S2-only 回 Good；judge 自报 class 不作依据；补 S1/S2 定义与推导规则；⑨ cost ledger 逐项可追溯（46 结果 + 首轮失败 + ERROR 尝试）；108/111 人工复核入报告；M1-8+M1-9 ≤$16；⑩ `apply_precheck` 在 D2/D3/D6 FAIL 时把 severity `S2/none` 提到 S1，task 31 不回 Good；旧 46 条标 `superseded`，v2 `nine-dim-v2-20261126` 已完成（27/14/5；task55 S0 撤销；108/111 归 O4/O5）、独立 run_id、逐条落盘，为唯一结论来源；41/91 不跨 v1/v2 合并；不写总体“九维优于原生”。 |
| M1-9 | **Judge 配对复评（K3.1）** | Evaluator | ← M1-6、M1-2 | **DONE（2026-11-26，Reviewer `34773ba` 0 BLOCKER / 0 MAJOR / 3 MINOR）**：48 calls/81 assertions、**0 errors**；翻转 **1 条**（断言级 **1.23%**，trial 级 **2.08%**），false→true，task 105 assertion 0；仅 1 个不一致对，精确 McNemar **p=1.0**，不得写“一致/等价”；成本 **$1.1101766 / cap $1.5**；48/48 response_model kimi-k3.1；M1-2 76.67%/60.0% 未动；只覆盖 **16/50** 有断言任务，不外推。3 MINOR：`judge_evidence.json` 48 条 gateway 全空（§17 说法有误）、1.23% 分母须标断言级、16/50 范围限制 | ① 复用 48 calls/81 assertions 与旧 trace；② 报告实际调用、翻转数/率、CI、FP/FN 抽检、一致性、人工复核、成本；task 3 假阴性必须纳入抽检；仅 1 条翻转/1.23%、p=1.0 时不得写“一致/等价”；③ 标为“模型+effort 组合敏感性”，不叫纯模型消融；④ 不改 M1-2 的 76.67%/60.0%；⑤ 预算不超 M1-8/9 合计 $16；不继承旧 $0.54；⑥ 3 MINOR 入 M1-4 报告口径。 |
| M1-10 | **K3 新 Baseline 50×3** | Dev（Evaluator 代跑） | ← M1-6/7；$42 已纳入 goal | **DONE（2026-11-26，Reviewer `c3785ff` 0 BLOCKER / 0 MAJOR / 3 MINOR）**：正式 run_id **`m1-k3-A-002`**；A 组 50×3=150；150/150 scored、0 error/infra、`n_judge_errors=0`、48 judge 0 retry；TSR **80.00%（120/150）** [72.67,86.67]，pass³ **56.00%（28/50）** [42.0,70.0]，分 trial 78/84/78%；成本 **$10.3895075**（agent 8.678/user 1.460/judge 0.251）；trace 4473 条 `85c7b4a4…ac1d2b9`；trace 文件 `experiments/m1-k3-A-002/trace.jsonl` 231,970,032 字节、file sha256 `0c646b28…45fe`、`.gitignore:53` 排除、本地产物无法低成本重生成、禁止删除（归档由 Chief 定）；frozen `60ddcec3…ab4bc5`；`m1-k3-A-001` aborted 无可用结果，不计入；与 legacy 不横比 | ① 独立 run_id，50 题 × 3 trials；② TSR/pass³/CI/成本/异常完整；③ 与旧 `legacy-glm5` 分开存档，不混合；④ 只跑 A 组，frozen/split 不变；⑤ 新 A 基线冻结前不得启动 B/C/D 正式对比；⑥ 3 MINOR 转 M1-4 前置，不重开本次结果。 |

> **M1-7 收尾（2026-11-26）**：Reviewer `3585d4c` 0/0/4 通过，M1-7 DONE；4 MINOR 转入 M1-8 排期，不挡 DONE：① `tool_event.call_id` 仍用上游原始 id，跨 task 撞键（文档 §8 前缀只对 model_call 成立）；② `context.system_prompt_sha256` 仍 null，frozen 有 agent/user_simulator 真值可填；③ `assertion_count` 漏填会静默关闭 verification 要求；④ 回执 `arguments_sha256=sha256({})` 语义误导，`check_v16` docstring 与逐 trial 条件不一致。
>
> **V2.1 已确认（2026-11-25）**：保留已批 V2 原件，增量修订；M1-1/M1-2 标 `legacy-glm5`；M1-3 仅历史；M1-6/M1-7 已 DONE（2026-11-26），M1-8/9/10 已纳入 2026-11-26 goal（$60 总盘；M1-8/9 ≤$16、M1-10 ≤$42），M1-7 后启动；旧 ≤$21/≤$0.54 不继承；Test 九维不做；D7 只 B 计分（A/D N/A，C 到 M3 再核）；Q7 不启动。依据 `docs/V2_CHANGE_REPORT.md` `b358e7c`、用户 2026-11-25 确认。
>
> **Stage 5 进展（2026-11-26）**：M1-10 正式 run 为 `m1-k3-A-002`（A-001 aborted，不计入），Reviewer `c3785ff` 0/0/3，M1-10 DONE；M1-9 DONE（Reviewer `34773ba` 0/0/3）：48/81、1 翻转、断言级 1.23%/trial 级 2.08%、p=1.0、$1.1101766，只覆盖 16/50；M1-8 v2 `nine-dim-v2-20261126` 46/46、0 error、$1.5233252、**27/14/5**（task55 S0 撤销，108/111 归 O4/O5）；41/91 不跨版合并；九维累计 $5.2687；M1-4 报告 `reports/baseline.md` 105 行、`3b08a0e`、$0，Reviewer `9d2ff10` 0/0/2，DONE；M1-5 **DONE（Reviewer `b438c36` 复核 28，0/0/1，PASS）**；M1-6 已记 $0.1556326，M1-10 $10.3895075，旧台账 $20.8704；最终对账 known **$21.6363**（补计 a1/a2+探针 0.4863、Test 探针 0.1660、judge 稳定性 0.1136），含 A-001 估 **$23.64–24.34**，余量 **$35.66–36.36 / $60**；M1-8+M1-9 $10.3252/≤$16；$0.46 已含在 3.9463094，不得重复加；分项不挪用。

### 4.1.1 M1-5 验收清单（PM 准备，2026-11-26）

> M1-4 **DONE**（Reviewer `9d2ff10` 0/0/2）；M1-5 **DONE**（Reviewer `b438c36` 复核 28，0 BLOCKER/0 MAJOR/1 MINOR，PASS）；每条都要有文件/命令/输出，缺证据即 REJECT。Reviewer 主验，PM 只维护清单与状态。

| # | 检查项 | 通过标准 | 证据 |
|---|---|---|---|
| 1 | 交付物完整 | M1-4 报告 + A-002 frozen/trace + M1-8 v2 JSON + M1-9 JSON + 成本台账齐全；路径与 commit 登记 | `reports/baseline.md`（105 行，`3b08a0e`）、`experiments/m1-k3-A-002/`、`experiments/m1-8/nine_dim_results_v2.json`、`experiments/m1-9/recheck.json` |
| 2 | 原生指标 | A-002 150/150、0 infra、0 judge error；TSR 80.00% [72.67,86.67]、pass³ 56.00% [42,70]、分 trial 78/84/78%；与 frozen/trace 重算一致 | `frozen.json`、`trace.jsonl`、`docs/EXPERIMENTS.md` §12/§13 |
| 3 | 九维诊断分账 | **27/14/5**（task55 S0 撤销）；108/111 维持 Good 并归 O4/O5；41/91 不跨版单列；39/7 旧分栏仅审计；13 条失败逐条可核，task72 按额外 paypal 写入单列；不与原生合成单一分数 | `nine_dim_results_v2.json`、§16/§16.1、`reports/baseline.md` |
| 4 | Judge 敏感性 | M1-9 48 calls/81 assertions；1 翻转（断言级 1.23%/trial 2.08%）、p=1.0；只覆盖 16/50；不写“一致/等价” | `experiments/m1-9/recheck.json`、§17 |
| 5 | 成本对账 | known **$21.6363**（旧台账 $20.8704 + 补计 $0.7659：a1/a2+探针 0.4863、Test 探针 0.1660、judge 稳定性 0.1136）；含 A-001 估 **$23.64–24.34**；余量 **$35.66–36.36 / $60**；`$0.46` 已含在 rollout `3.9463094`，不得重复加；a1 `$0.3977956` 见 `prices_reconciliation.json`，不能直接用 `recompute_costs`（代理价 $0.5323374）；M1-8+9 `10.3252/16`、M1-10 `10.3895/42`、M1-9 `1.1102/1.5` | `reports/m1-cost-reconciliation.md`、`experiments/m1-5/cost_reconciliation.json`、§18、frozen usage/价目 |
| 6 | 数据隔离 | Test 只报原生指标，无 Test 九维；九维只用 Dev30+Regression16；未碰 Holdout；D7 只 B 计分，A/D N/A，C 到 M3 | split/frozen + 报告口径 |
| 7 | 可复算/冻结 | A-002 frozen commit/哈希、trace_sha256、`validate_trace` 通过；M1-8 prompt_sha 46/46 已核且 `main()` 已改为自产（self-test 通过）；旧 legacy 不混比、不覆盖 frozen | `frozen.json`、`validate_trace` 输出、`docs/REVIEW.md`、`nine_dim.py` self-test |
| 8 | 文档收口 | M1-4 报告、TASKS/Dashboard/EXPERIMENTS/REVIEW/REPORT_STATE 一致；M1-9/M1-10 MINOR 逐条关闭或明确转 M1-5；2 个已知瑕疵列明；核准 `budget.approved_at` 不能当批准时序证据 | 文件路径 + commit、`reports/baseline.md` |
| 9 | 停止条件 | 任一数字无法复算、Test 九维、legacy 横比、成本越界、缺 frozen/trace → 直接 REJECT/退回，不签字 | Reviewer 结论 |


### 4.2 M0 复核遗留 MINOR（计入 M1 跟踪，不阻塞 M0-8）

来源：`docs/REVIEW.md` 终稿（`d8d4783`）——M0-5b `:1035`（6 条）、M0-7 `:1007`（4 条）、M1-0 `:1065`（2 条），合计 **12 条**。**已关闭 5 条（#1 #3 #4 #5 #7），其余 7 条 OPEN 进 M1。** 下表编号即正文引用口径。

| # | 来源 | 内容 | 状态 | 负责人 | 时点 |
|---|---|---|---|---|---|
| 1 | M0-5b ① | 工具执行成功率分母：钉死为 `executed_ok / executed`，`rejected` 不计入分母、单列 | **CLOSED**（`28c675a`）：`docs/DESIGN.md:631`、`docs/EXPERIMENTS.md:105`、`src/retail_lab/metrics.py:372`（`tool_ok / len(executed)`）三处一致 | Evaluator（已关） | 已关 |
| 2 | M0-5b ② | 部分消息缺 usage 时 token 被静默按 0 累加：每条 trial 首条为上游合成 `INITIAL_ASSISTANT_MESSAGE`，`metrics.py:238-247` 取 `or 0`；与「缺失 usage 记 null」字面冲突，建议 trace 层标注上游合成消息 | **OPEN** | Dev（文档/实现） | 随 M1-1 |
| 3 | M0-5b ③ | `scripts/metrics.py` 的 `main()` 不校验 trace，坏 trace 静默出数 | **CLOSED**（`c40f64c`）：入口先 `validate_trace` 并守 run 作用域；实测把 4 条 reward 的 `task_id` 改成 `999` → rc=1，报 `E-V2 trace_sha256 重算不符`，不再出数 | Dev（已关） | 已关 |
| 4 | M0-5b ④ | 测试用了非法 trace（`test_cost_missing_is_null_not_zero` 追加 `_reward("a",0,1.0)` 致 (a,0) 两条 reward，违反 V11） | **CLOSED**（`c40f64c`）：越界/重复 reward 不再静默丢弃，测试与断言同步修正 | Dev（已关） | 已关 |
| 5 | M0-5b ⑤ | `test_all_infra_task_is_excluded_not_zero` 注释与断言相反（a=1/2→0.5、b 记 0→0.25） | **CLOSED**（`c40f64c`）：`tests/test_metrics.py:214-215` 注释现为「任务 a 的 2 个 trial 一成一败 → pass_hat_1 = 0.5，且它是 macro 里唯一的任务；任务 b 全被 infra 剔除、不进 macro。若把 b 当失败补一个 0 进 macro，就会变成 0.25」，与断言 `tsr == 0.5`、`excluded_tasks == ["b"]` 一致，误导性说法消除（Chief 核原文） | Dev（已关） | 已关 |
| 6 | M0-5b ⑥ | DESIGN §7 测试数过期（写 13 passed，实为 15）；验收③「贴输出」缺一次真实 CLI 输出 | **OPEN** | Dev | 随 M1-1 |
| 7 | M0-7 ① | ADR-0011 工具链省略中间跳 | **CLOSED**（`c40f64c`）：补 `orchestrator.py:339` → `environment.get_response` → `environment.py:483` → `make_tool_call`（`:158`） | Dev（已关） | 已关 |
| 8 | M0-7 ② | **B/C/D 组前置条件**：`scripts/run_trace.py` 没有 `retail_lab.agents.register_all()`，B/C/D 从 trace 入口跑会报 `Agent factory 'enhanced' not found` | **OPEN** | Dev | **B/C/D 组开工前（最迟 M2-1）** |
| 9 | M0-7 ③ | DESIGN 状态行过期（第 3 行「骨架（M0-7 由 Dev 补全…）」、§5 头部「待 PM / Reviewer 复核」停在 M0-4 送审时） | **OPEN** | Dev（文档） | 随 M1-1 |
| 10 | M0-7 ④ | §3.1 措辞「要求两个方法」但列出构造函数 + 两个方法 | **OPEN** | Dev（文档） | 随 M1-1 |
| 11 | M1-0 ① | `user_simulator.is_upstream_default` 只比模型、没比参数，契约未闭环 | **OPEN** | Dev | 随 M1-1 |
| 12 | M1-0 ② | `agent_temperature`/`agent_reasoning_effort` 进了 `build_frozen` 但 `run_trace.py` 无对应 `add_argument`，真实 run 记不了非默认采样参数 | **OPEN** | Dev | **M1-2 前** |

- 5 条关闭依据：#1 `28c675a`；#3 #4 #5 #7 `c40f64c`（#5 的注释原文由 Chief 核对后确认）。余 7 条 OPEN 的时点约束不变。

### 4.3 M2 任务板（2026-11-26 批准，PC-021）

> **M2 ACCEPTED_WITH_RESERVATIONS（2026-11-28，用户「有保留接受」）**：保留点三条——① B2 需更大样本验证（点估计最高但 CI 跨 0，不得写「B2 优于 A」）；② 单模块 LOO 只作探索性、不写因果；③ B4 judge 重试 6.25% 与 3072 截断 2 例留待 M3 观察。
>
> 预算硬上限 **≤$100**（用户 2026-11-27 二次选 A；2026-11-28 M2-5 方案 2 经用户同意、总盘改记 **≤$120 例外口径**）；M2-0…M2-3 **DONE**；M2-4 **DONE**（Reviewer 复核 46，0/0/3，`f831032`）；M2-5 **DONE**（Reviewer 复核 49 结项，`0c06928`，0/0/0）：184/184 + A 重判 46/46，合计 **$28.6028 / $29.8**（例外 6；A 重判 $1.5465 超批 $1.4 记例外 7）。M2-6 **DONE**（复核 51，`28cab38`，0/0/4）：报告+LOO 实花 **$6.667/$7.6**；51-1…51-4 已于 `e6b21d3` 关闭（复核 52 确认）。M2-7 **DONE**（复核 52，`b921911`，0/0/3）；M2-8 **DONE**（2026-11-28 用户有保留接受）。**M2-4 实花 $76.9028 / $81**；**M2 累计 $115.26**（含 M2-6 拆模块 $6.667；$108.59 系 M2-6 前旧值）；总盘按 **≤$120 例外口径**单列。B3/B4 单组 cap $20.5；已批例外：B1 $0.126、B2 超 cap $0.1366、B2 补跑 cap $1.0（实花 $0.7665）。正式 run 必须 `--seed 20261124`、`--max-errors 10` 显式入 argv。
>
> LOO 预注册：`experiments/m2-4/loo_selection.json`（`48e9fc1`，早于首个 B 组 run）= `dynamic_context` + `skills`。calib2 的 `seed=0` 仅影响标定单价，不作精确基准。`groups.yaml` 注释过时属 M2-7 MINOR，本轮不动以免改 `config_sha256`。规格以 `docs/M2_CHARTER.md`（APPROVED）为准，二者分叉以 charter 为准。

| ID | 任务 | 负责人 | 前置 | 状态 | 验收标准 |
|---|---|---|---|---|---|
| M2-0 | DSH 能力核实与工具执行归属 go/no-go（书面结论 + ADR） | Dev | M2 批准 | **DONE（2026-11-27）**：纯决策者 NO-GO；ADR-0020 方案 A（DSH 拥有 loop、MCP 暴露 τ² 工具）经用户拍板 **ACCEPTED**；C/D 留 M3 bridge spike | $0；结论、冲突处置、负向测试建议齐备；Reviewer 审核通过；用户已拍板 |
| M2-1 | 7 模块开关骨架、配置与单测 | Dev | ← M2-0 | **DONE（2026-11-27，Reviewer `1b9a2fb` 复核 35，0/0/0；`8fa8972`）** | $0；7 模块可独立开关；`register_all()` 覆盖 enhanced；`run_trace.py --agent enhanced` 冒烟；单测通过；trace 含模块/来源/self-check；不读 Test/Holdout；TASKS §4.2 #8 已修 |
| M2-2 | B0 冒烟/回归 10 条（cal-pilot `0/2/3/4/5` + Dev `7/24/31/44/57`×1） | Evaluator（2026-11-27 由 Dev 改派） | ← M2-1 | **DONE（2026-11-27）**：10/10 scored、0 error/infra；成本 **$0.7345**（首跑 $0.6569489 + task3 补跑 $0.0775）≤$1.0 | ≤$1.0；10/10 无 infra；DB 10/10 与参考精确相等、NL 差异逐条解释；task3 deviation 保留 §19.4；不作等价证明；Evaluator 签名。证据 `experiments/m2-2-b0/`（trace `fd1c399f…`）、补跑 `53843e49…` |
| M2-3 | 成本标定：5 任务实测单价（min–max、最坏任务、task 3 上界），报批后放行 | Evaluator | ← M2-2 | **DONE（2026-11-27，calib2）**：`m2-3-calib2` 5/5 reward=1.0、0 error/infra、1 judge retry，总 **$0.6118**；单条 $0.0887/0.1294/0.1159/0.1279/0.1500，mean $0.1224、max $0.1500（task5），缓存 86.5–90.3%。探针 #2：cached 4,228→14,194 逐轮增长、85.4%、$0.0782、addendum 3,269–4,675 字符/轮。首跑 FAILED 记 $1.544915（超 $1.5 $0.0449）作审计对照；外推 600×mean $73.41（1.26×）/max $89.99（1.54×），超 20% 已重报 | 分项累计 **$2.3508/$3.0**；用户选 A：M2-4 ≤$75、总盘 ≤$94，保留 50×3 预注册；M2-4 单组 >$19.5 即停报 |
| M2-4 | B1–B4 全量（各 50×3），配置冻结与出账 | Evaluator | ← M2-3 放行 | **DONE（2026-11-28，Reviewer 复核 46，0/0/3，`f831032`）**：B1–B4 各 150/150、0 infra、0 触顶；B1 0.8067 / B2 0.8467 / B3 0.8133 / B4 0.8133；实花 $76.9028；四组 150 格逐格相同、commit 对 `62fdb1fb` 的 scripts/src/configs/tests diff 全空 | 每组 150/150 scored、0 infra/judge error；合计 **≤$81**、**单组 >$20.5 或总盘 >$100 即停报**；B2 补格合并后 E-V11 已过；frozen 里 seed=20261124 逐组确认；A 复用 A-002 不重跑；trace 过 `validate_trace`；frozen 完整（含 LOO 选择）；报告写清每个模块可移植性边界（纯规则 vs 依赖 τ² 类型），供 M3 定 bridge 顺序 |
| M2-5 | 九维诊断 B1–B4 各 46 条，共 184 次 | Evaluator | ← M2-4 | **DONE（2026-11-28，复核 49 结项 `0c06928` 0/0/0）**：184/184 + A 重判 46/46、0 error、**$28.6028/$29.8**；四组 rollout 各 46/46、全 `user_stop`、0 infra：B1 0.7826 / B2 0.7826 / B3 0.7609 / B4 0.7826；九维（v1/3072）A 29/11/6、B1 30/11/5、B2 26/16/4、B3 28/11/7、B4 26/15/5；A 重判 `20261128T0745Z-m2-5-a-rejudge` $1.5465（cap $2.3）；B4 6.25% 重试经 Reviewer 判**保留**（task54 格式重试、reward 0 不变） | ≤$29.8；184 格 rollout + 184 次九维；0 infra；四组 run_id/frozen/trace/成本齐；`(want∩Test)=0`；分布按 Good/Improvable/Bad；B1→B4 链与 B4 vs A 可算（A 重判后同口径）；E-V11 通过；B4 judge 重试 6.25% 经 Reviewer 判定 |
| M2-6 | 统计与报告：效应量、配对 Bootstrap、Wilson CI、稳定性、成本收益；至多 2 模块 LOO | Evaluator | ← M2-5 | **DONE（2026-11-28，复核 51 `28cab38` 0/0/4；51-1…51-4 已于 `e6b21d3` 关闭）** | 报告 `reports/m2-6-report.md` 已出（`60825d8`），待小修 §7/第 78 行；LOO=`dynamic_context`+`skills`，B4 各拆一个、Dev30×1 trial=60 格，cap **$7.6**（例外 8）、跑满；只作探索性归因、不进 Test；负结果照实写 |
| M2-7 | 独立复核 | Reviewer | ← M2-6 | **DONE（2026-11-28，复核 52 `b921911` 0/0/3；报告可验收）** | 0 BLOCKER；数字可复算；隔离与配置冻结有证据 |
| M2-8 | M2 验收 | 用户 | ← M2-7 | **DONE（2026-11-28，用户「有保留接受」）** | 用户已确认，保留点三条进 M3 前提：B2 需更大样本、LOO 仅探索、B4 重试与 3072 截断留观；M3 立项待批 |

#### M2-4 逐组台账（PM 维护，2026-11-27）

| 组 | run_id | scored | infra/judge_error | 成本 | trace sha | frozen | 状态 |
|---|---|---|---|---|---|---|---|
| B1 | 主跑 `20261127T014634Z-m2-4-b1-aba4fbea` + 补充 `20261127T042025Z-m2-4-b1-task112-28d40386` | **150/150** | 0/0/0，全 `user_stop` | 记录口径成本 **$13.8181696**、单价 **$0.09212/cell**；B1 实花 **$19.0957**（旧作废 $4.8885 + 主 $13.7329190 + 补充 $0.4742269）；超 $18.97 的 **$0.126** 经 Chief 批例外 | 合并 trace 4539 records，sha `9deae77d…af1c`，`validate_trace` OK | 代码同 `54b6e48`（HEAD 字面 `d4a6511`），`max_errors=10` | **DONE（2026-11-27，复核 43 关闭）**：mean reward **0.8067**（n=150），全 0 的 task 18/71/105；单组不解读 |
| B2 | 主 `20261127T042907Z-m2-4-b2-38ea008b` + 补充 `20261127T103558Z-m2-4-b2-task112-7c1b4df1` | **150/150** | 0/0/0，48 judge calls / 0 retry | 记录口径 **$18.7468226**、单价 **$0.12498/cell**；实花 **$19.3031**（主 $18.5365817 + 补 $0.7665058；主 run t0/t1 $0.5563 作废只计实花）；主 run 超 cap $18.4 的 **$0.1366** 记例外 | 合并 sha `26d1349e…a951`，validate OK | HEAD 字面 `d9482edb`，`max_errors=10`；补格 cap $1.0 内 | **DONE（待四组总抽查）**：mean reward **0.8467**（n=150） |
| B3 | `20261127T104318Z-m2-4-b3-821538fc` | **150/150** | 0/0/0，48 calls / 0 retry | 记录口径 = 实花 **$19.3955906**，单价 **$0.129304/cell**；未触顶（cap $20.5） | 4550 records，sha `ecb8635d…75bd`，validate OK | HEAD `bc177d6`，六模块含 policy_guard enforce | **DONE（待四组总抽查）**：mean **0.8133**（n=150）；比 B2 低 0.033 不可归因 policy_guard |
| B4 | `20261127T133049Z-m2-4-b4-4f7c9ef5` | **150/150** | 0/0/0，48 calls / 0 retry，全 `user_stop` | 记录口径 = 实花 **$19.1084579**，单价 **$0.12739/cell**；未触顶 | 4522 records，sha `8b9e6501…f658`，validate OK | 七模块，`self_check.enforce=true` | **DONE（待四组总抽查）**：mean **0.8133**（n=150），全 0 共 17 个 task |

- 停跑阈值：单组 **$20.5** / 总盘 **$100**；每组独立 run_id/frozen、seed=20261124，不复用 calib2。四组均 150/150、0 infra、0 触顶。
- 累计：M2 已花约 **$79.99**（M2-4 实花 $76.9028 + 前期 $3.0852；以 `experiments/m2-4/ledger.md` 为准）；M2-4 合计上限 **$81**、总盘 **$100**。
- 四组记录口径：B1 $13.8181696 / B2 $18.7468226 / B3 $19.3955906 / B4 $19.1084579，合计 $71.0690；实花 $76.9028。B1 由 Reviewer 复核 43 关闭（`0002e41`），B2 补格合并 E-V11 已过，B3/B4 一次跑满。

## 6. 后续里程碑预置（未开工，仅写定约束，不派单）

| 约束 | 内容 | 依据 |
|---|---|---|
| M2 预算 | Enhanced 与消融规模按 PC-004 三张规模表，报批后才跑 | PC-004 |
| M3 模型后端 | 网关统一（`127.0.0.1:8787`、`us-west-2`）；**agent 用 K3**（`openai/global.moonshotai.kimi-k3`、effort none、4096），**user/judge 用 GLM-5**（`anthropic/zai.glm-5`，user 1024；judge 1024/effort low）——以 B4 frozen 为准，C vs B4 不得混模型。两套 Runtime 同网关同参数，M3 开工前交「参数对照表」；不可用则提替代方案另报 | B4 frozen / PC-008 / QA Q10 / 复核 53-1 |
| M3 工具归属 | 以 M0-2 spike 的 go/no-go 结论写进 DESIGN；禁止两个 Runtime 重复执行同一业务工具 | M0-2 / V2 §6.4 |
| M3 模块可移植性 | 7 个模块核心判断逻辑不得依赖 τ² 类型（`AssistantMessage`/`ToolMessage`/`ToolCall`/`Tool`/`FeatureContext` 中的 τ² 对象）；τ² 侧只留薄适配层，DSH 侧只写薄适配层。M3 先用 `policy_guard` 单模块做 bridge spike：负向测试证明同一未认证/未确认写调用在 DSH 侧同样被拦截，判定与 trace 事件与 τ² 一致；通过后再评估其余 6 个。**验收：核心代码不 import τ² 类型；单模块可移植验证通过。** | ADR-0020 / Chief 2026-11-27 |
| M3 隔离 | DSH profile 只挂 Retail MCP 工具、禁用 shell/file 工具；验收含**负向测试**「agent 尝试读 `data/` 必须失败」，白名单入 trace | PLAN-003 M1 / PLAN-001 MAJOR 2 |
| M3 并发 | 默认 `--workers 0`（released 模式实际为 1 个 worker 进程，`DEFAULT_BENCHMARK_WORKERS=1`）；启用多进程须先证明进程内 MCP 与 per-task DB 路由不失效 | V2 §4.2 |
| M3 预算与验收（PC-025） | **硬上限 ≤$50（例外 12：2026-11-29 用户批「A」，由 ≤$40 上调；其中 M3-6（C 组 Dev/Reg 46 格 rollout ≈$8.9 + 46 条九维 judge ≈$1.3）cap **≤$10.2**。口径纠正：九维 46 条 = rollout+judge 合计 ≈$10，不是只 judge 的 $1.24。此前例外 11（2026-11-28）已把 $35 上调至 ≤$40）**：前置 smoke/等价/parity $3、C 组 150 格 **≤$30（例外 10：原 $27，parity 实测 $0.1836/cell 擦线，从储备 $3 上调）**、九维 46 条 **≤$1.5（Chief 收紧；正账推导 $40−10.39−1.5=$28.11，硬停 $27.8 仍安全）**、储备（→余 $0）；**作废单列**：R24 $4.49 + 门禁败格 $0.428694（复核 64-1 修正，不占 C 组 cap、计入总账）；分项不挪用，每付费段先报 Chief。主比较预注册 **C vs B4**、次比较 C vs A；C 组必须用 **C1** 中性 core（pin `50bf8d1`）；G1 机制可行 → G2 M0-2 终决（用户已确认 CLOSED）→ G3 用户批 C 组预算。判据与 C0/C1 定义见 `docs/M3_CHARTER.md`（APPROVED）。**judge 稳定性探针 ≤$1.4（用户 2026-11-28 批，48 calls，排 M3-5 后跑；已花 $0.2348）** | PC-025 / M3_CHARTER v0.3.1 / 复核 53 / 例外 10（RISKS R23） |
| M3 阶段状态 | **G1 PASSED**：bridge `9c511bc` + `7291d5e` + `1c9109e`（复核均 0 BLOCKER）。**G2 判据全过、M0-2 CLOSED（2026-11-28 用户确认）**：M3-2 smoke PASSED（$0.1200）；M3-3 C0 重跑 `20261128T092235Z-m3-3-c0-rerun` 5/5 三级判定 PASS（$0.6433、$0.1287/cell、0 触闸）；G2 账 $2.7495；Reviewer 复核 59（0/0/3）。**G3 PASSED**：M3-4 C1 移植 DONE（`a26b958`→`50bf8d1`，279 passed、零 tau2 import）；C1 parity 5/5 硬判据全等（记录 $0.9178、实花 $1.5873 ≤$2、$/cell $0.1836、cache ≥92.9%），Reviewer 复核 60/61/62（0 BLOCKER），软判据定语义集合级；judge 探针已花 $0.2348/$1.4。**M3-5 DONE（2026-11-29，Reviewer 复核 65 `03a170d`，0 BLOCKER/0 MAJOR/5 MINOR）**：C 组 **150/150 scored**（commit `d971e11`），主口径 TSR **0.8200**（123/150）、敏感性口径 **0.8542**（123/144，剔 6 个 guard 中断格）；C vs B4 配对 diff +0.0067、95% CI [−0.0800,+0.0867] 跨 0，任务级 12 胜/11 负/27 平；花费 **$28.9268 ≤$30**（均值 $0.1928/格）；guard 中断 6 格（42:0、74:0 llm_calls；63:0、102:2、104:1、104:2 cell_cost，其中 104:2 $0.4652 已明示）按 0 计、manifest 留档；0 attach/0 5xx/0 judge error；触闸护栏（单批累计 5 格或单格 >$0.45 停批报 Chief）已执行。原批 run_id `20261128T153849Z-m3-5-c-group` 起。**guard 语义变更（Chief 裁定 2026-11-29，批中生效，runner `8199964`）**：cost/calls/wall 触闸格就地记 0 分（`reward=0.0`/`reward_basis=guard_interrupt_scored_zero`/`termination_reason=记具体闸名`/`guard_tripped=true`）并继续批，不再停整批；attach 连续 2 次或 judge error 仍停批。计分规则：guard 中断格按失败 0 计入 150 格；M3-7 必须双口径（主口径 150 格齐 + 剔除 guard 中断格的敏感性），两个都报。已执行：42:0 记 0 分不重跑（$0.4058 计 C cap）、30:0 撤 VOID_SKIP 补跑一次（旧 $0.3667 作废单列计总账、173218Z 误启中止单列）；单格 cost 闸 C 组 $0.45（用户 2026-11-29 裁定 A；gate-c0 仍 $0.35）。前置门禁已过：C0 两批 5/5（门禁真实总 $1.32648、败格 $0.428694 单列，复核 64-1 修正原重复计 preload 的 $1.6698/$0.5285；第 2 批 3/3；`experiments/m3-5/GATE_REPORT.md`，复核 64 `e3d6848`）：R24 已修——方案 A（状态落盘+回灌+锁）Dev `096ed29`（285 passed，7 条 state 测试）经 Reviewer 复核 63（`a38eae0`，0/0/3）放行；双前缀归一化口径认可（Evaluator `83a45a4`，`experiments/m3-5/NORMALIZATION.md`）；零成本跨进程连续性 9/9 PASS；R63-3 开跑硬前提已处置（21 作废格移 `experiments/m3-5/void-20261128/cells/`、新 run_id + 新 state 目录、run_cell 显式 RETAIL_MCP_TASK）；门禁=C0 5 条（≤$1.5，reward 5/5、DB sha 逐条 == B4 trial0、台账一致、归一化对、0 infra）→ Chief 批才放 C 组 150 格（≤$30）；验收仍按 150/150（复核 65 `03a170d` 0/0/5：①150 格无缺无重、②guard 6 格 manifest 真实、③30:0 补跑/作废单列、④双口径复算一致、⑤账目 $28.9268 逐格相等、⑥配对复现、⑦Test50 隔离、⑧C1 同源 50bf8d1） | 复核 59 `66e2178` / 复核 62 `09f29a8` / `experiments/m3-4/PARITY_RESULT.md` / R23 例外 9+10 / M0-2_FINAL / 复核 65 `03a170d` |
| M3-6 九维 | C 组 Dev/Reg 46 格 rollout + 46 条九维 | Evaluator | 例外 12 | **DONE（2026-11-29）**。Rollout run_id `20261129T001552Z-m3-6-c-nine-dim`（HEAD `03a170d`）：46/46、mean **0.8478**（39 个 1.0、7 个 0：2/27/41/55/91/99/111）、spent **$8.498823**、n_guard_trips=1、failed=None；B4 同 46 条对照 0.7826。九维 judge run_id `20261129T020000Z-m3-6-c-nine-dim-judge`（K3.1/3072、m2-nine-dim-v1、cap ≤$1.7 例外 13）：46/46 落盘、**0 error**，四类 **Good 30 / Improvable 12 / Bad 3 / Uncertain 1**（Uncertain=55 guard 截断；27/84 重试一次成功），judge **$1.5762708**、prompt_sha256 46/46 一致；与 B4 配对同类 27/异类 19（C 升 13/降 6）。总实花 **$10.0751 ≤$10.2** ✓。55:0 定核 guard 闸非 infra（41>40、$0.2890、幻觉订单号死循环、同类 42:0）；其余 6 个 0 为真实任务失败（2/91 零写+NL 挂；27/41/99/111 写台账与金标不符）。证据 `b48d6ad`/`59fe0d5`；`experiments/m3-6/nine_dim_c.json`、trace_records_export.json（39 格 state_sha256==db_sha256 0 mismatch，入库）；trace.jsonl 零成本回填 run_meta/run_end、按 `.gitignore:53` 惯例不入库；轻量 trace 口径差异写入 M3-7 | 46/46 rollout 0 infra、逐格 JSON+trace；46 条九维 0 judge error、与 B4 46 条可逐条配对；总实花 ≤$10.2 |
| M3-7 报告必办（复核 65 MINOR 清单） | M3-7 报告 | Evaluator | ← M3-6 | **已随报告全落（复核 66 判 M65-1/2/3/5 真实关闭，详见 M3-7 行）**；原清单：①M3 总账两口径统一（$39.51 用 R24=$4.287 vs $39.71 用 $4.49）并按例外 12 重算余量；②误启 <$0.03 按 gateway usage 精确核账；③median $0.1716 为含 void 的 n=151 口径、150 格实为 $0.1709，注明分母；④配对 bootstrap 脚本入 git + seed/顺序（CI 上界 +0.0867 vs +0.0933 差异归因）；⑤6 个 guard 格 usage=None、成本为 runner 计数口径，注明 | 报告含双口径 + MDE + 五条全落 |
| M3-7 报告 | `reports/m3-7-report.md` + `docs/EXPERIMENTS.md` §24 | Evaluator | ← M3-6 | **DONE（2026-11-29，报告 `f9f91ba`+`5e20cae`；复核 66 `a6919ec`/`01a941d` 0 BLOCKER/0 MAJOR/4 MINOR 注记级，M66-1~4 待 Evaluator 零成本补丁）**：Test50 双口径 **0.8200**（123/150）/**0.8542**（123/144）；C vs B4 任务级配对 Bootstrap 10k/seed 20261124 **+0.0067、CI [−0.0800,+0.0933]** 跨 0 不显著、MDE ±8.9pp；12 胜/11 负/27 平、全过 31 vs 33、工具错误率 1.16% vs 1.19%、MCP p50 0.01s/p95 0.20s、per-success $0.2352 vs $0.1566；DevReg46 0.8478 vs 0.7826、+0.0652、CI [−0.0652,+0.1957]、MDE ±14.5pp；九维 **30/12/3/1** vs 26/15/5/0、同 27/异 19（升 12/降 7，55=Imp→Unc 横移降档）、prompt_sha256 46/46；成本总账 **≈$49.93/$50（余 ≈$0.07）**——M65-2 误启按 usage 精确核 ≈$0.18（原估 <$0.03），M65 五条全落（脚本 `experiments/m3-5/paired_bootstrap.py` 入 git）；M0-2 CLOSED + R23 残余；Reviewer 抽查四修正（42:0 注入 12/55:0 注入 0、nine_dim_c retries、升 12/降 7、run_end n_not_evaluated=1）已落实 | 0 BLOCKER + 用户验收 |
| M3-8 验收 | `docs/M3_ACCEPTANCE.md` | 用户 | ← M3-7 | **DONE（2026-11-29，用户在项目群确认「接受」）**：验收页 `docs/M3_ACCEPTANCE.md` 已签认（交付物 `f9f91ba`/`5e20cae`/`ea0db7e`+复核 65/66 0 BLOCKER；成本 $49.9333/$50）。**M3 整体 ACCEPTED（2026-11-29）**：M3-0 立项（PC-025）、M3-1 bridge（复核 54）、M3-2 smoke+M3-3 C0（复核 59）、M3-4 C1+parity（复核 60/61/62）、M3-5（复核 65）、M3-6（复核 66 前置抽查）、M3-7（复核 66）、M3-8 全 DONE | 用户确认 |
### 4.5 M3.1 任务表（2026-12-03 立项，零付费；章程 `docs/M3.1_CHARTER.md`）

| ID | 任务 | 负责人 | 依赖 | 状态 | 验收标准 | 证据 |
|---|---|---|---|---|---|---|
| M3.1-0 | 复核首轮返工成果（G1） | Reviewer/Evaluator（复核）+ PM（落档） | — | **DONE（2026-12-03）**：Reviewer 终判报告 v1.4 **0 BLOCKER/0 MAJOR/10 MINOR**（`docs/REVIEW.md` 复核 67 v1.3 0/2/8、复核 68 v1.4 终判）；两个 MAJOR（M67-A1 分母钉死 §5.2:251、M67-A2 配方 §5.2:248-250）已由 v1.4 关闭（diff 增量恰好两处，冻结后 verify rc=0 RESULT PASS）；Evaluator 终判 0/2/6 同两 MAJOR。10 MINOR 挂账（M68-1/2 新增，M67-1…8 未处理）。 | 首轮返工件：`docs/M3.1_REWORK_REPORT.md`、`docs/M3.1_VALIDATION.md`、`docs/M3.1_EVIDENCE_MANIFEST.json`、`scripts/verify_m31_rework.py`、`scripts/m31_reuse_prototype.py`、`experiments/m31-rework/reuse_results.json`（**当前未提交，提交策略待定，先登记**）；复核基线 commit `33bf9dc` |
| M3.1-1 | 同钟测量（G2）：P1 耗时基线 | Dev/Evaluator/Reviewer | M3.1-0 | **DONE**：P1 同钟打点 `39fa231`（same-clock JSON、feature-flag `--m31-same-clock`、gated `clock_marker`、`tests/test_m31_clock_markers.py`）；Reviewer 边界裁定复核通过（见 `docs/REVIEW.md` M3.1 G2 节、复核链 67–70）；打点复现 `aba8700` |：`experiments/m31-rework/same-clock-20261203T111849Z-m3-5-c-group.json`（10 invocation 逐条 ns 时间戳）+ `SAME_CLOCK.md` + `run_group.py --m31-same-clock`（feature-flag）+ bridge gated `clock_marker` + `tests/test_m31_clock_markers.py`；自报 [t0,t7] p50 3.88s/p90 4.26s、Node 段 p50 3.42s、bridge 段 p50 1.28–1.31s、t5 无观测点；caveat：与 30.5s 不同 profile 不可对账 | 待裁定：边界可加性/样本量/与 30.5s 口径隔离/常驻可回收区间/30% 可行性 |
| M3.1-2 | G3 公开审查+同步（2026-12-04 机制调整：暂停 Codex/AI-Office 自动审查，重要成果由用户与 ChatGPT 讨论审查；GitHub 推送取消外部前置、Chief 自主定） | Chief（组织） | M3.1-1 | **DONE**：公开材料整理并同步 GitHub（`fd07dfe` 及前序）；推送前轻量敏感信息检查 |
| M3.1-3 | 常驻 bridge + expected-state（G4） | Dev | M3.1-2 | **DONE**：G4 原型与收尾 `a417992`/`514c822`/`f8a26b9`（56 passed；paired_keys 并入 manifest+verify RESULT PASS；R3 reset 修复带 run_id 审计；R1 口径差注/R5 归档差注）；复核 70 通过；R24 语义回归全绿、C1 50bf8d1 语义未动 |
| M3.1-4 | 46 条固定输入配对 + 故障注入（G4） | Dev/Evaluator | M3.1-3 | **DONE**：配对实验 run `022805Z`（baseline）/`024024Z`（candidate）+ 复跑 `024510Z`/`025252Z`，46/46 双臂 reward 全等（4×1.0+42×0.0 两臂一致）；`paired_keys.json`（46 键、sha `a7363eaa…`，`514c822`）；8 类故障注入 + expected-state 5+2 测试全绿（`f8a26b9`）；故障注入矩阵逐条落地（复核 70） |
| M3.1-5 | 四维证据报告与 30% 判定（G5） | Evaluator/Reviewer | M3.1-4 | **DONE（2026-12-04）**：Evaluator `a77cdfa` 报告 `reports/m3.1-report.md` + stats_plan 判定——**点估计 0.7689（76.9%）、CI95 [0.7616, 0.7752]、判定 PASS**（n=46、Dev 两臂 022805Z/024024Z 主判、假模型受控口径不外推真实模型；单格墙钟 9.548→2.198s；residual 1.442→0.069s/格全正）；Reviewer 复核 71 **0 BLOCKER/0 MAJOR/3 MINOR**（numpy 交叉复算逐位一致、seed ±1 判定不翻转；3 条报告层 MINOR 由 Evaluator 修正中）。：主判臂=Dev 两臂（022805Z/024024Z，Chief 拍板）；判定=点估计≥30% 且任务级 Bootstrap 10k/seed 20261124 CI 下界>0；T_replay/session_seeded 按未测列出（t5 null）不算 0；报告 `reports/m3.1-report.md` | **判定数字待 G5（占位）** |
| M3.1-6 | 用户验收 | 用户 | M3.1-5 | **DONE（2026-12-04，用户项目群确认「M3.1 确认签收」）**：验收页已签认（依据含 `docs/ARCH_ROUTE_ADJUSTMENT_20261204.md`）。**M3.1 整体 ACCEPTED（2026-12-04）：M3.1-0…6 全 DONE**；复核链 67–71 全 0 BLOCKER | 用户签认 |
### 4.6 M4 架构补强（B 阶段，2026-12-04 起，零付费；PC-026 APPROVED）

| ID | 任务 | 负责人 | 依赖 | 状态 | 验收与证据 |
|---|---|---|---|---|---|
| B0 | 五点补充纳入设计 + PC-026 APPROVED | Dev（M4_ARCH_PLAN）/PM（V3/PC-026） | 用户原则批准 | **DONE**：Dev `9ddaa62`、PM `97d3b00`/`3e09842`；复核 75 0 BLOCKER（DB dump 载体判正确设计；三缺陷代码实证） |
| B1=P0 | trace_v2 在线产出 + 完整性三缺陷修复 | Dev | B0 | **DONE**：`7fb1975`；三挂点+step db_sha 锚、verification 1:1/orphan_result/后向可达各配篡改负向、在线/离线共有字段一致、flag 关逐字节等价；复核 76；Evaluator m4-p0 15/15 |
| B2=P1 | 三层干预 + 增强假模型测试矩阵 | Dev | B1 | **DONE**：`f925b43`+`d61a179`；上下文注入/工具结果受控替换/生成侧短路 + correction 记录；测试含工具读写/失败/多轮/状态恢复/干预前后对照；复核 77；m4-p1 16/16 |
| B3=P2+P3 | checkpoint 真实状态恢复 + 模型替换 + fork/配对 | Dev | B2 | **DONE**：`39540ed`/`65b184f`/返工 `ce2f10b`；恢复四要素等价、fail-closed、resume 防重复计费、fork_readonly 只读通道、四类根因验证各跑通一次；复核 77/78（返工核验 0 BLOCKER）；m4-p2p3-eval 25/25（`dc6428d`）；全量 347 passed |
| B4 | 阶段验收 + GitHub 同步 | PM/Chief/用户 | B0–B3 | **DONE（有保留接受，2026-12-04 项目群）**：验收页已签认；**四条保留点转 P4 前置门禁**（sim_runtime 语义一致性/逐步 Context 记录/干预精确定位隔离/Checkpoint 完整性校验，ChatGPT 基于 `e301993` 独立审查，不重启 P0–P3 返工） | 验收页 `docs/M4_ARCH_ACCEPTANCE.md` §6/§6a |
| P4 | 立项设计+执行（小规模真实模型工程验收，$2.4–3.6/$5.0 已批） | Dev/Evaluator/PM/Reviewer/用户 | B4 收口 | **DONE（有保留接受 2026-12-04，架构准备阶段结档）**：D1 门禁+付费工程（复核 80）、D2 探针 10/10 格五项全过 $2.3711（复核 81）、D3 报告+复核 82 0 BLOCKER；**五条 ChatGPT 保留点转 M4 实验前置门禁（挂账不返工）** | 验收页 `docs/M4_P4_ACCEPTANCE.md` §7/§8 |
| M4 | 待立项：评测与归因研究 | 用户（方案与 ChatGPT 讨论）+团队（实施） | P4 结档 | **PENDING**：用户与 ChatGPT 讨论方案后另行启动；**五条前置门禁挂账**（`docs/M4_P4_ACCEPTANCE.md` §8）；暂不启动正式研究及新增付费实验 | 待产出：M4 研究方案 |
| M4 隔离 | Optimizer 不得读取 Test/Holdout 金标与 Judge prompt；校准集只验证 Verifier 本身 | AGENTS §7 / PC-009 |
| M4 judge | judge 模型/版本/prompt hash 随 run 冻结，verdict 落 trace | PC-009 |
| M6 报告 | 必须含 Holdout 18 结果（只在此出现一次，结论限「未发现退化」）、效应量 + 配对 Bootstrap CI（10k、固定 seed）；Test 无已知 issue，不设含/不含两套分母 | PC-006 / PC-007 / PC-009 |

## 4.7 M4 正式研究任务表（2026-12-05 立项，PC-027；计划书 `docs/M4_DEVELOPMENT_PLAN.md` M4 v1.0 为唯一依据）

| 任务 | 核心工作 | 负责人 | 依赖 | 状态/验收 |
|---|---|---|---|---|
| M4-0 | 数据盘点与研究协议：历史工件可用性清单、B4+ 核查、冻结划分与协议、实验预注册、Trace v1/v2 联合完整性+run 级隔离门禁、风险清单 | Dev（清单+门禁）/PM/Chief | 架构准备结档 `04ab620` | **DONE（2026-12-05）**：Dev `a4acb76`（清单+门禁，6 测试绿）、Evaluator `a532ed3`、PM `8bdaf6b`；复核 83 **0 BLOCKER/0 MAJOR/2 MINOR**（M83-1 CLI 参数、M83-2 Reg16 失败分布——均转 M4-1 处理）；张力①裁决=维持原划分（不移失败任务入复核组；Reg16 另有 5 个历史失败 34/41/54/81/91，按冻结仅回归） |
| M4-1 | Evaluator 建设与标定：九维子判据、规则+Judge、D7、缺陷级输出、多 Bot 共识金标（3 Bot 盲标）、E1 | Dev/Evaluator/Reviewer/PM | M4-0 | **DONE（2026-12-07 过门）**：工程 `46bbb47`（383 绿）→ 轮次修复 round-2/3/4（`b0ef5b0`/`4d862db`/`4dbc2c4`，415 绿）；金标 gold-v1/gold-inj/gold-heldout 三集冻结（kimi 系×2+glm×1，Annotator-C 配额故障→kimi-k3.1 记档）；E1 三臂对照（EV0 Bad F1 0.500→EV1 0.615→EV2 0.714、EV2 Bad recall 1.000，复核 84 口径）；held-out 终检无调优零提交实证；复核 83–86 全 0 BLOCKER（M84-A1 已修、M86-1/2 勘误 `6492b19`、M86-3 转 M4-2）。§5.2 三态：**1 达标**（无效引用 0 三集一致）、**4 阻塞+处理意见**（κ、Bad F1、Macro-F1、S0 零漏检——judge 升级精度/行为矛盾型/标注 A 偏严）、**1 移交 M4-2**（judge 升级路径精度-敏感度权衡）。费用：E1 $3.0806+恢复链 $3.9891+批 3 ≈$8.8 | `reports/m4-e1-real.md`、`reports/m4-e1-heldout.md`、`docs/REVIEW.md` 复核 84–86 |
| M4-2 | Attributor 建设与标定：单轨迹首错/传播、多标签、跨轨迹检索与对照、E2 | Dev/Evaluator/Reviewer/PM | M4-1 | **DONE（2026-12-07 过门）**：工程 `d68cb83`+收口适配；E2 R0/R1/R2 消融（R1_dev n=27：**首错 Top-1 63.0%/Top-3 70.4%**，§5.2 目标 80%/90% 未达——按明确阻塞口径）；负结果三条如实（多调用型系统性漏检、注入事件锚定偏移、R2 跨轨迹检索零增益）；GOLD_FE 三集冻结（R1_dev 33 例并入后单文件可复算，M88-1）；复核 87/88 全 0 BLOCKER（M87-1/M88-1/2/3 已落实 `07c0dcf`，指标零变动）；E2 账 **$2.8635**（LEDGER 171 笔对账一致）。三条失败发现转 M4-3 输入 | `reports/m4-e2.md`、`experiments/m4-e2/`、复核 87–88 |
| M4-3 | Root Cause Validator：关闭适用 P4 门禁（§4.4 M4-3 段）、四类干预+必要组件消融、G0/G1/G2、E3 | Dev/Evaluator/Reviewer/PM | M4-2 | **DONE（2026-12-07 过门）**：付费前门禁三项工程关闭+**真实 LLM 替换门禁①关闭**（预置响应边界实证）；E3 受控实验 44 有效格（ARMS_FINAL_V2，intervention_delivered 全 True、五类 run tag）；五根因候选四态——**RC-1 Refuted 高价值负结果**（政策事实送达 5/5 签名复现不改顺序决策，根因在规划层，M5 直接输入）、RC-2/3/4 Inconclusive（RC-2 扩样 n=5–6 后 80% vs 33% vs 40%，负控漂移新观察如实入报告）、RC-5 Supported-partial；复核 89/90 全 0 BLOCKER（M89-1/M90-1/2 落实 `c4f7ee9`）；**M4-3 累计 ≈$9.7**（E3 $8.2818+扩样 $0.83+RC-4 $0.579，硬停 $18 未触）；六项 post-hoc 事项（RC-6 正式验证臂、judge 升级门槛等）交用户决策 | `reports/m4-e3.md`、`experiments/m4-e3/out/E3_ARMS_FINAL_V2.json`、复核 89–90 |
| M4-4 | Failure Bank：Case Bank/Cluster、证据与版本索引、E4、M5 输入 | Dev/Evaluator/Reviewer/PM | M4-3 | **DONE（2026-12-07 过门）**：Dev `7c9b08e`（两级 JSONL+hash 链 append-only+冻结集硬断言+M5 过滤门，437 绿）；E4 两臂对照预注册命中（L1 过度合并实证）、52 案例+4 簇、supported=0 → M5 自动队列空；复核 91 0 BLOCKER（M91-1 簇关联注记 `dd8ed38`、M91-2 两口径 schema `45f9ccd`）；两起事故处置合规留痕 | `experiments/m4-gold/`、`docs/M4_ACCEPTANCE.md` §1 |
| M4-5 | 综合验收：汇总全部研究结果、独立复核、文档与 GitHub 同步 | 全员+用户与 ChatGPT 独立验收 | M4-0…4 | **DONE（2026-12-07 有保留接受，用户+ChatGPT 独立审查）**：总报告 `7294995`（五层结论+13 项负结果+10 复算命令）、复核 92 终判 0 BLOCKER（M92-1/2 落实）、验收页三分状态（交付完成/可靠性未达标/M5 准入未通过）+ChatGPT 六项记录 §0a；成果冻结、原始结果不改、门槛不降、六项待决实验暂不启动、**不自动进 M5** | `reports/m4-final-report.md`、`docs/M4_ACCEPTANCE.md` §0/§0a、复核 92 | | `reports/m4-final-report.md`（起草中）、`docs/M4_ACCEPTANCE.md` |

| M4 补强挂账 | ChatGPT 六项中 #5（Failure Bank 豁免路径程序级审批权限校验）、#6（官方 reward 接入 fork runner）+六项待决实验 | 待用户与 ChatGPT 补强方案 | M4 冻结（有保留接受） | **PENDING（挂账）**：冻结期不改代码不启动实验；补强方案确定后按需处理 | `docs/M4_ACCEPTANCE.md` §0a |

## 4.8 EVL v1.0 任务表（2026-12-08 立项；计划书 `docs/EVL_DEVELOPMENT_PLAN.md` 唯一依据；分支 feat/evl-v1；M4 全冻结分类复用）

| 任务 | 核心工作 | 负责人 | 依赖 | 状态/验收 |
|---|---|---|---|---|
| EVL-0 | 资产盘点与研究协议：代码/数据/模型/费用清单、隔离检查、统一 schema 与数据划分、金标协议、E1–E5 预注册、费用估算与风险清单；计划书逐字归档 | Dev/Evaluator/PM/Chief | M4 冻结 `3870ec8` | **DONE（2026-12-09 协议冻结过门）**：Dev `de24488`（代码盘点+隔离 15 测试）、Evaluator `77eb812`+整改 `ee9fbd3`（数据盘点+协议+预注册+R1–R6 全落实，自然失败实测仅 9 格/6 任务如实重核）、PM `08d2927`；有条件通过（2026-12-08 用户，三项审批：A+B 构造/样本规模/$38–83+$120 暂停报批）；**复核 93 通过 0 BLOCKER/0 MAJOR/1 MINOR**（M93-1 盘点「链 head」命名歧义=创世条 sha，随手注明）；正式协议冻结，EVL-1/EVL-2 按授权直接启动 | `docs/EVL_ASSET_INVENTORY.md`、`docs/EVL_PROTOCOL_DRAFT.md`（冻结版）、`docs/EVL_PREREG_DRAFT.md`、复核 93 |
| EVL-1 | 结果评测器：有效性/安全性/效率/稳定性四类独立指标（不加权） | Dev/Evaluator/Reviewer/PM | EVL-0 协议冻结 | **DONE（2026-12-09 过门）**：Dev evl_core 通用核心+四指标（复核 94 0 BLOCKER/2 MINOR：零 Retail 语义源码断言锁死、M4 原文件零 diff、449 测试实跑、reward=1 可 safety FAIL）；**双金标终冻结**（S0 裁定 10 确认/1 降级/1 INVALIDATED——T5 客观事实核查推翻初裁留痕；κ 案例级 any 0.112/S0 0.586 如实未达）；E1 三组 96 案配对（复核 96 0 BLOCKER/2 MINOR）：**官方回读 100% 达标**、B 规则召回 1/7（抓不了编造型）、C 召回 7/7 但二项下界 0.652<0.95 判证据不足、C 精度 0.135（45 假警=k=1 过敏感）——发现转 E2/E3；E1 账 judge $1.0052/294 笔、EVL 累计 ≈$11.5/$120 | `reports/evl-e1.md`、复核 94/96、`docs/EVL_COST_LEDGER.md` |
| EVL-2 | 过程评测器：P0 固定九维对照、P1 动态约束、P2 混合约束 | Dev/Evaluator/Reviewer/PM | EVL-0 协议冻结 | **DONE（2026-12-10 过门）**：三引擎 `77a5fa2`+复核 95（P0 零 diff/映射冻结/TB 三硬规则）；E2 四组 96/96 三跑零错（复核 97 逐位复算一致）：缺陷 F1 **P0-new 0.048/P1 0.071/P2 0.069 全 ≤0.071 远低 0.85**——主因=引擎主张产量 4–11 vs 金标 162 覆盖不足（与 E1 精度发现互补）；P2 vs P0-new 无显著差异、P1 vs P2 负向（预注册方向）——**核心研究问题初步答案负向，合规保留**；P0 口径不可比与约束 P/R 不可评（工件缺陷）如实声明；收口三修复 `ca1707f`（约束文本持久化+M97-1 记账接线+M97-2 per-tp 明细，466 绿）；E2 账三跑 ≈$4+作废 ≈$4 单列 | `reports/evl-e2.md`、复核 95/97、`experiments/evl-gold/` |
| EVL-3 | 独立分层金标与实验：E3 消融/E4 稳定性/E2 补跑/替代路径 | 标注 Bot/Evaluator/Reviewer/PM | EVL-0…2 | **RUNNING（受阻+部分完成）**：双金标冻结（769+163）；E4 完成（翻转率+pass^k 双口径）；E2 v2 补跑完成但 **复核 98 不通过（1 BLOCKER/2 MAJOR）**——B98-1 judge 契约失效致 E3 消融与 E2 judge 维结论**标记不可用**（672+283+263 次调用全拒收→UNKNOWN，零付费复现坐实）；修复链已落地：契约修复 `7cddc60`（引擎侧归一层+3 条双向锁测试，477 绿）+M98-1/2 更正 `662b354`（E2 v2 实付 ≈$35.8 非 $4、**EVL 累计 ≈$95.9/$120**、pass^k 0.167 双列、事故 8 入档）；**核心负向结论维持**（P2 无增益+提取捕获 21% 不依赖 judge 维）；**待用户裁定**：重跑 A ≈$38/B 不重跑 $0/C 折中 A 组 ≈$19（⑤替代路径 $4.5 随之） | `reports/evl-e3.md`（含失效注记）、复核 98、`docs/EVL_COST_LEDGER.md` |
| EVL-4 | E1–E5 研究实验 + Coding 轻量跨领域验证 | Evaluator/Reviewer | EVL-1/2/3 | **PREP（无依赖准备先行）**——Dev Coding 适配器工程中（适配器侧禁入核心、M95-1 indexer 注入模式复用；正式跑批须固定核心版本，冻结点随重跑决策定）；预注册比较（E2 主比较 P2 vs P0/P0-new） |
| EVL-5 | 综合验收：总报告+可复算+独立复核 | 全员+用户与 ChatGPT 独立验收 | EVL-0…4 | PENDING；**不自动进入 M5** |

| EVL-0 后续执行授权（用户 2026-12-08） | 整改完成+Reviewer 0 BLOCKER+协议冻结后：直接启动 EVL-1、EVL-2，并行独立金标建设，无需用户/ChatGPT 再次审批或重复申请启动授权 | Chief 依授权执行 | EVL-0 整改+协议冻结 | **ACTIVE**：依赖驱动调度避免不必要等待；仅重大方向变化/关键口径调整/费用超界/无法解决阻塞才提交用户；M4 冻结、不恢复归因器/根因验证器/改进器、不启动 M5 | 用户指令 2026-12-08 |

约束：归因器/根因 Validator/失败聚类暂停开发不设依赖；Test50/Holdout18 全冻结；同任务 trial 归同一划分；已看过验收结果的集合不再充当新独立验收集；EVL 费用独立账本（`docs/EVL_COST_LEDGER.md`）与 M4 ≈$33 不混。


约束（计划 §7）：Test50/Holdout18 完全冻结不用于 M4 任何用途；Dev30 开发/复核按 task 隔离、Regression16 仅回归；作废/负结果/失败全保留；M4 完成后交用户与 ChatGPT 独立验收，不自动进 M5。

## 7. 当前约束

- 未获预算批准前不跑付费实验；M0-2 若需调模型，按 Q5 单独报批。
- M2 已批 ≤$80，但分项不挪用；M2-3 标定放行前不得跑 M2-4 全量。M2-0/M2-1 为 $0 工作，不触发付费。
- 任何任务只能由一个 Bot 推进；跨 Bot 协作走 Chief 派单。
- 已批准的目标与实验设计不改；口径调整走 `docs/PLAN_CHANGES.md` 并经用户/Chief 批准后才落到本表。
