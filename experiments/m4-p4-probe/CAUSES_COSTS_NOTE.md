# P4 causes 阶段 fork/judge 成本逐笔记录（复核 82 M82-2 补档）

> 来源：run_causes.py 执行期 stdout（2026-12-04 探针 run，操作者 Evaluator）；本文件按复核 81/82 的逐笔对账补写进 repo，满足「证据落 repo」纪律。**未改任何探针产物数值**；CAUSES_SUMMARY.json 内 fork_costs_usd 仅落首笔，故以此 note 为逐笔权威记录。

| 笔 | 场景 | 金额（USD） |
|---|---|---|
| 1 | prefix-replay（前缀重放根因验证） | $0.0448 |
| 2 | oracle（Oracle Context 注入） | $0.0702 |
| 3 | tool-replace（工具结果替换） | $0.0713 |
| 4 | model-replace（模型替换） | $0.1128 |
| — | **四笔合计** | **$0.2991** |
| + | preflight 探测腿（401/200） | ≈$0.0001 |
| = | causes+preflight 小计 | **$0.2992** |

对账：cells $1.7840 + 作废 $0.2878 + 本表 $0.2992 = **$2.3711**，与 budget_ledger.json（$2.3710505 / 283 入账笔）一致（复核 81/82）。
