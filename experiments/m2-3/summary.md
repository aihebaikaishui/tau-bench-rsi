# M2-3 成本标定结果（m2-3-calib，2026-11-27）

- 组：B4（7 模块全开）；任务：Dev `0/2/3/4/5`，各 1 trial；配置与 `m2-2-b0/frozen.json` 一致
- run_id `20261127T000246Z-m2-3-calib-f0f7a39b`；trace `experiments/m2-3-calib/trace.jsonl`（154 records）
- `trace_sha256=4ed4588782a03b93950014fbfe5bbca31c02cdbd2d0b939cc9d96f51f9a6cbd3`；`validate_trace OK`
- 退出码 **3**（预算超限停机）：`已花费 ¥11.20 > 上限 ¥10.88`

## 成本（n=5，pricing 2026-11-26.4）

| task | turns | agent | user | judge | total |
|---|---|---|---|---|---|
| 0 | 9 | 0.152847 | 0.0071824 | 0 | 0.1600294 |
| 2 | 16 | 0.389847 | 0.0078992 | 0.0046926 | 0.4024388 |
| 3 | 19 | 0.453822 | 0.0117280 | 0.0047554 | 0.4703054 |
| 4 | 10 | 0.181692 | 0.0077830 | 0.0026168 | 0.1920918 |
| 5 | 14 | 0.310944 | 0.0091056 | 0 | 0.3200496 |

总 **$1.544915**（agent $1.489152 / user $0.0436982 / judge $0.0120648）；min $0.1600294、max $0.4703054（task3）、mean $0.308983。judge 3 calls，单价 $0.0040216。

## 外推

| 项 | 公式 | 结果 | cap | 倍数 |
|---|---|---|---|---|
| M2-4 | 600×max | $282.18 | $58.4 | 4.83× |
| M2-6 | 60×max | $28.22 | $6.0 | 4.70× |
| M2-5 | 184×judge单价 | $0.74 | $8.6 | 口径不匹配，见下 |

M2-5：本标定 judge 为 GLM-5/1024，M2-5 用 K3.1/3072，**不可直接套用**，仍按 `docs/EXPERIMENTS.md` 19.3 的 $7.07 估。

## 两个阻塞问题

1. **prefix cache 全失效**：B4 所有任务 `cached_input_tokens=0`（B0 为 661k cached / 709k input）。机制：`src/retail_lab/agents/__init__.py:77-85` 每轮把变化的 addendum 拼到 `system_messages[0]`，system prompt 每轮变化。
2. **B4 行为回归，5/5 reward=0**：5 条 DB hash 同为 `b25c9cb2…0e9c`（空库，无写操作）。agent 在 `get_order_details` 成功后连续多轮输出同一句「I need to verify those details before I can confirm anything further.」且无 tool call。该句是 `src/retail_lab/agents/features.py:617-620` 的 `_SELF_CHECK_MESSAGE`，由 `SelfCheckModule.post`（features.py:678-698）在 `enforce=true` 命中时覆写 assistant.content，覆写后无 tool call、状态不变 → 确定性死循环。逐任务命中次数：0→5、2→5、3→7、4→5、5→8；`policy_guard` 的 `_GUARD_BLOCKED_MESSAGE` 命中 0。

## 未测

- trace 未持久化 `retail_lab_features` 事件，无法判定 self_check 每次报的 `unsupported_number` 还是 `claim_without_receipt`，也无法定位触发词。M2-4 前必须补。

## 预算

M2-2 $0.7345 + 本次 $1.5449 = **$2.2794**（合计 cap $2.5 内）；M2-3 分项 $1.5 **超 $0.0449**。此后无付费调用。

## 判定

M2-3 按「超预估 20% 重报」条款**不通过**；M2-4 按现配置**不可放行**。建议先修 self_check 覆写逻辑与 addendum 位置、补 features 事件落 trace，零成本单测 + 5 条冒烟确认后再重新报预算。
