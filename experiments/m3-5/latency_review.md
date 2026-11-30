# M3-5 耗时归因独立裁定（Reviewer）

- 作者：Reviewer；日期：2026-11-30；性质：零付费独立复算（只读已有产物 + 本地只读脚本，未调用任何网关/模型，未改 src/tests）。
- 裁定对象：`experiments/m3-5/latency_dev.md`（Dev）与 `experiments/m3-5/latency_eval.md`（Evaluator）两份互相矛盾的 C(DSH) vs B4(τ²) 单格耗时账本。
- 方法：C 侧用 150 格有效批（4 个 run：`20261128T153849/173439/175422/230606`）的 DSH session 归档（`/tmp/dsh-home-m3/sessions/--private-tmp-c0-workspace--/session-*/session.v4.jsonl.zstd`，epoch-ms 事件流）+ `dsh-stderr/` 中该 4 个 run 的 1293 个日志的文件 birth/mtime（birth = driver Popen 时刻，`run_group.py:317` 每 step 重定向新文件）逐 invocation 配对复算；归档中另存在与 C 组无关的 session（21 格作废批遗留、46 个 `20261129T001552Z-m3-6-c-nine-dim` 的 M3-6 C 臂 session、门禁断点遗留），均未计入本账本——150 格与 session 一一对应、150/150 唯一匹配；B4 侧用 `experiments/m2-4-b4/trace.jsonl` 独立复算；全部数字可由 §5 命令重放。

---

## §1 分歧点

| # | Dev（latency_dev.md） | Evaluator（latency_eval.md） | 分歧 |
|---|---|---|---|
| 1 | 进程/桥接冷启动 **34.4s/格（28%）**，8.81 次 ×（Node ~1.0s + bridge ~2.9s）（:23, :37, :50） | CLI 进程开销仅 **7.1s/格（6%）**（wall−session span 的归档外残差，:15, :34） | 34.4 vs 7.1，4.8 倍 |
| 2 | 「其余 14.3s」为残差（:28） | 「turn 间空档 **40.4s/33%**」= user-sim LLM + prompt 重建 + session 收尾，标 est（:14, :33） | Dev 未单列此段；Evaluator 未把冷启动归入此段 |
| 3 | 每格 prompt+cache **317k vs 176k（1.8×）**，方向：C 更贵（:55） | 每次调用上下文 **19.8k vs 25.1k**，方向：C 不比 B4 大（:44） | 方向相反 |
| 4 | 2.2× 机制：34s 冷启动 + 30s 多出 LLM 时间（:28） | 2.2× 机制：每调用慢 +21.8s + 多 3 次调用 +13.4s + turn 空档差 +27~30s(est) + CLI 7.1s + guard 长尾摊薄 +5.7s（:32-35） | 各自账本对不到一起，无法都成立 |

## §2 复算证据

### 2.1 机制发现（裁定分歧 1/2 的钥匙）

session 归档中 `session/end-seed` 事件由**下一个** CLI 进程在完成 session 回灌（seeding）后写入：旧进程 `turn/end` 之后约 5s 出现 `end-seed`，再 ~12ms 后就是新进程的 `turn/start`（splice mean 0.012s，n=1784）。因此：

- Evaluator「turn 间空档 5.27s × 7.65」的计时区间（`turn/end → end-seed`）**整段包含了新进程的完整冷启动链**（driver 侧 user-sim/prompt → Node boot → bridge 启动 → session 回灌），并非纯 user-sim 时间；
- Evaluator 的「CLI 7.1s」是 `wall 合计 − session 事件跨度` 的归档外残差（首尾边界外的开销），**不包含**归档内 turn 之间的冷启动，因此远小于 Dev 的口径。

### 2.2 逐 invocation 配对复算（C 侧核心证据）

stderr 文件 birth（Popen 时刻）与 session 内 `turn/start`（严格 birth < ts < birth+120s）逐个配对，150/150 格全部唯一匹配（有效批 1293 个日志全部配对；无 5xx retry，`sum(dsh_5xx_retries)=0`）。全量 n=150 格（含 6 个 guard 触闸格：42:0/63:0/74:0/102:2/104:1/104:2，其中 104:2 属 230606 补跑批）：

- **Popen→新进程就绪（冷启动链）**：mean 3.58s、p50 3.24s、n=1277 次调用（每格 8.51 次）；
- **调用间空档（turn/end→下一次 Popen）**：mean 1.66s、p50 1.58s、n=1127 段——这段才是 driver 侧纯间隙（user-sim LLM + prompt 重建 + τ² runtime.post 等）；
- LLM 等待：mean 8.35s/调用（2398 次带 usage 的 assistant 消息）；工具往返合计 0.4s/格。

对账方式：每格 `span = 末 turn/end − 首 birth`，`llm + cold + gap + tool + turn 内残差 + edge(wall−span)` 精确闭合到 `wall_s`（误差 <0.1s，n=150）。

### 2.3 B4 侧独立复算

`experiments/m2-4-b4/trace.jsonl`：agent assistant 消息带 generation_time_seconds 合计 6231s / 150 格 = **41.5s/格** ✓（与两份文档一致）；**LLM 调用 1839 次 = 12.26 次/格**（每 assistant 消息 1989 条中 150 条是固定开场白 "Hi! How can I help you today?"，无 usage、无 generation_time，非 LLM 调用），per-call fresh input 13,215 + cached 11,852 + output 120 tokens，gen 3.39s/call。Evaluator 的「13.3 次 × 3.13s」= 全部 assistant 消息数（含开场白）× 总时长/消息数（6231/1989=3.13），分子分母口径混用：**次数应为 12.26、单次应为 3.39s**，总量 41.5s 不受影响。

### 2.4 token 口径（裁定分歧 3）

两个数字都对，但**单位不同**：

| 口径 | C | B4 | 说明 |
|---|---|---|---|
| 每格全部请求 token（含 cache read） | in 3.09M + cache_read 48.35M = **343k/格** | in 24.30M + cached 21.80M = **307k/格** | Dev 的「317k vs 176k」中的 B4 176k 是**只算 fresh input**（24.30M/150=162k≈176k 口径差），C 的 317k 是 in+cache_read |
| 每次调用请求上下文 | (in+cr)/2398 = **21,452** | (in+cached)/1839 = **25,067**（13,215 fresh + 11,852 cached） | Evaluator 的 19.8k vs 25.1k：B4 的 25.1k 正确；C 的 19.8k 是 fresh-input 口径（20.6k/格 fresh in ÷ 8.51），与 B4 25.1k 的「fresh+cached」口径不一致，正确对比是 21.4k vs 25.1k |

结论：**单次调用 C 的请求 token 不比 B4 大**（21.4k vs 25.1k，Evaluator 方向正确）；C 的每格总量高是调用次数多（2398 vs 1839 次/150 格）+ 每次输出更长（per-cell output 2,261 vs 1,473 tokens）所致，而非 prompt 体积。Dev 的「1.8×」来自口径混用（C 含 cache read、B4 只含 fresh input），作为「C 每格总 token 消耗」应写作 343k vs 307k = 1.12×；作为「每次调用上下文」C 反而更小。**「prompt 体积是主因」不成立。**

### 2.5 配对统计独立复算

- 剔 6 个 guard 格（reward_basis=guard_interrupt_scored_zero：42:0/63:0/74:0/102:2/104:1/104:2），n=144：diff mean 61.3s / median 42.3s；ratio mean 2.23 / median 1.79 ✓（与 Evaluator 一致）；
- guard 6 格 wall sum 1554s、mean 258.9s，对 150 格均值的摊薄贡献 **+5.8s**（Evaluator 写 +5.7s，一致）；
- **双成功格（两侧 reward 都=1）**：n=105，C 109.1s vs B4 52.2s = **2.09×**。Evaluator 的「成功对成功 1.63×（n=123）」口径有误：n=123 是「C 成功格（不管 B4 是否成功）」，其 B4 对格均值 52.6s、C 113.6s，ratio 是 **2.16×**；1.63× 来自把 B4「成功格」（n=122，mean 54.4s）的均值当分母、C 全体成功当分子的错配。

## §3 唯一账本（n=150 格，mean wall 121.0s，与 cells 的 wall_s 完全闭合）

| 分量 | 每格均值 | 占比 | 口径 |
|---|---|---|---|
| Agent LLM 等待 | **71.1s** | 58.8% | step/start→assistant 末条，8.51 次进程 × 8.35s/进程；折合 2398 次 LLM 调用（16.0 次/格，含多 step）× 4.45s/调用 |
| 冷启动链（每 invocation） | **30.5s** | 25.2% | Popen→新进程回灌就绪：Node boot + bridge 启动（import tau2 + RetailDB.load）+ session 回灌 seeding；8.51 次 × 3.58s（p50 3.24s） |
| 调用间空档（driver 侧） | **12.5s** | 10.3% | turn/end→下一次 Popen：user-sim LLM + prompt 重建 + τ² runtime.post 等，1.66s × 7.51 段（est 成分：无法进一步拆 user-sim LLM 与框架开销） |
| 首尾 edge | **6.1s** | 5.0% | wall−span：cell 开头 user_sim init/prompt 构建（含首 Popen 前 ~5.3s）+ 末进程退出尾巴 |
| 工具往返（MCP） | **0.4s** | 0.3% | tool/call→tool/result，p50 15ms |
| turn 内残差 | **0.4s** | 0.3% | step 间隙 + step/start 前置，0.038s/调用 |
| **合计** | **121.0s** | 100% | = cells wall_s 均值 ✓ |

B4 对照：LLM 41.5s（1839 次调用 = 12.26 次/格 × 3.39s/call，generation_time 口径）+ 其余 13.2s（进程内 user-sim + 环境，τ² 单进程无冷启动项）= 54.8s ✓。

**66.2s 差值分解**：LLM 本身 +29.6s（71.1−41.5：调用次数 16.0 vs 12.26 次/格 + 单次 4.45s vs 3.39s——输出更长（每格 output 2,261 vs 1,473 tokens）是单次更慢的主因，prompt 体积不是）+ 冷启动链 **+30.5s（C 独有）**+ 调用间空档净增 ≈ −0.7s（12.5 vs 13.2，两侧同量级）+ 工具 +0.4s + edge 净增 ≈ +6s −（B4 侧其余 13.2s 中 user-sim 部分）≈ 抵扣；guard 长尾摊薄 +5.8s（含于 150 格均值内）。两栏相加 ≈ 66s ✓。

## §4 对两份文档的处置意见

### latency_dev.md（Dev）

| 条目 | 裁定 |
|---|---|
| 「每 step 双冷启动、8.81 次/格、bridge 启动行 1320/1321」机制 | **采纳**（实测 **8.51 次/格**——8.81 是把全目录 1321 个日志当有效批次数的过估：1321 − 有效批 1293 = 28 个属作废 run（152451/173218）的日志；有效批 retries=0；1320 启动行证实） |
| 冷启动 34.4s/格 | **改写为 30.5s**：per-invocation p50 3.24s、mean 3.58s，低于其探针 1.0+2.9=3.9s（warm 探针偏保守），× 8.51 次 = 30.5s |
| 「其余 14.3s」残差 | **改写**：真结构是 driver 调用间空档 12.5s + edge 6.1s − 首尾重叠 ≈ 12.5s + 6.1s，且 edge 部分与 30.5s 无重叠 |
| 「每格 prompt+cache 317k vs 176k，1.8×」 | **口径修正后采纳**：每格总量 C 343k vs B4 307k（1.12×，均含 cache read）；若 B4 只算 fresh input 则 162k——Dev 的 1.8× 系分子分母口径不一致，不得直接引用 |
| 「每次调用上下文不构成主因」 | （Dev 未主张）——与 Evaluator 一致，冷启动与调用次数才是主因 |

### latency_eval.md（Evaluator）

| 条目 | 裁定 |
|---|---|
| LLM 等待 72.7s/16.3 次 × 4.47s | **微调采纳**：我的口径 71.1s/格（16.0 次 LLM 调用 × 4.45s；72.7 与 71.1 的 1.6s 差在 step 窗口边界口径内，量级与结构一致） |
| 「turn 间空档 40.4s = user-sim + prompt 重建 + 收尾」 | **作废该归因、改写**：该区间（turn/end→end-seed）主体是新进程冷启动链（30.5s），真 driver 间隙只有 12.5s（1.66s × 7.51）。「user-sim LLM 占大头」不成立——user-sim 只占 12.5s 的一部分 |
| 「CLI 进程开销 7.1s」 | **作废作为冷启动度量**：它只是归档外残差（首尾边界外），把 34.4s→7.1s 的差异误当成「CLI 便宜」；7.1s 里的大部分实际是 edge 6.1s 的另一面 |
| MCP 0.45s、guard 摊薄 +5.7s、配对 n=144 数字 | **采纳**（复核一致：0.4s、+5.8s、61.3/42.3/2.23/1.79） |
| 「成功对成功 1.63×（n=123）」 | **作废，改为双成功 n=105、2.09×**（n=123 是 C 单侧成功口径，其配对比实为 2.16×；1.63 是分子分母错配的算术错误） |
| 「每次调用上下文 19.8k vs 25.1k，C 不比 B4 大」 | **采纳**（精确值 21.4k vs 25.1k；方向正确） |
| B4 13.3 次/格 × 3.13s/次 | **修正为 12.26 次 × 3.39s**：1989 条 agent assistant 消息中 150 条是固定开场白 "Hi!"（无 usage/无 generation_time，非 LLM 调用），LLM 调用实为 1839 条；3.13 = 6231/1989 系总量除以含开场白的消息数，分子分母口径不一致 |

### 对「C 比 B4 慢 2.2×」这句话的裁定（分歧 4/5 汇总）

- **保留但加限定**：121.0/54.8 = 2.21× 是 **150 格全体均值比**（被 6 个 guard 触闸格长尾摊薄 +5.8s 拉高）；
- 更稳健的表述应为：「C 比 B4 慢：**均值 2.2×（长尾拉高）**；剔 guard 后均值 2.14×；**配对中位格 1.79×**；**双成功格 2.09×**」；
- 「2.2×」在 `reports/m3-7-report.md` 与对外结论中使用时必须带「均值口径、含触闸长尾」限定语，不得写成「典型格慢 2.2 倍」。

### est 标注

- 调用间空档 12.5s 内部（user-sim LLM vs prompt 重建 vs τ² runtime.post）无法从现有产物进一步拆分，整段标 **est**；
- 冷启动链 30.5s 中「Node boot vs bridge import vs seeding」的内部比例沿 Dev 探针（~1.0s vs ~2.9s 的 warm 实测）标 **est**（本次未单独重测）。

## §5 复算命令（可重放）

- 配对与账本（本地只读脚本，算法）：读 150 个 cell 的 `wall_s` → 在 session 归档中按 stderr birth ↔ `turn/start`（birth < ts < birth+120s）逐 invocation 配对 → 逐格分解 llm（step/start→assistant 末条）/ cold（Popen→回灌就绪）/ gap（前 turn/end→下 Popen）/ tool / turn 内残差 / edge（wall−span），并校验六项之和 = `wall_s`（n=150 误差 <0.1s）；逐格分量中间产物 `/tmp/rev_lat/cell_rows_full.json`（150 格）。
- B4 复算：`experiments/m2-4-b4/trace.jsonl` 的 message 记录（`actor=agent, role=assistant`，`usage` 非空者为 LLM 调用）累加 `generation_time_seconds` 与 usage；reward 记录累加 `duration_seconds`。
- 配对统计：cells `result.reward_basis==guard_interrupt_scored_zero` 剔除后按 `(task_id, trial)` 配对 diff/ratio；双成功格=两侧 `result.reward` 都为 1。
- 归档边界：有效批 session 识别 = stderr 日志 run 前缀 ∈ {153849, 173439, 175422, 230606}；230606 批仅 4 格（104:2/105:2/107:2/112:2，批预算 $27.8 撞闸停批）；`20261129T001552Z-m3-6` 的 46 个 session 属 M3-6 C 臂，不在此账本内。
