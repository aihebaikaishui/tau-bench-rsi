# M1-8 标定实验目录

- 协议（权威）：`docs/EXPERIMENTS.md` 的「M1-8 九维评测协议（草案，待批）」节。
- 预算与停止规则：`experiments/m1-8/budget.json`。
- 运行约定：`m1-8-cal-001`（46 tasks x 1 trial，Dev30+Regression16，K3 agent / GLM-5 user / K3.1 judge）。
- 产物：`rollout/`（frozen + trace，trace 按 ADR-0009 不入库）、`eval/`（九维判定与证据）、`gold/`（人工金标与 κ）。
- 禁止：Test/Holdout 任务、复用已缓存判定、把九维结果替换原生 TSR/pass^k。
