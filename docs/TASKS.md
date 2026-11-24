# TASKS — 任务、负责人与验收标准

状态：TODO / DESIGN / DEVELOPING / REVIEW / EVALUATION / ACCEPTANCE / DONE
所有任务单一负责人；验收标准可执行、可核对。

## M0 调研与初始化

| ID | 任务 | 负责人 | 状态 | 验收标准 |
|---|---|---|---|---|
| M0-1 | 锁定 τ²-bench 版本：clone、记录 commit、核实 CLI 参数、Retail 数据规模与划分、原生 Agent/Orchestrator/Evaluator 源码要点 | Dev | TODO | `docs/M0-UPSTREAM.md` 有 commit、`tau2 run --help` 真实输出、Retail 任务数/数据文件清单、关键源码 file:line；Reviewer 复核通过 |
| M0-2 | 核实 DSH 能力：Python SDK、MCP、hook/plugin 接口；跑通最小多轮对话 + 工具调用 demo | Dev | TODO | demo 可复现（命令+输出），接口以源码 file:line 为证；记录与计划的差异 |
| M0-3 | 项目环境初始化：uv、pyproject、上游引用方式（submodule 或锁定依赖）、`.env.example`、目录骨架 | Dev | TODO | 新机器按 README 可复现安装；`uv run python -c "import tau2"` 通过 |
| M0-4 | 统一 Trace 数据结构 + 统一实验入口骨架 | Dev | TODO | 一条 dry-run 能产出 `experiments/<id>/trace.jsonl`；schema 有文档和单测 |
| M0-5 | 评估器骨架：结果层复用官方 Evaluator；过程层基础指标（工具成功率、违规、虚假承诺、过度拒绝） | Evaluator（设计）+ Dev（实现） | TODO | 指标定义有分母/缺失值规则；单测覆盖；对 3 条构造样本判定正确 |
| M0-6 | 数据划分方案：Smoke 5 / Dev / Regression / Test（官方 50 冻结） | Evaluator | TODO | `data/splits/*.json` 落地，ID 可审计，无重叠；冲突写 `docs/PLAN_CHANGES.md` |
| M0-7 | 架构文档与首批 ADR | Dev | TODO | `docs/DESIGN.md` 含架构图与模块边界；`docs/DECISIONS.md` 至少 3 条带理由的决策 |
| M0-8 | 计划审查汇总 + 启动报告 | Chief / PM | TODO | 四份审查意见汇总，风险与待确认问题成文 |

## M1 Baseline 复现（M0 验收 + 预算批准后）

| ID | 任务 | 负责人 | 状态 | 验收标准 |
|---|---|---|---|---|
| M1-1 | 冒烟：Retail 5 任务跑通原生 Agent | Dev | TODO | 5 条轨迹落盘，评估结果可读；记录单任务成本 |
| M1-2 | 完整 Baseline 运行（规模与预算经用户批准） | Dev + Evaluator | TODO | 配置、commit、种子、任务列表固定；原始 trace 完整 |
| M1-3 | 离线复算：从 trace 重算指标，与在线结果一致 | Evaluator | TODO | 复算脚本可跑，差异 ≤ 0（或给出解释） |
| M1-4 | Baseline 报告 + 失败分类体系 | Evaluator | TODO | `reports/baseline.md` 含指标表、典型成功/失败案例、失败分类 |
| M1-5 | M1 审核与验收 | Reviewer | TODO | `docs/REVIEW.md` 通过结论 |

## 当前约束

- 未获预算批准前，不运行大规模付费实验。
- 任何任务只能由一个 Bot 推进；跨 Bot 协作走 Chief 派单。
