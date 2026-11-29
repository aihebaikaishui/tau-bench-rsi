# M3-5 作废台账（VOID_NOTE）

- 日期：2026-11-28
- 负责人：Evaluator
- 事由：C 组批跑 21:34 停批。bridge env 为进程内缓存（`src/retail_lab/mcp_bridge/server.py:206-210 self.envs[key]`），DSH 每次调用新起 bridge 子进程 → **跨 DSH 调用（每个 turn）写状态全部丢失**，agent 每个新 turn 看到全新 DB。已用两个独立 bridge 子进程零付费实证（A `modify_pending_order_items` ok=True → B `get_order_details` 返回原始状态）。该缺陷影响所有跨 turn 读写链的格，整批作废。
- 作废口径：**不占 C 组 $30**（Chief 21:36 拍板），计入 M3 总账。
- 关键证据：
  - task36（session-e48fa27a）：turn 9 modify ok → turn 10 `get_order_details` 显示原 items（首次写丢失）→ turn 10 重做 modify 也 ok → 轨迹重放第二次 modify 报 `Non-pending order cannot be modified`（tools.py:527 严格 `status != "pending"`，首次 modify 后 status 已变 `pending (item modified)`）→ strict ValueError → reward=None。
  - task42（session-7cb1ea68）：`modify_pending_order_items` turn 7 与 turn 10 同 order（#W4082615）同 item 重做，同模式。
  - task19（session-80fdf3ea）：turn 5 exchange + return 同 turn 内正常；重放 ValueError 的双前缀（`Error: Error:`）是 DSH 客户端对 `isError:true` 文本再包一层所致，与本缺陷同家族（跨 turn 状态失真下的行为畸变），单独归因待修复后复核。

## 逐格清单（21 格，文件名前缀 `20261128T11xxxxZ/122346Z/124936Z-m3-5-c-group-<task>-<trial>.json`，experiments/m3-5/cells/）

| task:trial | reward | 成本 $ | 写台账 | 归因 |
|---|---|---|---|---|
| 6:0 | 1.0 | 0.142035 | exchange×1 | 写后无跨 turn 读回（session 校验 exchange #W2890441 一次写后 user_stop），无重做，但整体批次仍按批级缺陷作废 |
| 8:0 | 0.0 | 0.186873 | exchange×1 | 非缺陷类：单写、终态与金标不符，任务失败（reward 0 与 infra 无关，保留记录、非 infra，Chief 21:36 已注明） |
| 11:0 | 1.0 | 0.173426 | return×2 | session 校验：两次 return 为不同 order（#W5490111 不同 item 集 + #W7387996），非重做；批级缺陷作废 |
| 13:0 | 1.0 | 0.134210 | return×1 | 无跨 turn 读写链；批级缺陷作废 |
| 14:0 | 1.0 | 0.149462 | return×2 | 同 11 模式（多单多 item 合法 return）；批级缺陷作废 |
| 16:0 | 1.0 | 0.176750 | cancel×2 + return | session 校验：cancel 为不同 order（#W5199551、#W8665881），非重做；批级缺陷作废 |
| 17:0 | 1.0 | 0.136892 | modify_address×1 | 单写；批级缺陷作废 |
| 18:0 | 1.0 | 0.157149 | exchange×1 | 单写；批级缺陷作废 |
| 19:0 | None | 0.211254 | exchange + return | **直接致害**：重放双前缀 ValueError（DSH isError 客户端包一层）+ 跨 turn 状态失真；归因「双前缀 + 跨进程状态丢失」 |
| 21:0 | 1.0 | 0.281732 | modify_items×1 | 单写；批级缺陷作废 |
| 22:0 | 1.0 | 0.185375 | modify_user_addr×2 + modify_order_addr | session-cc9571d6：`modify_user_address` turn 6 与 turn 9 同参数重做（DUP 特征）——**跨 turn 重做实锤** |
| 23:0 | 1.0 | 0.307982 | exchange×2 + modify_items | session-b796b504：exchange 为不同 order（#W3947049、#W6876713），modify_items 单写；非重做；批级缺陷作废 |
| 25:0 | 1.0 | 0.120552 | 无写 | 纯问答；批级缺陷作废 |
| 26:0 | 1.0 | 0.114612 | return×1 | 单写；批级缺陷作废 |
| 30:0 | 0.0 | 0.364821 | return + cancel | session-14bdaefb/4420856c：cancel #W9373487 出现在两个 session（turn 12 / turn 6 重复 cancel 不同 order？——14bdaefb 为 task30 主 session，cancel #W9373487 turn 12 与 #W7449508 return turn 16 均单次）；非 infra：任务失败保留记录 |
| 32:0 | 1.0 | 0.241360 | cancel×2 + return | session-4420856c：cancel #W9373487、#W5481803 不同 order，非重做；批级缺陷作废 |
| 36:0 | None | 0.337534 | modify_items×2 | **直接致害**：跨 turn 重做（session-e48fa27a turn 9→10 同参数 DUP）→ 重放 Non-pending ValueError → reward=None |
| 38:0 | 0.0 | 0.201410 | cancel×1 | 非 infra：单写、终态不符，任务失败 |
| 39:0 | 0.0 | 0.115698 | 无写 | 非 infra：纯问答无写，reward 0 为沟通失败 |
| 40:0 | 1.0 | 0.107601 | modify_payment×1 | 单写；批级缺陷作废 |
| 42:0 | None | 0.439915 | modify_user_addr + modify_order_addr×2 + modify_items×2 | **直接致害**：session-7cb1ea68 turn 7→10 同 order 同 item modify_items 重做 → ValueError → reward=None；tool_errors=3 亦为重做所致 |

## 批外作废（未落盘）

| 项 | 成本 | 说明 |
|---|---|---|
| 22:0 首跑（nohup 断，会话切换杀进程） | ≈$0.10 | 未落盘，无 JSON |
| 47:0 中断（21:34 停批 job_kill 时在跑） | ≈$0.10 | 未落盘，无 JSON |

## 汇总

- 21 格合计：**$4.2866**（逐格见表）
- 批外作废：≈$0.20
- **总计 ≈$4.49**，单列「M3-5 作废」，不占 C 组 $30，计入 M3 总账。
- reward 分布（作废格，仅记录不作数）：1.0×14、0.0×4、None×3。
- 0.0 四格（8/30/38/39）为任务失败（非 infra），Chief 已注明保留清单内标注。

## 复用说明

- 21 格 JSON 保留在 `experiments/m3-5/cells/`，**不得**作为 C 组有效数据或用于任何优化（含失败轨迹），仅作缺陷取证与后续回归对照。
- 修复合复测后，新批使用全新 run_id，不与本台账续跑（runner 的跨 run_id 跳过逻辑对作废格不适用——新批前须清空/隔离 cells 目录）。

## 归因分类口径

- **跨进程状态丢失（infra）**：bridge 每 turn 新进程，写状态不跨 turn 持久。
- **跨 turn 重做（infra 连锁）**：agent 下一 turn 读回未见写入，同参数重发写操作（session 同 (name, order_id) DUP 实锤）：task 22、36、42。
- **双前缀（infra 家族，待复核）**：DSH 客户端对 isError 文本再包 `Error: `，轨迹重放与 τ² 单前缀期望不等：task 19。
- **非 infra 任务失败**：终态与金标不符且无重做/无写污染特征：task 8、30、38、39。
- **批级作废**：其余 14 格虽无局部实锤，但 agent 决策链基于每 turn 重置 DB，凡跨 turn 读写均受污染，整批不计有效数据。

## 补记（M64-2，2026-11-28）：C0 门禁第 1 批 3 个 infra 败格

第 1 批（run_id 20261128T144829Z）task 2/3/4 因 MCP attach 失败（0 个 retail 工具挂载，
agent bash/JSON 兜底）败格，JSON 已按作废处理删除，成本从批 1 运行日志逐格复原：

| task:trial | reward | cost_usd | 归因 |
|---|---|---|---|
| 2:0 | 0.0 | $0.247769 | MCP attach 失败（infra，session-9e2dcc39：23 工具 0 retail） |
| 3:0 | 0.0 | $0.110756 | MCP attach 失败（infra，session-e351d738：bash×7 兜底实锤） |
| 4:0 | 0.0 | $0.070169 | MCP attach 失败（infra，session-8847140a：23 工具 0 retail） |

败格小计 **$0.428694**，单列作废口径（不占 C 组 cap，计入总账）。
修复链见 GATE_REPORT.md「第 1 批失败根因」（commit f93b36b）。

## 补记（Chief 裁定 A，2026-11-29 01:31）：C 组 cell 30:0 触闸作废

| task:trial | run_id | reward | cost_usd | 归因 |
|---|---|---|---|---|
| 30:0 | 20261128T153849Z-m3-5-c-group | None（guard 拦截） | $0.3667 | 单格 guard 触闸（cell_cost_exceeded，$0.3667 > $0.35 上限，超 $0.0167）；合法长任务（用户多轮改单，return→cancel→return 3 次写），Chief 裁定 A：单格上限调 $0.45，本格作废不重试 |

单列口径：不占 C 组 cap，计入 M3 总账。裁定依据：已跑 14 格 p90 $0.243 / max $0.256，$0.45 保留护栏；批硬停 $27.8 不变。

## 补记（Evaluator 操作事故，2026-11-29 01:32–01:34）：173218Z 误启 30:0 重跑、即时中止

裁定 A 落地时我先移走 30:0 JSON 再续跑，runner 的断点续跑按「cells/ 无文件即未完成」判定，
误将 30:0 当未完成格重新启动（run_id 20261128T173218Z，约 2 分钟，8 个 user-sim 轮次，
未写任何 DB、未落盘 cell JSON）。我在约 90 秒内发现并 kill（managed job bash-e8eab1176f094a21）。
该次误启的 gateway 侧花费单列（估算 < $0.03，以 gateway usage 事件精确核账后填入 M3 总账，
不占 C 组 cap）。
修复：commit 8fc64f5 增加 VOID_SKIP = {("30", 0)}，作废格在主循环显式跳过、永不重跑。
复核 173439Z 续跑 log 确认：`cell 30:0 voided per ruling, skip (no retry)`，批从 30:1 之后
（32:0 起）正常续跑，guard $0.45 已生效，preload 14 格 $2.3883 计入 $27.8 硬停。

## 补记（Chief 统一口径裁定，2026-11-29 01:53）

- **42:0**（run 173439Z）：K3 死循环（turn 1 内同一组 7 调用重复 6 遍、零写、零工具错误，DSH 循环检测注入 6 次无效）。
  裁定：**记 0 分、不作废、不重跑**（作废会抬高 C 组分数）。cell JSON 已改 `reward=0.0`、
  `reward_basis=guard_interrupt_scored_zero`、`termination_reason=guard_llm_calls`、`note=deterministic_loop`。
  $0.4058 计入 C 组 cap（不单列）。
- **30:0**：撤销此前的作废裁定，**放行补跑一次**（$0.45/40 calls/600s）；跑通按实际结果计分，再触闸记 0 分（同 42:0 口径）。
  此前作废的 $0.3667（run 153849Z）转为「首次触闸失败尝试」留档 void-20261128/cells-cgroup-trip/，计入 M3 总账、不占 C 组 cap。
  VOID_SKIP 移除 ("30", 0)；173218Z 误启中止的花费（估 <$0.03）仍单列总账。
- **M3-7 双口径**：主口径 150 格齐（guard 中断格按失败 0 计）；敏感性口径剔除 guard 中断格后的 TSR 与配对结果。两个数都报。

## C 组 150 格结批记录（Chief 07:05 裁定 A 执行，2026-11-29）

- 批硬停 $27.8 → $29.0（commit 8258616，仅此一批；分项 cap $30 未动、未挪九维）。
- 补跑 4 格（run 20261128T230606Z）：104:2 触 cell_cost 闸 $0.4652 记 0；105:2 真实失败 0 分（user_stop，DB/NL 未过）；107:2 reward 1.0 $0.2437；112:2 reward 1.0 $0.4070。4 格新增 $1.4890 ≤ $1.6 硬停 ✓。
- 终态 150/150 scored，批总 $28.9268，failed=None。

## M65-2 修正（2026-11-29，M3-7 报告期）：误启花费估值修正

前文「估算 < $0.03」为早期误估，现按 session 取证修正：误启 cell 30:0（run 173218Z）对应 session-dc6b372b-6159-4398-b8a8-6b2451581e63，session 持续 78.0s（agent 请求跨度 69.2s）、7 个 agent 请求（K3）、~6 轮 user-sim、8 工具调用。gateway 无 usage 落盘、被杀 runner 无 cost 行，无法实测；按 frozen pricing（K3 in $3/M、out $15/M、cache_read $0.30/M；GLM-5 in $1/M、out $3.2/M）与实测 cache_read_ratio ~93% 估算 **≈$0.18（区间 $0.05–0.54）**。M3 总账按 est ≈$0.18 计（标注「est」）。见 reports/m3-7-report.md §5。
