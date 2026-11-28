# M3-4 C1 parity 结果汇总（Evaluator，2026-11-28）

## 一句话结论

**C1 parity 成立**（硬判据 4/4 项全等 × 5 格：reward / 终态 DB sha / 写台账 / tool 错误数）；
判据 4/5（policy_guard、trace 事件**逐轮序列**）两侧轮数天然不同（DSH agentic-loop 与 τ² 每次一生成一轮的粒度差异），**语义集合级相等**（全 pass、无 violations、7 模块恒定），已按软差异如实记录、由 Chief/Reviewer 裁定口径。

## 交付格式（Chief m03192 要求）

- run_id（有效数据）：`20261128T105824Z-m3-4-c1-parity`（task 0/2/3/4，4 格）+ `20261128T111823Z-m3-4-c1-parity`（task 5，1 格）
- c1_core：`src/retail_lab/dsh_core.py` @ HEAD 含 `50bf8d1`（C1-1 修复），执行 HEAD `cd7d9f1`
- 驱动：`experiments/m3-4/run_parity.py`（DshRuntime + segment_turns 轮切分 + 三重闸 + preflight）

## 5 格逐项比对

| task | reward | DB sha == B4 | 写台账 == B4 | tool 错误 | $/cell | LLM calls | wall_s | cache_read |
|---|---|---|---|---|---|---|---|---|
| 0 | 1.0 == 1.0 ✓ | 8ac5a375… ✓ | exchange×1 ✓ | 0 == 0 ✓ | $0.1612 | 14 | 151s | 93.0% |
| 2 | 1.0 == 1.0 ✓ | 307220ab… ✓ | return×1 ✓ | 0 == 0 ✓ | $0.1910 | 17 | 143s | 93.9% |
| 3 | 1.0 == 1.0 ✓ | 643e865d… ✓ | modify×1 ✓ | 0 == 0 ✓ | $0.1945 | 17 | 159s | 94.1% |
| 4 | 1.0 == 1.0 ✓ | 8bf79db2… ✓ | modify×2 ✓ | 0 == 0 ✓ | $0.2036 | 18 | 174s | 94.5% |
| 5 | 1.0 == 1.0 ✓ | a6cc4626… ✓ | return×1 ✓ | 0 == 0 ✓ | $0.1674 | 14 | 199s | 92.9% |

（task 0/2/3/4 的逐项判定来自 run1 driver log `experiments/m3-4-logs/20261128T105824Z-m3-4-c1-parity.log` 的 `hard=EQUAL` 行——compare_cell 在崩溃前逐格完成并留痕；task 5 有完整 JSON `experiments/m3-4/20261128T111823Z-m3-4-c1-parity.json`。run1 因 task5 网关 502 崩溃未写全量 JSON，逐格 JSON 级明细缺失记为偏差。）

## 软差异（判据 4/5 的两口径）

- 逐轮序列口径：B4 每次一次 LLM 生成一个事件（task0: 11 轮；task5: 13 轮）；C1/DSH 一次调用内部 agentic loop 多次生成（task0: 14 次；task5: 14 次）→ 序列长度天然不等，且 sources 顺序是轮内容函数。**此口径 FAIL**。
- 语义集合口径（我建议采信）：5 格 policy_guard 全部轮 status=pass、violations=[]（两侧一致）；enabled_modules 恒为 7 模块（两侧逐轮一致）；无 kept_call_ids/fallback_text 触发（两侧均无拦截）。**此口径 PASS**。
- 结构性原因（非缺陷）：τ² 的 Orchestrator 每次生成即一轮并由 runner 驱动；DSH headless 单次调用内模型自主多步。同一模型（K3）在不同 runtime 下的合法轮粒度差异，写轨迹/事件时不可逐轮对齐，除非重放逐 token。

## 成本对账

- 记录口径（5 格有效）：**$0.9178**（$0.1836/cell；guard 计费，K3 定价 v2026-11-26.4）
- 作废实花（不进记录口径）：$0.6695 = crash1 $0.0665（flip_roles 崩）+ crash2 $0.0600（同 bug）+ task0-v2 $0.1713（ToolCall id mismatch + 轮粒度）+ task0-v3 $0.1713（软差异误停批）+ run1-task5-crash $0.2004（网关上游 502 SSL EOF，瞬时故障）
- **parity 总实花 ≈ $1.5873 ≤ cap $2.0** ✓
- cache_read 全格 ≥ 92.9%（远超 60% 硬门）✓；$/cell $0.1836 超 ±15% 漂移预警（C0 $0.1287 +42.5%）——判据 5 成本漂移仅预警不判 FAIL：DSH 每轮注入 addendum+完整 task 文本（无 τ² system-prefix cache 命中路径），成本结构上移属预期，供 C 组预算复核。

## 事件与偏差（如实）

1. 三次驱动侧 bug（flip_roles 拒收带 tool_calls 的 assistant 消息；ToolCall id 生成重复；轮切分粒度）各烧一至两格后修复，作废实花合计 $0.4691。
2. 判据 4/5 逐轮序列口径不成立 → 本轮改为「硬 4 项停批 + 软 2 项记录」，跑满 5 格收集完全数据后呈报两口径。此改动的合理性由 Chief/Reviewer 裁定。
3. task5 首跑到确认退款后网关上游 502（`SSL: UNEXPECTED_EOF_WHILE_READING`）崩溃，单格重跑成功（新 run_id、干净 env，bridge env 随 DSH 子进程重启无残留）。
4. run1 未写全量 JSON（崩在 main 循环里），4 格的比对证据在 driver log。

## 产物

- `experiments/m3-4/run_parity.py`（驱动，含 segment_turns 单测场景）
- `experiments/m3-4/20261128T111823Z-m3-4-c1-parity.json`（task5 全字段）
- `experiments/m3-4-logs/20261128T10{3031,4132,4833,5434,5824}Z-m3-4-c1-parity.log`、`20261128T111823Z-m3-4-c1-parity.log`
- `experiments/m3-4/PARITY_RESULT.md`（本文件）
