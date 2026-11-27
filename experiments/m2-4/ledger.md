# M2-4 成本台账（Evaluator 维护，USD）

预算：M2-4 ≤$75；单组硬停 $18.6；M2 总盘硬停 $74.5（Chief m00383）。
运行前 M2 已花 $3.0852413（M0–M3 全部）。

| 项 | run_id | 状态 | 成本 | 备注 |
|---|---|---|---|---|
| B1 首次启动（cap ¥141.0） | 20261127T005121Z-m2-4-b1-294c2d5b | ABORTED（sig15，主动停） | $0.0706325 | 改用 $18.6 硬停重启；仅 1 条 scored，产物在 `experiments/m2-4-b1-aborted-sig15/` |
| B1 首跑 | 20261127T005243Z-m2-4-b1-0a83fd88 | ABORTED（59/150，`--max-errors 1` 致 7 条 too_many_errors） | $4.8178846 | 作废，见 EXPERIMENTS.md §20.1 |
| B1 重跑（主） | 20261127T014634Z-m2-4-b1-aba4fbea | 149/150（cap 触顶停，缺 task112 trial2；全部 user_stop，0 infra/error） | $13.7329190 | trace sha `1145d774…9884`；E-V11 完整性自校验失败 |
| B1 补充 run（task112×3） | 20261127T042025Z-m2-4-b1-task112-28d40386 | 3/3 scored，0 infra/error；cap ¥2.5 实际 ¥3.44（超 $0.129） | $0.4742269 | 长对话单价约均值 2 倍；trace sha `f76c300b…1f15` |
| B1 合并（最终） | 20261127T014634Z-m2-4-b1-aba4fbea | **150/150 scored**，0 infra/error/judge_error，validate OK | **$14.2071459** | 合并 trace sha `339291c5…c228c`；见 `experiments/m2-4-b1-merged/MERGE.md` |
| B1 合计 | — | — | **$19.0956630** | 超批准 $18.97 共 $0.126（cap 越限 ¥0.16 + ¥3.44），已报 Chief |
