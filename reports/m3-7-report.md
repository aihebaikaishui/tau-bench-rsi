# M3-7 报告：DSH Runtime（C 组）vs τ² Orchestrator（B4）主对照

- 作者：Evaluator；日期：2026-11-29；状态：**待 Reviewer 复核 66**
- 版本锚点：C 组 HEAD `03a170d`（Reviewer 复核 65 提交）、C1 core `50bf8d1`、devreg46 `data/splits/retail50/devreg46.json` sha256 `686e5da4…`；B4 frozen trace sha（canonical）`8b9e6501f359f1e662dee61e62ad30d390daa014826af7af7fc324a1a760f658`（本报告复算相等，见 §7.1）。
- 数据源：C 组 Test50 `experiments/m3-5/cells/*.json`（150 格）+ run json `d971e11`；C 组 devreg46 `experiments/m3-6/`（rollout `20261129T001552Z`、judge `20261129T020000Z`）；B4 Test50 `experiments/m2-4-b4/trace.jsonl`（frozen）；B4 devreg46 `experiments/m2-5-b4-rollout/trace.jsonl` + `nine_dim_b4.json`。
- 全程未碰 Test/Holdout 之外数据集；Holdout 未使用。所有付费 run 前均做 401/200 探测（本报告零新增付费）。

## 1. C 组主结果（Test50，n=150=50 任务×3 trial）

| 口径 | 值 | 分母 |
|---|---|---|
| **主口径 TSR** | **0.8200**（123/150） | 150 格齐（guard 中断格按 0 计） |
| **敏感性口径** | **0.8542**（123/144） | 剔 6 个 guard 中断格 |

- **6 个 guard 格逐格原因**（manifest 留档，reward=0.0 / reward_basis=guard_interrupt_scored_zero，Chief 2026-11-29 裁定口径）：

| 格 | 闸 | 实花 | 行为特征 |
|---|---|---|---|
| 42:0 | llm_calls 41>40 | $0.4058 | K3 确定性循环（同一 7 调用组重复 6 遍，loop-detector 注入 12 次全部被无视，零写零错误）——模型行为故障非 infra（session-c0dec239 取证） |
| 74:0 | llm_calls | $0.4401 | 同类调用循环 |
| 63:0 | cell_cost $0.4539>$0.45 | $0.4539 | 合法长对话超本闸 |
| 102:2 | cell_cost $0.4583>$0.45 | $0.4583 | 合法长对话超本闸 |
| 104:1 | cell_cost $0.4598>$0.45 | $0.4598 | 合法长对话超本闸 |
| 104:2 | cell_cost $0.4652>$0.45 | $0.4652 | 合法长对话超本闸（单格超闸已明示 Chief，按裁定记 0 继续） |

- **21 个真实失败格**：官方评估 basis 全部为 **[DB, NL_ASSERTION]**（DB 终态与 NL 断言同挂；无「仅 NL 挂」或「仅 DB 挂」格）。逐格：13:2、18:2、22:2、26:1、30:2、49:1、59:0/1/2、64:0、74:1/2、78:0、79:2、80:2、97:2、104:0、105:0/1/2、107:0（task 59/105 三 trial 全挂）。写台账形态（vs 金标不符的多写/漏写/错写）见 cells；其中 26:1/80:2/105:0/105:1 写台账为空（零写失败）。10 格 B4 同 trial 也为 0（共同难任务），11 格 B4 为 1.0（C 独有失败）。
- 0 attach 失败、0 5xx、0 judge error；batch 150/150 scored。

## 2. C vs B4 主比较（Test50，同 (task,trial)、同 seed 20261124）

| 指标 | C | B4 | 差 |
|---|---|---|---|
| TSR（3-trial 均值口径） | **0.8200** | **0.8133** | **+0.0067** |
| 任务级胜负 | — | — | 12 胜 / 11 负 / 27 平 |
| 全过任务（3/3 trial 全 1.0） | **31/50** | **33/50** | −2 |
| 工具错误率 | 12/1033 = **1.16%** | 13/1088 = 1.19% | −0.03pp |
| cache_read_ratio（agent 消息，口径见下注） | 0.933（n=144 格） | 0.897 | +3.6pp |
| 工具调用延迟 p50/p95（retail MCP 工具，session 取证） | **0.014s / 0.200s**（n=1172，M3-5 窗口 152 sessions） | 未测（τ² 无对应层） | — |

- **cache 口径注（M66-4）**：两侧字段约定不同、语义一致——B4（τ² trace）`input_tokens` **含** cached 部分，ratio = cached/input = 0.8969；C（DSH 网关事件）`input` 与 `cached_read` 为**互斥（exclusive）**口径，ratio = cr/(cr+in) = 0.9326。+3.6pp 为同语义比较（Reviewer 复核 66 已独立验证两侧公式）。
- **MCP 延迟口径注（M66-2）**：n=1172 的过滤规则——session 归档（/tmp/dsh-home-m3/sessions/…），按 `session.createdAt`（ms epoch）取 M3-5 批窗口 2026-11-28T15:38Z–2026-11-29T00:05Z 共 152 个 session；只计 `tool/call.name` 以 `mcp__retail__` 开头的调用（1175 个），配对同 `callId`↔`toolCallId` 的 `tool/result`（3 个无 result 配对被剔），latency = result.time − call.time（秒，ISO8601）。复跑脚本口径如上，p50=0.014s/p95=0.200s/max=0.45s。早前表格写 p50 0.01s 为截断显示，以本注 0.014s 为准；「全窗 2045 对」（含 DSH 原生工具，全时段）是另一口径，不采用。

- **配对 Bootstrap**（脚本 `experiments/m3-5/paired_bootstrap.py`，已入 git）：任务级（n=50）3-trial 均值差，重采样任务 10,000 次、seed **20261124**、percentile 95% CI。
  - 输出：`point diff +0.0067，CI [−0.0800, +0.0933]，significant at 5%: False`。
  - **M65-4 归因**：早前报的 +0.0867 是 cell 级重采样、seed 20261129 的旧算法；本报告以任务级、seed 20261124 为准口径（脚本入 git，顺序=先抽任务索引再算均值，单线程）。两个数字都是「跨 0 不显著」，结论不变。
- **MDE**：n=50 任务、α=0.05 双侧、任务级差 sd 的 t 近似半宽 **±0.0887**。**本实验只能排除 ≥8.9pp 的组间差异**；+0.67pp 的点估计远小于该分辩率，**不能宣称 C 优于/劣于 B4**，只能说不显著。n=150 cell 级的近似半宽 ±8pp 说法同理（同数据两种重采样单位）。
- **per-success 成本**：C $28.9268/123 = **$0.2352/success**；B4 $19.1085/122 = **$0.1566/success**。C 单成功成本高 50.2%——结构性原因：DSH 每轮注入完整 task 文本（R23 例外 10 已记，C1 parity 实测 $0.1836/cell vs C0 $0.1287 +42.6%）+ guard 记 0 格的花费全部计入 C 账（6 格合计 $2.6831）。

## 3. Dev/Reg 46 条（M3-6 rollout，n=46 单 trial，同 seed 20261124）

- C **0.8478**（39×1.0 + 7×0）vs B4 **0.7826**（36×1.0 + 10×0）；配对 diff **+0.0652**，Bootstrap 10k/seed 20261124 CI **[−0.0652, +0.1957]**，跨 0 **不显著**；任务级 7 胜/4 负/35 平。n=46 的 MDE 半宽 **±0.1454**——本集只能排除 ≥14.5pp 差异，+6.5pp 不可下显著性结论。
- **7 个 0 逐格原因**（cell JSON 实证）：55:0=guard llm_calls 41>40（$0.2890，K3 幻觉订单号 `#W4086199/#W6771357` 确定性循环，同类 42:0）；其余 6 格真实失败（user_stop 正常收尾）：2/91 零写 + DB/NL 双挂；27 writes=[return, exchange] 与金标不符（1 工具错）；41 writes 3 笔顺序内容不符；99 writes=[exchange×2, cancel]；111 writes=[modify_pending_order_items] 一项不符。
- 46 格 (task,trial) 与 B4 九维 46 条**同集同执行序**（Dev 核验 0493edb：multiset True + 序==devreg46 序）；逐格 cost 求和 $8.498823 == run json 精确相等；max $0.3316 ≤$0.45。

## 4. 九维对比（46 条，K3.1/3072，prompt `m2-nine-dim-v1`，A 无标注金标 → 诊断层）

| | Good | Improvable | Bad | Uncertain | 成本 | 调用/重试 |
|---|---|---|---|---|---|---|
| C | **30** | 12 | 3 | 1 | $1.5762708 | 50 次（含 27/84 首轮 3072 截断重试成功） |
| B4 | 26 | 15 | 5 | 0 | $1.2395 | 49/3 |

- 配对（46 条）：**同类 27 / 异类 19**；异类按序 Bad<Uncertain<Improvable<Good 计 **C 升 12 / C 降 7**（升 12：3、7、31、34、37、76、82、87 为 Imp/Bad→Good；41、46、81 为 Bad→Imp；57 为 Bad→Good。降 7：2、4 为 Good→Bad；12、93、111 为 Good→Imp；55 为 Imp→Uncertain（横移降档：guard 截断无完整轨迹，判 Uncertain 是保守处理非任务质量下降）；99 为 Imp→Bad。全表见 `experiments/m3-6/nine_dim_c.json` × `experiments/m2-5/nine_dim_b4.json`）。Uncertain=55（guard 截断，如实记）。
- prompt_sha256 46/46 唯一、同版本；0 judge error 终态。- **native × 九维 2×2（C）**：native=1 判 Bad 1 条、判 Improvable 8 条；native=0 判 Improvable 4 条（27/41/91/111）、Bad 2 条（2/99）、Uncertain 1 条（55）。与 B4 的同类不一致（native=1 判 Bad 1 条 task 46）结构相近。
- 27/84 重试口径：首轮两次尝试 completion=3072 截断 JSONDecodeError；`--resume` 后重试成功，最终 record 只保留**最终成功调用**（attempts=1、cost 为成功那次 $0.0103/$0.0089），首轮失败花费计入 summary 累计 $1.5762708（首轮 $1.3604892 + resume $0.2157816）。

## 5. 成本总账（M3 全程，例外 12 cap ≤$50）

| 项 | 花费 | 依据 |
|---|---|---|
| G2（smoke $0.1200 + C0 失控 $1.9812 + C0 重跑 $0.6433 等） | $2.7495 | RISKS R23/TASKS |
| G3 C1 parity | $1.5873 | PARITY_RESULT.md |
| M3-7 judge probe | $0.2348 | §23 |
| M3-5 门禁有效 | $0.897786 | GATE_REPORT（复核 64-1 修正口径） |
| M3-5 门禁败格（作废单列） | $0.428694 | 同上 |
| R24 作废 21 格 | $4.2866 | VOID_NOTE.md |
| 22:0 首跑 + 47:0 kill 损失（无落盘 JSON，估算） | ≈$0.20 | VOID_NOTE.md |
| 30:0 首次触闸（作废单列） | $0.3667 | VOID_NOTE.md 补记 |
| 173218Z 误启中止 | **≈$0.18（修正）** | 见下 M65-2 |
| C 组 150 格 | $28.9268 | d971e11，复核 65 逐格相等 |
| M3-6 rollout + judge | $10.0751 | $8.498823 + $1.5762708 |
| **合计** | **≈$49.93 / ≤$50** | 余量 ≈$0.07 |

- **M65-1 双口径统一**：旧 $39.51 用「R24=$4.287 + 误启 $0.03」（39.5082 复算吻合）；$39.71 用「作废族 $4.49（21 格 + 22:0 首跑 + 47:0）」。本报告统一为**上表逐项口径**，差异全部显式列出，不在任何一处用黑箱合计。按例外 12 重算余量：$50 − $49.93 ≈ **$0.07**，**M3 已无可用余量**。
- **M65-2 误启精确核账**：gateway 无 usage 落盘、被杀 runner 无 cost 行 → 无法按 gateway usage 精确核。本报告改为**session 取证估算并修正 VOID_NOTE 的 <$0.03**：误启 session-dc6b372b：agent 请求跨度 69.2s（7 个 K3 请求，session 持续 78.0s）、~6 轮 user-sim；按 frozen pricing（K3 in $3/M、out $15/M、cache_read $0.30/M；GLM-5 in $1/M、out $3.2/M）与 93% cache_read 估 **≈$0.18（区间 $0.05–0.54，无 cache 上界 $0.54）**。此为估算非实测，已在账目标注「est」。VOID_NOTE.md 的 <$0.03 为早期误估，一并修正。
- **M65-3 median 分母**：C 组单格成本 median **$0.1709（n=150 格，本报告口径）**；早前 $0.1716 是 n=151（含作废 30:0 首跑 $0.3667）口径，两者并存、以 n=150 为准。p90 $0.3141、max $0.4652（n=150，线性插值）。
- **M65-5 guard 格成本口径**：6 个 guard 格 cell JSON `usage=None`（触闸时 runner 不聚合 usage），成本为**网关事件逐条计数口径**（guard.py usage_event_cost，事件级累加），与正常格的轮末汇总口径不同源但同 pricing；6 格合计 $2.6831 计入 C 组 $28.9268。

## 6. M0-2 收口（方案 A 终决）

- **结论**：方案 A（DSH 完整 loop + MCP bridge 单执行者）在 G1/G2 实测成立，M0-2 已 **CLOSED（2026-11-28 用户确认）**，证据链 `docs/M0-2_FINAL.md`。
- C0/C1 等价证据：C0 重跑 5/5 三级判定 PASS（官方 db_check strict 重放、reward==B4、写台账逐格相等）；C1 parity 5/5 硬判据全等（cache ≥92.9%）；本报告 §1–§4 为 C 组全量对照收口。
- **残余风险（如实）**：① **R23**：DSH headless 单次调用内无 step 上限——结构性风险仍在，本批以驱动级三重闸兜底，M3-5/3-6 实际触闸 6+1 格全部被闸拦截、无失控（task0 $1.9812 事故后未再发生）；闸门阈值（$0.45/40 calls/600s）为经验值，M4 前应按本报告 p90/p95 复核。② bridge 白名单只覆盖 retail 16 工具当前形态。③ 驱动侧 db_sha256 字段曾不可用（已修，recompute_db_sha `0d6de71`/`8019929`）。

## 7. 口径与可复现性

- **轻量 trace 口径（复核 64/Dev 核对）**：M3-6 trace.jsonl 为 m0-4-lite schema（message 1347 + reward 46 + run_meta/run_end **零成本回填**），无 db_snapshot/reward_breakdown；`validate_trace` 全 schema 不适用，九维消费（`nine_dim_m2.build_plan`）不依赖缺失字段。M3-5 无 trace（cell JSON 为准）。**trace.jsonl 不入 git**（`.gitignore:53` 仓库既有惯例，B4 rollout 同样不入库），落盘本机；`trace_records_export.json`（R63-2 审计导出）已入 git。
- **lite 字段不可作统计源（Reviewer 抽查 d）**：run_end `n_scored=45 / n_not_evaluated=1`（task 55 guard 记 0 走裁定、官方 evaluate_simulation 未评 → 计入 not_evaluated）；`tokens_by_role` 全 0——lite writer 未做 per-role token 聚合（message 记录只带 user_sim 侧 cost_usd，agent 成本在 runner 账本），**该字段非统计源，权威成本 = run json cost_usd_total=$8.498823（cells 逐格求和）**。统计一律用 `cells/*.json` 与 run json。
- **复现材料（Dev `0493edb`）**：`experiments/m3-6/REPRODUCE.md`（版本锚点、产物 sha256 清单、复现命令（key 用 `$KARE_GATEWAY_KEY` 占位）、(task,trial) 配对核验、src/tests 零漂移）+ `experiments/m3-6/cells_sha256.txt`。
- 本报告所有数字的复算脚本/命令：
  - 主比较 bootstrap：`.venv/bin/python experiments/m3-5/paired_bootstrap.py` → `diff +0.0067, CI [−0.0800,+0.0933], MDE ±0.0887`
  - **M66-1 注**：`experiments/m3-5/paired_vs_b4.json` 的 C 侧 trial 序在 10 个任务上与 cells 的 trial 标签错位（生成脚本 trial 键序 bug，多集不变，报告统计全部为 trial 序不变量：任务级均值/diff/win-lose/bootstrap 均不受影响，Reviewer 独立重建同 seed CI 逐字一致已证）。**2026-11-29 已按 (task_id,trial) 精确键重生成**，重跑 bootstrap 输出逐字不变（+0.0067，CI [−0.0800,+0.0933]）；文件内嵌 note 字段说明此次修正。报告 §2 使用的是任务级 3-trial 均值，非单 trial 值。
  - devreg46 配对：同法 n=46 → `diff +0.0652, CI [−0.0652,+0.1957], MDE ±0.1454`
  - B4 trace 完整性：`compute_trace_sha256(trace.jsonl)` → `8b9e6501…f658` == frozen.json ✓
  - 成本/延迟/分布：cells/*.json 与 session 归档（`/tmp/dsh-home-m3/sessions/…`）零成本复算，见正文各 n。

## 附录 A：九维异类逐条（C vs B4，46 条，序 Bad<Uncertain<Improvable<Good）

C 升 12：3（Imp→Good）、7（Bad→Good）、31、34、37、76、82、87（Imp→Good）、41、46、81（Bad→Imp）、57（Bad→Good）。
C 降 7：2（Good→Bad）、4（Good→Bad）、12、93、111（Good→Imp）、55（Imp→Uncertain，guard 截断）、99（Imp→Bad）。
同类 27。逐条源数据：`experiments/m3-6/nine_dim_c.json` × `experiments/m2-5/nine_dim_b4.json`（复算脚本见 §4 输出：UP 12 / DOWN 7 / same 27）。
