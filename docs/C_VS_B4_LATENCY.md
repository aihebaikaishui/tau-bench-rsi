# C(DSH) vs B4(τ²) 单格耗时归因（正式文档）

> 2026-11-30，PM 汇总。依据 Reviewer 独立裁定书 `experiments/m3-5/latency_review.md`（commit `1f1b794`，零付费本地复算）——本文档唯一权威口径；与两份原稿（`latency_dev.md` Dev、`latency_eval.md` Evaluator `fb8d763`）冲突处一律以裁定书为准。本次调研**零付费**（0 次网关/模型调用）、未改 src/tests、未改 C1/frozen、未重跑任何实验；不涉及「C 优于 B4」。

## 1. 一页结论

1. **C 单格慢约 2.2×（均值口径）**：121.0s vs B4 54.8s；但 2.2× 被 6 个 guard 触闸格长尾拉高——**配对中位格 1.79×、双成功格 2.09×（n=105）**，对外不得写「典型格慢 2.2 倍」。
2. **最大 C 独有开销是每步冷启动链 30.5s/格**：每个 step 新起 Node + bridge Python 子进程（8.51 次 × p50 3.24s）；B4 单进程无此项。
3. **LLM 时间差 +29.6s/格**：调用更多（16.0 vs 12.26 次/格）且单次更慢（4.45s vs 3.39s，主因是**输出更长**：每格 output 2,261 vs 1,473 tokens）。
4. **prompt 体积不是主因**：每次调用请求 token C 21.4k vs B4 25.1k，C 反而更小；每格总量 343k vs 307k（1.12×）系调用次数多所致。
5. **可优化**：bridge 常驻化可省 ≈30.5s/格（收益最大、传输层改动、语义不变但需重验 R24 状态回灌）；其余见 §5 推荐顺序。

## 2. 唯一账本（n=150 格，mean wall 121.0s，逐格六项之和精确闭合，误差 <0.1s）

| 分量 | C 每格均值 | 占比 | B4 对照 | 口径 |
|---|---|---|---|---|
| Agent LLM 等待 | **71.1s** | 58.8% | 41.5s（12.26 次 × 3.39s，generation_time） | 8.51 次进程 × 8.35s，折合 2398 次 LLM 调用 × 4.45s |
| 冷启动链（每 invocation） | **30.5s** | 25.2% | 0（τ² 单进程） | 8.51 次 × 3.58s（p50 3.24s）：Node boot + bridge 启动（import tau2 + RetailDB.load）+ session 回灌 |
| 调用间空档（driver 侧） | **12.5s** | 10.3% | ≈13.2s 内含（τ² 进程内 user-sim+环境） | 1.66s × 7.51 段；**est**：user-sim LLM / prompt 重建 / runtime.post 无法进一步拆 |
| 首尾 edge | **6.1s** | 5.0% | （并入上项 13.2s） | wall−span：user_sim init + 末进程退出尾巴 |
| 工具往返（MCP） | **0.4s** | 0.3% | — | p50 15ms |
| turn 内残差 | **0.4s** | 0.3% | — | step 间隙 0.038s/调用 |
| **合计** | **121.0s** | 100% | **54.8s** | = cells wall_s ✓ |

**66.2s 差值分解**：LLM +29.6s（次数 + 单次更长）｜冷启动 +30.5s（C 独有）｜调用间空档净 ≈−0.7s｜edge +6.1s｜guard 长尾摊薄 +5.8s（含于 150 格均值）——两栏相加 ≈66s ✓。

## 3. 关键口径钉死（裁定书 §2.4/§2.5）

- **token**：每格总量 C 343k vs B4 307k（1.12×，均含 cache read）；每次调用 C 21.4k vs B4 25.1k（fresh+cached）。Dev「1.8×」与 Evaluator「19.8k」均系口径混用，不采信。
- **配对统计**：全体均值 2.21×（121.0/54.8，含触闸长尾）；剔 6 guard 格 n=144：diff mean 61.3s/median 42.3s，ratio mean 2.23/**median 1.79**；**双成功格 n=105：109.1s vs 52.2s = 2.09×**。Evaluator「成功对成功 1.63×（n=123）」作废（口径错配，其口径实为 2.16×）。
- **B4 调用数**：12.26 次/格 × 3.39s（非 13.3 次 × 3.13s——后者把 150 条固定开场白 "Hi!" 计入分母）。

## 4. 机制（file:line）

- `experiments/m3-5/run_group.py:310-322`：每个 step `subprocess.Popen` 新起 `dsh --profile headless --json`（Node 进程），stderr 每 step 重定向新日志文件（:317）。
- bridge（16 个 retail 工具的 MCP server）随 DSH 子进程生灭：每 step 重新启动 Python 子进程（`import tau2` + `RetailDB.load ≈2.9s`，warm 探针 est），16 工具 schema 每轮重发。
- session 归档中 `session/end-seed` 由**下一个** CLI 进程完成回灌后写入（splice mean 0.012s，n=1784）——这就是 Evaluator「turn 间空档 40.4s」整段包含冷启动链的原因。

## 5. 优化清单（按推荐顺序）

| # | 措施 | 预期收益/格 | 实现成本 | 风险 | 公平性 |
|---|---|---|---|---|---|
| 1 | **bridge 常驻化**（单实例跨 step 复用，不再每步重启） | **−30.5s**（冷启动链归零） | 中（传输层改造） | 需重验 R24 状态回灌与 fail-closed sha；DSH 每 turn 新子进程的既定行为改变 | 纯传输层，C1 `50bf8d1` 语义不变，可与 B4 公平对照 |
| 2 | 减少每格 step 数（agent 提前收敛/回合控制） | −20~30s | 中 | guard 闸门（40 calls/600s）要按新基线重设计 | 留 M4 决策 |
| 3 | bridge lazy import / 延迟加载 RetailDB | −10~18s | 低 | 与 #1 重叠，#1 落地后该项归零 | 同 #1 |
| 4 | prompt/schema 精简 | 单次 token ↓（但 prompt 非主因，收益小） | 低 | **破坏与 B4 同构——必须单列 C′ 组单独比较，不得并入现有 C vs B4 结论** | 不公平，仅探索 |
| 5 | 工具调用并行 | 0.4s→更低（收益极小） | 高 | 依赖 DSH 能力 | — |

**推荐顺序：#1（收益最大、语义不变）→ #2（M4 一并设计）→ #3（#1 的低成本替代或补充）；#4/#5 不建议近期做。**

## 6. 口径与边界

- **est 标注**：调用间空档 12.5s 内部结构无法从现有产物拆分，整段 est；冷启动链内部比例（Node ~1.0s vs bridge ~2.9s）沿 Dev warm 探针，est。
- **数据边界**：150 格有效批 = run `20261128T153849/173439/175422/230606`（230606 仅 4 格补跑）；归档中 M3-6 C 臂 46 个 session、作废批遗留、门禁 session 均未计入。
- **复现**：见裁定书 §5（`experiments/m3-5/latency_review.md:109-114`）：stderr birth ↔ `turn/start` 逐 invocation 配对，六项逐格闭合校验；B4 用 `experiments/m2-4-b4/trace.jsonl` 独立复算。
- 两份原稿的采纳/作废明细见裁定书 §4（`latency_review.md:74-102`）；**作废清单**：Evaluator 的「CLI 开销 7.1s」作冷启动度量、「turn 间空档 40.4s」归因、「成功对成功 1.63×」、B4「13.3 次 × 3.13s」；Dev 的「8.81 次/格」「34.4s」「1.8× token」。以上均未写入本文档正文数字。
- 全程零付费；本文档不改任何结论——C vs B4 主比较仍为 +0.0067、CI [−0.0800,+0.0933] 不显著（M3-7 报告，复核 66）。
