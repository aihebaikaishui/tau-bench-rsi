# TASKS — 任务、负责人与验收标准

状态：TODO / DESIGN / DEVELOPING / REVIEW / EVALUATION / ACCEPTANCE / DONE
所有任务单一负责人；验收标准可执行、可核对。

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
- 任务只有一名负责人；跨 Bot 协作由 Chief 派单，不自行改他人任务。

## 1. M0 任务看板（调研与初始化）

依赖列中 `←` 表示前置任务。产出一律落在仓库内，禁止只留在 Bot 私有记忆或会话里。

| ID | 任务 | 负责人 | 依赖 | 状态 | 产出路径 | 验收标准（可核对） |
|---|---|---|---|---|---|---|
| M0-1 | 锁定 τ²-bench 版本并核实 Retail 事实 | Dev | — | TODO | `docs/M0-UPSTREAM.md`、`upstream/` | ① 记录 clone 的 40 位 commit 与日期；② 贴 `uv run tau2 run --help` 原始输出；③ 用命令统计 Retail train/test 任务数并给出 n；④ 列出数据文件清单；⑤ 原生 Agent / Orchestrator / Environment / Evaluator 的关键位置给到 `file:line`，不少于 5 处；⑥ Reviewer 复核通过 |
| M0-2 | 核实 DSH 能力并跑最小多轮+工具调用 demo | Dev | — | TODO | `docs/M0-DSH.md`、`experiments/m0-dsh-demo/` | ① demo 一条命令可复现，贴真实输出；② Python SDK / MCP / hook 接口以 DSH 源码 `file:line` 为证；③ 明确列出与计划假设的差异与降级方案；④ 不依赖真实付费模型时可标注，依赖则先报预算 |
| M0-3 | 项目环境初始化（uv/pyproject/上游引用/`.env.example`/目录骨架） | Dev | —（锁定依赖一步 ← M0-1） | TODO | `pyproject.toml`、`uv.lock`、`.env.example`、`README.md` 安装段 | ① 按 README 命令在干净环境安装成功，贴 `uv run python -c "import tau2"` 输出；② 上游以 submodule 或锁定版本引用，commit 与 M0-1 一致；③ `.env.example` 只含键名，无真实密钥；④ `git status` 无未跟踪的密钥/大文件 |
| M0-4 | 统一 Trace 结构 + 统一实验入口骨架 | Dev | ← M0-1、M0-3 | TODO | `src/**`、`tests/**`、`experiments/<id>/trace.jsonl` | ① 一条 dry-run 命令产出 `experiments/<id>/trace.jsonl`；② 字段表文档（名称/类型/必填/缺失值语义）；③ schema 校验有单测且通过（贴测试命令与结果）；④ Reviewer 复核字段能支撑 M1-3 离线复算 |
| M0-5 | 评估器骨架：官方 Evaluator 复用 + 过程层 4 指标 | Evaluator（设计）+ Dev（实现） | ← M0-4 | TODO | 指标定义写入 `docs/EXPERIMENTS.md`；实现 `src/**`、`tests/**` | ① 4 个过程指标（工具成功率、违规、虚假承诺、过度拒绝）各自定义分母、缺失值、uncertain 处理；② 对 3 条构造样本判定正确并贴输出；③ 有单测；④ 官方 Reward 逻辑零修改，用 diff 或说明证明 |
| M0-6 | 数据划分：Smoke 5 / Dev / Regression / Test（官方 50 冻结） | Evaluator | ← M0-1 | TODO | `data/splits/*.json`、划分说明 | ① 四个集合 ID 列表可审计（文件内直接可见）；② 集合间无重叠，有校验脚本或命令输出证明；③ Test 与官方 test 划分一致且冻结，改动需走 `PLAN_CHANGES.md`；④ 官方测试不足 50 条时如实写差异，不硬凑 |
| M0-7 | 架构文档与首批 ADR | Dev | ← M0-1、M0-2、M0-4 | TODO | `docs/DESIGN.md`、`docs/DECISIONS.md` | ① `DESIGN.md` 含架构图、模块边界（负责/不负责）、Adapter 接口签名；② 新增 ADR 至少 3 条，含背景/备选/理由/影响；③ 所有接口以锁定版本源码为准，不凭印象 |
| M0-8 | M0 汇总审查 + 启动报告 | Chief（报告）+ PM（汇总） | ← M0-1…M0-7 结论齐 | TODO | 启动报告、`docs/REVIEW.md`、`docs/RISKS.md`、`docs/QA.md` 更新 | ① 四份审查意见汇总成文；② 风险与待确认问题逐条列明负责人；③ 启动报告提交用户，用户确认后才进 M1 |

## 2. M0 关键路径与并行

```
M0-1 ──┬──> M0-3 ──> M0-4 ──> M0-5 ──┐
       ├──> M0-6                     ├──> M0-8
       └──> M0-7 <── M0-2 ───────────┘
```

- **关键路径**：M0-1 → M0-3 → M0-4 → M0-5 → M0-8。任一项延期直接推迟 M0 验收。
- **可并行**：M0-1 与 M0-2 互不依赖，可同时开工；M0-6 只依赖 M0-1，可与 M0-3/4 并行。
- **硬依赖说明**：M0-3 的「锁定依赖」和 M0-4 的 schema 必须建立在 M0-1 的 commit 上，否则后续全部返工；M0-5 的离线复算能力依赖 M0-4 的 trace 字段。
- **单点瓶颈**：8 项任务里 Dev 占 5 项（M0-1/2/3/4/7），且都在关键路径上。Dev 阻塞时 M0 整体不动，已登记为 R9。

## 3. M0 出口条件（全部满足才算验收）

1. M0-1…M0-7 状态为 ACCEPTANCE/DONE，证据在仓库内可查。
2. `docs/REVIEW.md` 有 Reviewer 的通过结论（含复核范围）。
3. `docs/QA.md` 的 OPEN 问题都有答复或明确「不阻塞 M0」。
4. `docs/RISKS.md` 已更新（关闭项写依据，新增项写应对）。
5. 用户明确确认 M0 验收 + M1 预算口径。

## 4. M1 Baseline 复现（M0 验收 + 预算批准后）

| ID | 任务 | 负责人 | 依赖 | 状态 | 验收标准 |
|---|---|---|---|---|---|
| M1-1 | 冒烟：Retail 5 任务跑通原生 Agent | Dev | ← M0-4、M0-6、预算 | TODO | 5 条轨迹落盘（M0-4 schema），评估结果可读；记录单任务成本（token + 时长 + 费用） |
| M1-2 | 完整 Baseline 运行（规模与预算经用户批准） | Dev + Evaluator | ← M1-1 | TODO | 配置、commit、种子、任务列表固定并入库；原始 trace 完整；无人工干预 |
| M1-3 | 离线复算：从 trace 重算指标，与在线结果一致 | Evaluator | ← M1-2 | TODO | 复算脚本可跑；与在线指标差异 ≤ 0，若有差异给出逐项解释 |
| M1-4 | Baseline 报告 + 失败分类体系 | Evaluator | ← M1-2 | TODO | `reports/baseline.md` 含指标表（带 n 与口径）、典型成功/失败案例、失败分类为 M2 提供依据 |
| M1-5 | M1 审核与验收 | Reviewer | ← M1-1…M1-4 | TODO | `docs/REVIEW.md` 通过结论；PM 更新 PROGRESS 里程碑状态 |

## 5. 当前约束

- 未获预算批准前，不运行大规模付费实验；M1-1 前先做 5 任务成本标定。
- 任何任务只能由一个 Bot 推进；跨 Bot 协作走 Chief 派单。
- 已批准的目标与实验设计不改；确需调整走 `docs/PLAN_CHANGES.md` 并经用户/Chief 批准。
