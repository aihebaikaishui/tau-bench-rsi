# M3-1 / M3-0b 独立静态审核（Reviewer，2026-11-28）

- 对象：`9c511bc`（`src/retail_lab/mcp_bridge/{__init__,__main__,server}.py`、`tests/test_mcp_bridge.py`、`docs/DESIGN.md` §9.2）；`ddaa10a`（`docs/M3_PARAMS.md`）。
- 基准：ADR-0020（方案 A + 5 条负向测试）、`docs/DESIGN.md` §9.1.3 第 1/2/3/5/6 条、`docs/M3_CHARTER.md` v0.3.1 M3-1 验收行、PC-025。
- **结论：0 BLOCKER / 1 MAJOR / 4 MINOR。机制层面成立（可判「机制可行」），但 MAJOR 必须在 M3-3 之前修，否则 G2 的 DB 三级判定第一级会全线误判。**

## 一、已独立核实的事实（全部自己跑过）

- 范围：`git show --stat 9c511bc` → 5 文件（bridge 3 + tests 1 + DESIGN §9.2），786 insertions；`ddaa10a` → 仅 `docs/M3_PARAMS.md`。frozen/experiments 零改动，零付费。✓
- 测试：`.venv/bin/python -m pytest -q -o addopts='' tests/test_mcp_bridge.py` → **26 passed**；全套 → **257 passed**（原 231 + 新 26）。✓
- 上游对照逐条核实：
  - 执行路径：`Environment.get_response(ToolCall)`（`upstream/tau2-bench/src/tau2/environment/environment.py:473`）内部 `make_tool_call` + `sync_tools`，与 orchestrator 同路径；`server.py:279` 是 bridge 唯一执行点。✓（ADR-0020 方案 A 单执行者）
  - 白名单：`get_tools()` 实测 16 个 retail 工具；mutating 实测 7 个写工具（`tool_mutates_state`），与测试断言一致。✓
  - 初始化：`Environment.set_state(initialization_data, initialization_actions, message_history, strict=True)` 签名与 `orchestrator.py:507-528` 的取值方式一致；retail 114 条 task 的 `initial_state` 实测全为 None（与 DESIGN §9.2 注记相符）。✓
  - per-task 隔离：`get_environment()` 不传 db 时 fresh `RetailDB.load`、传 db 时 `model_copy(deep=True)`（`retail/environment.py:22-30`）；测试覆盖跨 task/跨 trial。✓
  - 负向 ②③：`RESERVED_NAMES` 12 类 + 路径/盘符/`..`/超长名拒绝，全部落 `mcp_denied_call` 台账；协议层 `handle_request` 只注册 `initialize`/`notifications/initialized`/`tools/*`，其余 method 一律 `BridgeProtocolError`。✓
  - 负向 ①④⑤：①前后 `db_sha256` 对比 + 失败写不计；④`mcp_tool_call` 全带 task_id/trial/call_seq，`write_count` 按 (task,trial) 分桶；⑤降为静态断言（未执行记录 ok=False 且不计写）。✓
- M3_PARAMS 与 B4 frozen 逐项一致：agent `openai/global.moonshotai.kimi-k3`/none/4096、user `anthropic/zai.glm-5`/1024、judge GLM-5/1024/low、seed 20261124、num_trials 3（等价/parity 1）、max_steps 200、**max_errors 10 显式**、workers 0、pricing 快照入 frozen、B4 复用不重跑。✓ 写操作记录来源（一级 trace 写类成功数、二级 DB diff、不一致即停）与 charter §4.2/§4.0 一致，且 `RetailBridge.write_count()` 就是该一级口径的可执行实现。✓

## 二、MAJOR

**54-1：`db_canonical_sha256` 与 `run_trace.py` 的 `db-canon-v1` 不同构，DESIGN §9.2「同构、M3-3 直接复用该口径」是错误声明。**
证据：同一 task 3 的初始 DB dump，`run_trace.py:1146` `_db_canon` + `sha256_canonical`（`src/retail_lab/trace.py:76` `canonical_json` 用 `separators=(",", ":")`）= `373f120d…a8a6ed0`；而 `server.py:145-165` `db_canonical_sha256` 用默认 `json.dumps`（separators 含空格）= `a3cf754a…a2b6b6115`。**同库不同哈希。**DESIGN §9.2 末行写「`db_canonical_sha256` 与 `scripts/run_trace.py` 的 `db-canon-v1` 规范化同构……M3-3 DB 三级判定直接复用该口径」——若照此执行，M3-3 拿 C 侧 `db_sha256` 对 τ² trace 的 `db_snapshot.db_sha256` 比对，第一级「DB 终态完全相同→通过」永远不成立，会把所有格误判成差异。测试 `test_db_canonical_sha256_stable_under_key_order` 只测了键序稳定性，没测与 run_trace 的逐字节 parity，所以没拦住。
改法：`db_canonical_sha256` 改为复用 `retail_lab.trace.sha256_canonical`（或 `json.dumps(..., separators=(",", ":"))`），并加一条 parity 测试：同一 DB dump 两种口径哈希必须相等。M3-2 前修完即可，不阻塞 G1 判「机制可行」。

## 三、MINOR

- **54-2：`trial` 缺省静默为 0（`server.py:354`）。** `_context.task_id` 缺失会拒绝，但 `_context.trial` 缺失或传非数字时不报错（非数字会被 stdio 层包成 -32603，缺失则静默落 trial=0），写台账会记到错误桶。建议与 task_id 同等对待：缺失/非法即拒绝。
- **54-3：`list_tools` 在 MCP 工具描述里加了非标准字段 `mutates_state`（`server.py:237`）。** 标准 MCP 客户端对未知字段的容忍度未验证；DSH 客户端若严格校验 schema 会在 M3-2 挂掉。smoke 时验证，或从对外 schema 移除、只在 bridge 内部台账保留。
- **54-4：`RetailBridge.tasks_path` 是死字段（`server.py:172`），从未使用**；`test_negative_2` 用 module 级共享 bridge，`rec[0]` 断言的是「第一条被拒记录」而非本轮参数对应的那条，证据力弱（台账本身正确，只是断言松）。
- **54-5：M3_PARAMS §2「judge 重试：格式重试不换结论、保留」缺一个数值阈值。** B4 的判据是重试率 >5% 触发复核（M2 复核 48）；建议表里补「>5% 按 M2 同判据上报」，避免执行时口径漂移。

## 四、与基准的一致性结论

- ADR-0020 负向测试 ①–④：真落地、有台账、可复跑；⑤按 charter 降级为静态断言。✓
- DESIGN §9.1.3 第 5 条（隔离）：bridge 侧白名单+denied 台账已满足；DSH profile 侧禁 shell/file 属 M3-2，未越权提前实现。✓ 第 6 条（不破坏 M2）：无任何 M2 产物改动。✓ 第 1/2/3 条属 M3-4，不在本次范围。
- charter M3-1 验收行（负向 ①–④ 全过 + ⑤ 降级 + Reviewer 0 BLOCKER）：**满足**；0 BLOCKER。
- M0-2：本审核支持「机制可行（可行性 GO）」的判定输入；终决按 PC-024 留 G2。✓

## 五、给 Chief 的话

G1 的 M3-1 + M3-0a/0b 两项从机制与文档层面成立，**可判「机制可行」**；54-1（canon 哈希不同构）必须在 M3-3 开跑前修掉（M3-2 顺带验证即可），其余 MINOR 随手清。

## 六、修复复核（54-fix，2026-11-28，Dev commit `1c539b3`）——全部关闭

独立复验（只读 + 本文件追加，未跑付费）：

- **54-1 关闭**：`src/retail_lab/mcp_bridge/server.py:41` 现 import `canonical_json, sha256_canonical`（`retail_lab.trace`）；`:147-169` `_db_canon`（sorted keys/round 6/dict 列表按 canonical 序）+ `db_canonical_sha256 = sha256_canonical(_db_canon(db_dump))`。残留的 4 处 `json.dumps`（server.py:133/255/267/365）全部只用于 `arguments_sha256`，与 canon 哈希无关。parity 测试 `test_db_canonical_sha256_parity_with_run_trace` 用 importlib 载入 `scripts/run_trace.py`，同一 task 3 dump 走 `rt_mod.sha256_canonical(rt_mod._db_canon(dump))` vs bridge 两条真实路径并断言相等——我单独跑过：`pytest -k "parity_with_run_trace or missing_trial_rejected" tests/test_mcp_bridge.py` → **2 passed**。
- **54-2 关闭**：`tools/call` 缺 `trial` 与缺 task_id 同等拒绝（错误「missing task routing: tools/call 需要 _context.task_id 与 _context.trial」），并记 `mcp_denied_call`（reason 含「route_error: 缺 _context.task_id 或 _context.trial」）；测试 `test_tools_call_missing_trial_rejected` 覆盖。
- **54-4 关闭**：`tasks_path` 死字段已删；负向测试 ② 重写为逐名循环断言（每个禁止名恰好新增一条 denied，name/reason 精确匹配），不再取 `rec[0]`。
- **54-3**：按指示不改协议字段，DESIGN §9.2 已注「`mutates_state` 为扩展字段，M3-2 smoke 验证 DSH 客户端是否接受」——记录在案，随 smoke 验证。
- 改动范围：`git show 1c539b3 --stat` → 仅 `docs/DESIGN.md`(2 行)、`src/retail_lab/mcp_bridge/server.py`、`tests/test_mcp_bridge.py` 3 文件；frozen/experiments 零改动，工作树未跟踪文件与本次修复无关（旧实验日志）。零付费。✓
- 测试总数解释成立：bridge 26→17（负向 ② 12 个 parametrize 并为单条 −11，新增 parity/缺 trial +2），全套独立复跑 → **248 passed, 2 warnings in 62.71s**。✓
- 备注（MINOR，不挡）：`tests/test_mcp_bridge.py` 的 `test_negative_2` 里残留一行死代码 `expected = {name: name for name in ()}`，无副作用，下次顺手删。

**结论：54-1/54-2/54-4 全部关闭，54-3/54-5 已按指示落档（54-5 在 PM commit `ff114ee` 的 M3_PARAMS:34：>5% 触发 RETRY_RATE_EXCEEDED 并报 Chief，B4 原判据）。无 BLOCKER/MAJOR 遗留，M3-2 smoke（≤$1）可放行。**

## 七、M3-2 阻塞修复复核（_context 双通道路由，2026-11-28，Dev commit `95fa8f9`）

背景：DSH dsh-mcp-client 调工具只发 `{name, arguments}`，原 `params._context` 路由在真实链路永远到不了 bridge。Chief 拍板 A+B。独立复核（只读 + 本节追加，零付费）：

- **优先级与拒绝语义 ✓**（server.py:395-442）：`arguments._context` > `params._context` > env；三源全无 → 拒绝记 denied（54-2 行为保留）；残缺 `_context`（caller_ctx_present 但缺字段）不静默用 env 补、按缺路由拒（`not caller_ctx_present` 才走 env 兜底）；env 与调用方 `_context` 指向不同 (task,trial) → 拒绝记 denied（reason 前缀 `context_conflict`），冲突路径不产生执行记录（测试 `test_env_context_conflict_rejected` 断言 `b.calls == []`）。
- **剥离 ✓**（server.py:314-315）：`clean_args` 只剥 `_context` 键，进上游 `Environment.get_response` 前剥离，其余参数原样；`mcp_tool_call` 台账记的是剥后的 `clean_args` 哈希。
- **list_tools ✓**（server.py:236-244, CONTEXT_SCHEMA :241-252）：16 工具 inputSchema 全部加 optional `_context`（object，task_id string/trial integer，required 内层完整但 `_context` 不进外层 required）；`test_list_tools_context_optional_property` 逐工具断言。
- **route_source ✓**：ExecutedCall 恒带（server.py:129/137 默认 "unknown"，实际路径必为三值之一），DeniedCall 有来源才带（:103-113），取值域 arguments_context/params_context/env，测试覆盖三值 + conflict 场景。
- **parse_env_task ✓**（__main__.py:26-39）：`task_id:trial` 校验、trial 非整数启动即抛；`make_bridge` 注入 `bridge.env_context`（__main__.py:41）；DESIGN §9.2:801-805 注明 stdio 子进程由 DSH `buildChildEnv` 的 config.env 通道注入。注意：`env_context` 是动态属性、不在 dataclass 字段里（server.py 用 `getattr(bridge, "env_context", None)` 防御），功能正确，属实现风格而非缺陷。
- **范围与测试 ✓**：`git show 95fa8f9 --stat` → 5 文件（DESIGN 6 行/__init__ 3 行/__main__ 32 行/server.py 122 行/tests 137 行），frozen/experiments 零改动，零付费；全套独立复跑 → **255 passed, 2 warnings in 52.69s**（248+7）；6 条指定测试 + `test_parse_env_task_validation` 全在（tests/test_mcp_bridge.py:357/377/392/408/433/457/472）；复核 54 备注的死代码行 `expected = {name: name for name in ()}` 已删（diff 第 15 行）。

**结论：0 BLOCKER / 0 MAJOR / 1 MINOR（新增）。放行 M3-2 smoke（≤$1）。**

- MINOR 54-6：`RetailBridge.env_context` 未声明为 dataclass 字段，靠 `getattr` 动态取；建议下次改成 `env_context: Optional[dict] = None` 显式字段，防未来 `__init__` 顺序或序列化踩坑。不挡 smoke。

## 八、M3-2 阻塞 #2 修复复核（CallToolResult 出栈，2026-11-28，Dev commit `7291d5e`）

背景：smoke 实测 DSH→bridge 的 tools/call 被 MCP SDK zod 拒（`content` 需 `ContentBlock[]`，bridge 给的是 str）。smoke 已花 $0.0532。独立复核（只读 + 本节追加，零付费）：

- **包装点与作用域 ✓**（`__main__.py:69-73`）：stdio serve 循环仅对 `method == "tools/call"` 调 `to_call_tool_result`；`initialize`/`tools/list`/`notifications` 原样（我子进程实测 tools/list 仍返回 16 工具 dict，未被误包）。
- **形状 ✓**（`server.py:373-407`）：`content: [{"type":"text","text":<str>}]`、`isError` 布尔、`ok`/`error`/`mutates_state` → 可选 `structuredContent`；已是 list content 的输入原样透传；错误路径 text 取 `content` 空则 `error`。对照 SDK（`@modelcontextprotocol/core/dist/auth-D1CeV_Jr.cjs:787-791` CallToolResultSchema、:647-651 TextContentSchema）逐字段一致（Dev 摘录，我核对 diff 无出入）。
- **内部形状未破坏 ✓**：`handle_request`/`call_tool` 仍返回旧 dict，`test_call_tool_result_failure_is_error_text` 显式断言 `inner["ok"] is False`（内部口径不变），台账 `mcp_tool_call`/`mcp_denied_call` 字段不受影响。
- **零成本子进程实测（验证级别：raw JSON-RPC 形状断言，非 SDK zod）**：我起 `python -m retail_lab.mcp_bridge` stdio 子进程各两次——①设 `RETAIL_MCP_TASK=0:0`：initialize/tools/list 未误包，tools/call（get_order_details, #W0000000 不存在）出栈 `content` 为 text-block 数组、`isError=true`、text 可 JSON 解析、`structuredContent` 含 ok/error/mutates_state 三键；无 `_context` 的调用按 B 通道 env 兜底成功（isError=false）——**这是预期行为**，我的首轮断言误把它当拒绝路径。②去掉 env：无三源的 tools/call `isError=true`，text=「missing task routing: tools/call 需要 _context.task_id 与 _context.trial」。
- **测试 ✓**：全套独立复跑 → **259 passed, 2 warnings in 53.55s**（255+4）；4 条新测试覆盖成功/执行失败/拒绝（缺路由+白名单外）/stdio 三类出栈，`test_stdio_serve_end_to_end` 已改按新对外形状断言。
- **范围 ✓**：`7291d5e` 只动 5 文件（server.py:35 行新增/__main__.py:12 行/__init__.py 导出/DESIGN 2 行/tests 103 行），frozen/experiments 零改动，零付费。Evaluator 的 `4c5ba6b`（C0 驱动与 smoke 中间报告）不属本次复核范围但已确认其存在与归属。

**结论：0 BLOCKER / 0 MAJOR / 0 新增 MINOR。放行 Evaluator 重跑 smoke（剩余 $0.95 内）。**

- 待 smoke 验证的既知点（不新开问题）：54-3 `mutates_state` 扩展字段、54-6 env_context 动态属性、`structuredContent` 的 DSH 客户端容忍度——三条都属 smoke 判据，Evaluator 报结果时逐条带上即可。

## 九、M3-3 task0 失控事故根因修复复核（2026-11-28，Dev commit `1c9109e`）

背景：95fa8f9 的 schema description「每次调用必须携带」诱导 K3 编造 `_context`，与 env 冲突 → 死循环 166 次调用/$1.9812/600s（事故报告 experiments/m3-3/INCIDENT_task0_runaway.md）。独立复核（只读 + 本节追加，零付费）：

- **① 措辞 ✓**（server.py CONTEXT_SCHEMA :250-253）：我独立起 bridge 实测 16 工具出栈 schema——全部带新文案「可选。不传时由进程环境变量 RETAIL_MCP_TASK 提供路由；不要自行编造 task_id/trial…」，「每次调用必须携带」在 src 零残留（grep 仅测试断言里出现）。单点改 ClassVar、16 工具同源，无遗漏风险。
- **② 冲突文本 ✓**（server.py:503-508）：实测错误文本含 env 实际值与两条可复制改法（`当前进程路由为 (task_id='0', trial=0)。请去掉 _context 参数重试，或改用 {'task_id': '0', 'trial': 0}`）；拒绝语义未变——仍记 `mcp_denied_call`（reason=context_conflict，route_source=arguments_context）、`calls == []` 零执行、不写 DB。
- **③ 54-6 ✓**（server.py:187）：`env_context: Optional[dict] = None` 显式 dataclass 字段；`getattr(bridge, "env_context", None)` 兼容保留；`make_bridge` 注入路径未动。
- **测试非同义反复 ✓**：`test_context_description_no_must_carry_wording` 逐 16 工具断言四要素（无「必须携带」/含「可选」/含 RETAIL_MCP_TASK/含「不要自行编造」）；`test_conflict_error_text_is_self_correcting` 断言 env 值 + 两条改法 + 可直接复制的正确值；`test_env_context_is_dataclass_field` 用 `dataclasses.fields` 验显式字段。
- **全量独立复跑 ✓**：**262 passed, 2 warnings in 40.40s**（259+3）。
- **范围与事实一致 ✓**：`1c9109e` 只动 server.py/tests/DESIGN 3 文件（+58/−3），frozen/experiments 零改动，零付费；DESIGN §9.2 事故段与 INCIDENT_task0_runaway.md 关键事实一致（$1.9812、166 次、600s、0 工具成功 0 DB 写）。

**结论：0 BLOCKER / 0 MAJOR / 0 新增 MINOR。54-6 关闭。放行 Evaluator 重跑 M3-3（≤$1.5 追加预算内）。**

- 备注：新措辞对真实 K3 的遵从度属 M3-3 重跑的实测项；若重跑仍现 context_conflict 死循环，优先考虑 C1 前驱动级硬闸（Chief 已定三重闸：LLM 调用数/墙钟/单格成本）而不是再改文案。
