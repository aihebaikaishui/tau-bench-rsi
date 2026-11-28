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

## 十、M3 G2 证据复核：M3-2 smoke + M3-3 C0 重跑 + 三级判定 + 预算（2026-11-28，run `20261128T092235Z-m3-3-c0-rerun`，提交 `af9cb4d`/`0d6de71`/`8019929`）

Chief m01131 派单。独立复核（只读 + 独立重算 + 零成本重放，不改任何文件，零付费）：

### 1. M3-2 smoke 五判据与 $0.1200 对账 ✓
- 五判据证据链完整：读+写链路通（`7291d5e` 后重跑全过）；单执行者 1 CALL→1 RESULT（我逐条核 `experiments/m3-2-logs/` 三个写会话事件文件，每个恰 1 tool_call + 1 tool_result）；一笔退款一次写（write_count 0→1、DB sha 单次变化）；台账含 task/trial/call_seq/route_source；成本分列含 cacheReadTokens。
- $0.1200 精确对账：阻塞期 $0.0771（list-tools 10311/85 无 cache $0.0322 + 探针 3635/675/79679cr $0.0449）+ 修复后 $0.0429（4785 in/556 out/67311 cr = 93.4%）——我从三个会话事件原始 token 数按 pricing v2026-11-26.4（in $3/M、out $15/M、cr $0.30/M）独立复算，逐项相等，合计 $0.1200 ✓。

### 2. M3-3 C0 重跑逐格数字 ✓
- 5/5 全 `user_stop`、guard 0 触发（guard 日志逐格 `tripped=None`、`infra_error` 0 条）；阈值与 Chief 指令一致（cell 40 calls/600s/$0.35、batch $1.5，rerun.json guard_constants 与日志首行一致）。
- 合计 $0.64328 == 逐格加总（0.12262+0.117384+0.119263+0.147812+0.136201）✓；均值 $0.1287/cell ≤ $0.16 ✓；cache_read 最低 86.21%（task0）≥ 60% ✓（口径 = cache_read/(cache_read+input)，5 格全复算一致）。
- 每格 cost_usd 按 token 数×pricing 复算逐格相等 ✓。注：cost_usd 只含 agent token 成本，user_cost（$0.0034–0.0091/格）单列未计入 $0.6433——与 B4 单价口径（agent-only）一致，不影响闸门，但对账时不要把两口径混用（agent+user 全含均值 $0.1348）。
- `head` 字段 = `d7dce75`（执行时代码），产物提交于 `af9cb4d`，两者关系已在 §TASKS 记录，无混账。

### 3. 三级判定独立核验（重点：不止看报告）
- **级2 reward ✓**：rerun.json 5 格 reward 1.0、reward_basis [DB, NL_ASSERTION]；B4 参考源我独立确认 = `experiments/m2-5-b4-rollout/trace.jsonl`（非 m2-4-b4，Test50 id 不同），task 0/2/3/4/5 trial0 reward 全 1.0。
- **级1 DB 终态 ✓（零成本独立重放）**：我从 `/tmp/dsh-home-m3/sessions/--private-tmp-c0-workspace--/` 5 个 session.v4.jsonl.zstd（mtime 17:22/17:24/17:25/17:27/17:29，与 run 窗口一一对应）重建全部工具调用对（5/10/10/11/6 格），在 fresh env 上 `set_state(None,None,traj,strict=True)` 严格重放后取 `db_canonical_sha256`——**5/5 全部等于 B4 trial0 终态 sha**（8ac5a375…/307220ab…/643e865d…/8bf79db2…/a6cc4626…，与 rerun.json b4_ref.db 及 m2-5-b4-rollout trace db_snapshot 三方一致）。官方 db_check（evaluate_simulation strict 重放，reward_basis 含 DB）同结论。
- **级3 写台账 ✓**：从同 5 个 session 存档数 mutating 工具成功执行数 = 1/1/1/2/1，与 B4 参考完全一致（task0 exchange、task2 return、task3 modify、task4 modify×2、task5 return）。
- **`db_sha256` 缺口根因（已定案）**：原驱动 run_batch.py 调 `local_env.set_state(message_history=trajectory, strict=True)` **漏传前两个必填位置参数**（upstream `tau2/environment/environment.py:293` 签名 `(initialization_data, initialization_actions, message_history, strict=True)`）→ `TypeError: set_state() missing 2 required positional arguments`。**不影响级1 结论**：judge 走 evaluate_simulation 自建 env，与该字段无关；且 `0d6de71` 已修（显式传 None×2）并零成本重算 5/5 sha（recompute_db_sha.py，与我的独立重放方法等价、结果一致；4 条单测过）。原错误保留为 `db_sha256_original_error`，可追溯。

### 4. 预算与混账检查 ✓
- G2 累计 = smoke $0.1200 + 事故 $1.9812 + 修法验证 $0.005 + 重跑 $0.6433 = **$2.7495 ≈ $2.75**，与 PM/RISKS R23 例外 9 台账一致；原始 G2 $3.0 + 例外 9 追加 $1.5 = $4.5 口径内，M3-3 分项 $2.6295 ≤ $3.5。事故 run 与重跑 run 分开记账，无混账。
- Test/Holdout 泄漏检查：task 0/2/3/4/5 均在 `data/splits/retail50/dev.json`，∩Test=∅、∩Holdout=∅（与 m2-3 标定同 5 条）；驱动/重放脚本无 test.json/holdout 引用。

### 问题清单
- **G2-1（MINOR）**：`experiments/m3-3/20261128T092235Z-m3-3-c0-rerun.json` 每格 `write_count`/`route_source` 字段为 `null`（run_batch.py:206-207 只在触闸分支写入占位，正常分支从未填值），级3 证据实际来自 session 存档计数（可行但字段名承诺未兑现）。C1 驱动应填上这两个字段，避免下轮复核再绕道存档。
- **G2-2（MINOR）**：rerun.json `analysis.hard_gates.per_cell_usd=0.1287` 是 5 格 agent-only 均值；M0-2_FINAL.md「$0.1287/cell ≤$0.16」未注明不含 user_cost（全含 $0.1348 仍 ≤$0.16，结论不变，但口径要写明）。
- **G2-3（MINOR）**：recompute_db_sha.py 以 `os.path.getmtime > 1795857600` 过滤 + mtime 排序 zip 到 task 顺序，隐含「mtime 顺序 = 跑动顺序」假设；本次 5 个会话时间隔 >1min 成立，但该脚本是一次性修复工具，不宜在 C1 复用此假设（应在 run 时直接落 session_id↔task 映射）。

**结论：0 BLOCKER / 0 MAJOR / 3 MINOR。G2 判据（smoke 五判据、C0 三级判定 5/5、$/cell ≤$0.16、cache_read ≥60%、guard 0 触发）全部独立复算通过；`db_sha256` 缺口已定案为驱动参数遗漏、已修已重算、不污染级1 证据。建议：G2 通过、可进 G3；M0-2 终决材料（docs/M0-2_FINAL.md）事实与数字与我独立复核一致，建议用户按「方案 A 成立、CLOSED」确认 M0-2。3 条 MINOR 不阻塞，随 C1 一并处理。**

## 十一、M3 G3 C1 中性 core 复核（2026-11-28，Dev commit `a26b958`）

Chief m01380 派单。独立复核（只读 + 独立 fuzz + 零付费，不改 src/**）：

### 1. 可移植性（要点 1）✓
- 源码级：`grep -n "tau2" src/retail_lab/dsh_core.py` 仅 5 处 docstring/注释提及，代码行 0 import。
- AST 级：我独立跑 AST 扫描（Import/ImportFrom/Attribute/字符串 import/`__import__`）——无任何 tau2 依赖；两条命中均为 docstring 文本。
- 隔离导入：我独立写 Blocker（meta_path 拦截 tau2 + 清空 sys.modules）后 `import retail_lab.dsh_core` 成功，`DshRuntime`/`build_tool_call_requests` 可用，tau2 模块零泄漏。
- 无 isinstance/issubclass/字符串导入等隐藏依赖；类型注解全部用本模块中性 view（dsh_core.py:141-166）。

### 2. 语义等价（要点 2）✓（含独立差分 fuzz）
- 常量逐一相等（我独立断言）：`MODULE_ORDER`/`AUTH_TOOLS`/`WRITE_TOOLS`/`CONFIRM_WORDS`/`_NEGATION_PATTERNS`/`_POSITIVE_NEGATION_IDIOMS`/`_GUARD_BLOCKED_MESSAGE`/`_ACTION_CLAIMS`/`ToolRoutingModule._INTENTS` 全部与 features.py 一致；`_slug`/`_terms` 逐输入相等。
- **独立差分 fuzz（超出 Dev 测试）**：随机对话 200 组（B4，含 tool 回执 error 率 20%、中英文确认/否定、$ 金额、SystemMessage）逐字段比对 prepare addendum/sha/chars/sources/state 全 12 键/results —— **0 漂移**；post 事件 enabled_modules/context_sources/addendum_*/tool_routing/skills/state_tracking + self_check 8 字段 + policy_guard status/violations/enforced/kept 语义 —— **0 漂移**。
- 跨组 fuzz：B1/B2/B3/B4 × 60 组 + strict select 七意图逐个比对 `select_tools` vs `select_names` —— **0 漂移**；frozen round-trip（to_frozen→from_frozen）后四组 options 仍逐模块一致。
- self_check 反馈生命周期：warn/warn/warn(→released)/clean(→reset)/warn/warn/warn(→released) 七步序列 tau 侧与 core 侧 feedback_sent/released/_self_check_feedback 文本全同步。
- 系统消息回环防护（SystemMessage 不进 state/最近消息）、跨轮 orders/emails/zips 累积去重——两侧一致。

### 3. 工具请求构造（要点 3）✓
- `_context` 注入（dsh_core.py:715-733）：显式 call_context 且 arguments 原有 `_context` 时**不覆盖**（留给 bridge 冲突拒）；env 路由时不注入（B 通道）；输入 view 不被变异（我独立断言三种边界）。
- DESIGN §9.2 一致：冲突裁决归 bridge，核心不做静默择一。

### 4. 开关矩阵（要点 4）✓
- B1–B4 enabled 集与 `configs/m2/groups.yaml` 逐组一致（我独立复算 groups.yaml group_options：B3 pg.enforce=true；B4 pg.enforce=true + sc.enforce=true/max_feedback=2；四组 tr.strict=false——与 `experiments/m2-4-b4/frozen.json` agent_features.module_options 一致，C parity 口径同源）。
- options「漂移」表象核查：DshRuntime._module_options 对**未启用**模块也返回基础 options，与 FeatureRuntime（未启用模块无实例）形状不同——但 enabled 模块的 options 两侧逐组相等（round-trip 验证），且未启用模块 options 从不进入任何判定/事件，无行为影响。

### 5. 测试质量（要点 5）基本 ✓，1 处未钉住（见问题清单）
- 15 条全是真断言（无同义反复）：parity 五条直接对拍 FeatureRuntime 同输入输出；guard 测试覆盖 fallback 逐字（`== _GUARD_BLOCKED_MESSAGE`）与 assistant 不被核侧变异（deepcopy 对照）；self_check 测试覆盖 warn/feedback/released 三态；B4 enforce/max_feedback 断言在位。
- 我独立重跑：`.venv/bin/python -m pytest -q -o addopts=''` → **277 passed**（与 Dev 自报一致）；`tests/test_dsh_core.py` 单跑 15 passed。

### 6. 范围（要点 6）✓
- `git show --stat a26b958`：仅 `docs/DESIGN.md`(+27)/`src/retail_lab/dsh_core.py`(+733)/`tests/test_dsh_core.py`(+307)；frozen/experiments 零改动；`features.py` 未动（`git diff 5af0fcb..a26b958 -- src/retail_lab/agents/` 为空）。

### 问题清单
- **C1-1（MAJOR，放行前必须钉住）**：**guard→self_check 的适配器顺序未约定、无测试覆盖**。τ² 侧 `FeatureRuntime.post` 按 MODULE_ORDER 先跑 policy_guard（直接改 `assistant.tool_calls`/`content`，features.py:718-723），self_check 看到的是**拦截后**的 assistant；而 `DshRuntime.post`（dsh_core.py:648-707）中 guard 只返回 kept_call_ids 不改输入，self_check_decide 看到的是**原始** tool_calls/content。我构造混合批次探针（写+读调用、claim 文本、未确认）：τ² 侧 guard 保留读调用后 self_check 报 `claim_without_receipt` 并 feedback_sent=True；C1 侧 self_check 看到原始写调用 → pass、feedback_sent=False —— **事件字段真实分歧**。DESIGN §9.3「kept_call_ids 写回归适配层」没有规定写回必须发生在 core.post 之前。**修法（二选一，零成本）**：① C1 驱动在调 core.post 前，先 policy_guard_decide 并按 kept_call_ids/fallback_text 写回 MessageView（与 τ² 侧同序）；或 ② dsh_core.post 内部在 self_check_decide 前应用 guard 决定。两者都要补一条「guard 拦截后 self_check 事件与 τ² 侧逐字段相等」的单测（我的探针场景可直接复用）。**未钉住前不得放付费 parity**——parity 6 项里 policy_guard 与 self_check 事件都是比对项，C 组一旦出现 guard 拦截轮，两侧事件必然不等，150 格 C 组有白跑风险。
- **C1-2（MINOR）**：`docs/DESIGN.md:832` 等价表写 `groups_for_core()`「同源」，但该函数不存在（grep 全仓 0 命中）——实际等价手段是 `load_feature_config` 同一函数（DESIGN §9.3 正文正确）。表格笔误，修文档即可。
- **C1-3（MINOR）**：`tests/test_dsh_core.py:224` `test_event_fields_match_tau2` 只断言 `policy_guard["status"]` 一个字段；violations/enforced 未比对（虽被 test_policy_guard_matches_tau2 覆盖，但事件级字段建议补齐，防将来事件组装回归）。

**结论：1 BLOCKER(无) / 1 MAJOR / 2 MINOR。**核心可移植性、七模块判定语义、开关矩阵、范围全部独立验证通过（fuzz 460 组零漂移）；唯一 MAJOR 是 guard→self_check 执行顺序的适配器契约缺口——修法明确、零成本、有现成探针场景。**建议：Dev 修 C1-1（含单测）后即可放行付费 parity（≤$2）；C1-2/C1-3 随后随手修。**

## 十二、C1-1 修复复核：guard→self_check 顺序契约（2026-11-28，Dev commit `50bf8d1`）

**结论：0 BLOCKER / 0 MAJOR / 0 MINOR。C1-1 关闭，建议放行付费 parity（≤$2）。**

### 1. 实现核验（dsh_core.py:652-703）
- 修复采用方案 A：`DshRuntime.post` 在 policy_guard 判定后、self_check 之前，把 guard 决定应用到**本地视图副本** `effective`——按 `kept_call_ids` 过滤 tool_calls、全拦时 content=fallback_text；触发条件 `enforced 且 (kept 数 < 原数 或 fallback 非空)`。仅共享字段与 τ² 对拍；`kept_call_ids`/`fallback_text` 为设计内新增字段（驱动写回契约）。
- 输入 `MessageView` frozen 不变异：8 场景探针逐一 deep-compare 前后快照，全部未变。
- 与 τ² `FeatureRuntime.post`（features.py:718-723 先 guard 原地清理、self_check 看清理后消息）同序同输入。

### 2. 独立差分验证（零付费，全部以 τ² FeatureRuntime.post 为 oracle）
定向 8 场景：① 混合批次（写+读、claim、未确认）——修复前分歧点：τ² warn+claim_without_receipt+feedback_sent=True vs C1 修复前 pass；**修复后两侧一致**；② 全拦+claim；③ 全拦+ unsupported $ 金额；④ 已确认+已认证写+claim；⑤ 非 enforce guard（τ² 不清理、C1 kept=全部 ids+fallback None）；⑥ guard pass 只读；⑦ transfer 需 auth 免确认（`_REQUIRE_CONFIRM = WRITE_TOOLS - {transfer}` 生效，带 auth 回执后 kept=['t1'] 两侧一致）；⑧ 无工具纯文本。共享事件字段全等；τ² 原地清理结果与 C1 extras 语义一致。**0 不符。**
随机 fuzz 100 组（writes/reads/claim/neutral × auth receipt × confirm × enforce 开关随机组合）：共享字段 + kept/fallback 语义 + 非 enforce extras 语义全部一致，**0 mismatch**。
self_check 反馈生命周期（warn→feedback×2→第 3 次 released）：两侧 feedback_sent/released 逐步同步。

### 3. 测试质量
- `test_post_guard_then_self_check_matches_tau2`：真 oracle（τ² FeatureRuntime.post 同输入），断言混合批次 guard 三共享字段、kept_call_ids=["r1"]、fallback None、self_check warn/feedback_sent=True（修复前分歧点）、输入视图不变异（len==2）。
- `test_guard_blocked_then_self_check_event_fields`：全拦场景 guard 事件逐项（status/violations/enforced/kept_call_ids=[]/fallback_text==_GUARD_BLOCKED_MESSAGE）+ self_check 全字段相等（C1-3 补全）。
- 独立复跑：`.venv/bin/python -m pytest -q -o addopts=''` → **279 passed, 2 warnings in 53.59s**（277+2，与 Dev 自报一致）。

### 4. 范围与文档
- `git show --stat 50bf8d1`：仅 src/retail_lab/dsh_core.py(+31)、tests/test_dsh_core.py(+92)、docs/DESIGN.md(+6)；a26b958→50bf8d1 无 frozen/experiments/features.py 改动。
- C1-2 已修：DESIGN.md 等价表 `groups_for_core()` → `load_feature_config`；§9.3 新增「guard→self_check 顺序契约」段，测试计数 279 与实际一致。

### 5. 遗留
无新增问题。复核 60 的 C1-1/C1-2/C1-3 全部关闭。

## 十三、G3 C1 parity 5 格复核（2026-11-28，Evaluator 提交 `3bd7ccf`；run `20261128T105824Z`+`20261128T111823Z`）

**结论：0 BLOCKER / 0 MAJOR / 3 MINOR — C1 parity 成立（硬判据 5/5），软差异口径可接受，放行 C 组。**

### 1. 硬 4 项独立重验（零付费，不信汇总）

我用 7 个 DSH session 存档（`/tmp/dsh-home-m3/sessions/--private-tmp-c0-workspace--/`，18:57–19:21）重建工具调用对 → `local_env.set_state(None,None,trajectory,strict=True)` 严格重放 → `db_canonical_sha256`：

| session mtime | 对应格 | 终态 DB sha 重放 | 写台账 | tool 错误 |
|---|---|---|---|---|
| 18:57 | task0（crash 复跑的备份格） | 8ac5a375… **== B4** | exchange×1 | 0 |
| 19:00 | task0（有效格） | 8ac5a375… **== B4** | exchange×1 | 0 |
| 19:03 | task2 | 307220ab… **== B4** | return×1 | 0 |
| 19:06 | task3 | 643e865d… **== B4** | modify×1 | 0 |
| 19:08 | task4 | 8bf79db2… **== B4** | modify×2 | 0 |
| 19:13 | task5（502 崩格） | a6cc4626… == B4 | return×1 | 0 |
| 19:21 | task5（有效格） | a6cc4626… **== B4** | return×1 | 0 |

5 个有效格终态 DB sha 逐格 == B4 trial0（m2-5-b4-rollout，我此前已从 trace.jsonl 独立核过），写台账（工具名+次数+顺序）== B4，tool 错误全 0；reward 由 driver 调上游 `evaluate_simulation`（judge override GLM-5/1024/low）得 1.0，与 B4 相等。**driver log 的 `hard=EQUAL` 逐格为真。**

### 2. 软差异口径裁定：可接受，判据改写如下

「逐轮序列」FAIL 是真实结构差异（τ² orchestrator 每轮一次生成；DSH 单次调用内 agentic loop 多步），不是行为分歧。语义集合级我独立核验：task5 全量 JSON 的 14 个 C1 事件 pg status 全 `pass`、violations 总数 0、enabled_modules 恒 7 模块、无 kept/fallback 触发；B4 侧 28 条消息 pg status 全 `pass`、violations 0、7 模块一致。**建议 C 组及后续 parity 的判据 4/5 改为语义集合级**：① pg status 集合相等且 violations 总数相等（本例两侧 {pass}/0）；② enabled_modules 恒定集合相等；③ kept_call_ids/fallback_text 触发次数相等；④ 逐轮序列长度差如实记录不判等。

### 3. 工具调用序列（非判据）：不逐名相等，如实记录

task5 两侧序列逐名相等；task0 C1 多 `get_user_details`（6 vs 5 调）；task2/3/4 C1 是 B4 的近似重排（`list_all_product_types`+`get_product_details` 位置不同，task2 多 `calculate`）。全部是读操作差异，不影响终态 DB/写台账/reward。这正是「过程指标不要求序列一致」纪律的活例，但 C 组报告应如实记录序列不逐名相等。

### 4. 作废与重跑不污染

作废格（18:31=2 调 flip_roles 崩、18:42=4 调同 bug、18:48=5 调 ToolCall id 崩、19:13=502 崩）session 身份已核（工具序列与报告偏差描述吻合）；有效 5 格同一驱动（`run_parity.py`，c1_core=50bf8d1）、同 frozen/preflight（5 查全 True ×2 次日志）；task5 重跑新 run_id 干净重放 DB == B4。作废实花 $0.6695 单列不进 $/cell 分母（记录口径 $0.9178 = 5 有效格之和，逐格对账 $0.161235+$0.191007+$0.194530+$0.203591+$0.167425=$0.917788 ✓；总实花 $1.5873 ≤ $2.0 ✓）。task5 agent cost 由 usage tokens 独立复算 $0.1674249 == json ✓；cache 92.88% 复算 ✓（cr/(cr+in)=262743/282877）。其余 4 格 cache 92.9–94.5% 与 tokens 一致性由 log/guard 计费链覆盖（全量 JSON 缺失，见 MINOR-1）。

### 5. 口径与隔离

$/cell $0.1836 比 C0 $0.1287 高 +42.6% ✓（报告写 42.5%，同一数）；DSH 每轮注入完整 task 文本属结构性解释，合理；预警不判 FAIL 符合 plan。5 格 task 0/2/3/4/5 ⊂ dev30，∩Test=∅ ∩Holdout=∅（沿用复核 59 已核的 splits）；B4 未重跑（引用 m2-5-b4-rollout，`git diff 50bf8d1 cd7d9f1` dsh_core 零改动；执行 HEAD cd7d9f1→3bd7ccf 仅加实验产物 9 文件，src/tests 零改动）。

### MINOR（不阻塞）

- **M62-1**：run1 4 格全量 JSON 缺失（502 崩在 main 循环），逐项证据只有 driver log + 我的 session 重放；C 组正式跑要求逐格写盘后再继续（run_parity.py 应每格落盘）。
- **M62-2**：par/COMPARISONS 的 policy_guard `equal=false` 由序列长度差导致，但 b4_trial0_messages.json 里 B4 28 条消息仅 13 条带 features 事件——B4 侧也有「消息数 vs 事件数」不同源，报告未区分。
- **M62-3**：task5 `user_cost` $0.008329 无法从存档 usage 复算（user tokens 未存）；建议 C 组逐格存 user usage tokens。

### 证据

- 零付费重放脚本 `/tmp/parity-verify/replay_parity.py`（复用 m3-3 recompute_db_sha.py 口径）；输出：7 session 终态 sha 逐格 MATCH B4。
- 成本对账：recorded sum 0.917788≈$0.9178；waste 0.6695；total 1.5873 ≤ 2.0；drift +42.6%。
- `experiments/m3-4/run_parity.py:445-499`（6 项比对实现）、`:541-556`（硬 4 停批/软 2 记录）；`PARITY_RESULT.md` 与 log 逐行吻合。
- `git diff cd7d9f1 3bd7ccf --stat`：9 文件全为 experiments 产物；src/tests 零改动。

## 十四、R24 跨进程状态丢失修复复核（2026-11-28，Dev 提交 `096ed29`，零付费）

**结论：0 BLOCKER / 0 MAJOR / 3 MINOR — 修复成立，放行 C0 5 条门禁与 C 组 150 格。**
（前置条件：C0/新批开跑前**必须**先清空或隔离 `experiments/m3-5/cells/` 中的 21 个作废格——见 R63-3，这是新批正确性的硬前提，不是建议。）

### 逐检查点独立验证（零付费）

1. **一致性/无 TOCTOU ✓**：`env_for`（server.py:365-401）锁内先 `_load_persisted_state`（存在→`RetailDB.model_validate` 回灌 + `get_environment(db=…)`，上游 environment.py:29 model_copy(deep=True) 同语义；不存在→fresh+`set_state`）；`call_tool` mutating 成功后 `_persist_after_write`（server.py:565-571，重新取锁、锁内 dump+seq+1+原子写）。我实测两进程交替写读单调前进：A 写 `1 Main St` → 子进程 B（全新解释器）读见同值 → B 写 `2 Proc B St` → 新 A' 读见 B 的写，`state_seq` 1→2 单调；只读调用不落盘（seq 不变）。每个 bridge 进程生命周期内同一 (task,trial) 只有 `self.envs` 单实例，进程内无竞态；跨进程由 flock 串行化。
2. **原子写 ✓**：`_atomic_write_json` tmp(`.tmp.<pid>`)+fsync+`os.replace`；损坏半文件只会残留在 tmp 名（不污染正式文件）。注：未 fsync 父目录（`os.replace` 后无 `dirfd` fsync）——断电窗口内 rename 可能丢失，但 fail-closed（重启后回灌失败报错而非静默 fresh）使该窗口不产生脏数据，见 MINOR R63-1。
3. **fail-closed ✓（独立复现）**：篡改状态文件注入 `users.injected` → sha 对不上 → `BridgeStateError: 状态文件 sha 校验失败`（抛错，**不**静默 fresh）；写 `{not json` → `状态文件损坏` 报错。Dev 的 `test_state_corrupt_file_fail_closed` 断言真实，我的独立探针输出 `CORRUPT_REJECTED`。
4. **flock ✓**：同键第二把锁 0.3s 超时报 `状态锁等待超时`；不同键不互斥；**kill 后锁自动释放**——我起子进程持锁后 kill，父进程立即取锁成功（flock 随 fd 释放，输出 `LOCK_RELEASED_AFTER_KILL:True`）。
5. **键安全 ✓**：`_safe_key_component` 拒空串/>128/`/``\`/`:`/首尾点空格；`..`、`../evil`、`a/b`、`a\b`、`C:evil`、`" "` 全部被拒（实测 6/6 `BAD_KEY_REJECTED`）。
6. **契约不变 ✓**：16 工具 inputSchema/返回形状零改动（diff 仅加状态层）；frozen/experiments 未碰；**285 passed 独立复跑**（218.96s）。
7. **审计字段 ✓**：`state_seq` 单调 1,2；`ExecutedCall.state_sha256/state_seq` 经 `record()` 进 trace 记录（`mutates_state && ok` 才带）；`db_sha256(task,trial)` 跨进程一致。注：C 组 cell JSON 目前不导出 bridge `trace_records()`，三级判定若要用 bridge 侧 state_sha256 需驱动补导出——MINOR R63-2。

### 双前缀归一化口径：**认可**

- 证据链核实：bridge wire 单前缀 = τ² `environment.py:488 resp = f"Error: {e}"` 同构（我读源码确认）；DSH 客户端会话存档实测双前缀（session-80fdf3ea）；τ² strict `compare_tool_responses`（environment.py:404-415）逐字比较——不剥必然 ValueError。
- 规则正确性：仅 error 结果、仅 `"Error: Error: "` 开头剥一层、剥后必须仍是 `Error: ` 开头（保证剥的是 DSH 包装层而非 τ² 单前缀）、raw 保留进 `normalized_errors`。我独立跑 5 用例：双前缀剥一层✓、单前缀不动✓、纯文本不动✓、三前缀保守剥一层✓、空串✓。
- **不破坏可比性**：归一化是把 C 组轨迹恢复到「τ² 假如原生跑会产出的形状」（单前缀），对齐 B4/A-002 的重放口径；剥离仅作用于 DSH 客户端注入的包装层，不改工具语义文本；raw 全保留可审计。B4 侧无此层（τ² 原生路径无双前缀），无需对称处理。

### R24 修复前的 C 组驱动 wiring 复核（run_group.py，额外查证）

- `RETAIL_MCP_STATE_DIR` 按 `RUN_ID` 隔离（run_group.py:140-142），每格开跑前 `reset_task_state`（:143-144）——Chief 检查点 4 已落实。env 经 `dict(os.environ)` 传给 DSH 子进程（:203-204），DSH mcp-client 用 `scrubbedParentEnv()`（@deepseek-ai/dsh-subprocess/lib/index.js:120-129——仅剔除 KEY/PASSWORD/SECRET/TOKEN 形与 `DSH_*` 名）+ 显式 `env` 合并；`RETAIL_MCP_STATE_DIR`/`RETAIL_MCP_TASK` 不匹配敏感模式、会随 parent env 传到 bridge 子进程——**路由链闭合**。
- 工具路由走 B 通道 env `RETAIL_MCP_TASK`（无 `--only-task` 时不设？——查证：run_group.py 未设 `RETAIL_MCP_TASK`！**见 MAJOR 级问题排查如下**）

#### ⚠ 排查后确认非问题：RETAIL_MCP_TASK 未在 run_group 设置

run_group.py 全文无 `RETAIL_MCP_TASK` 赋值；grep 全仓只有 c0_driver.py:376 在设。若 DSH bridge 子进程无此 env 且工具参数无 `_context`，`call_tool` 会拒（`missing task routing`）→ 全格 0 工具成功。**但**：G3 parity 与 M3-5 作废批的 21 格都真实跑出了工具成功（写台账非空、reward 有值），说明实际执行时该 env 有值——最可能来自 Evaluator 跑批 shell 的外层环境（跑批命令行 export）。这暴露一个**流程脆弱点而非本次修复缺陷**：新批若不在同一 shell 口径下启动会全格失败（fail-fast，浪费 $0 但烧 wall time）。判 MINOR R63-3 附加：跑批脚本应显式 `os.environ["RETAIL_MCP_TASK"]=f"{tid}:{trial}"` 于 run_cell 内（与 state_dir 同段），把路由与格绑定，消除对启动 shell 的隐式依赖。

### MINOR（不阻塞，修法已给）

- **R63-1**：`_atomic_write_json` rename 后未 fsync 父目录，断电窗口 rename 丢失可能（fail-closed 兜底，不产脏数据）。改法：`dirfd = os.open(path.parent, ...); os.fsync(dirfd)`。
- **R63-2**：C 组 cell JSON 未导出 bridge `trace_records()`（state_sha256/state_seq/调用台账在 bridge 进程内存里随进程消亡）；三级判定若要引用 bridge 侧审计字段，驱动需在格结束前导出（bridge 是 DSH 子进程，当前架构 driver 拿不到——建议 C0 门禁先用 DSH session 存档+重放口径，同 G2/G3）。
- **R63-3**：**新批开跑前必须清空/隔离 `experiments/m3-5/cells/` 的 21 个作废格**——run_group.py:438-441 断点续跑 glob `*-{tid}-{trial}.json` 会把作废格当已完成跳过、:417-421 成本预载会把作废 $4.2866 计入新批 spent（挤占 $30 cap）。VOID_NOTE.md「复用说明」已自我声明此点，但代码不强制。**这是开跑前置动作，不清即跑会造成新批 21 格缺失 + cap 被虚占，等同 BLOCKER 级后果；因属操作规程而非代码缺陷、且 VOID_NOTE 已写明，判 MINOR + 硬前提。**

### 证据

- 改动文件：`docs/REVIEW.md`（复核 63）、本文件 §十四。
- 独立探针：`/tmp/r24-verify/two_proc.py` + `child_b.py`（零付费）→ 输出 `PROC_B_SEES:1 Main St`、`PROC_B_WRITE_OK:True`、`STATE_SEQ:2`、`AFTER_B_WRITE_A_SEES:2 Proc B St`、`CORRUPT_REJECTED:状态文件 sha 校验失败…`、`LOCK_RELEASED_AFTER_KILL:True`、6×`BAD_KEY_REJECTED`、`ALL_R24_PROBES_PASS`。
- 归一化独立复验：`experiments/m3-5/run_group.py::_normalize_error_text` 5/5 PASS。
- 全量测试：`.venv/bin/python -m pytest -q -o addopts=''` → `285 passed, 2 warnings in 218.96s`。
- 源码核对：`upstream/tau2-bench/src/tau2/environment/environment.py:404-415`（strict 比较）、`:473-492`（单前缀）；`retail/environment.py:18-30`（get_environment deep copy）；`/tmp/dsh-home-m3/profiles/headless/cordis.patch.yml`（bridge 挂载）；`@deepseek-ai/dsh-subprocess/lib/index.js:120-129`（env scrub 保留 RETAIL_MCP_*）。

## 十五、C0 门禁证据复核 + GATE_REPORT 账目（2026-11-28，Evaluator 提交 `f2dac47`/`f93b36b`/`f0943b2`；Chief 派单 m01792）

**结论：0 BLOCKER / 1 MAJOR / 2 MINOR — 门禁技术与等价证据全部成立；GATE_REPORT 及 PM 落档的账目数字错误须修正（已给出正确口径），修正后 C 组 150 格维持放行。**

### Chief 四问逐项

1. **5 过格证据 ✓（独立重验）**：`experiments/m3-5/gate-20261128/cells/` 5 格 JSON 逐格核——reward 全 1.0（`result.reward_basis=[DB,NL_ASSERTION]`）、term 全 `user_stop`、`n_tool_errors=0`、`normalized_errors=[]`、`dsh_5xx_retries=0`；db_sha256 逐条 == B4 trial0（8ac5a375…/307220ab…/643e865d…/8bf79db2…/a6cc4626…）；写台账 exchange×1/return×1/modify×1/modify×2/return×1 == B4。**第 2 批 3 个补跑格会话首请求工具清单独立解压核验**：session-da712d6f/deceacd4/d11b3eae（/tmp/dsh-home-m3/sessions/--private-tmp-c0-workspace--/）`request/header` 首条均 **16 个 `mcp__retail__*` / 共 42 工具**——不是 23 原生。cache 88.9–94.0%，成本 $0.174997/$0.168321/$0.187864/$0.198491/$0.168113 与两批 log 逐格一致。
2. **第 1 批 3 败格 infra 定性 ✓（独立实证）**：session-e351d738/8847140a 全部 `request/header` 均 (retail 0, total 23)，e351d738 `tool/call` 仅 `bash×7`（兜底实锤）；session-9e2dcc39 前 3 个 header (0,23)、第 4 个起 (16,42)——「迟到挂载」与 Evaluator 披露一致。**定性成立：attach 失败是 infra，不是模型行为**。
3. **f93b36b ✓**：`LITELLM_LOCAL_MODEL_COST_MAP=True` 只影响 litellm 启动时是否拉远端价格表（我独立复测：不设 9.97s → 设后 2.51s）；cost 台账是 guard.py:59-66 `usage_event_cost` 用自建 pricing（K3 $3/$15/$0.30/$3.75 per M），与 litellm 价格表无关——**计价口径不受影响**。逐格 preflight 在付费调用前：`Popen(.venv/bin/python -m retail_lab.mcp_bridge, stdio)` → initialize+tools/list → 断言 16 否则 RuntimeError abort（cell 0 成本产生前）；`f0943b2` 进一步落实 Chief 裁定：BATCH_CAP_USD=27.8、CELL $0.35/40/600、preflight 失败 0 成本记 `mcp_preflight_failed`、连续两格 attach 失败停批（`_attach_fail_streak>=2` break）。stderr 落盘 `experiments/m3-5/dsh-stderr/`（git status 确认文件存在）。主跑 log 实证逐格 preflight 生效：`cell 6:0 MCP preflight ok: 16 retail tools via stdio`。
4. **配对口径 ✓**：门禁 5 格只在 `gate-20261128/cells/`，不进 C 组 `cells/`；C 组独立 run_id `20261128T153849Z-m3-5-c-group`（cells/ 现只有 153849Z 新格），50×3 从头跑——(task,trial) 集合与 B4 150 格同集，配对不受影响。

### MAJOR 64-1：GATE_REPORT 与 PM 落档的账目数字错误（影响总账与预算推导）

独立对账（两批 log 逐格重算）：
- 第 1 批实花 **$0.772012** = 0.1750(过0) + 0.1683(过5) + **0.428694(3 败格 0.247769+0.110756+0.070169)**；
- 第 2 批 log `spent=$0.897786` **已含 resume preload $0.3433**（0/5 两过格重复预载）+ 新增 3 格 $0.554468；
- **门禁真实总花费 = 0.772012 + 0.554468 = $1.32648**（GATE_REPORT 写 $1.6698 = 0.7720+0.8978 把 preload 重复计入，**多报 $0.3433**）；
- **有效门禁成本 = 5 过格实际 $0.897786**（报告写 $1.1413，错误）；**败格单列应为 $0.428694**（报告写 $0.5285，多报 $0.0998——$0.5285 疑似把某过格成本混入）；
- 均值 $0.179557/格、150 格投影 $26.93（这两个数字报告正确，但基数应按上述口径重述）。
错误已传播到 docs/RISKS.md:92、docs/TASKS.md:206、docs/PROGRESS.md:872、docs/DASHBOARD.md:22（「$10.73/$40」应为 **$10.39**；「$40−10.73−1.5≈27.77」的硬停 $27.8 推导按错账得出——按正确账 $40−10.39−1.5=$28.11，硬停 $27.8 仍安全且更宽松，**预算结论不变但推导须改**）。修法：GATE_REPORT §账目 + 4 个 docs 文件按本节口径改正；不改任何实验产物。

### MINOR

- **M64-2**：第 1 批 3 败格的 cell JSON 未落盘/未入 void 台账（git 全历史无 144829Z-2/3/4-0.json；void-20261128/ 无 144829Z 文件；`experiments/m3-5-logs/` 两批 log 未提交 git——`?? experiments/m3-5-logs/`）。败格证据链靠 session 存档 + log 可复原，但按 R24 作废口径应入 void-20261128（含 $0.428694 台账）并把 m3-5-logs 两批 log 提交入库。
- **M64-3**：VOID_NOTE 21 格 sum $4.286643 与我逐格核一致 ✓，但 VOID_NOTE 表内 task 8/30 标 reward 0「保留记录、非 infra」与「21 格全部作废」并存——建议 M3-7 报告明确该两格只作废不入 C 组统计，避免读者混淆。

### 放行意见

**C 组 150 格维持放行**（技术证据 4 项全过、preflight+硬停已生效、主跑已开跑且逐格 preflight ok）；条件：账目数字按 MAJOR 64-1 口径修正后再报 Chief/用户，M64-2/M64-3 随 M3-7 报告一并处理。
