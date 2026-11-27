# B1 合并 trace（主 run 149 格 + task112 补充 run 3 格）

日期：2026-11-27　维护人：Evaluator

## 结论

B1 最终 **150/150 scored、0 infra / 0 error / 0 judge_error**，全部 `user_stop`，
合并成本（记录口径）**$13.8181696**，trace sha256 `9deae77d648928b3ba9849e0f2c57ab2a12d32e12e26f5b5a1b4a7596721af1c`，
`validate_trace` **OK**（4539 records，run_id `20261127T014634Z-m2-4-b1-aba4fbea`）。

## 来源与口径（Chief m00588 批准 A 方案，Reviewer 三条附加条件）

| 段 | run_id | HEAD | 贡献 | 成本 | trace sha256 |
|---|---|---|---|---|---|
| 主 run | `20261127T014634Z-m2-4-b1-aba4fbea` | `54b6e48` | 49 个 task × 3 trial = 147 格（原 149 格中含 task112 trial0/1，合并时**整段丢弃**） | $13.7329190 | `1145d77490d75b1bbfbc13bbc1b5b3e36213ef8141ff6f7d6f89a8f5b4879884` |
| 补充 run | `20261127T042025Z-m2-4-b1-task112-28d40386` | `d4a6511` | task112 的 3 个 trial（同源，同一次 run） | $0.4742269 | `f76c300b1f642ed56466ec30507b68b7b9ad42a84ac463854d5b054ca1e01f15` |
| 合并 | 沿用主 run_id | — | 150 格 | **$13.8181696**（记录口径） | `9deae77d…af1c` |

- 代码一致性：`git diff 54b6e48 d4a6511 -- scripts src configs tests` **为空**；两者之间只有文档/台账提交（`5bca2cf`、`d4a6511` 等）。所以「代码内容相同、HEAD 字面不同」，报告里不得把两侧 frozen 说成同一 commit。
- frozen/参数：两侧 `max_errors=10`、`seed=20261124`、`num_trials=3`、`max_steps=200`、同模型、同 gateway、同 `enhanced-group B1`、同 prices（`v2026-11-26.4`）；只有 `--task-ids` 与 `--budget-cap-cny` 不同。
- 合并实现：`experiments/m2-4/merge_b1.py`。丢弃主 run 中 `task_id=112` 的全部记录（102 条），追加补充 run 的全部中间记录（126 条，`run_id` 改签为合并 run_id），保留**一条** `run_meta`（主 run）与**一条** `run_end`（按 150 格重算 `n_scored`/`n_simulations`/`tokens_by_role`/`cost_by_role_usd`/`cost_total_usd`；汇总**从记录重算**，不把两个 `run_end` 相加——复核 43 MAJOR 已修），重算 `run_meta.trace_sha256` 并同步 `frozen.finish`。
- judge 成本：补充 run **0 次 judge 调用**（task112 无 NL 断言），其 `cost_by_role_usd.judge=null` 表示「无调用」而非未知 ⇒ 合并后 judge 取主 run 的 $0.240167。
- 统计口径：`orchestrator.py:542-545` 每条 simulation 开始都用同一 `seed` 重置 agent/user，task112 单独跑与在批内跑随机流等价（Reviewer 复核结论）。

## B1 指标（n=150 cell，50 task × 3 trial）

- mean reward **0.8067**（150 格等权）；全 0 的 task：18、71、105（各 3 trial 全 0）。
- 成本单价 **$0.09212/cell**（$13.8181696/150，与 `recompute_costs` 的 old=new 一致）。
- 补充 run 用 `--budget-cap-cny 2.5`（$0.3448）启动，实际 ¥3.44（$0.4742），**超 cap $0.129**，原因是 task112 是长对话（3 trial 120 条 message），单价约全局均值的 2 倍；主 run 也在 cap 上超 ¥0.16。B1 **实花**合计 **$19.0957**（$4.8885 + $13.7329 + $0.4742），比批准的 $18.97 高 $0.126。注意：合并 trace 的 `run_end` 只统计**保留的 150 格**（$13.8181696），被丢弃的 task112 trial0/1 的 $0.3889763 只在实花里，不在 trace 汇总里。

- 复核 43 MAJOR 修正：`run_end` 汇总改为从记录重算（不再相加两个 run_end），成本口径 $13.8181696、单价 $0.09212/cell，sha `9deae77d…af1c`；实花 $19.0957 见上文。
- B2 起跑 frozen 的 `code.project_commit` 记 `d9482edb`（复核 43 的 REVIEW 提交），与 `d4a6511` 的 scripts/src/configs diff 为空——代码相同、HEAD 字面不同，报告按 frozen 字面写。

## 产物

- `experiments/m2-4-b1-merged/trace.jsonl`（4539 records）
- `experiments/m2-4-b1-merged/frozen.json`
- 校验：`.venv/bin/python scripts/validate_trace.py experiments/m2-4-b1-merged/trace.jsonl --frozen experiments/m2-4-b1-merged/frozen.json` → `OK: 1 run, 4539 records … trace_sha256=9deae77d…af1c`
