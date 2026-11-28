# M3-5 DSH isError 双前缀记录归一化口径

- 日期：2026-11-28 · 负责人：Evaluator · 状态：待 Reviewer 认口径（跑前门禁）

## 背景（实测证据链）

1. bridge wire 上错误文本为**单前缀**：`Error: Non-delivered order cannot be returned`（τ² `environment.py:488 resp = f"Error: {e}"` 同构；bridge `server.py` `to_call_tool_result` isError=true text=content；live probe 实证）。
2. DSH 客户端对 `isError:true` 的文本块再包一层 `Error: `：会话存档（session-80fdf3ea，task19）实测 `"text":"Error: Error: Non-delivered order cannot be returned"`。
3. DSH headless `resultText()`（json-stream-Dc3g2Bl1.js:113）只 join 文本块、不加前缀；双前缀产生于 DSH core 在 wire→会话记录之间。
4. run_group.py 轨迹 ToolMessage 的 content 取自该双前缀文本 → τ² strict 重放时官方 `get_response` 产单前缀 → `compare_tool_responses`（environment.py:404-415，仅 MUTATING 工具、strict）报 ValueError → task19 reward=None 的直接原因。

## 归一化规则（`experiments/m3-5/run_group.py::_normalize_error_text`）

- **仅对 status=="error" 的工具结果**应用（成功结果一字不动）。
- 剥离条件：content 以 `"Error: Error: "` 开头 → 去掉最前面**一层**前缀。
- 只剥一层，且剥后剩余部分仍以 `"Error: "` 开头（保证剥的是 DSH 包装层、不是工具自身的 τ² 单前缀）；三前缀以上只剥一层（`Error: Error: Error: X` → `Error: Error: X`，按理不存在，保守处理）。
- 其他情形（单前缀、非 Error 开头、空串）原样返回。
- **raw 保留**：发生剥离时，cell JSON 新增 `normalized_errors: [{call_id, tool, raw, normalized}]`，原始文本不丢失。
- 归一化后的文本写入 trajectory ToolMessage.content（喂 τ² 重放）；`msgs_for_core`、`tool_results` 同源同值。

## 不改的东西

- 不改 bridge（不硬造前缀，Chief 21:36 指令）；不改官方 Reward / τ² 上游；不改已作废产物。

## 验证（零付费）

- 单元用例 5/5 PASS（双前缀剥一层、单前缀不动、JSON 结果不动、三前缀保守剥一层、空串不动）。
- task19 真实会话文本回放：raw `Error: Error: Non-delivered order cannot be returned` → norm `Error: Non-delivered order cannot be returned`，与 τ² 期望一致。

## 生效范围

- 只影响 C 组重跑（及后续付费 run）；作废批不回改。
