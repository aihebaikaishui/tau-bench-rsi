# V2-Dev 变更影响分析（技术可行性）

结论：V2 §2 的「三模型 + reasoning_effort=none」在当前 8787 网关上**无法按原样落地**——网关只实现 Anthropic Messages 协议，且不转发任何 reasoning 字段（LiteLLM 又把 `none` 映射成 `thinking=None` 后丢弃），需先做网关扩展 + 一次付费探针才能宣称“参数到达模型”。§6 Trace、§9.4 九维接口可增量实现，不用重做。

## 零成本检查结果（2026-11-25，只读 + 本地 GET，无模型调用）

| 检查 | 结果 | 证据 |
|---|---|---|
| `GET /health` | ok，region=us-west-2，model=zai.glm-5 | `curl 127.0.0.1:8787/health` |
| `GET /v1/models` | 只返回单个硬编码模型 | `kare_harness/services/kare_ai/llm_gateway.py:408-413` |
| OpenAI 兼容路由 | **不存在**，带 key 访问 `/v1/chat/completions` 仍是 404 | 同上 `:417-438` |
| 字段翻译 | 只转 messages/system/max_tokens/temperature/top_p/stop/tools；`reasoning_effort`、`thinking`、`cache_control` 全部不转 | `to_converse`，同文件 `:114-175` |
| usage 回传 | 仅 inputTokens/outputTokens，无 cache 读写 token | `from_converse`，同文件 `:191-203` |
| model 路由 | `body.model` 直接拼进 Bedrock URL，Region 固定 | 同文件 `:43-49`、`:430` |
| LiteLLM `none` | `_map_reasoning_effort("none") -> None`，请求里不再有 thinking 字段 | `.venv/.../litellm/llms/anthropic/chat/transformation.py:745-751` |
| 凭据 | `x-api-key`/Bearer 校验；key 在进程环境，未落盘 | 同文件 `:390-395` |
| 价目表 | 只有 `zai.glm-5`，三角色全指向它 | `configs/pricing.yaml` |

外部旁证（待官方确认，均未付费验证）：Kimi K3 需跨区 profile，如 `global.moonshotai.kimi-k3`（[AWS 博客](https://aws.amazon.com/cn/blogs/machine-learning/introducing-india-based-inference-for-kimi-k3-on-amazon-bedrock/)）；K3.1 Pro Highspeed 已上 Bedrock、共用端点（[AWS 博客](https://aws.amazon.com/cn/blogs/machine-learning/introducing-kimi-k3-1-pro-on-amazon-bedrock/)）；GLM-5 经 `additionalModelRequestFields.reasoning_effort` 开关思考，`none` 关闭（[pydantic-ai #11467](https://github.com/pydantic/pydantic-ai/issues/11467)，第三方非官方）。

## BLOCKER

- **B1 `reasoning_effort=none` 在当前链路上不可证实、也不可表达。** 上游把 kwargs 原样交给 LiteLLM（`upstream/tau2-bench/src/tau2/utils/llm_utils.py:712-718`），LiteLLM 把 `none` 变成 `thinking=None` 后不发送；即使发 `thinking`，网关 `to_converse` 也不转。结果：**“关闭思考”与“没传参数”在协议层完全同形**，§2 的“验证到达最终请求”做不到。必须先扩网关（显式写 `additionalModelRequestFields` 并回显请求体哈希），再做一次付费探针。
- **B2 OpenAI-compatible 协议缺失，与 §2 首选方案冲突。** 现网关只有 `/v1/messages`；要改走 Chat Completions 等于重写网关（工具/流式/错误语义都要重测），不建议为 V2 新增第二套协议。
- **B3 三模型可用性目前无法零成本确认。** `/v1/models` 是写死的，模型 id 透传但账户是否有 Bedrock 权限、Kimi/K3.1 的 region/profile、Kimi 是否接受 `reasoning_effort` 都只能付费探针或 AWS 控制面确认；本轮不允许付费，故记为阻塞而非已通过。

## MAJOR

- **M1 缓存能力为零。** 网关不转 `cache_control`，usage 无 cache token，价目表也没有 cache 价；§2 要“验证缓存与成本”，需先加协议字段，否则只能报“不支持”。
- **M2 价目表与角色绑定写死。** `configs/pricing.yaml` 三角色同一模型、单一价格；换模型必须升 version、补 Kimi 输入/输出（及 cache）单价，否则 costs 会按 GLM-5 错算（宁可 null 也不能错价）。
- **M3 Trace 缺“调用级配置”与“九维判定”记录。** 现 schema（`src/retail_lab/trace.py:160-290`）有 message/judge_call/assertion_eval/db_snapshot/reward，但无 model_call（请求体哈希、profile、wire 字段回显）、无 tools 候选/选中/schema 哈希、无 verification/correction、无 D1–D9 verdict 与 case 分类、无 failure attribution。§6 要求的是**新增记录类型**，不是加几个字段。
- **M4 §9.4 的 task18/task59 复核缺口径字段。** reward 只记 `termination_reason`（如 user_stop），无法区分“正常结束”与 user-sim 提前 `###STOP###`；judge 假阳性也无 `judge_uncertain` 标记。需加 `termination_detail` 与 failure owner 枚举（agent/environment/user_sim/evaluator）。

## MINOR

- **m1 角色与模型解耦不彻底。** 现在 agent/user 共用 `_agent_llm_args`、judge 单独覆盖；V2 三角色三模型应统一走 Model Profile，否则 frozen 里三份配置容易漏记。
- **m2 结构化输出未验证。** 网关只支持 toolUse，不走 response_format；judge 的 JSON 依赖围栏剥离（`judge.py`），换模型后需重测。
- **m3 `.env.example` 与 Model Profile 无关联**，凭据来源仍分散在代码默认值/环境变量里，易漂移。

## 建议改动（按顺序，均需先报批）

1. **网关扩展（P0，零成本可实现）**：新增 `additionalModelRequestFields` 直通 + `cachePoint` 映射 + 响应头 `x-kare-wire-sha256`（Bedrock 请求体规范化哈希，不含密钥），并在 `to_converse` 单测里断言 `reasoning_effort:"none"` 出现在 wire body。
2. **`reasoning_effort=none` 三级验证**：L1 单测看 wire body；L2 客户端比对 `x-kare-wire-sha256` 与本地构造哈希；L3 付费探针（每模型 1 次 ≤32 tokens，另发一次非法值确认 Bedrock 会拒绝，证明字段真的到达）。L3 需单独报预算。
3. **Model Profile**：`configs/models/<role>.<model>.vN.yaml`，字段含 profile_id/version/role、bedrock_model_id、region、gateway_model_alias、`reasoning{requested,wire_field,wire_value,verified,evidence_sha256}`、temperature/max_tokens、capabilities(tools/caching/structured)、pricing(table_version,model_key)、sha256；frozen 记三角色 profile sha256 + 每次调用的 wire 哈希；`--model-profile` 三件套（agent/user/judge）强校验，缺一即拒绝开跑。
4. **Trace v2（增量、向后兼容）**：新增 `model_call`、`context_ref`、`tool_invocation`、`verification`、`correction`、`eval_verdict`（D1–D9）、`case_class`、`failure_attribution` 八类记录；大文本只存哈希/引用，回显配置只存 sha256。旧 trace 仍可通过 v1 校验，新实验强制 v2。
5. **价目表升版**：补 Kimi K3/K3.1 单价（官方页人工核对）与 cache 价，roles 改按 profile 引用，不直接写模型名。

## 九维可计算性（依据现有 trace）

D1 原生 reward 直接可用；D2 需补 tool schema/候选；D3 缺政策规则库；D4 缺 PII 检测；D5/D8 需带标定集的 rubric judge；D6 可用 message↔tool_call 对齐计算；D7 现在**没有**任何 verification/correction 记录，无在线质检组应标 N/A；D9 需场景变体，benchmark 不提供。归因缺 `first_error_node`/cluster，需在 trace v2 里串起 message→tool→error→reward。

## 不确定项

- Kimi K3.1 的精确 Bedrock model id 与价格（博客只说共用端点）；Kimi 是否接受 `reasoning_effort` 还是别的字段。
- GLM-5 的 `reasoning_effort:"none"` 是走 `additionalModelRequestFields.reasoning_effort` 还是 `reasoning_config`（两处第三方资料不一致）。
- 网关用 Bedrock bearer token，能否零成本调用控制面 `ListFoundationModels` 未验证。
- 本报告未执行任何付费调用；上表“结果”均为静态代码/本地 HTTP 检查。
