# M3-5 耗时归因：C（DSH）vs B4（τ²）单格 121.0s vs 54.8s 的定量拆解

- 作者：Evaluator；日期：2026-11-30；零付费（只读已有产物，无任何付费调用）
- 口径：C = `experiments/m3-5/cells/*.json`（150 格，wall_s）；DSH session 归档 `/tmp/dsh-home-m3/sessions/--private-tmp-c0-workspace--/`（M3-5 主批窗口 2026-11-28T15:38Z–2026-11-29T00:05Z，152 个 session ≈ 150 格 + 2 个 preflight 探针）；B4 = `experiments/m2-4-b4/trace.jsonl`（150 格 duration_seconds + message 级 generation_time_seconds）。
- 方法：C 侧把每格 wall_s 分解为「agent LLM 等待（step/start→assistant/message，逐 step 实测）+ turn 间空档（turn/end→session/end-seed）+ MCP 工具往返（tool/call→tool/result）+ CLI 进程开销（wall 总和 − session 事件跨度总和）」；B4 侧用 assistant generation_time_seconds 之和与 duration_seconds 求差。

## 1. 单格时间账本

**C（150 格，mean 121.0s）：**

| 分量 | 每格秒数 | 占比 | 实测依据 |
|---|---|---|---|
| Agent LLM 等待 | **72.7** | 60% | 16.3 次调用/格 × 4.47s/次（窗口合计 10909s/2440 次，逐 step 实测） |
| Turn 间空档 | **40.4** | 33% | 7.65 个 turn 间隙/格 × 5.27s（窗口 6053s/1148 次；含 runner 侧 user-sim LLM 调用 + prompt 重建 + inbox splice + DSH session 收尾） |
| CLI 进程开销 | **7.1** | 6% | wall 合计 18156s − session 事件跨度 17093s = 1063s（DSH CLI 启动 + bridge attach + 关闭，落在归档之外） |
| MCP 工具往返 | **0.45** | <1% | 7.8 次/格 × 0.06s（窗口 68s/1172 次） |

**B4（150 格，mean 54.8s）：**

| 分量 | 每格秒数 | 占比 | 实测依据 |
|---|---|---|---|
| Agent LLM 生成 | **41.5** | 75.8% | assistant generation_time 合计 6231s / 150 格，13.3 次/格 × 3.13s |
| 其余（user-sim + 环境 + 循环开销） | **13.2** | 24.2% | duration 8217 − 6231 = 1986s |

## 2. 差值 66.2s/格 的机制归因（配对口径）

同格配对（剔 6 个 guard 格，n=144）：diff mean **61.3s**、median 42.3s、p90 139.1s；ratio mean 2.23 / median 1.79——**中位数格只慢 1.79 倍，长尾把均值拉到 2.2 倍**。成功格对成功格配对（n=123）：C 113.6s vs B4 69.9s = **1.63 倍**。

| 归因 | 每格约 | 依据 |
|---|---|---|
| ① 每次调用更慢（C 4.47s vs B4 3.13s） | **+21.8s** | 16.3 次 × (+1.34s)。C 每次输出更长（2.2k vs 1.5k token/格）且 DSH 请求路径逐轮重注入完整 task 文本抬高 prefill |
| ② 调用次数更多（16.3 vs 13.3 次） | **+13.4s** | 3.0 次 × 4.47s。C 的 turn 结构（8.67 turn/格，DSH 空回复/澄清步更多）+ guard 死循环长尾 |
| ③ Turn 间空档远大于 B4（40.4s vs ≈13.2s 全部非 LLM 开销） | **+约 27–30s** | B4 的 user-sim 是进程内函数后的直接 LLM 调用；C 每 turn 结束要 runner 侧 user-sim LLM + prompt 重建 + inbox splice + DSH session 收尾（5.27s × 7.65），是**估算**（无法从产物把 user-sim LLM 与框架开销精确分开，标 est） |
| ④ DSH CLI 每格一次冷启动 | **+7.1s** | bridge attach + litellm 导入 + node 启动（归档外实测 1063s/150） |
| ⑤ MCP 桥接 | **+0.45s** | 可忽略——p50 14ms/p95 200ms，**桥接不是慢的主因** |
| ⑥ Guard 长尾（6 格 mean 258.9s） | **+5.7s**（摊到 150 格均值） | 42:0/74:0/63:0/102:2/104:1/104:2 跑满 40 次调用上限/成本闸才停 |

## 3. 回答 Chief 的六个问题

1. **wall_s 与「LLM+工具」的缺口**：C 缺口 = 121.0 − 72.7 − 0.45 ≈ **47.9s/格**，其中 turn 间空档 40.4s（user-sim + prompt 重建 + 框架）、CLI 启动 7.1s。B4 缺口 13.2s（user-sim + 环境）。
2. **多出的调用是否长尾来源**：是主要长尾来源之一。guard 6 格 llm_calls 31–41 次（均值 36.2 vs 正常格 15.2），贡献 +5.7s/格均值；但 2.2× 的主因不是长尾——**中位格也已 1.79×**（配对 median diff 42.3s），长尾只是把 1.79 推到 2.23。
3. **分桶**：成功 113.6s / 真实失败 125.2s / 触闸 258.9s（mean）。放大是全局的（成功格 1.63× 配对），不是少数长尾独占。
4. **配对**：见 §2 头部：n=144 配对 diff median 42.3s、mean 61.3s、p90 139.1s；成功对成功 n=123 C 113.6 vs B4 69.9。
5. **token/缓存**：C 每格 agent 消耗 fresh input 20.0k + cache_read 297.3k + output 2.2k（≈19.8k context/次 × 16.3 次）；B4 13.2k+11.9k/次 × 13.3 次（25.1k context/次）。**C 每次调用的上下文并不比 B4 大**（19.8k vs 25.1k）——慢不在 prompt 体积，在**每秒生成的 token 与调用次数**；缓存侧 C 反而更省（0.933 vs 0.897）。
6. **四类占比（2.2× 总差异 66.2s/格）**：
   - 架构开销（CLI 冷启动 + 桥接 + turn 间框架空档超出 B4 的部分）：**≈34–37s（52%±，其中 turn 间空档的 user-sim/框架拆分为估算）**
   - Prompt/请求路径导致的每调用变慢：**≈21.8s（33%）**
   - 模型行为差异（多调用 3 次）：**≈13.4s（20%）**
   - 长尾失败（guard 摊薄）：**≈5.7s（9%）**
   （四项相加 72 > 66.2 因各项与 guard 项部分重叠，已注明；区间为归因口径估计，标 est 的仅 turn 间拆分。）

## 4. 优化空间（Evaluator 视角，供团队文档汇总）

1. **Turn 间空档（最大项，~40s/格）**：runner 侧 user-sim 与 DSH session 收尾串行。并行化（user-sim 与 DSH 收尾并行）或缩短 DSH session 收尾（5.27s/turn 的机制需 Dev 代码级确认）预期省 15–25s/格；风险低，不改 C1 语义。
2. **每格 CLI 冷启动（7.1s）**：已知 litellm 导入是主因之一（本地 cost map 后 ~2s）；resident bridge 或复用进程可再省 3–5s/格；风险中（改动 harness 生命周期，需过等价门）。
3. **调用次数（16.3 vs 13.3）**：属模型行为 + guard 拦截成本，不可在不改公平性的前提下优化；guard 长尾可用更早的循环检测（交替参数绕过相邻重复检测的缺口）减少 42:0/55:0 类死循环的绝对耗时，但只影响 6+1 格。
4. **Prompt 重注入**：C 每次调用 context 19.8k 并不比 B4 大，此项**不构成主因**；优化空间有限，不建议动（会改 C1 语义）。

## 5. 复算命令与输出（零成本）

- cells 统计：`glob experiments/m3-5/cells/*.json` → wall mean 121.0 / median 98.8 / sum 18156；guard 6 格 mean 258.9（llm_calls 31–41）
- B4：`m2-4-b4/trace.jsonl` reward duration → mean 54.8 / sum 8217；assistant gen_time 合计 6231s（75.8%）
- 配对（剔 guard，n=144）：diff mean 61.3s / median 42.3s / p90 139.1s；ratio mean 2.23 / median 1.79；成功对 n=123：113.6 vs 69.9 = 1.63×
- Session 分解（窗口 152 sessions）：span 17093s；step→assistant LLM 等待 10909s（2440 次 × 4.47s）；turn/end→end-seed 6053s（1148 × 5.27s）；tool/call→result 68s（1172 × 0.06s）；CLI 归档外 1063s
- 事件计数/格：step 16.29、assistant 16.27、tool/call 7.83、turn 8.67（DSH 一次 CLI 进程跑完一整格，非每 turn 一进程）
- token：C 20.0k/297.3k/2.2k per 格；B4 25.1k context/次 × 13.3 次

## 6. 估算标注

- turn 间空档 5.27s 中 user-sim LLM 与框架开销的**精确拆分不可得**（user-sim 生成时间两侧 trace 都未记录）；§2 ③ 与 §3 四类占比的架构项标 **est**。
- 其余数字均为产物实测（cells/trace/session 归档逐事件求和）。
