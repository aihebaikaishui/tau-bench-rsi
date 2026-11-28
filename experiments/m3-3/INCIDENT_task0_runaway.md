# M3-3 task0 失控事故报告（2026-11-28 17:10）

## 事实
- run_id 20261128T1000Z-m3-3-c0-task0，DSH session 32f59398-123c-4130-aa7b-e65703d73371（cwd /tmp/c0-workspace）。
- 第 1 轮正常（agent 鉴权流程正常推进）。
- 第 2 轮 DSH 内部 step 失控至 166+：模型在工具参数里编造 `_context={"task_id":"retail-exchange-W2378156","trial":1}`（schema description「每次调用必须携带」诱导），与 env `RETAIL_MCP_TASK=0:0` 冲突 → bridge 按设计拒绝（context_conflict）→ 模型重试再编 → 死循环。600s timeout 由驱动终止。
- 成本（session log 精确）：166 次 agent LLM 调用，39,537 in / 23,183 out / 5,049,315 cache_read = **$1.9812**；加第 1 轮 user sim（估 $0.01）与 _context 指示验证（$0.005）。
- 该轮 0 条工具调用成功（全部被拒），无 DB 写入。

## 根因
- Dev 95fa8f9 的 A 通道 schema 声明（_context optional property + description「每次调用必须携带」）与 B 通道（env 固定路由）组合下：模型确实尝试携带 _context 但编造了错误的 task_id（它把任务语义当 task_id），触发 context_conflict 拒绝循环。DSH 内部 loop 无步数上限（headless 一次调用内 step 无界），放大为 166 次调用。

## 修法（驱动侧，已实施，不改 src）
- 首轮 task 文本加指示：`_context 路由由环境自动处理，不要在工具参数里带 _context`（小成本验证：模型遵守，工具调用成功走 env 路由）。
- frozen 适配差异已补第 5 条（sha 0e5420d94ba248a3f88ed1240e52a1f94b382b864e8b6ed8a60f9dfe7fea502f）。
- 建议（供 Chief/Dev 评审，M3-4 C1 时考虑）：bridge 对 context_conflict 的拒绝文本里给出「env 路由为 task X trial Y，请勿携带 _context」提示，或 C0 驱动改用 arguments 通道并显式下发正确 _context 值。

## 账目
- M3-2 smoke：$0.1200（cap $1.0，通过）
- 本事故（计入 M3-3）：$1.9812 + 估 $0.015 ≈ **$1.9962**
- M3-3 已花 ≈ $2.00 / cap $2.0 → **触顶，按纪律停机报批**
- G2 合计已花 ≈ $2.12 / $3.0
