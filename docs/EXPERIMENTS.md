# EXPERIMENTS — 实验索引

一次实验 = 一个目录 `experiments/<exp-id>/`，内含 `config.yaml`、`tasks.json`、`trace.jsonl`、`metrics.json`、`README.md`。

## 索引

| exp-id | 日期 | 组 | 配置摘要 | 任务集 | n | 状态 | 报告 |
|---|---|---|---|---|---|---|---|
| （待 M1 填写） | | A | | Smoke 5 | 5 | | |

## 记录规则

- 实验前冻结：commit、模型名、温度、种子、任务 ID 列表、预算上限。
- 指标必须可从 `trace.jsonl` 离线复算（M1-3 验证）。
- 失败实验也保留，不删目录；结论写进 `reports/`。
- 命名：`<milestone>-<group>-<seq>`，例如 `m1-A-001`。
