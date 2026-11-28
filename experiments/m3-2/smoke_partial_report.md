# M3-2 smoke 中间报告（2026-11-28 16:50，阻塞中）

## 已完成（零/低成本）
- frozen 写死：experiments/m3-2/frozen_c0.json（sha 3110508fd6d196ae630da49e91e75c90c350805780471730ccb14ad5d296fe55）
- bridge 54-6 实测（零成本，进程内全路径）：RETAIL_MCP_TASK=0:0 + MCP SDK 形状 params（只有 name+arguments）→ env 兜底路由成功，mcp_tool_call record route_source="env"、ok=true、call_seq=0、task_id="0"、trial=0（write_count=0，初始 db_sha256(0,0)=373f120dd8c7e1e306c213b66da17924a7032244650e2df30f3b50719a8a6ed0）
- 判据 1 前半 + 54-3：真实 DSH 客户端（session-b3702c9b…）接受 bridge tools/list，16 工具全部列出，mutates_state 扩展字段未触发拒收（10311 in / 85 out）
- C0 驱动脚本：experiments/m3-2/c0_driver.py（331 行，未跑）

## 判据 1 后半（tools/call）：**FAIL — 硬阻塞 #2**
- 真实 DSH → bridge tools/call（get_order_details #W2378156，task 0:0）：4 次调用全部被 MCP SDK zod 拒收：
  `Error: Invalid result for tools/call: [{"expected":"array","code":"invalid_type","path":["content"],"message":"Invalid input: expected array, received string"}]`
- 根因：src/retail_lab/mcp_bridge/server.py:337-342 的 call_tool 响应形状 {"ok","content"(str),"error","mutates_state"} 不是 MCP 规范的 CallToolResult {content: ContentBlock[], isError?, structuredContent?}（node_modules/@modelcontextprotocol/core/dist/auth-D1CeV_Jr.cjs:787-791 CallToolResultSchema）。
- 修法建议（Dev）：响应改为 {"content": [{"type":"text","text": resp.content}], "isError": bool(resp.error)}，ok/mutates_state 可放 structuredContent 或 _meta（MCP SDK 允许 extra fields？——zod 默认 strip；structuredContent 是官方扩展位）。
- smoke 真实调用累计（K3 定价 input $3/1M、output $15/1M，v2026-11-26.4，按无 cache 保守计）：
  调用1（tools/list 列名）10311 in / 85 out = $0.0322；调用2（tools/call 失败链路）3635 in / 675 out = $0.0210；合计 **$0.0532**（cap $1.0 内）。DSH 侧 usage 事件未报 cache_read 明细，按全价计为上界。

## 下一步
- 阻塞 #2 需 Dev 修 src/（MCP CallToolResult 合规），Reviewer 复核后我重跑 tools/call 判据 → smoke 剩余判据 → M3-3 5 条。
