# M3-2 smoke 报告（2026-11-28 17:00，PASS）

frozen：experiments/m3-2/frozen_c0.json（sha 3110508fd6d196ae630da49e91e75c90c350805780471730ccb14ad5d296fe55，提交 4c5ba6b）
代码 HEAD：45c1b66（含 7291d5e CallToolResult 修复，Reviewer 复核 45c1b66 放行）
run_id：20261128T0953Z-m3-2-smoke（session 链：b3702c9b…（list）、07fd58c5…（空跑 0 token）、fda4deaf…（write 两轮））

## 判据逐条
1. **initialize/tools/list/tools/call 全链路 ✓**：真实 DSH 客户端连 bridge 成功；16 工具含 mutates_state 扩展字段被接受（54-3 ✓）；tools/call 读工具（get_order_details）与写工具（return_delivered_order_items）均 completed；structuredContent 被 DSH 容忍（无报错）。
2. **单执行者 ✓**：整个链路工具执行唯一走 bridge 的 Environment.get_response；DSH 事件流每工具恰好一次 CALL→一次 RESULT；τ² runner 不在场，无双写。
3. **一笔退款一条 DB 变更 ✓**：真实链路 return_delivered_order_items 恰一次调用（事件流）；进程内同路径验证 write_count 0→1、db_sha256 单次变化（373f120d… → 1a8e96ec…）。
4. **台账可审计 ✓**：mcp_tool_call record 带 task_id/trial/call_seq/route_source；54-6 env 注入实测 route_source="env"（MCP SDK 形状 params，env 兜底）；真实 DSH 链路经 env 路由成功执行（调用成功 + 事件流双证）。
5. **成本与 tokens 分列 ✓**（K3 $3/1M in、$15/1M out、cache_read $0.30/1M，v2026-11-26.4；DSH usage 事件含 cacheReadTokens，修正计价）：
   - 0953Z 前（阻塞#2 探测）：list-tools 10311/85（未存事件流，按无 cache 全价 $0.0322）+ 探测轮 3635/675/cacheRead 79679 = $0.0449
   - 修复后本轮：4785 in / 556 out / **cacheRead 67311（93.4% cache_read）** = $0.0429
   - **smoke 合计 $0.1200 / cap $1.0**（修正后；此前中间报告的 $0.0532+$0.0227 因缺 cache 字段偏高约 $0.05）

## 结论
M3-2 smoke 五条判据全部通过（含 54-3 mutates_state 容忍、54-6 env 路由实测、structuredContent 容忍）。产物：experiments/m3-2-logs/smoke_{readtool,writetool,write_confirm}_events.jsonl（NDJSON 事件流原件）。
已知限制：第一次 list-tools 调用的事件流未落盘（成本按无 cache 全价计为上界）；bridge 审计记录在 bridge 进程内存、随进程退出销毁（事件流 + 进程内验证双证替代）；本轮 DB 为 bridge 进程私有（进程退出即销毁，不留全局状态）。
