# Retail Agent Evolution Lab

基于李博杰《深入理解 AI Agent——从原理到实践》与 τ²-bench Retail 的电商售后客服 Agent 实验项目。目标是把「Agent 构建 → 自动评估 → 失败归因 → 持续进化」做成一条可复现、可对照、可审计的闭环。

## 四组实验

| 组 | Agent | 作用 |
|---|---|---|
| A | τ²-bench 原生 Agent | 基准 |
| B | 原生 Agent + 算法增强 | 验证算法设计价值（A vs B） |
| C | DSH Agent + 同等增强 | 验证 Harness 价值（B vs C） |
| D | C + 自动评估与持续进化 | 验证进化价值（C vs D） |

## 当前状态

M0（调研与初始化）进行中。M1（Baseline 复现）待 M0 验收后开始。M2 及以后需要用户确认。

## 目录

```
docs/          计划、任务、进度、设计、决策、实验、问答、复盘
src/           agents / adapters / context / skills / rag / tools / evaluation / evolution
configs/       四组实验配置
data/          splits（数据划分）、calibration（校准集）
experiments/   每次实验的配置、原始 trace、指标
reports/       正式实验报告
upstream/      上游源码（τ²-bench 等，子模块或锁定版本）
tests/         pytest
```

## 文档索引

- 计划：`docs/DEVELOPMENT_PLAN.md`
- 任务与验收：`docs/TASKS.md`
- 进度：`docs/PROGRESS.md`
- 设计：`docs/DESIGN.md`
- 决策：`docs/DECISIONS.md`
- 计划变更：`docs/PLAN_CHANGES.md`
- 问答：`docs/QA.md`
- 审核：`docs/REVIEW.md`
- 实验：`docs/EXPERIMENTS.md`
- 学习笔记：`docs/LEARNING_NOTES.md`
- 风险：`docs/RISKS.md`
- 协作规范：`AGENTS.md`

## 运行方式

待 M0 完成后填写（锁定版本、`uv sync`、统一实验入口、冒烟命令）。
