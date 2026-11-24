# DESIGN — 系统架构与技术方案

> 状态：骨架（M0-7 由 Dev 补全；接口一律以锁定版本源码为准，禁止凭印象写）

## 1. 总体分层

```
τ²-bench Orchestrator（任务调度 + User Simulator + 官方 Evaluator）
        │  统一 Agent 接口
        ├── agents/baseline   → τ²-bench 原生 LLMAgent
        ├── agents/enhanced   → 原生 Agent + 算法增强（B）
        └── agents/dsh        → DSH Runtime 适配层（C/D）
                    │
                    ├── MCP Client ── Retail MCP Server ── Retail Tools / DB
                    ├── Context / Skills / Policy Guard
                    └── Trace 事件
```

## 2. 模块边界（待 M0 确认）

| 模块 | 职责 | 不负责 |
|---|---|---|
| Orchestrator | 用户交互、任务级调度、结束判定 | 不做客服轮次内的推理 |
| Agent Adapter | 把 Orchestrator 的轮次请求转成对应 Runtime 调用 | 不重复执行业务工具 |
| Retail MCP Server | 暴露零售业务工具，绑定当前任务的唯一 DB 状态 | 不做权限与政策判定 |
| Verifier | 结果/过程/质量三层独立评估 | 不改官方 Reward |

## 3. 关键约束

- 每个评测任务独立 Session 与业务数据库状态，禁止跨任务读写。
- 工具调用必须只执行一次：Orchestrator 与 DSH 不得重复执行同一业务工具。
- 过程轨迹必须完整记录（工具名、参数、回执、耗时），不能只留最终回复。

## 4. 待 M0 填充

- τ²-bench 版本与 CLI 真实参数（M0-1 已产 `docs/M0-UPSTREAM.md`）
- 自定义 Agent 注册机制（`src/tau2/agent`）的确切接口
- DSH Python SDK 的会话/工具/hook 接口
- ~~Trace schema 字段表~~ → 见 §5（M0-4 设计稿 v1，2026-11-24）

---

# 5. Trace Schema（M0-4 设计稿 v1）

> 状态：**待 PM / Reviewer 复核**，复核通过后照此实现并对齐单测。
> 上游依据：`upstream/tau2-bench` @ `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`（2026-11-20），下文 `file:line` 均指该版本。
> 本 schema 只做记录与离线复算，不替换官方 `RewardInfo`（`src/tau2/data_model/simulation.py:796`）。

## 5.1 目标与非目标

| 目标 | 验收对应 |
|---|---|
| 支撑 M1-3 三档离线复算（Tier① DB/动作重放、Tier② judge verdict 缓存比对、Tier③ re-judge 翻转率） | M0-4 ⑨ |
| 按角色（agent / user simulator / judge）记 token 与 cost，可汇总到 run 与配置 | M0-4 ⑥ |
| judge 调用级记账（官方 reward_info 不含 judge 调用信息） | M0-4 ⑦、D-1 |
| 每份 trace 带 run 级 `trace_sha256`；每个断言 verdict 带 `assertion_index` 与断言文本 sha256 | M0-4 ⑩、PM 口径 |
| 缺字段时校验**必须报错**（不是补默认值） | M0-4 ⑪ |

非目标：不记录 Agent 内部推理链/系统提示全文；不替代官方 evaluator；不对缺失值做任何估算。

## 5.2 文件布局

```
experiments/<exp-id>/
├── trace.jsonl        # 实验产物
└── frozen.json        # 跑前冻结 + 收尾摘要（两阶段，见 §5.6）
```

`trace.jsonl`：UTF-8 JSON Lines，一行一条记录。第 1 行**必须是** `run_meta`，其余按事件发生顺序追加。

## 5.3 run 级 `trace_sha256`（按 PM 口径）

规范化算法 `hash_spec = "sha256-canonical-lines-v1"`：

1. 读入全部行，逐行 `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`；
2. 计算前**递归删除所有名为 `trace_sha256` 的键**（当前仅 `run_meta.trace_sha256` 一处，避免自指）；
3. **行序不重排**（按文件原始顺序，即事件顺序）；
4. 用 `"\n"` 连接各规范化行，**末尾不加换行**，UTF-8 编码；
5. `sha256(...).hexdigest()`，64 位小写 hex；
6. 该值同时写入 `trace.jsonl` 第 1 行 `run_meta.trace_sha256` 与 `frozen.json` 的 `finish.trace_sha256`，二者必须相等（校验规则 V2）。

不做 record 级 hash。将来若要加，字段名用 `record_sha256`（同样排除自身），**不得复用 `trace_sha256` 这个名字**。

## 5.4 记录类型总览

| `record_kind` | 每条 trace 数量 | 用途 | 关键字段 |
|---|---|---|---|
| `run_meta` | 恰好 1（第 1 行） | run 身份与全局配置 | run_id、upstream_commit、task_ids、trace_sha256、frozen_sha256 |
| `message` | 每条 simulation N 条（= 上游 trajectory 长度） | 对话与工具回执 | task_id、trial、turn_idx、role、actor、tool_calls、usage |
| `judge_call` | 每个 judge 调用 1 条 | judge 调用级记账 | purpose、provider/model/revision、prompt_sha256、tokens、cost |
| `assertion_eval` | 每条 nl_assertion 1 条 | Tier② 缓存键载体 | task_id、trial、assertion_index、assertion_text_sha256、met、prompt_sha256、judge |
| `db_snapshot` | 每条 simulation 1 条（收尾） | Tier① DB 重放 | task_id、trial、db_sha256、db、upstream_db_hash |
| `reward` | 每条 simulation 1 条 | 官方评估结果原样落盘 | reward、reward_basis、db_check、action_checks、nl_assertions 计数 |
| `error` | 0..N | 基础设施/任务/评估异常分开统计 | kind、task_id、message、retryable |
| `run_end` | 恰好 1（最后一行） | run 汇总与收尾 | tokens_by_role、cost_by_role、n_simulations、n_errors |

所有记录公共字段：`record_kind`（string，必填）、`run_id`（string，必填）。任务级记录另带 `task_id`（string，必填；上游 `Task.id` 在 retail 为 str，统一 `str()`）与 `trial`（integer，必填，**0 基**，与上游 `batch.py:954` 的 `for trial in range(config.num_trials)` 及 `SimulationRun.trial` 对齐；展示层才 +1）。

## 5.5 字段表

### 5.5.1 `run_meta`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | 固定 `"run_meta"` |
| `schema_version` | string | 是 | 本版 `"m0-4/1"`；不兼容变更才升大版本 |
| `hash_spec` | string | 是 | 固定 `"sha256-canonical-lines-v1"` |
| `run_id` | string | 是 | 全局唯一；建议 `YYYYMMDDTHHMMSSZ-<exp_id>-<8hex>` |
| `exp_id` | string | 是 | 与 `configs/` 的实验配置 id 一致 |
| `group` | string | 是 | `A` / `B` / `C` / `D`；dry-run 填 `"dry-run"` |
| `mode` | string | 是 | `"experiment"` \| `"dry-run"`；dry-run **不得**进入任何指标/报告 |
| `data_source` | string | 是 | `"upstream"` \| `"synthetic_fixture"`；dry-run 用后者 |
| `created_at` | string | 是 | ISO-8601 UTC，带 `Z` |
| `upstream_commit` | string | 是 | 40 位 hex，须与 `frozen.json.frozen.upstream.commit` 一致 |
| `upstream_version` | string | 是 | 如 `"2.0.0"`（`tau2 --version` / pyproject） |
| `task_split` | string | 是 | 如 `smoke` / `dev` / `test`（划分由 Evaluator 定） |
| `task_ids` | string[] | 是 | 本次 run 的任务 ID 列表（有序，去重） |
| `seed` | integer \| null | 是 | run 级随机种子；null 表示未设，**不得**事后填 |
| `num_trials` | integer | 是 | ≥1；每任务 trial 数 |
| `max_steps` | integer | 是 | 上游 `--max-steps` 实际生效值 |
| `trace_sha256` | string | 是 | 见 §5.3；校验时先剔除自身再重算 |
| `frozen_sha256` | string | 是 | `frozen.json` 中 `frozen` 块的规范化 sha256（算法：canonical JSON 后 sha256，同 §5.3 第 1 步） |

### 5.5.2 `message`

来源：上游 `SimulationRun.get_messages()`（`simulation.py:1083`；half-duplex 即 `orchestrator.get_trajectory()` `orchestrator.py:956`，**不含 system prompt**）。

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"message"` |
| `task_id` | string | 是 | 上游 `Task.id` |
| `trial` | integer | 是 | 0 基 |
| `turn_idx` | integer | 是 | 0 基，上游 `get_trajectory()` 赋的 `turn_idx`；同一 (task_id, trial) 内唯一且连续 |
| `role` | string | 是 | `"user"` \| `"assistant"` \| `"tool"` |
| `actor` | string | 是 | `"agent"` \| `"user_simulator"` \| `"environment"`；tool 消息一律 `environment` |
| `content` | string \| null | 是 | 上游 content；tool 消息可为空，assistant 纯 tool_call 时可为 null |
| `tool_calls` | object[] \| null | 是 | 每项 `{id, name, arguments, requestor}`（`message.py:61`）；无则 null |
| `tool_call_id` | string \| null | 是 | 仅 tool 消息：对应 `ToolCall.id`；其余 null |
| `tool_error` | boolean \| null | 是 | 仅 tool 消息：上游 `ToolMessage.error`；其余 null（N/A） |
| `execution_status` | string \| null | 是 | 仅 tool 消息：`"executed"` \| `"rejected"`（`message.py:554`）；其余 null |
| `usage` | object \| null | 是 | `{input_tokens:int|null, output_tokens:int|null, cached_input_tokens:int|null}`；provider 未返回的键填 null，**不估算**；无 usage 的 role 填 null |
| `usage_raw` | object \| null | 否 | 上游 provider 原始 usage dict，原样保留供审计 |
| `generation_time_seconds` | number \| null | 是 | 上游同名字段；未采集 null |
| `timestamp` | string \| null | 是 | 上游 message timestamp；缺失 null |
| `cost_usd` | number \| null | 是 | 该消息 cost；有 agent/user cost 才有值；缺价目表记 null |
| `price_table_version` | string \| null | 是 | `cost_usd` 非 null 时**必须**非 null，且与 `frozen.json` 价格表版本一致 |

### 5.5.3 `judge_call`

来源：上游 `NLAssertionsEvaluator`（`src/tau2/evaluator/evaluator_nl_assertions.py:12`）内部调用；官方 `RewardInfo` **不落** judge token/调用信息，故由我们包一层 LLM client 记账（D-1 硬依赖）。

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"judge_call"` |
| `task_id` | string | 是 | |
| `trial` | integer | 是 | 0 基 |
| `call_id` | string | 是 | 本 run 内唯一；`assertion_eval.call_id` 引用它 |
| `purpose` | string | 是 | `"nl_assertions"`（首批）；扩展用途另加枚举值 |
| `provider` | string | 是 | 如 `deepseek` |
| `model` | string | 是 | 模型 id |
| `revision` | string | 是 | 模型/服务版本标识；拿不到填 `"unknown"`，**不得**编造 |
| `temperature` | number \| null | 是 | 与 `reasoning_effort` 二者**至少一个非 null**，按实际入参 |
| `reasoning_effort` | string \| null | 是 | 同上 |
| `prompt_sha256` | string | 是 | 组装后发给 judge 的**完整 prompt**（system+user）规范化 sha256 |
| `input_tokens` | integer \| null | 是 | provider 返回才有；否则 null（N/A） |
| `output_tokens` | integer \| null | 是 | 同上 |
| `cached_input_tokens` | integer \| null | 是 | 同上 |
| `cost_usd` | number \| null | 是 | 由 tokens × 价格表算出；价格缺失 null |
| `price_table_version` | string \| null | 是 | `cost_usd` 非 null 时必填 |
| `latency_ms` | integer \| null | 是 | 未采集 null |
| `provider_request_id` | string \| null | 否 | 有则记，便于对账 |
| `response_sha256` | string \| null | 是 | judge 原始响应体 sha256；解析失败也要记（用于 Tier③ 比对） |

### 5.5.4 `assertion_eval`

每题 1–4 条（retail 实测：114 题中仅 40 题有 nl_assertions；分布 0 条 74 / 1 条 25 / 2 条 10 / 3 条 4 / 4 条 1）。对应上游 `NLAssertionCheck`（`simulation.py:382`）逐条展开。

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"assertion_eval"` |
| `task_id` | string | 是 | |
| `trial` | integer | 是 | 0 基 |
| `assertion_index` | integer | 是 | **0 基**，`task.evaluation_criteria.nl_assertions` 列表下标；**必填，缺失即校验失败** |
| `assertion_text` | string | 是 | 断言原文（用于审计与重复检测；retail 数据为公开任务定义，不含答案泄漏） |
| `assertion_text_sha256` | string | 是 | `assertion_text` UTF-8 的直接 sha256（不规范化，避免空白差异被吞） |
| `met` | boolean | 是 | 上游 `NLAssertionCheck.met`；**不允许 null** |
| `justification` | string | 是 | 上游 `judge` 给出的理由；缺失填空串 `""`（上游类型为 str） |
| `judge` | object | 是 | 三元组 `{provider, model, revision}`，须与对应 `judge_call` 完全一致 |
| `prompt_sha256` | string | 是 | 与对应 `judge_call.prompt_sha256` 一致（同题多断言共享同一次调用） |
| `call_id` | string | 是 | 对应 `judge_call.call_id`（Tier② 定位原始响应） |
| `verdict_source` | string | 是 | `"judge"`（在线新判）\| `"cache"`（M1-3 Tier② 复用缓存 replay） |

> 一题多条断言时：上游 `evaluate_nl_assertions` 只发一次 judge 调用，按 `expectedOutcome` 文本映射回结果；若 judge 返回数量/文本与输入不符，**不猜**——写 `error(kind="judge_missing_assertion")`，缺失的断言不出 `assertion_eval` 记录（校验 V8 检查条数不符即报错）。

### 5.5.5 `db_snapshot`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"db_snapshot"` |
| `task_id` | string | 是 | |
| `trial` | integer | 是 | 0 基 |
| `phase` | string | 是 | `"final"`（首批只记终态） |
| `db_sha256` | string | 是 | 规范化 DB 的 sha256，算法 `db-canon-v1`：dict 键排序、浮点四舍五入 6 位、对象列表按 canonical JSON 字符串排序；与上游 `get_dict_hash` 口径**不同**，故另记 `upstream_db_hash` |
| `db` | object | 是 | 规范化后的终态 DB 全量（Tier① 重放依据） |
| `db_normalization` | string | 是 | 固定 `"db-canon-v1"` |
| `upstream_db_hash` | string \| null | 是 | 上游 `Environment.get_db_hash()` 原值（`environment.py:275` → `utils.py:36`）；取不到 null |

### 5.5.6 `reward`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"reward"` |
| `task_id` | string | 是 | |
| `trial` | integer | 是 | 0 基 |
| `reward` | number | 是 | 官方 `RewardInfo.reward`，原样 |
| `reward_basis` | string[] | 是 | 如 `["DB", "NL_ASSERTION"]` |
| `reward_breakdown` | object \| null | 是 | `{reward_type: value}` 原样 |
| `db_check` | object \| null | 是 | `{db_match: bool, db_reward: number}` |
| `action_checks` | object[] \| null | 是 | `{action, action_match, action_reward, tool_type}` |
| `env_assertions` | object[] \| null | 是 | `{env_assertion, met, reward}` |
| `nl_assertion_count` | integer | 是 | 该题判定数；与 `assertion_eval` 条数交叉校验（V8） |
| `termination_reason` | string | 是 | 上游 `SimulationRun.termination_reason` |
| `duration_seconds` | number | 是 | 上游 `SimulationRun.duration` |
| `agent_cost_usd` | number \| null | 是 | 上游同名字段 |
| `user_cost_usd` | number \| null | 是 | 上游同名字段 |
| `agent_usage` | object \| null | 是 | 上游 `SessionUsage` 原样 |
| `seed` | integer \| null | 是 | 该 simulation 的 seed |

### 5.5.7 `error`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"error"` |
| `kind` | string | 是 | `"infrastructure_error"` \| `"agent_error"` \| `"simulation_error"` \| `"judge_missing_assertion"` \| `"schema_error"`，分别统计 |
| `task_id` | string \| null | 是 | run 级错误 null |
| `trial` | integer \| null | 是 | |
| `message` | string | 是 | 原始错误文本（**不得**含密钥） |
| `retryable` | boolean \| null | 是 | 未知 null |
| `at` | string | 是 | ISO-8601 UTC |

### 5.5.8 `run_end`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"run_end"` |
| `finished_at` | string | 是 | ISO-8601 UTC |
| `n_simulations` | integer | 是 | 期望 = len(task_ids) × num_trials |
| `n_errors` | integer | 是 | `error` 记录总数 |
| `tokens_by_role` | object | 是 | `{agent: {input_tokens, output_tokens, cached_input_tokens} \| null, user_simulator: ... \| null, judge: ... \| null}`；**不可测的角色整体 null（N/A），不填 0** |
| `cost_by_role_usd` | object | 是 | `{agent, user_simulator, judge}`；同上，不可测 null |
| `cost_total_usd` | number \| null | 是 | 三项皆非 null 才求和，否则 null |
| `price_table_version` | string | 是 | 与 frozen 一致 |

## 5.6 `frozen.json`（两阶段，不可变校验）

```jsonc
{
  "schema_version": "m0-4/1",
  "frozen": {                       // 阶段一（跑前）写入后不可再改
    "run_id": "...",
    "exp_id": "...", "group": "A", "mode": "experiment",
    "created_at": "...Z",
    "upstream": { "repo": "...", "commit": "768f3d8...", "version": "2.0.0",
                  "clone_date": "...", "dirty": false },
    "code":     { "project_commit": "...", "project_dirty": false },
    "agent":    { "implementation": "llm_agent", "provider": "...", "model": "...",
                  "revision": "...", "temperature": 0.0, "reasoning_effort": null,
                  "prompt_sha256": "...", "is_upstream_default": true,
                  "patch_sha256": null },
    "user_simulator": { /* 同 agent 结构，implementation="user_simulator" */ },
    "judges": { "nl_assertions": { "provider": "...", "model": "...", "revision": "...",
                  "temperature": null, "reasoning_effort": "medium",
                  "prompt_sha256": "...", "is_upstream_default": true,
                  "source": "runtime_override",          // ADR-0008；非文件 patch
                  "upstream_original": {"model": "...", "args": {}},
                  "applied_at": ["tau2.config.DEFAULT_LLM_NL_ASSERTIONS", "..."],
                  "api_key_source": "env:OPENAI_API_KEY", "api_key_present": true,
                  "file_patch": null,
                  "code_commit": "...", "patch_sha256": null } },
    "tasks":    { "split": "smoke", "task_ids": ["3","46"], "n": 2,
                  "task_ids_sha256": "...", "tasks_sha256": "..." },
    "seed": 0, "num_trials": 1, "max_steps": 100,
    "budget":   { "currency": "USD", "max_total_usd": 5.0, "approved_by": "user" },
    "pricing":  { "version": "2026-11-24", "file_sha256": "...", "effective_date": "..." }
  },
  "frozen_sha256": "<canonical(frozen) 的 sha256>",
  "finish": {                       // 阶段二（收尾）写入；null 表示 run 未正常收尾
    "finished_at": "...Z",
    "trace_sha256": "<与 trace 第 1 行一致>",
    "verdicts_sha256": "<缓存 verdict 文件 sha256>",   // M0-4 ⑧；无缓存 null
    "n_records": 0,
    "n_errors": 0
  }
}
```

- 阶段一：写 `frozen` + `frozen_sha256`，`finish=null`；`frozen_sha256` 即 PM 要的「不能事后改动」凭证，由 `run_meta.frozen_sha256` 交叉校验（V2）。
- 阶段二：只填 `finish`；`frozen` 块与 `frozen_sha256` 不动。
- `max_total_usd` 由用户批准额度决定，**不参与**自动扣费判断，仅记录。

## 5.7 M1-3 Tier② 缓存键（可直接从 `assertion_eval` 记录构造）

```
key_payload = {
  "run_id":             <assertion_eval.run_id>,
  "task_id":            <assertion_eval.task_id>,
  "trial":              <assertion_eval.trial>,
  "assertion_index":    <assertion_eval.assertion_index>,
  "assertion_text_sha256": <...>,        // 防文本漂移的附加守卫
  "judge":              {"provider","model","revision"},
  "prompt_sha256":      <assertion_eval.prompt_sha256>
}
cache_key = sha256(canonical_json(key_payload))   // 键排序、无空格、UTF-8
```

- **不需要 join**：7 个来源字段全部落在同一条 `assertion_eval` 记录上（PM 口径 3）。
- `run_id` 保证 run 作用域；`trace_sha256` 是更强的 run 身份，M1-3 比对时若两条 trace 的 `trace_sha256` 不同即视为不同 run，即使 `run_id` 相同也判不一致（防改 id）。
- 缺任一项 → 校验失败（V7），**禁止**用空值拼键；无缓存 → `cache_missing`，不得算 0 差异。
- 同一题 1–4 条断言共享一次 judge 调用，因此 `prompt_sha256` 相同而 `assertion_index` 不同，键仍唯一。

## 5.8 缺失值语义（统一口径，实现必须照此）

| 情形 | 写法 | 禁止 |
|---|---|---|
| 字段必填且真实存在 | 实际值 | — |
| 上游/provider 未返回（如 judge token） | `null`，并在文档/指标口径里标 N/A | 填 0、按 token 估算 |
| 未采集（未插桩） | `null` | 事后补造 |
| 不适用（如 user 消息无 tool_error） | `null` | 填 `false` |
| 价格表无该模型 | `cost_usd=null`，`price_table_version` 照记 | 用平均价代替 |

## 5.9 校验规则（`validate_trace`，每条缺/错都必须非零退出）

| # | 规则 | 违反时 |
|---|---|---|
| V1 | 第 1 行是 `run_meta`，最后 1 行是 `run_end`，各恰好 1 条 | `schema_error` |
| V2 | 重算 `trace_sha256`（剔除自身）== `run_meta.trace_sha256` == `frozen.finish.trace_sha256`；`run_meta.frozen_sha256` == 重算 `canonical(frozen)` | 报错 |
| V3 | 必填字段缺失或类型错（按 §5.5 表） | 报错并列出字段路径 |
| V4 | 每条 `message` 的 `(task_id, trial, turn_idx)` 唯一且连续 0..N-1 | 报错 |
| V5 | 每条 `assertion_eval` 的 `assertion_index` ∈ `[0, nl_assertion_count)` 且同 `(task_id,trial)` 内不重复 | 报错 |
| V6 | 每条 `assertion_eval` 的 `call_id` 在 `judge_call` 中存在，且 `judge`/`prompt_sha256` 与该 call 一致 | 报错 |
| V7 | 缓存键 7 字段齐全（§5.7） | 报错，不允许拼半键 |
| V8 | 同 `(task_id,trial)` 的 `assertion_eval` 条数 == `reward.nl_assertion_count` == 该题 `len(nl_assertions)` | 报错 |
| V9 | `cost_usd != null` ⇒ `price_table_version != null` 且与 frozen 一致 | 报错 |
| V10 | dry-run（`mode="dry-run"`）不得含 `data_source="upstream"` 的任务结果 | 报错 |

## 5.10 证据计划（M0-4 ⑪）

- 正例：`tests/fixtures/dry_run/trace.jsonl`（由合成 `SimulationRun` 生成，2 条 message + 1 条 assertion_eval，含 `assertion_index` 与 `trace_sha256`），`validate_trace` 退出 0 并打印 `OK: 1 run, N records`。
- 反例：同一 fixture 删掉 `assertion_index` 后 `validate_trace` 退出非 0，打印 `E-V5: assertion_eval[0] missing assertion_index`。
- 两条命令与输出贴进 `docs/TASKS.md`（PM 维护）与 REVIEW 回复。

## 5.11 入口选择（M0-4 ④，ADR-0007）

选 **包装脚本 + 直调 `run_simulation`**，不选「`tau2 run` 再读 `results.json`」：

1. `results.json`（`simulation.py:1230` `Results`）只保留 `SimulationRun` 的公开字段，judge 调用/token 与断言级 verdict 需要我们包 LLM client 才能拿到，读 results.json 会丢（`RewardInfo` 无 judge 字段）；
2. 入口为 `src/tau2/runner/simulation.py:20` `run_simulation(orchestrator, ...)`，无 registry/config 依赖，直接调用可拿到 `SimulationRun` 与 trace 事件；
3. 自定义 agent 注册另走包装脚本（`scripts/run_tau2.py`：import agents→`registry.register_agent_factory`→`tau2.cli.main()`），不改上游；`--workers>0` 会起独立 worker 进程（`cli.py:174`、`batch.py:1072`），M3 前锁单进程；
4. 替代方案「解析 results.json + 另开 judge 调用」被否：会二次调用 judge，成本翻倍且与官方判定不一致，违反「不重复执行/不替换官方评分」。

## 6. judge 运行时覆盖（M0-3b ⑧，ADR-0008）

为什么不打文件 patch：`ensure_locked()` 要求上游工作树干净（ADR-0006），「patch 登记后豁免脏树」会自己削掉门禁。上游调用点允许纯运行时替换：`src/tau2/evaluator/evaluator_nl_assertions.py:3` 按值导入常量，但 `:118`/`:121` 是调用时查模块全局，所以覆盖模块属性即生效（`tau2.config` 同名常量同步改）。

| 关注点 | 取值 |
|---|---|
| 实现 | `src/retail_lab/judge.py`：`apply_judge_override()` / `require_judge_override()` / `judge_record()` / `judge_calls()` / `install_generate_hook()` / `reset_for_tests()` |
| 生效位置（5 处） | `tau2.config.DEFAULT_LLM_NL_ASSERTIONS(_ARGS)`、`tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS(_ARGS)`、`tau2.evaluator.evaluator_nl_assertions.generate`（包装） |
| 生效值 | `anthropic/zai.glm-5`、`api_base=http://127.0.0.1:8787`、`temperature=0.0`；env `RETAIL_LAB_JUDGE_MODEL`/`_BASE_URL` 可覆盖 |
| 网关协议 | 8787 是 **Anthropic Messages** 协议：`POST /v1/messages` 200、`/v1/chat/completions` 404 ⇒ 必须 `anthropic/` 前缀（2026-11-24 实测） |
| 上游默认 | `gpt-5.4-mini-2026-03-17` + `{"reasoning_effort": "low"}`（`config.py:49-50`）⇒ `is_upstream_default=false` |
| 密钥 | 依次读 `RETAIL_LAB_JUDGE_API_KEY` / `KARE_GATEWAY_KEY` / `RETAIL_LAB_JUDGE_API_KEY_FILE`，导出到 `ANTHROPIC_API_KEY`；记录只写 `api_key_source` 与布尔 |
| generate 包装 | 剥 ```json 围栏（上游 `evaluator_nl_assertions.py:123` 直接 `json.loads`）＋逐次记账（`response_model`/tokens/`upstream_cost_usd`/`fence_stripped`）；幂等且可卸载 |
| 入口 | `scripts/run_tau2.py` 在 `tau2.cli.main()` 之前调用，并 `require_judge_override()` 兜底（未覆盖即失败） |
| 门禁失败退出码 | `run_tau2.py` 返回 2（与 `check_upstream.py` 一致） |

`frozen.json` 的 judge 块直接嵌 `judge_record()`（字段见 §5.6），`file_patch` 恒为 `null`。`configs/patches/0001-judge-glm5.patch` 只留档，不 apply。
