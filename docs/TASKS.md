# TASKS — 任务、负责人与验收标准

状态：TODO / DESIGN / DEVELOPING / REVIEW / EVALUATION / ACCEPTANCE / DONE
所有任务单一负责人；验收标准可执行、可核对。最后更新：2026-11-24（依据：`docs/reviews/` 四份计划审查 + 上游 main@768f3d8 实测）。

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

### 1.1 环境与上游锁定

| ID | 任务 | 负责人 | 依赖 | 状态 | 产出路径 | 验收标准（可核对） |
|---|---|---|---|---|---|---|
| M0-3a | 最小可跑环境：clone τ²-bench、`uv sync`、跑通 `tau2 run --help` | Dev | — | TODO | `upstream/`、`docs/M0-UPSTREAM.md` 环境段 | ① 贴 clone 的 commit 与 `uv sync` 结果；② `uv run tau2 run --help` 原始输出入库；③ 不写业务代码，只验证能跑 |
| M0-1 | 锁定版本 + 核实 Retail 事实 + 假设核实表 | Dev | ← M0-3a | TODO | `docs/M0-UPSTREAM.md` | ① 40 位 commit + 日期；② 实测 Retail `tasks.json` 数、`split_tasks.json` 各划分 n、`retail_50.json` 条数与 sha256；③ 数据文件清单；④ 原生 Agent/Orchestrator/Environment/Evaluator 关键位置 `file:line` ≥5 处；⑤ 「假设 → 实际 → 差异 → 影响 → 是否走 PLAN_CHANGES」表（计划至少 6 处假设）；⑥ Reviewer 复核通过 |
| M0-3b | 工程化：pyproject/uv.lock（path 依赖锁 commit）、`.env.example`、目录骨架、agent 注册入口 | Dev | ← M0-1 | TODO | `pyproject.toml`、`uv.lock`、`.env.example`、`README.md`、`scripts/run_tau2.py` | ① 干净环境按 README 安装成功，贴 `uv run python -c "import tau2"`；② 依赖锁定的 commit 与 M0-1 一致；③ `.env.example` 只含键名；④ 注册入口能在 parser 构造前注册自定义 agent（`--agent enhanced` 不报 invalid choice）；⑤ `git status` 无密钥/大文件 |

> 说明：原 M0-3 拆 a/b 以消掉「锁版本需要先能 clone+sync、而环境又依赖锁定版本」的依赖环（见 PLAN_CHANGES PC-001）。

> **数据划分计数口径（2026-11-24，PM 复算）**：`retail50` 为 **Test 50 / Dev 30 / Regression 16 / Holdout 18 / Smoke 5**，其中 **Smoke ⊆ Dev**（不是独立分区）。互斥性：除 `dev∩smoke=5` 外两两不交；并集 114 = 50+30+16+18。写「五个集合」必须同时说明 smoke 在 dev 内，否则 5+30+16+18+50=119 与 114 对不上。`official40` 备选：Test 40 / Dev 30 / Regression 39 / Smoke 5，两两不交，并集 114。

### 1.2 数据与评测骨架

| ID | 任务 | 负责人 | 依赖 | 状态 | 产出路径 | 验收标准（可核对） |
|---|---|---|---|---|---|---|
| M0-6 | 数据划分：Smoke / Dev / Regression / Holdout / Test 冻结（Q4 已定 `retail50`） | Evaluator | ← M0-1（口径已定，解除阻塞） | **REVIEW**（PM 已核对 sha256/计数，待 Reviewer 复核） | `data/splits/retail50/*`、`docs/EXPERIMENTS.md` 划分节 | ① ✅ `retail50/manifest.json` 已 `status=FROZEN`、`frozen=true`、note 写明「Q4 decided… Frozen 2026-11-24」；② ⚠️ 实际标为 `BACKUP-ALTERNATIVE`（非 `ARCHIVED-BACKUP`，语义一致：备选保留、不用于实验、不删除）；③ 冻结口径写死 commit `01e812d1…`、tasks/split/retail_50 三份 sha256、显式 task_ids；④ Test 50 冻结后改动只能走 PLAN_CHANGES，且 Dev/Regression/Holdout 不得使用这 50 条；⑤ Smoke 必须用 `--task-ids`（`3,46,67,76,99`），禁止 `--num-tasks 5`；⑥ 已知 issue 任务 4/5/7 保留不剔除；⑦ Holdout 18 已就位（Q9 RESOLVED，见 QA）；⑧ ✅ `docs/EXPERIMENTS.md` 划分节已改「FROZEN 2026-11-24」并列表（含「Smoke 是 Dev 的 5 条子集」）。**PM 复核**（commit `bc3134d`）：六个文件 sha256 与 `data/splits/README.md` 表逐条一致；并集 114、除 dev∩smoke=5 外两两不交 |
| M0-4 | 统一 Trace 结构 + 统一实验入口骨架 | Dev | ← M0-3b | TODO | `src/**`、`tests/**`、`experiments/<id>/trace.jsonl`、`experiments/<id>/frozen.json` | ① 一条 dry-run 产出 `trace.jsonl`；② 字段表文档（名称/类型/必填/缺失值语义）；③ schema 校验单测通过并贴输出；④ 入口选定「包装脚本 + 直调 run_simulation」或「调 tau2 run 再读 results.json」之一并写明理由；⑤ 跑前生成 `frozen.json`（commit/模型/温度/judge 版本/task 列表哈希/预算）；⑥ Reviewer 复核能支撑 M1-3 离线复算 |
| M0-5a | 指标口径定义（对齐官方实现） | Evaluator | ← M0-1 | TODO | `docs/EXPERIMENTS.md` | ① 每个指标写官方字段名、分母、是否 gate reward；② 明确 Retail `reward_basis` 为 DB + NL_ASSERTION（无 COMMUNICATE），Communication 只作诊断且按是否非空分层给分母；③ TSR 分母剔除 `INFRASTRUCTURE_ERROR` 并单列 `error_trials`；④ pass^k 沿用官方 `pass_hat_k`，不自定义；⑤ 不给 DB Accuracy 单列（DB 是 reward 乘积因子），不报 COMMUNICATE；⑥ 过程指标给出可机械计算的子集与「M4 前未测」边界 |
| M0-5b | 评估器骨架实现 | Dev | ← M0-4、M0-5a | TODO | `src/**`、`tests/**` | ① 官方 Evaluator 逻辑零修改（用 diff 或调用关系说明）；② 机械可算指标实现并单测；③ 对 3 条构造样本判定正确并贴输出；④ judge 类指标如未实现，显式标未测，不留空 |

### 1.3 DSH 与架构

| ID | 任务 | 负责人 | 依赖 | 状态 | 产出路径 | 验收标准（可核对） |
|---|---|---|---|---|---|---|
| M0-2 | DSH 能力核实 + 工具执行归属 spike（可做，demo 付费上限 **¥20**，Q5 已批） | Dev | —（不阻塞 M1） | TODO | `docs/M0-DSH.md`、`experiments/m0-dsh-spike/` | ① 环境准备、SDK 安装前提、一条可复现命令与真实输出；② SDK/MCP/hook 接口以 DSH 源码 `file:line` 为证；③ 给出「工具由 DSH 执行、Adapter 只回文本」或「拦截交 Orchestrator」的 go/no-go 结论与证据；④ 与计划假设的差异清单；⑤ 若需付费调用，先按 Q5 获准，否则只做静态核实并如实标「未跑 demo」 |
| M0-7 | 架构文档与首批 ADR | Dev | ← M0-1、M0-4 | TODO | `docs/DESIGN.md`、`docs/DECISIONS.md` | ① 架构图 + 模块边界（负责/不负责）+ Adapter 接口签名；② 新增 ADR ≥3 条，含背景/备选/理由/影响；③ 所有接口以锁定版本源码为准；④ DSH 相关部分如 M0-2 未完成，标为「待验证假设」，不写成事实 |
| M0-8 | M0 汇总审查 + 启动报告 | Chief（唯一负责人；PM 提供汇总输入） | ← M0-1…M0-7 | TODO | 启动报告、`docs/RISKS.md`、`docs/QA.md` | ① 四份审查意见汇总成文（`docs/reviews/` 为一次性产物，汇总后归档）；② `docs/REVIEW.md` 只由 Reviewer 写结论，PM 与 Chief 只引用，不代写；③ 风险与待确认问题逐条有负责人；④ 启动报告提交用户；⑤ 用户确认后才进 M1 |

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

| ID | 任务 | 负责人 | 依赖 | 状态 | 验收标准 |
|---|---|---|---|---|---|
| M1-1 | 冒烟：5 个显式 task_id 跑通原生 Agent + 成本标定 | Dev | ← M0-4、M0-6、预算 | TODO | 5 条轨迹落盘；每条记录 token/工具轮/时延/重试；输出单任务成本均值与区间（per scored task / per successful task） |
| M1-2 | 完整 Baseline 运行（规模以批准的规模表为准） | Dev | ← M1-1 | TODO | 规模、trials、max_steps/超时/并发、种子全部写入 `frozen.json`；原始 trace 完整；无人工干预；规模表见 PLAN_CHANGES PC-004 |
| M1-3 | 离线复算：DB 分量逐任务全等；judge 翻转率单报 | Evaluator | ← M1-2 | TODO | 复用首轮 judge verdict 时差异 = 0；重跑 judge 只报翻转率 + judge 版本；DB 分量必须逐任务全等，不等即失败 |
| M1-4 | Baseline 报告 + 失败分类体系 | Evaluator | ← M1-2 | TODO | `reports/baseline.md` 含指标表（点估计 + n + 配对 Bootstrap CI）、典型成功/失败案例、失败分类为 M2 提供依据 |
| M1-5 | M1 审核与验收 | Reviewer | ← M1-1…M1-4 | TODO | `docs/REVIEW.md` 通过结论；PM 更新 PROGRESS 里程碑状态 |

## 5. 当前约束

- 未获预算批准前不跑付费实验；M0-2 若需调模型，按 Q5 单独报批。
- 任何任务只能由一个 Bot 推进；跨 Bot 协作走 Chief 派单。
- 已批准的目标与实验设计不改；口径调整走 `docs/PLAN_CHANGES.md` 并经用户/Chief 批准后才落到本表。
