# M1-6 OpenAI 兼容路由设计（零成本设计稿）

- 日期：2026-11-25
- 背景：K3 经 Converse 不执行 `reasoning_effort`（官方 Note 明确），多轮带 reasoning content 还会 `InternalServerException`；AWS 建议走 OpenAI-compatible。用户已选路线 A。
- 结论：**推荐 A1（新增 `/v1/chat/completions` 透传路由，客户端显式切换）**；A2（保留 `/v1/messages` 内部转 Chat Completions）不推荐。

## 1. 两条子方案对比

| | A1 新增 `/v1/chat/completions` | A2 `/v1/messages` 内部转 |
|---|---|---|
| 网关职责 | 换 URL + 鉴权 + 透传 body/SSE | Anthropic ↔ OpenAI 全量翻译 |
| 翻译面 | 0 层（两端同为 OpenAI schema） | system/tools/tool_choice/图片/stop_reason/usage/SSE 事件全要映射 |
| 客户端 | 改 provider 与 base_url | 不改 |
| 风险 | 客户端兼容性（litellm/DSH） | 自研翻译与 litellm 行为分叉，bug 面大 |

选 A1 的理由：Bedrock 的 `POST /openai/v1/chat/completions` 本身就是 OpenAI 协议（`https://bedrock-runtime.{region}.amazonaws.com/openai/v1/chat/completions`，Bearer Bedrock API key 可用），网关缓存 `TOKEN`（`llm_gateway.py:31`）可直接复用，不需要再写一层翻译。A2 等于在网关里重写 litellm 的 Anthropic→OpenAI 转换，收益只是省客户端一行配置，不划算。

## 2. 请求 / 响应契约

请求（客户端 → 网关 → Bedrock 原样转发）：
- `model`：`global.moonshotai.kimi-k3`（跨区 profile；K3.1 走原 `/v1/messages` 不变）
- `reasoning_effort: "none"`：顶层字段，原样转发，这是 A1 的核心收益
- `messages` / `tools` / `tool_choice` / `stream`：原样转发，不做结构改写
- `max_tokens`：必填建议显式给；`temperature`：K3/K3.1 不支持，Model Profile 里省略；网关对 K3 系加防御性剥离，并在 `x-kare-stripped-params` 回显（禁止静默删参）

响应：
- `choices[0].message.content` → 文本；`reasoning_content`（若返回）原样透出，由 retail 侧适配器只记 sha256+字符数，**thinking 正文不落 trace**
- `finish_reason` → 映射到现有 termination_reason；`usage.prompt_tokens`/`completion_tokens`、`prompt_tokens_details.cached_tokens`、`completion_tokens_details.reasoning_tokens` → 现有 usage 字段（cache_read_tokens 取 cached_tokens）
- 多轮：历史 assistant 的 `reasoning_content` 先按「丢弃」处理（与 Converse 官方建议一致）；若实测 400/500 再试「原样回传」（Moonshot 官方要求），由付费探针二选一，不凭猜测定稿
- 错误：上游 HTTP 状态码与 error body 透传；网关附加 `x-kare-model`、`x-kare-reasoning-effort`、`x-kare-wire-sha256`（转发 body 的规范哈希，沿用 `wire_sha256`）

## 3. 与现有 `/v1/messages` 的兼容边界

- `/v1/messages`、`/v1/messages/count_tokens`、`/v1/models`、`/health` 行为不变；GLM-5 与 K3.1 继续走原路，不受影响
- 默认模型仍 `zai.glm-5`；只有请求 body 显式 `model` 为 K3 时才建议走新路由（路由不按 model 自动切换，避免隐式行为）
- 鉴权仍用 `KARE_GATEWAY_KEY`（`llm_gateway.py:449-454`）；不新增凭据，不改 frozen/trace

## 4. 单测清单 + 1 次付费探针

单测（mock `urllib.request.urlopen`，零联网零密钥，放进 `tests/test_llm_gateway.py`）：
1. 新路由鉴权通过后转发到 `.../openai/v1/chat/completions`
2. 请求 body 原样透传（规范化后与输入逐字段相等，含 `reasoning_effort`）
3. `wire_sha256` 稳定；改 effort 后变化
4. K3 剥离 `temperature` 并在 `x-kare-stripped-params` 回显；GLM 不剥离
5. 非流式响应原样透出（含 `reasoning_content`、usage）
6. 流式 SSE 逐块透传，客户端断开不报错
7. 上游 400/500 状态与 body 透传
8. `/v1/messages` 回归用例不变

付费探针（需 Chief 转用户批，上限沿用 ≤$2）：
- 1 次 `POST /v1/chat/completions`，K3、`reasoning_effort:"none"`、`max_tokens=512`，记录 model/effort/wire hash/usage/是否有 `reasoning_content`
- 验收：200 + 非空文本 + `none` 下 `reasoning_tokens` 明显下降或为 0 + 回显 model 可核
- 若仍有 thinking：说明该路径也没关掉 thinking，立即停，不重试，交用户定后端

## 5. 工作量、风险、回滚

- 工作量：网关约 50-70 行（路由 + 转发 + 头 + 剥离表），单测约 150 行；0.5 天。retail 侧只改模型配置（provider/base_url），不改 trace schema
- 风险（按严重度）：① Bedrock Chat Completions 对 K3 的 `reasoning_content`/多轮回放行为未实测；② K3/K3.1 拒绝 `temperature`，需 profile + 网关双层防御；③ DSH 侧是否支持 OpenAI-compatible base_url 未确认；④ `prompt_tokens_details` 字段名可能随模型不同
- 回滚：新路由是独立 path，单文件可回退；`/v1/messages` 与 GLM-5/K3.1 链路不受影响；不涉及 frozen、M1-2/M1-3
- 未测：以上均为零成本设计与文档核实，真实 Bedrock Chat Completions 调用尚未发生

## 附录：τ²/litellm 兼容性零成本实测（2026-11-25）

环境：`.venv` litellm **1.82.6**；本地假服务器捕获请求，**未调用 Bedrock、费用 $0**。

- 命令要点：`completion(model="openai/global.moonshotai.kimi-k3", api_base="http://127.0.0.1:<port>/v1", api_key="test-gateway-key", reasoning_effort="none", allowed_openai_params=["reasoning_effort"])`
- 捕获结果：`POST /v1/chat/completions`；`Authorization: Bearer test-gateway-key`；body `model=global.moonshotai.kimi-k3`（`openai/` 前缀被剥掉）、`reasoning_effort=none`、无 `temperature`
- **关键坑**：不传 `allowed_openai_params=["reasoning_effort"]` 时 litellm 直接报 `UnsupportedParamsError: openai does not support parameters: ['reasoning_effort']`。`drop_params=True` 会静默丢掉 effort，禁用；必须显式 allow。
- τ² 透传链已核实：`llm_agent.py:138-144` 把 `llm_args` 原样给 `generate()`，`llm_utils.py:715` 再原样传给 `litellm.completion(**kwargs)`；因此 `api_base`/`api_key`/`allowed_openai_params`/`reasoning_effort` 都能从配置注入。
- retail 侧改动点（M1-6 实施时，届时由我改）：`scripts/run_trace.py:824-831` 的 `_gateway_args` 现在只给 `anthropic/*` 加 `api_base`，需扩到 `openai/*`（`api_base` + `api_key` + `allowed_openai_params=["reasoning_effort"]`）；`_agent_llm_args` 不动。judge 若也切 `openai/*`，`JUDGE_ARGS_DEFAULT`（`src/retail_lab/judge.py:47`）同样要带 allow 参数。
- **实施状态（2026-11-26，Dev；按 Reviewer 两条 MAJOR 修订）**：`_gateway_args(model, api_base)` 改为 **per-role base**——`openai/*` 补到 `/v1`、`anthropic/*` 去掉 `/v1`，混合 user=GLM-5 / agent=K3 同一 `--api-base` 两边都对（`_gateway_api_base`）。`openai/*` 显式 `allowed_openai_params=["reasoning_effort"]`，无 `drop_params`。`api_key` **不放进 llm_args**（上游 `llm_utils.py` 会落 LLM 日志）；`_ensure_openai_route_key` **只认 `KARE_GATEWAY_KEY`**，缺失、为 `[secret:...]` 占位符、或 `openai/*` 没给 `--api-base` 时都 fail-closed，不回退 stale `OPENAI_API_KEY`/judge key、也不静默回退公网；生效 base 与 key 来源（仅变量名）写入 frozen。`--agent-reasoning-effort` 补了 `none` 档（K3 关闭 thinking 用）。全量 125 passed；含一条 litellm 本地集成测试（假网关断言 `POST /v1/chat/completions`、Bearer=KARE 口令、body `reasoning_effort=none`、无 `temperature`），`$0` 无外网；同一 base 下 agent=`/v1`、user 不带 `/v1`。judge 切 `openai/*` 时仍需给 `JUDGE_ARGS_DEFAULT` 补 allow，尚未做。
- **MAJOR 复审修复（2026-11-26，Dev）**：① `message`/`judge_call` 新增 `gateway` 字段，装 `_GatewayHeaderCapture` 包装 `litellm.completion`，把 `x-kare-*` 头（含 `x-kare-wire-sha256`）落到 run_trace 链路；② `frozen.agent`/`user_simulator` 新增 `region`/`region_source`/`max_tokens`/`max_tokens_source`，region 读网关 `/health`、max_tokens 走新 CLI `--agent-max-tokens`/`--user-max-tokens`；judge 块同步补 region/max_tokens（judge 不传 max_tokens → `provider_default`）；③ 新增 `src/retail_lab/gateway_probe.py` + `scripts/probe_structured_output.py` 做 `json_schema` 结构化输出探针，单测走本地假网关（$0），真实探针需批准。全量 142 passed。随后 Reviewer 发现挂钩点错误：上游 `tau2/utils/llm_utils.py:15` 是 `from litellm import completion` 按值导入，只 patch `litellm.completion` 挂不到真实调用（`message.gateway` 仍为 null）。已修：`_GatewayHeaderCapture` 同时替换 `litellm.completion` 与 `tau2.utils.llm_utils.completion`，uninstall 恢复两者；judge 调用按 `len(judge_calls)` 从 message 池尾部剔除；新增经过真实 `LLMAgent.generate_next_message` 的集成测试断言 `message.gateway` 非 null；143 passed。随后 Reviewer 又指出同模型场景下静态开场 user 会抢走 agent 的头（`user task opening -> AGENT-CALL`），已修：只有带 `usage` 的真实模型消息才消费 gateway，并补「同模型 + 静态开场」单测；144 passed。**judge 侧补齐（Evaluator m01250 证据）**：judge generate 返回 AssistantMessage、没有响应头，改由 run_trace 注入 `judge.set_gateway_lookup(lambda: capture.last_gateway)`，`judge_call.gateway` 有值；frozen 的 judge 块本身已有 `model`/`region`（`us-west-2`），`max_tokens=null` 是 judge 未显式传参、`max_tokens_source="provider_default"`（不猜值）；145 passed。**复审 smoke 命令用 `--subset dev`**（task 3 不在 `retail_50` 子集，用 retail_50 会在启动前 exit 2、$0）。
- 成本：litellm 对网关自定义 model 无价目，`get_cost` 会是 `None`；继续用本仓库 tokens×冻结价目表，不依赖 litellm。
- DSH：按 Chief 决定留到 M3 验证 OpenAI-compatible base_url，本轮不测。
- 未测：真实 8787 网关的 A1 付费探针与 5 条 smoke 尚未跑（属 Evaluator，需用户单独批预算）；本轮只证明客户端侧协议与参数组装。

- **第三轮复审修复（2026-11-26，Dev）**：① `_gateway_headers` 接受 LiteLLM 给 Anthropic 路由加的 `llm_provider-` 头前缀（`litellm/llms/anthropic/common_utils.py:661-666`），user_simulator/judge 的 `/v1/messages` wire 证据不再因改名丢失；② `message_cost` 接入缓存分账（ADR-0017）：`(input-cached-write)×input_per_1m + cached×cache_read_per_1m + write×cache_write_per_1m + output×output_per_1m`，无对应 cache 单价退回 input 全价；`_usage_of`/judge 同时取 `cache_write_tokens`；`pricing.yaml` 升 `2026-11-26.4`；③ judge 新增 `--judge-max-tokens`，传入时写进 judge args，frozen 记 `max_tokens`/`max_tokens_source="cli:--judge-max-tokens"`，`judge_call` 同步记 max_tokens；④ 结构化探针 artifact 增加 `request`/`schema`/`schema_name`，且 `scripts/derive_structured_request.py` 可对旧产物零成本重建并校验 `request_sha256`（旧产物实测：`a0538969…` 重建一致）。150 passed。
- **零成本重算命令**（必须用与 frozen 一致的价目快照，否则脚本 exit 1）：`git show 62bc63c:configs/pricing.yaml > /tmp/pricing-2026-11-26.2.yaml && python scripts/recompute_costs.py --exp-id m1-smoke-a2 --pricing-file /tmp/pricing-2026-11-26.2.yaml` → 旧 $0.3566796 / 新 $0.0827106 / ratio 4.3124（与 Reviewer 独立重算一致；trace 未改）。
- **复审 smoke 命令（更正）**：task 3 属 Dev 集，必须 `--subset dev --allow-partial`；`retail_50` 会在启动前 exit 2（$0）。结构化请求证据重建命令：`python scripts/derive_structured_request.py --artifact experiments/m1-model-probe/structured_output.json --out experiments/m1-model-probe/structured_output_request.json`（$0，由 Evaluator 落盘）。

- **第四轮复审修复（2026-11-26，Dev，Reviewer MAJOR cache_write）**：`message_cost` 把 input 拆成 uncached/cache read/cache write 三段（`(input−cached−write)×input + cached×cache_read + write×cache_write + output`），`cached+write>input` 时先保 cached、write 截断；`_usage_of` 与 `judge._record_call` 从 `usage.prompt_tokens_details` 同时取 `cache_write_tokens`，`judge_call` 记 `cached_input_tokens`/`cache_write_input_tokens`；`pricing.yaml` 升 `2026-11-26.4`。两个 MINOR：`recompute_costs.py` 校验 frozen `pricing.file_sha256`，不一致即拒绝并要求 `--pricing-file`（m1-smoke-a2 用 2026-11-26.2 快照复算仍 $0.0827106、4.3124×）；judge `_record_call` 真正写 `cached_tokens`/`cache_write_tokens`。缺 cache 单价时退回「已知单价最大值」，不再称严格上界。**未验证假设**：`prompt_tokens` 含 `cache_write_tokens`（OpenAI 兼容 schema 的语义）；本 run write=0，首次出现 write>0 时须拿真实账单对账，若不含则改成三段相加口径。151 passed。

- **第五轮复审修复（2026-11-26，Dev，Reviewer MAJOR：Anthropic 非流式响应头）**：根因是 LiteLLM Anthropic 非流式分支只把头改名放进 `_hidden_params["additional_headers"]`，从不写 `_response_headers`，导致 user_simulator/judge 的 `gateway` 全 null。`_GatewayHeaderCapture.install()` 现同时包装 `AnthropicConfig.transform_response`，在原实现返回后把 `dict(raw_response.headers)` 补回 `_response_headers`；`uninstall()` 恢复。新增 agent(openai)、user(anthropic)、judge(anthropic) 三条真实非流式 HTTP 集成测试（本地假网关，$0）——分别断言 capture、`reply._response_headers`、`judge_call.gateway` 拿到 `x-kare-*`。155 passed。

- **第六轮 MINOR 修复（2026-11-26）**：① `uninstall()` 恢复 `AnthropicConfig.transform_response`，补 install→uninstall→install 嵌套测试；② judge 端到端改为真实 HTTP 非流式 + `AssistantMessage` + `last_gateway` 注入（模拟 main 接线）；③ 补头从「`_response_headers` 全空才写」改为按 `GATEWAY_HEADER_KEYS` allowlist 合并，保留已有头。新增 3 条测试，全量 **158 passed**；未重跑 smoke；`m1-smoke-a4` 的 frozen commit 是 `be890e7`（代码修复 commit 为 `4f4702f`）。
