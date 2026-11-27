# M2-4 成本台账（Evaluator 维护，USD）

预算：M2-4 ≤$75；单组硬停 $18.6；M2 总盘硬停 $74.5（Chief m00383）。
运行前 M2 已花 $3.0852413（M0–M3 全部）。

| 项 | run_id | 状态 | 成本 | 备注 |
|---|---|---|---|---|
| B1 首次启动（cap ¥141.0） | 20261127T005121Z-m2-4-b1-294c2d5b | ABORTED（sig15，主动停） | $0.0706325 | 改用 $18.6 硬停重启；仅 1 条 scored，产物在 `experiments/m2-4-b1-aborted-sig15/` |
| B1 首跑 | 20261127T005243Z-m2-4-b1-0a83fd88 | ABORTED（59/150，`--max-errors 1` 致 7 条 too_many_errors） | $4.8178846 | 作废，见 EXPERIMENTS.md §20.1 |
| B1 重跑 | 20261127T014634Z-m2-4-b1-aba4fbea | 运行中（`--max-errors 10`，cap ¥99.4=$13.7115） | 待填 | HEAD 54b6e48，frozen max_errors=10，seed 20261124 |
