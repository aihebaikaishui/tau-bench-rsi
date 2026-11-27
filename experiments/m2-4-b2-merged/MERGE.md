# M2-4 B2 合并说明（主 run 149 格 + task112 补充 run 3 格）

- 主 run：`run_id=20261127T042907Z-m2-4-b2-38ea008b`（149/150，缺 task112 trial2），trace sha `0cd3f493de60ba8a71b57c5592ac789faef981432bbd45b9e5e4aef8387e622b`。
- 补充 run：`run_id=20261127T103558Z-m2-4-b2-task112-7c1b4df1`（task112×3 全 1.0），trace sha `f144e76b9b410d51abc0ae99cf067e10c6d739a65060966bd0299def63acd4c1`。
- 合并脚本：`experiments/m2-4/merge_b2.py`（与 `merge_b1.py` 同口径，只改路径）。
- 口径：task112 三格全部取自补充 run（主 run 的 98 条 task112 记录整段丢弃）；保留一条 `run_meta`（主 run）与一条 `run_end`；`run_end` 的 `n_scored`/`n_simulations`/`n_judge_calls`/`tokens_by_role`/`cost_by_role_usd`/`cost_total_usd` **从合并后的记录重算**（不把两个 `run_end` 相加）；`run_meta.trace_sha256` 重算并同步 `frozen.finish`。
- 合并结果：4532 records、**150/150 scored**、0 infra/error/judge_error、全部 `user_stop`；成本（记录口径）**$18.7468226**（agent $17.0211492 / user $1.4791282 / judge $0.2465452）；单价 **$0.12498/cell**；mean reward **0.8467**（n=150）；trace sha **`26d1349eaf01affb5b303ae7d6d7596ad10fded2a61a2a2aaa1f87a87058a951`**。
- 校验：`validate_trace` OK；`recompute_costs --exp-id m2-4-b2-merged` → `ratio 1.0`、`records_changed=0`。
- 实花口径：主 run $18.5365817 + 补充 run $0.7665058 = **$19.3030875**；被丢弃的 task112 t0/t1 $0.5563 只计实花、不进本 trace 的 `run_end`（记录口径与实花差 $0.5563）。
- 代码版本说明（复核 44 MINOR ①）：补充 run 的 `frozen.code.project_commit` 是 `bc177d6c`，主 run 冻结的是 `d9482edb`；`git diff bc177d6c d9482edb -- scripts src configs tests` 为空（只差文档提交），代码等价。
- 单价说明（复核 44 MINOR ②）：B2 记录口径单价 $0.12498/cell，比 B1 的 $0.09212 高 35.7%；B3/B4 若有缺格补跑会贴近单组 cap $20.5，补跑仍走 Chief 单独批准。
