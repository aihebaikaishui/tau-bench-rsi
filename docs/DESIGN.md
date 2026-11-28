# DESIGN — 系统架构与技术方案

> 状态：骨架（M0-7 由 Dev 补全；接口一律以锁定版本源码为准，禁止凭印象写）

## 1. 总体分层

> 状态：M0-7 定稿（2026-11-24）。上游依据：`upstream/tau2-bench` @ `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`，下文 `file:line` 均指该版本；仓库内路径指本项目。

```
┌──────────────────────── 上游运行层（不改一行） ────────────────────────┐
│ tau2.runner.build.build_text_orchestrator    src/tau2/runner/build.py:570
│   ├── build_environment   build.py:55   →  Environment + 任务 DB/政策
│   ├── build_agent         build.py:100  →  按 registry 名字造 Adapter
│   └── build_user          build.py:180  →  官方 User Simulator
│ Orchestrator.step()                src/tau2/orchestrator/orchestrator.py:840
│   └── _execute_tool_calls()        orchestrator.py:327（唯一执行点，调用点 :931）
│ Environment.make_tool_call()       src/tau2/environment/environment.py:158
│ tau2.evaluator.evaluate_simulation src/tau2/evaluator/evaluator.py:89（官方 Reward）
└────────────────────────────────────────────────────────────────────────┘
                              │ 统一 Agent 接口（HalfDuplexAgent）
                              │ src/tau2/agent/base_agent.py:52
        ┌─────────────────────┼──────────────────────┐
        ▼                     ▼                      ▼
┌───────────────┐   ┌──────────────────┐   ┌──────────────────────────┐
│ A 组 baseline │   │ B 组 enhanced    │   │ C/D 组 DSH Adapter       │
│ 原生 LLMAgent │   │ EnhancedLLMAgent │   │ 【待验证假设：M0-2 未做】│
│ llm_agent.py:54│  │ src/retail_lab/  │   │ 见 §4.2                  │
│               │   │ agents/__init__.py│  │                          │
└───────────────┘   └──────────────────┘   └──────────────────────────┘
                              │ 只产出 AssistantMessage，不执行工具（ADR-0011）
                              ▼
┌──────────────── 本项目记录与复算层（只读上游产物） ────────────────────┐
│ scripts/run_trace.py   in-process 驱动 + 两阶段写 frozen/trace
│   ├── retail_lab.upstream.ensure_locked   scripts/check_upstream.py 门禁
│   ├── retail_lab.judge.apply_judge_override  judge 换模型（运行时覆盖）
│   ├── retail_lab.trace  schema + V1–V14 校验 + run 级 trace_sha256
│   └── retail_lab.artifacts  产物回拷 experiments/
│ scripts/metrics.py → retail_lab.metrics  TSR / pass^k / 过程指标（只读 trace）
└────────────────────────────────────────────────────────────────────────┘
```

三层之间的两条铁律：

1. **上游运行层与记录层之间是单向的**：记录层只读上游对象（`SimulationRun`/`Environment`），从不改写上游状态；唯一允许的「写」是 `retail_lab.judge` 对上游模块全局量的运行时覆盖，且必须在 `frozen.judges` 里留痕（ADR-0008）。
2. **Adapter 与工具之间是单向的**：Adapter 只返回 `AssistantMessage`（可带 `tool_calls`），工具由 Orchestrator 执行（ADR-0011）。

## 2. 模块边界（负责 / 不负责）

| 模块 | 负责 | 不负责（明确排除） | 代码位置 |
|---|---|---|---|
| 上游运行层 Orchestrator | 用户交互、轮次推进、**唯一**的业务工具执行、结束判定 | 不做客服策略推理；不写 trace；不判分 | `src/tau2/orchestrator/orchestrator.py:840` |
| 上游 User Simulator | 扮演用户、按任务脚本施压/退让 | 不代表被测 Agent 决策 | `src/tau2/runner/build.py:180` |
| 上游 Evaluator | 官方 `RewardInfo`（DB / NL / Communicate / Action） | 不做过程指标；不做统计口径 | `src/tau2/evaluator/evaluator.py:89` |
| Agent Adapter（A/B 组） | 把「一条输入消息 + 状态」变成 `AssistantMessage`；持有自己的记忆/检索/技能 | **不执行工具**；不写 DB；不改上游文件；不直接写 trace | `src/retail_lab/agents/__init__.py`、上游 `src/tau2/agent/llm_agent.py:54` |
| DSH Adapter（C/D 组） | 把同一个 `generate_next_message` 转成 DSH Runtime 的会话轮次 | 同上；且**不接管**工具执行循环 | 未实现，见 §4.2 |
| Retail MCP Server | 仅当 C/D 组需要「工具可发现」时，把业务工具以只读/空实现暴露给 Runtime | 不持有任务 DB 真值（真值在 Environment）；不替代 Orchestrator 执行 | 未实现，见 §4.2 |
| trace 记录层 | schema 定义、记录落盘、`validate_trace` 自检、run 级 `trace_sha256` | 不判分、不解释指标、不修改上游消息对象 | `src/retail_lab/trace.py`、`scripts/run_trace.py` |
| 指标层 | 按 M0-5a 口径从 trace 复算 TSR / `pass^k` / 过程指标 | 不改官方 Reward；不重新评判轨迹内容；不读数据集以外的真值 | `src/retail_lab/metrics.py`、`scripts/metrics.py` |
| judge 覆盖层 | 运行时把 NL 断言判分模型/参数换成本项目批准值，并记账 | 不改上游文件、不改判分逻辑、不改 prompt 结构 | `src/retail_lab/judge.py`、`scripts/judge_boot/sitecustomize.py` |
| 上游锁定门禁 | 断言 HEAD == 锁定 commit、工作树干净 | 不做版本升级、不自动 stash/重置 | `src/retail_lab/upstream.py` |
| 产物归档 | 把上游 `data/simulations/<run>` 回拷到 `experiments/` | 不筛结果、不改 results.json | `src/retail_lab/artifacts.py` |
| 数据划分 | 维护本仓库冻结划分 `data/splits/retail50/*.json` 与 sha 校验 | 不改上游 `data/tau2/**` 数据集 | `data/splits/retail50/` |

## 3. Adapter 接口签名（以锁定版本源码为准）

### 3.1 必须实现的接口

上游基类 `HalfDuplexAgent`（`src/tau2/agent/base_agent.py:52`）要求两个方法：

```python
# 构造：tools / domain_policy 由上游注入
def __init__(self, tools: list[Tool], domain_policy: str): ...   # base_agent.py:70

# 初始化状态
def get_init_state(
    self, message_history: Optional[list[Message]] = None
) -> AgentStateType: ...                                        # llm_agent.py:94

# 单步：输入一条 UserMessage/ToolMessage，返回一条 AssistantMessage + 新状态
def generate_next_message(
    self, message: ValidAgentInputMessage, state: AgentStateType
) -> tuple[AssistantMessage, AgentStateType]: ...                # llm_agent.py:115
```

- `stop()` 是可选钩子，默认空实现（`base_agent.py:75`），本项目不依赖它。
- 返回的 `AssistantMessage` 必须通过上游 `message.validate()`（`src/tau2/data_model/message.py:284`）：至少有 `content` 或 `tool_calls` 之一；上游约定两者不同时出现（`src/tau2/agent/AGENTS.md:37`，代码层面无硬校验）。

### 3.2 注册签名

```python
# 上游注册表：同名重复注册会 raise ValueError
registry.register_agent_factory(
    factory: Callable, name: str, task_filter=None, metadata=None
)                                                              # src/tau2/registry.py:112

# 工厂调用形式（build_agent 以关键字传参）
factory(tools=..., domain_policy=..., llm=..., llm_args=..., task=..., ...)
                                                               # src/tau2/runner/build.py:100,166
```

- `--agent` 的 `choices` 在 argparse 构造时就求值（`src/tau2/cli.py:79-83`）⇒ 自定义 Agent **必须在** `tau2.cli.main()` 之前注册；本项目唯一入口 `scripts/run_tau2.py` 就是为此存在（`src/retail_lab/agents/__init__.py` 文档串）。
- 本项目 B 组实现：`create_enhanced_agent(tools, domain_policy, **kwargs)`，注册名 `enhanced`（`src/retail_lab/agents/__init__.py`）。
- **trace 入口的注册前置（B/C/D 前置）**：`scripts/run_trace.py` 用自建 argparse，不经 `tau2.cli` 的 `choices`；但 `build_text_orchestrator()` 最终走 `src/tau2/runner/build.py:136` 的 `registry.get_agent_factory(agent_name)`，未注册的名字在 `:137-141` 直接 `raise ValueError("Agent '…' has no factory registered")`，**没有**静默回退到 `llm_agent`。因此接 B/C/D 前必须在 `scripts/run_trace.py:1037` 调 `build_text_orchestrator(...)` **之前**执行一次幂等的 `retail_lab.agents.register_all()`；A 组用上游 `llm_agent` 不需要，当前实现也尚未调用。judge 覆盖同理，必须在 `tau2` 侧全局生效。

### 3.3 Adapter 不变量（写代码时必须守）

| 不变量 | 依据 | 违反后果 |
|---|---|---|
| Agent **不执行**工具，只返回 `tool_calls` | `orchestrator.py:931` 统一调 `_execute_tool_calls`；`environment.py:158` 只管单次调用 | 同一业务工具被跑两次，DB 双写、断言与成本全错 |
| 一条消息内 `content` 与 `tool_calls` 不同时出现 | `src/tau2/agent/AGENTS.md:37` | 上游部分路径只读 `content`，工具被静默丢弃 |
| 每个任务独立 `Environment`（独立 DB 状态） | `build_environment` 逐任务构造 `build.py:55` | 跨任务串数据，Reward 失效（AGENTS.md §7 禁止） |
| Adapter 不直接写 trace | 记录层在 `run_trace.py` 统一落盘 | 并发写导致 `trace_sha256` 对不上（曾发生 E-V2） |
| 多进程 worker 内的 judge 也必须被覆盖 | `src/tau2/runner/controller.py:375-389` `_spawn_worker` 起独立进程 | 父进程 glm-5、子进程上游默认模型（M0-3b B1） |

## 4. 关键约束与待验证假设

### 4.1 关键约束（已由代码与运行验证）

- 每个评测任务独立 Session 与业务数据库状态，禁止跨任务读写。
- 工具调用只执行一次，Orchestrator 是唯一执行点（§3.3 第一条）。
- 过程轨迹必须完整落盘并可离线复算：trace 只由 `scripts/run_trace.py` 产出（DESIGN §5.11）；`--benchmark` 多 worker 路径不产 trace。
- 上游零改动：`ensure_locked()` 在有未提交改动时直接拒绝运行（`src/retail_lab/upstream.py`，退出码 2）；judge 换模型走运行时覆盖（ADR-0008），子进程靠 `scripts/judge_boot/sitecustomize.py` 继承，失败即 `os._exit(78)`。

### 4.2 DSH 部分：**待验证假设**（M0-2 未完成，不得当作事实）

以下为设计意图，尚无任何代码或运行证据；写 M1/M2 方案时必须重新核实 DSH 的会话、工具与 hook 接口：

| 假设 | 当前状态 | 验证方式（M1-1 前） |
|---|---|---|
| DSH Runtime 能作为「纯决策器」接入 `generate_next_message`，不自行执行工具 | 待验证 | 读 DSH 会话 API，跑一条只含 `tool_calls` 的轮次看是否越权执行 |
| 需要 Retail MCP Server 才能让 Runtime 看到工具清单 | 待验证 | 若 Runtime 支持在 prompt 内声明工具则不引入 MCP |
| DSH 的 hook 能覆盖 judge 调用与成本记账 | 待验证 | 与 `retail_lab.judge.install_generate_hook()` 对拍 |
| `--workers>0` 时 DSH 的进程内状态（MCP 连接、hook）可跨进程继承 | 已知风险 | 目前只用 in-process `run_trace.py`；多 worker 需另行设计 |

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
| `message` | 每个有 `messages` 的 simulation N 条（= 上游 trajectory 长度，含 `evaluated=false` 的提前终止轨迹；infra-error 的 `messages=[]` 故 0 条） | 对话与工具回执 | task_id、trial、turn_idx、role、actor、tool_calls、usage |
| `judge_call` | 每个 judge 调用 1 条 | judge 调用级记账 | purpose、provider/model/revision、prompt_sha256、tokens、cost |
| `assertion_eval` | 每条 nl_assertion 1 条 | Tier② 缓存键载体 | task_id、trial、assertion_index、assertion_text_sha256、met、prompt_sha256、judge |
| `db_snapshot` | 每条非 infra-error simulation 1 条（收尾） | Tier① DB 重放 | task_id、trial、db_sha256、db、upstream_db_hash |
| `reward` | 每个**有 `RewardInfo` 的** simulation 恰 1 条（含未进入评估的 0.0，见 §5.5.6 `evaluated`）；仅 infra-error trial 不出 reward，改出 `error(kind="infrastructure_error")` | 官方评估结果原样落盘 | evaluated、reward、reward_basis、db_check、action_checks、communicate_checks、nl_assertions 计数 |
| `error` | 0..N | 基础设施/任务/评估异常分开统计 | kind（含 `infrastructure_error` / `judge_missing_assertion`）、task_id、trial、message、retryable |
| `run_end` | 恰好 1（最后一行） | run 汇总与收尾 | tokens_by_role、cost_by_role、n_simulations、n_scored、n_infra_error、n_errors |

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
| `group` | string | 是 | 实验组 `A` / `B` / `C` / `D`（等价的里程碑写法 `M1`–`M4` 亦接受，`docs/EXPERIMENTS.md` 的 M1-1 命令用 `M1`）；dry-run 填 `"dry-run"`；成本标定填 `"calibration"`（**不进任何指标/报告**） |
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

来源：上游 `SimulationRun.get_messages()`（`simulation.py:1192`；half-duplex 即 `orchestrator.get_trajectory()` `orchestrator.py:956`，**不含 system prompt**）。`simulation.py:1083` 是 `SimulationRun` 类本身，不是该方法。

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
| `execution_status` | string \| null | 是 | 仅 tool 消息：`"executed"` \| `"rejected"`（`message.py:567`）；其余 null |
| `usage` | object \| null | 是 | `{input_tokens:int|null, output_tokens:int|null, cached_input_tokens:int|null}`；provider 未返回的键填 null，**不估算**；无 usage 的 role 填 null。`cached_input_tokens` 来自 `message.raw_data["usage"]["prompt_tokens_details"]["cached_tokens"]`（上游 `llm_utils.py:161-168` 只回 `prompt_tokens`/`completion_tokens`，不派生就恒 null） |
| `usage_raw` | object \| null | 否 | `message.raw_data["usage"]` 原样保留供审计（`message.raw_data` 是 `response.to_dict()`，见 `llm_utils.py:758`） |
| `generation_time_seconds` | number \| null | 是 | 上游同名字段；未采集 null |
| `timestamp` | string \| null | 是 | 上游 message timestamp；缺失 null |
| `cost_usd` | number \| null | 是 | **自算**：`tokens × frozen.json.pricing` 价目表，**不用**上游 `message.cost_usd`（来源不同源、失败静默 0.0，`llm_utils.py:154-155` `except: return 0.0`）；缺 tokens 或价目缺该模型 ⇒ null，**不填 0** |
| `upstream_cost_usd` | number \| null | 是 | 上游 `message.cost` 原值，**只做对账**，不作为指标来源；0.0 与 null 都必须原样保留（区分「真 0」与「取不到」） |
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
| `cached_input_tokens` | integer \| null | 是 | 同 `input_tokens`；上游 `llm_utils.py:161-168` 不派生，需从 `raw_data["usage"]` 取 `cached_tokens` |
| `cost_usd` | number \| null | 是 | **自算**：`(input_tokens, output_tokens, cached_input_tokens) × frozen.json.pricing`；缺任一 token 或价目 ⇒ null（不估算、不填 0） |
| `upstream_cost_usd` | number \| null | 是 | `judge_calls()[i].upstream_cost_usd`（上游 litellm `reply.cost`）原值，只做对账；litellm 失败时为 `0.0` 或 null，如实保留 |
| `price_table_version` | string \| null | 是 | `cost_usd` 非 null 时必填 |
| `latency_ms` | integer \| null | 是 | 未采集 null |
| `provider_request_id` | string \| null | 否 | 有则记，便于对账 |
| `response_sha256` | string \| null | 是 | judge 原始响应体 sha256；解析失败也要记（用于 Tier③ 比对） |

### 5.5.4 `assertion_eval`

每题 1–4 条（retail 实测：114 题中仅 40 题有 nl_assertions；分布 0 条 74 / 1 条 25 / 2 条 10 / 3 条 4 / 4 条 1）。对应上游 `NLAssertionCheck`（`simulation.py:382`）逐条展开。

> 另有 §5.4 公共字段 `record_kind` / `run_id`（`_COMMON` 统一要求、V7 检查非空），下表不再重复列。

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

> 一题多条断言时：上游 `evaluate_nl_assertions` 只发**一次** judge 调用，且**不校验**回显条数与文本（`evaluator_nl_assertions.py:139-147` 原样打包 `result_data["results"]`）。因此：
>
> - **位置映射**：`results[i] ↔ task.evaluation_criteria.nl_assertions[i]`（条数相等时），不按 `expectedOutcome` 文本匹配、不去空白、不去重——上游没有这个行为，我们也不假装有。
> - `assertion_text` 一律取**任务原文** `nl_assertions[i]`，不取 judge 回显（回显可能改写措辞）。
> - 条数不等时：能按位置对齐的前 `min(n, m)` 条照常出 `assertion_eval`，缺失的下标写入 `error(kind="judge_missing_assertion", missing_assertion_indices=[...])`；**不得**猜测补位。
> - 校验 V8 的例外口径：`n(assertion_eval) + n(missing_assertion_indices) == len(nl_assertions)`。

### 5.5.5 `db_snapshot`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"db_snapshot"` |
| `task_id` | string | 是 | |
| `trial` | integer | 是 | 0 基 |
| `phase` | string | 是 | `"final"`（首批只记终态）。**infra-error trial 不出 `db_snapshot`**（`controller.py:61-78 make_infra_failure_sim` 没跑环境，没有可信 DB 态；与 `message` 为空一致） |
| `db_sha256` | string | 是 | 规范化 DB 的 sha256，算法 `db-canon-v1`（与 M1-3 同一套口径）：dict 键排序、浮点 `round(x, 6)`、对象列表按 canonical JSON 字符串排序后逐项输出；与上游 `get_dict_hash` 口径**不同**，故另记 `upstream_db_hash` |
| `db` | object | 是 | 规范化后的终态 DB 全量（Tier① 重放依据） |
| `db_normalization` | string | 是 | 固定 `"db-canon-v1"` |
| `upstream_db_hash` | string \| null | 是 | 上游 `Environment.get_db_hash()` 原值（`environment.py:275` → `utils.py:36`）；取不到 null |

### 5.5.6 `reward`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"reward"` |
| `task_id` | string | 是 | |
| `trial` | integer | 是 | 0 基 |
| `evaluated` | boolean | 是 | **派生**：`termination_reason ∈ {"agent_stop","user_stop"}`（上游 `evaluator.py:123-125` 只对这两种终止真正评分；其余返回 `reward=0.0, reward_basis=null`）。`evaluated` 只决定 **V8 是否校验**，**不**决定 TSR 分母（TSR ≡ `pass_hat_1`，只剔 infra，见 §5.5.8） |
| `reward` | number | 是 | 官方 `RewardInfo.reward`，原样（未评估的 trial 上游就是 `0.0`，照记不丢） |
| `reward_basis` | string[] \| null | 是 | 如 `["DB", "NL_ASSERTION"]`；未评估的 trial 上游为 null，原样 |
| `reward_breakdown` | object \| null | 是 | `{reward_type: value}` 原样 |
| `db_check` | object \| null | 是 | `{db_match: bool, db_reward: number}` |
| `action_checks` | object[] \| null | 是 | `{action, action_match, action_reward, tool_type}` |
| `communicate_checks` | object[] \| null | 是 | 上游 `RewardInfo.communicate_checks`，原样；无则 null（M0-5a 要数 null 条数） |
| `env_assertions` | object[] \| null | 是 | `{env_assertion, met, reward}` |
| `nl_assertion_count` | integer | 是 | **派生字段**（上游 `RewardInfo` 无此名）：= `len(task.evaluation_criteria.nl_assertions or [])`，供 V8 交叉校验 |
| `termination_reason` | string | 是 | 上游 `SimulationRun.termination_reason` |
| `duration_seconds` | number | 是 | 上游 `SimulationRun.duration` |
| `agent_cost_usd` | number \| null | 是 | **自算**（agent 消息 tokens × frozen 价目）；缺 tokens/价目 null |
| `user_cost_usd` | number \| null | 是 | **自算**（user 消息 tokens × frozen 价目）；同上 |
| `upstream_agent_cost_usd` | number \| null | 是 | 上游 `SimulationRun.agent_cost` 原值，只做对账 |
| `upstream_user_cost_usd` | number \| null | 是 | 上游 `SimulationRun.user_cost` 原值，只做对账 |
| `agent_usage` | object \| null | 是 | 上游 `SessionUsage` 原样 |
| `seed` | integer \| null | 是 | 该 simulation 的 seed |

> 三种终止要分清（上游 `TerminationReason` 枚举，`simulation.py:1070-1080`）：
> 1. **真正评估**：`agent_stop` / `user_stop` → `evaluated=true`，有 db/action/nl 断言结果，进 V8；
> 2. **有 reward 但未评估**：`max_steps` / `timeout` / `too_many_errors` / `agent_error` / `user_error` / `context_window_exceeded` / `unexpected_error` → 上游 `evaluator.py:123-131` 返回 `reward=0.0`、`reward_basis=null`、`messages` 仍在；**照出 `reward` 记录**（`evaluated=false`），不进 V8，但**仍计入 TSR 分母**（模型放弃 = 任务失败，`docs/EXPERIMENTS.md:53`；上游 `agent_metrics.py:136-145` 只过滤 `INFRASTRUCTURE_ERROR`）；
> 3. **infra-error**：`controller.py:61-78 make_infra_failure_sim` 造 `reward_info=None`、`messages=[]` → **不出 `reward`**，只出 `error(kind="infrastructure_error")`，**唯一**被 TSR 分母剔除的一类。
>
> 例：50 题各 1 trial，5 题 `max_steps`(reward=0.0)、其余成功 → TSR = 45/50 = 90%，不是 45/45。
>
> V11 保证每个 `(task_id, trial)` 恰有一条 `reward` 或一条 `infrastructure_error`。

### 5.5.7 `error`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"error"` |
| `kind` | string | 是 | `"infrastructure_error"` \| `"agent_error"` \| `"simulation_error"` \| `"judge_missing_assertion"` \| `"schema_error"`，分别统计。`infrastructure_error` 由 `termination_reason` 映射：`SimulationRun.termination_reason ∈ {"infrastructure_error", "INFRASTRUCTURE_ERROR"}` → 该 kind |
| `termination_reason` | string \| null | 是 | `infrastructure_error` 时存上游原值（映射依据，便于复核）；其他 kind 可为 null |
| `missing_assertion_indices` | integer[] \| null | 是 | 仅 `judge_missing_assertion`：judge 回显条数少于任务断言数时缺失的下标（0 基）；其他 kind null |
| `task_id` | string \| null | 是 | run 级错误 null |
| `trial` | integer \| null | 是 | |
| `message` | string | 是 | 原始错误文本（**不得**含密钥） |
| `retryable` | boolean \| null | 是 | 未知 null |
| `at` | string | 是 | ISO-8601 UTC |

> V11（每个 `(task_id, trial)` 恰一条 `reward` 或一条 `infrastructure_error`）是 M0-5a TSR 分母的唯一依据：`n_scored = #reward`（**含** `evaluated=false` 的 0.0）、`n_not_evaluated = #reward(evaluated=false)`（诊断用）、`n_infra_error = #infrastructure_error`，三者关系为 `n_scored + n_infra_error == n_simulations` 且 `n_not_evaluated ⊆ n_scored`。**`n_scored` 是参与汇总的 trial 池（只剔 infra），TSR 按任务 macro 计算**（逐任务 `success_count / 该任务有效 trials` 再对在场任务取算术平均 = 官方 `pass_hat_1`，`agent_metrics.py:240-244`），**不是 pooled 成功率**；各任务有效 trials 不等时两者不同，报告只认 macro。

### 5.5.8 `run_end`

| 字段 | 类型 | 必填 | 缺失值 / 约束语义 |
|---|---|---|---|
| `record_kind` | string | 是 | `"run_end"` |
| `finished_at` | string | 是 | ISO-8601 UTC |
| `n_simulations` | integer | 是 | 期望 = len(task_ids) × num_trials |
| `n_scored` | integer | 是 | = `#reward`（**含** max_steps 等 `evaluated=false` 的 0.0）；这是**参与汇总的 trial 池**（只剔 infra），TSR 按任务 macro 计算，见 §5.5.6 |
| `n_not_evaluated` | integer | 是 | = `#reward(evaluated=false)`，**仅诊断**，不参与 TSR 分母 |
| `n_infra_error` | integer | 是 | = `#error(kind="infrastructure_error")`；`n_scored + n_infra_error == n_simulations`（V11） |
| `n_errors` | integer | 是 | `error` 记录总数（含非 infra 错误，含 `judge_missing_assertion`） |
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
                  "commit_committed_at": "...", "dirty": false },
    "code":     { "project_commit": "...", "project_dirty": false,
                  "project_status_sha256": "...",
                  "project_status_excluded": ["experiments/**"],
                  "project_status_n": 0 },
    "agent":    { "implementation": "enhanced", "provider": "anthropic", "model": "anthropic/zai.glm-5",
                  "revision": "unknown", "temperature": null, "reasoning_effort": null,
                  "prompt_sha256": "<sha256 或 'N/A：非上游 agent 实现（<impl>）'>",
                  "prompt_sha256_scope": "上游 agent system prompt（domain policy + 固定指令）",
                  "is_upstream_default": false,
                  "upstream_original": { "implementation": "llm_agent", "model": "gpt-4.1-2025-04-14" },
                  "patch_sha256": null },
    "user_simulator": { /* 同 agent 结构；prompt_sha256 = 模板文件 sha256，
                           prompt_sha256_by_task = 每个 task 指令 sha256，
                           prompt_sha256_files = {user_simulator.py, guidelines.py} 文件 sha256，见下 */ },
    "judges": { "nl_assertions": <judge_record() 原样，见下> },
    "tasks":    { "split": "smoke", "task_ids": ["3","46"], "n": 2,
                  "task_ids_sha256": "...", "tasks_sha256": "..." },
    "seed": 0, "num_trials": 1, "max_steps": 200,
    "run":      { "argv": ["scripts/run_trace.py", "--exp-id", "..."],
                  "command": "python scripts/run_trace.py ...", "cwd": "...", "python": "3.12.4" },
    "budget":   { "approved_by": "user", "approved_at": "<ISO8601 或 null>",
                  "scope": "<按 group/exp_id 推导，或 --budget-scope 显式传>",
                  "cap_amount": 20.0, "cap_currency": "CNY", "cap_usd": 2.76,
                  "fx": { "version": "2026-11-24.1", "file_sha256": "...", "as_of": "2026-11-24",
                          "fx_cny_per_usd": 7.25, "source": "..." } },
    "pricing":  { "version": "2026-11-24", "file_sha256": "...", "effective_date": "..." }
  },
  "frozen_sha256": "<canonical(frozen) 的 sha256>",
  "finish": {                       // 阶段二（收尾）写入；null 表示 run 未正常收尾
    "finished_at": "...Z",
    "trace_sha256": "<与 trace 第 1 行一致>",
    "verdicts_sha256": "<缓存 verdict 文件 sha256>",   // M0-4 ⑧；无缓存 null
    "n_records": 0,
    "n_scored": 0,
    "n_not_evaluated": 0,
    "n_infra_error": 0,
    "n_errors": 0
  }
}
```

- 阶段一：写 `frozen` + `frozen_sha256`，`finish=null`；`frozen_sha256` 即 PM 要的「不能事后改动」凭证，由 `run_meta.frozen_sha256` 交叉校验（V2）。
- 阶段二：只填 `finish`；`frozen` 块与 `frozen_sha256` 不动。
- `budget` 由用户批准额度决定，**不参与**自动扣费判断，仅记录：`approved_by` / `approved_at` / `scope`（三者都由当次 run 配置传入：`--budget-approved-by` / `--budget-approved-at` / `--budget-scope`，未传 `scope` 时按 `group + exp_id` 推导，**不写死 M0 口径**）、`cap_amount` + `cap_currency`、折算 `cap_usd`、以及 `fx` 子块（`version`/`file_sha256`/`as_of`/`fx_cny_per_usd`/`source`）。上限**不由脚本常量决定**：必须通过 run 配置传入 `--budget-cap-cny`，未传时如实记 `null`；汇率只从 `configs/fx.yaml` 读（当前 `version=2026-11-24.1`、`fx_cny_per_usd=7.25`、`as_of=2026-11-24`），与 `docs/EXPERIMENTS.md` 的 ¥ 口径同一汇率，改汇率升 version、不回溯改已冻结的 frozen。
- `run.argv` / `run.command` / `run.cwd` / `run.python`：把实际调用参数逐字落进 frozen（M1-0 第 6 条），每条证据可原样重放，不依赖文档里的命令模板。`command` **必须可原样执行**：由 `shlex.join(["python", *argv])` 生成，也就是永远包含解释器与脚本路径 `argv[0]`（M1-0 复核 MAJOR：早前实现丢过 `argv[0]`，`command` 会退化成 `python --exp-id …`）。argv 里不含密钥（key 只经环境变量传入）。
- **agent 采样参数（M1-0 ②，2026-11-25）**：`--agent-temperature` / `--agent-reasoning-effort` 是唯一覆盖入口，不传 = 不注入，沿用上游 `DEFAULT_LLM_ARGS_AGENT = {"temperature": 0.0}`（`upstream/tau2-bench/src/tau2/config.py:34`）。注入链：`scripts/run_trace.py:_agent_llm_args` → `TextRunConfig.llm_args_agent` → 上游 `LLMAgent` 原样透传 `generate()`（`upstream/tau2-bench/src/tau2/agent/llm_agent.py:143`），`reasoning_effort` 由 `utils/llm_utils.py:535` 处理。显式传参即参与 `is_upstream_default` 比较（`_args_are_default`），不会出现「用了非默认参数却记默认」。
- **执行拓扑（M1-2 ①）**：本入口固定单进程串行，`frozen.run.workers = 0`、`run.execution = "in-process sequential"` 显式落盘；没有多进程 worker，所以 judge 调用级记账不会丢（§5.11）。
- **预算硬上限（M1-2 ④）**：`--budget-cap-cny` 不再只写进 frozen。每完成一条 simulation 用 `costs_by_role` 结算 CNY，超过上限立刻停止（不开始下一条），trace 照常 seal 并过 `validate_trace`，同时在产物目录写 `BUDGET_EXCEEDED.txt`、进程返回 3。最坏超支上界 = 单条 simulation 的成本，不是整批。
- **跨组聚合预算闸门（复核 51-2，2026-11-28）**：单组 `--budget-cap-cny` 只管本次 run，多组同批跑时没有跨组上限（M2-6 LOO 两组 frozen cap 合计 $8.47 > 批的 $7.6，靠人工盯才没超）。新增 `--batch-plan <YAML/JSON>`：`{batch_id, total_cap_usd, groups: {组名: cap_usd}}`，可选 `ledger_path`（默认同目录 `<plan 文件名>.ledger.json`）。**启动前**校验：各组分项 cap 之和 ≤ `total_cap_usd`、本次 run 折算 cap ≤ 本组 cap、当前组在 plan 内、台账已花 < 总 cap；任一不满足 `exit 2`，且在创建 run 产物目录之前退出。**运行中**每完成一条 simulation 用同一 `costs_by_role` 结算，`台账已花 + 本次已花` 超总 cap 即停：写 `BUDGET_EXCEEDED.txt`（注明批次累计口径）、trace 照常 seal 并过校验、返回 3。frozen 在 `budget.batch` 记 `batch_id` / `total_cap_usd` / `per_group_caps` / `sum_group_caps_usd` / `current_group` / `current_group_cap_usd` / `prior_spent_usd` / `remaining_total_cap_usd` / `ledger_path` / `check`。台账按 `run_id` 幂等追加（同 run_id 重写不重复计），run 结束（含中止）写实际花费；不传 `--batch-plan` 时行为与之前完全一致，聚合闸门不改变单组语义。
- **openai/* 网关路由的客户端参数（M1-6 A1，2026-11-26）**：`_gateway_args(model, api_base)` 按角色规整 base——`openai/*` 必须以 `/v1` 结尾（LiteLLM 拼 `/chat/completions`），`anthropic/*` 不能带 `/v1`（LiteLLM 拼 `/v1/messages`）；同一个 run 里 user=GLM-5、agent=K3 共用 `--api-base` 也各自正确。`openai/*` 另加显式 `allowed_openai_params=["reasoning_effort"]`，不加 `drop_params`（它会静默删掉 effort）。鉴权**不进 llm_args**：`_ensure_openai_route_key` 只认 `KARE_GATEWAY_KEY`，导出为 `OPENAI_API_KEY`；不回退 stale `OPENAI_API_KEY`/judge key，值缺失或仍是 `[secret:...]` 占位符时在写 frozen 前 fail-closed（复现 8787 401 事故路径）。返回值/日志只记变量名。零成本干跑（litellm 1.82.6 + 本地假服务器）已验证：请求 `POST /v1/chat/completions`、Bearer 用的是 KARE 口令、body `model=global.moonshotai.kimi-k3`、`reasoning_effort=none`、无 `temperature`/`drop_params`。未给 `--api-base` 时同样 fail-closed（否则 LiteLLM 会静默回退公网 `api.openai.com` 并携带网关口令）；生效 base 记进 frozen 的 `agent.api_base` / `user_simulator.api_base`，key 来源只记变量名（`run.gateway_key_source`）。
- **网关每次调用的 wire 证据（ADR-0016，2026-11-26）**：`run_trace` 用 `_GatewayHeaderCapture` 同时包装 `litellm.completion` 与 `tau2.utils.llm_utils.completion`（上游 `llm_utils.py:15` 是 `from litellm import completion` 按值导入，只 patch 前者挂不到真实调用；单进程串行，run 内安装、run 结束逐个恢复），把响应头里的 `x-kare-model` / `x-kare-reasoning-effort` / `x-kare-wire-sha256` / `x-kare-stripped-params` 按调用顺序取出；`message` 记录按 actor 的模型名消费对应调用，落到 `gateway` 字段（无头为 `null`，不臆造）。judge 的 `generate` 返回的是上游 `AssistantMessage`（LiteLLM 响应头在构造消息时已丢），所以 `judge._record_call` 通过 `judge.set_gateway_lookup()` 读取捕获器记录的「最近一次调用的头」（run_trace 在 install 后注入、uninstall 前清空），落在 `judge_call.gateway`；judge 在 `run_simulation` 的评估阶段发生、顺序在会话之后，主循环按 `len(judge_calls)` 从 message 池尾部剔除，避免与同模型（GLM-5）的 user 消息错配。**消费条件**：只有带 `usage` 的真实模型消息才消费 gateway——任务开场 user 消息是静态注入、没有模型调用，不能抢走 agent 的头（否则 A/B 组 agent/user 同为 GLM-5 时整段错位；Reviewer m01235）。这样 `x-kare-wire-sha256` 来自 run_trace 链路本身，而不是直连 HTTP 探针；`gateway` 只含网关回显的哈希/枚举，不含 thinking 正文与密钥。**Anthropic 非流式补丁（2026-11-26，Reviewer m01569）**：LiteLLM 的 Anthropic 分支只在 `_hidden_params["additional_headers"]` 里放改名后的头，不写 `_response_headers`；capture 额外包装 `AnthropicConfig.transform_response`，从 `raw_response.headers` 把原名头补回，覆盖 user_simulator/judge 的 `/v1/messages` 链路；agent 的 `/v1/chat/completions` 链路不变。三条真实本地 HTTP 集成测试分别覆盖 agent/user/judge。**MINOR 收口（2026-11-26）**：补头改为按 `GATEWAY_HEADER_KEYS` allowlist 合并（保留已有的限流/追踪头，不再只在全空时写）；`uninstall()` 同时恢复 `AnthropicConfig.transform_response`，install→uninstall→install 不嵌套；judge 端到端测试走真实 HTTP + `AssistantMessage` + `last_gateway`。
- **region / max_tokens 证据（ADR-0016）**：`frozen.agent` / `frozen.user_simulator` 新增 `region`、`region_source`、`max_tokens`、`max_tokens_source`。region 由 `_gateway_region()` 在启动时读网关 `/health`（零成本、2s 超时；失败记 `null` + `region_source`，不阻塞 run）；`max_tokens` 由 `--agent-max-tokens` / `--user-max-tokens` 显式传入并同时写进 `llm_args`（不传则如实记 `provider_default`，不补 0、不猜值）。`judges.nl_assertions` 由 `build_frozen` 复制后补 `region` / `region_source` / `max_tokens`（judge 目前不传 `max_tokens`，记 `provider_default`）。
- **结构化输出探针（M1-6 验收④，ADR-0016）**：`src/retail_lab/gateway_probe.py` 构造 `response_format={"type":"json_schema",...}` 请求并校验返回 JSON（`status`/`task_id`/`confidence`）；`scripts/probe_structured_output.py` 只认 `KARE_GATEWAY_KEY`、fail-closed、不打印密钥，产物含请求 sha256、`x-kare-wire-sha256`、usage 与解析结果。单测用本地假网关验证 `response_format` 真的进了请求体且响应可校验（$0、不联网）；真实探针是付费动作，须单独批准。
- **judge 两个哈希的时序与旁证（ADR-0014，2026-11-25）**：`judges.nl_assertions.prompt_sha256` 与 `finish.verdicts_sha256` 在冻结阶段就是 `null`——前者由 `judge_record()` 取「第一次 judge 调用」的 system prompt 摘要，而 frozen 在首次调用前写出；后者按 §5.5.1 只有「复用已有 verdict 缓存」才有缓存文件身份，无缓存时 `null` 是正确值，不是缺陷。已验收的 run 不重跑、不改 frozen/trace，改用旁证 `experiments/<id>/judge_evidence.json`（`scripts/derive_judge_evidence.py` 生成）：① `judge_template.prompt_sha256_expected_value` = system-only 摘要，零成本捕获锁定上游 `evaluator_nl_assertions.py` 构造的 messages 复算，即 frozen 本应记录的值；② `prompt_reconstruction` 对每次 `judge_call` 用 trace 轨迹 + 断言原文重建完整 prompt，摘要必须等于 trace 记录的 `prompt_sha256`（M1-2：48/48 命中，证明模板与轨迹重建可信）；③ `verdicts.canonical_sha256` = 判定内容索引，不是缓存文件身份。
- **verdicts 规范化 hash（ADR-0014）**：`retail_lab.trace.verdicts_sha256()` 只取判定事实 `task_id/trial/assertion_index/assertion_text_sha256/met/verdict_source/prompt_sha256/judge{provider,model,revision}`，排除 `justification`（措辞不同不代表判定不同）与 `call_id`/`run_id`（编号不同不代表判定不同）；排序 `(task_id 数值, trial, assertion_index)`，每行 canonical JSON，`\n` 连接后末尾补一个 `\n` 再 sha256。与 `finish.verdicts_sha256`（缓存文件身份）是两个量，M1-3 的「缓存复算 0 差异 / judge 翻转率」比这个。
- `is_upstream_default` 的唯一语义（Chief m02075 裁决，**agent / user_simulator / judge 三处同名同义**）：「该角色的实现、模型与参数是否**全部**沿用上游默认」。本项目 agent 换成 `enhanced` + `anthropic/zai.glm-5`、user simulator 换模型、judge 只换模型，三者都是 `false`；每个角色另带 `upstream_original` 记上游默认值（agent/user 由 `tau2/config.py:30-35` 的 `DEFAULT_LLM_AGENT`/`DEFAULT_LLM_USER` 给出，judge 见 §6）。已入库的两份标定 `frozen.json` 是不可变证据，不按新语义改写，差异由 Evaluator 在 `EXPERIMENTS.md` 加更正注记。
- `code.project_dirty` 只覆盖**代码/文档**，`git status --porcelain` 时排除 `experiments/**`（实验产物不入库，见 ADR-0009）；同时记 `project_status_sha256`（排除后的排序行文本）与 `project_status_n`，用于区分「只是未跟踪文档」与「跑了未提交代码」。
- `upstream.commit_committed_at` 是上游 HEAD 的**提交时间**（旧名 `clone_date` 有歧义，已改名）。
- `prompt_sha256` 不再留裸 `null`：agent 在冻结时按上游 `llm_agent.py:89-92` 的 `SYSTEM_PROMPT.format(domain_policy=…, agent_instruction=AGENT_INSTRUCTION)` 采集真实 sha256；**仅当 `agent.implementation` 是上游 `llm_agent` 时才采**，B/C/D 组换实现后写 `"N/A：非上游 agent 实现（<impl>）"`（把上游 prompt 的 hash 挂到别的实现上会误导核对）；user simulator 的 prompt 由任务指令插值生成（上游 `user_simulator.py:29 SYSTEM_PROMPT` + `:40 build_user_system_prompt`），run 级无唯一值，**按两段记**：`prompt_sha256` = 模板文件 `upstream/tau2-bench/src/tau2/user/user_simulator.py` 的 sha256，`prompt_sha256_by_task` = `{task_id: sha256(canonical(task.user_scenario.instructions))}`，另有 `prompt_sha256_files` 并列记 `upstream/tau2-bench/src/tau2/user/{user_simulator.py,guidelines.py}` 的文件 sha256（prompt 同时引用 guidelines，单 hash 模板会漏检它）；任一段取不到时写 `"N/A：<原因>"`，不留裸 `null`、不编造。
- `pricing` 是**唯一**成本来源：所有 `cost_usd` 由 tokens × 该表算出（§5.5.2/§5.5.3/§5.5.6），上游自报值另存 `upstream_cost_usd` 只做对账（评审 MAJOR-1）。`pricing.file_sha256` 必须指向 `configs/pricing.yaml` 的实际内容，V9 用它核对 `price_table_version`。
- **启动前价目 fail-closed（ADR-0015）**：`enforce_pricing_coverage()` 校验三个角色的实际模型（去掉 LiteLLM provider 前缀）必须与 `roles.<role>.model` 一致，且该模型在 `models` 中有 `input_per_1m`/`output_per_1m`，否则 `SystemExit`——不允许「实际 K3、按 GLM-5 单价记账」这类静默错价；检查发生在创建 `experiments/<id>/` 与写 `frozen.json` 之前。Kimi K3 / K3.1 Pro Highspeed 的官方 Global CRIS 单价与 cache 单价已入表，`roles` 已对齐 M1-6/V2（agent=K3、user/judge=GLM-5，换角色须同步改并升 version，否则拒跑）；成本公式已接入缓存分账（ADR-0017）：`cached_input_tokens` 按模型的 `cache_read_per_1m` 计价，`input − cached` 按 `input_per_1m`，输出按 `output_per_1m`；模型没有 cache 单价时 cached 退回 input 全价（上界，不静默当 0）。
- `judges.nl_assertions` **必须原样嵌 `retail_lab.judge.judge_record()`**（不做字段展平、不重命名、不补默认值）。实际输出形状（`src/retail_lab/judge.py`）：

```jsonc
{ "purpose": "nl_assertions", "source": "runtime_override",
  "is_upstream_default": false, "provider": "anthropic",
  "model": "anthropic/zai.glm-5", "revision": "unknown",
  "args": { "reasoning_effort": "low", "api_base": "http://127.0.0.1:8787" },
  "upstream_original": { "model": "gpt-5.4-mini-2026-03-17",
                         "args": { "reasoning_effort": "low" } },
  "applied_at": ["tau2.config.DEFAULT_LLM_NL_ASSERTIONS", "...5 处..."],
  "api_key_source": "env:KARE_GATEWAY_KEY", "api_key_present": true,
  "code_commit": "<40 hex>", "applied_at_utc": "...Z",
  "prompt_sha256": "<首次调用的 system prompt sha256；未调用为 null>",
  "file_patch": null }
```

  判分参数在 `args` 里**嵌套**记录（不设扁平 `temperature`/`reasoning_effort`），因为实际入参就是 `**args` 展开传给 `generate()`；`upstream_original.args.reasoning_effort="low"` 才是上游默认值。V9/§5.7 只需 `provider`/`model`/`revision`/`prompt_sha256` 四键。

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
- **run 身份**：Tier② replay 时以 `trace_sha256`（run 级）为准；`run_id` 可人为复用，`trace_sha256` 不同即判「不是同一 run」，缓存不得跨 run 复用（评审 MINOR）。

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
| V2 | 重算 `trace_sha256`（剔除自身）== `run_meta.trace_sha256`；若传了 `frozen`：`frozen.finish.trace_sha256` 与 `frozen_sha256` 也须一致。**`finish=null`（run 未收尾）时跳过 finish 侧比对**——两阶段写入中间态本来就还没有 finish，这是有意为之，不是漏检 | 报错 |
| V3 | 必填字段缺失或类型错（按 §5.5 表） | 报错并列出字段路径 |
| V3′ | **优先级**：`assertion_eval` 缺 `assertion_index` 一律报 `E-V3`；V5 只在字段存在但越界/重复时报（评审 MINOR 口径冲突） | 报 `E-V3` |
| V4 | 每条 `message` 的 `(task_id, trial, turn_idx)` 唯一且连续 0..N-1 | 报错 |
| V5 | 每条 `assertion_eval` 的 `assertion_index` ∈ `[0, nl_assertion_count)` 且同 `(task_id,trial)` 内不重复 | 报错 |
| V6 | 每条 `assertion_eval` 的 `call_id` 在 `judge_call` 中存在，且 `judge`/`prompt_sha256` 与该 call 一致 | 报错 |
| V7 | 缓存键 7 字段齐全（§5.7） | 报错，不允许拼半键 |
| V8 | **只对「实际进入评估」的 trial**（有 `reward` 且 `evaluated=true`，即 `termination_reason ∈ {"agent_stop","user_stop"}`）：`n(assertion_eval) + n(missing_assertion_indices) == len(nl_assertions)`；**无** `nl_assertions` 的题（74/114）允许 0 条且不要求 `missing`。`evaluated=false` 的 trial（max_steps/timeout/too_many_errors/…）不跑 V8——它们由 V11 管，否则只要有断言就必报错（评审 MAJOR-2 会从后门回来） | 报错 |
| V9 | `cost_usd != null` ⇒ `price_table_version != null` 且与 frozen 一致 | 报错 |
| V10 | dry-run（`mode="dry-run"`）的 `run_meta.data_source` 必须是 `"synthetic_fixture"`（`data_source` 只在 `run_meta`，不逐条比对——原稿「不得含 upstream 任务结果」不可实现） | 报错 |
| V11 | **集合语义**：期望集合 = `task_ids × range(num_trials)`，实际集合 = `reward` 的 `(task_id,trial)` ∪ `infrastructure_error` 的 `(task_id,trial)`，两者必须**完全相等**（缺 key / 多 key / 串 run / task_id 拼错都报错，不能只比总数）；每个 key 恰一条 `reward`（无论 `evaluated` 真假）或一条 `error(kind="infrastructure_error")`（互斥，不得两者都有/都无）；`run_end.n_scored == #reward`、`n_not_evaluated == #reward(evaluated=false)`、`n_infra_error == #infrastructure_error`，且 `n_scored + n_infra_error == len(task_ids) × num_trials` | 报错 |
| V12 | 同一 `(task_id, trial)` 内 `tool_call_id` 唯一；同一 `tool_call_id` 的 tool 消息恰好 1 条；`message.tool_calls[].id` 与对应 tool 消息的 `tool_call_id` 一一配对（悬空/重复都报错） | 报错 |
| V13 | 结算对账：`reward.agent_cost_usd`/`user_cost_usd` 若非 null，必须等于同题 `message` 记录按 role 汇总的 `cost_usd` 之和（±1e-9）；`run_end.cost_total_usd` 同理 | 报错 |
| V14 | `judge_call.temperature` 与 `reasoning_effort` **至少一个非 null**（两者全 null 说明采样参数未知，M1-3 缓存键与复现失效） | 报 `E-V14` |

**V3 附带枚举校验**：`run_meta.group` ∈ {`A`,`B`,`C`,`D`,`M1`–`M4`,`dry-run`,`calibration`}、`mode` ∈ {`experiment`,`dry-run`}、`data_source` ∈ {`upstream`,`synthetic_fixture`}、`message.role` ∈ {`user`,`assistant`,`tool`}、`message.actor` ∈ {`agent`,`user_simulator`,`environment`}、`assertion_eval.verdict_source` ∈ {`judge`,`cache`}、`error.kind` ∈ {`infrastructure_error`,`agent_error`,`simulation_error`,`judge_missing_assertion`,`schema_error`}。拼错枚举值会让 V11/V9 静默漏算（评审 MINOR）。

## 5.10 证据计划（M0-4 ⑪）

- 正例 A：`tests/fixtures/dry_run/trace.jsonl`（合成 scored trial：2 条 message + 1 条 assertion_eval + 1 条 reward，含 `assertion_index` 与 `trace_sha256`），`validate_trace` 退出 0 并打印 `OK: 1 run, N records`。
- 正例 B（评审 MAJOR-2）：合成 infra-error trial 的 fixture（1 条 `error(kind="infrastructure_error")`，**无** `reward`），`validate_trace` 退出 0，`run_end.n_scored=0 / n_infra_error=1`。
- 反例 1（缺 index）：正例 A 删掉 `assertion_index` → 退出非 0，打印 `E-V3: assertion_eval[0] missing assertion_index`（按 V3′ 优先级，不是 E-V5）。
- 反例 2（V8 例外）：`n(assertion_eval)=1`、`len(nl_assertions)=2` 且 `missing_assertion_indices=[1]` 时**通过**；若 `missing_assertion_indices` 为空则报 `E-V8`。
- 反例 3（V11）：同一 `(task_id, trial)` 同时出现 `reward` 与 `infrastructure_error` → 报 `E-V11`。
- 反例 4（V8 范围）：一个 `evaluated=false` 的 trial（`termination_reason="max_steps"`、`reward=0.0`、该题有 nl_assertions、无 `assertion_eval`）必须**通过** V8（由 V11 管）；若 V8 报错说明范围写错了。
- 两条命令与输出贴进 `docs/TASKS.md`（PM 维护）与 REVIEW 回复。

## 5.11 入口选择（M0-4 ④，ADR-0007）

选 **包装脚本 + 直调 `run_simulation`**，不选「`tau2 run` 再读 `results.json`」：

1. `results.json`（`simulation.py:1230` `Results`）只保留 `SimulationRun` 的公开字段，judge 调用/token 与断言级 verdict 需要我们包 LLM client 才能拿到，读 results.json 会丢（`RewardInfo` 无 judge 字段）；
2. 入口为 `src/tau2/runner/simulation.py:20` `run_simulation(orchestrator, ...)`，无 registry/config 依赖，直接调用可拿到 `SimulationRun` 与 trace 事件；
3. 自定义 agent 注册另走包装脚本（`scripts/run_tau2.py`：import agents→`registry.register_agent_factory`→`tau2.cli.main()`），不改上游；`--workers>0` 会起独立 worker 进程（`cli.py:174`、`batch.py:1072`），M3 前锁单进程；
4. 替代方案「解析 results.json + 另开 judge 调用」被否：会二次调用 judge，成本翻倍且与官方判定不一致，违反「不重复执行/不替换官方评分」。

**入口唯一性（评审 MAJOR，2026-11-24 定稿）**

写 trace 的运行**只有一条入口**：`scripts/run_trace.py`（in-process 包装，内部 `run_simulation`），**禁止**用 `tau2 run --benchmark text` 产出 trace。原因：`--benchmark` 强制 `workers>=1`（`cli.py:284-296` → `batch.py:1074-1078` → `controller.py:375-389`），`judge_calls()` 是**进程内**状态（`judge.py:80`），worker 里发生的 judge 调用不会回到父进程 → `judge_call`/`assertion_eval` 整类记录静默为空、`cost_by_role.judge` 只能 null，M0-4 ⑦ 与 M1-3 全坏。sitecustomize 只保证 worker 用对 judge 模型，**不能**把记账传回来。

- `--subset` 解析两处：上游 `data/tau2/task_subsets/<name>.json`（`test` → `retail_50`，Test 全量 50 条）与本仓库冻结划分 `data/splits/retail50/<name>.json`（`test`/`dev`/`regression`/`holdout`/`smoke`，M0-6，`status` 必须 `FROZEN`；`smoke` = 3/46/67/76/99，属 Dev 不属 Test）。
- `run_trace.py` 启动即自校验：`task_ids ⊆ retail_50`（读上游 `upstream/tau2-bench/data/tau2/task_subsets/retail_50.json`；其 sha256 必须等于 `upstream/tau2-bench/data/tau2/benchmarks/text.json` 的 `task_subsets.<domain>.sha256`，该冻结值的上游来源是 `upstream/tau2-bench/src/tau2/task_subsets/store.py:21-25` 的 `SHIPPED_SUBSET_SHA256`（**上游路径，本仓库无此文件**）；不一致即按上游约定「发布新 subset 名」，不得改旧文件）且 `len(task_ids) == 50`（Test）或显式加 `--allow-partial` 跑子集（dev/smoke/成本标定），不符即退出码 2。
- `tau2 run --benchmark text` 只保留两种用途：`--dry-run` 编排冒烟、或不需要 trace 的临时手查；其结果**不得**写入 `experiments/`，`validate_trace` 也不会看到。
- `docs/DEVELOPMENT_PLAN_V2.md` §4.2 的 Test 命令已由 PC-015 改为 `scripts/run_trace.py`，与本节一致。
- 验收（M1-1 首个 text 冒烟后）：`#judge_call` == judge 实际调用次数（与 `judge_calls()` 长度一致）、`cost_by_role.judge` 非 null、`assertion_eval` 条数 == 有断言任务的断言总数。

## 5.12 5 任务成本标定预估（M0-4 前置，**未测**）

正式跑之前先报预估，等 Chief 批。口径：`configs/pricing.yaml` 唯一价目（agent / user_simulator / judge **同模型** `zai.glm-5`，1.00 USD / 1M in、3.20 USD / 1M out，`version: "2026-11-24.1"`）。

单次调用成本 = `tokens_in/1e6*1.00 + tokens_out/1e6*3.20`（`pricing.yaml` 的 `formula.per_call`），角色分开累加，不补 0（`missing_data` 规则）。

**假设（不是实测，取自 Retail 任务形态估计，标定后必须用真实 trace 的 `run_end.cost_by_role` 覆盖）**

| 角色 | 每任务调用数 | 每次 in tokens | 每次 out tokens |
|---|---|---|---|
| agent | 6 | 4,000 | 300 |
| user_simulator | 6 | 1,500 | 120 |
| judge（nl_assertions） | 1.5 | 1,800 | 150 |

**按上表算**

- agent：24,000 in → $0.0240；1,800 out → $0.00576 ⇒ **$0.0298**
- user_simulator：9,000 in → $0.0090；720 out → $0.00230 ⇒ **$0.0113**
- judge：2,700 in → $0.00270；225 out → $0.00072 ⇒ **$0.0034**
- 合计 **≈ $0.0445 / 任务**；5 任务 **≈ $0.22（按 7.2 汇率 ≈ ¥1.6）**

**风险区间**：若真实平均到 20 条消息、agent prompt 涨到 6k（History 线性增长），单任务升到 ≈ $0.10，5 任务 ≈ $0.5（¥3.6）。仍远低于 M0 硬上限 ¥20（≈ $2.8）。

**注意**：这里不含 `llm_agent_gt`/`solo` 等变体、不含重试（`max_retries`）、不含 `communicate_checks` 的 semantic judge（若 M1 打开，judge 调用数会按 assertion 数量再涨，Retail 40/114 题有断言、最多 4 条）。

### 5.12.1 实测锚点（独立复算，仍非 GLM-5 实测调用）

上表是任务形态假设；为把它钉在真实轨迹上，我从上游 shipped results 反推 token（`scripts/cost_anchor.py`，只读文件、不调模型）：

- 数据源：`upstream/tau2-bench/data/tau2/results/final/gpt-4.1-2025-04-14_retail_default_gpt-4.1-2025-04-14_4trials.json`，n=456 simulations（4 trials × 114 tasks），全部 `termination_reason=user_stop`。
- 方法：该文件每条 assistant/user 消息带 `cost`（gpt-4.1 价 in $2e-6、out $8e-6/token），轨迹里没有 usage 字段，所以 out tokens ≈ (content + tool_call arguments 字符数)/4，in tokens = (cost − out×8e-6)/2e-6；再按 `configs/pricing.yaml` 的 GLM-5 价（in $1e-6、out $3.2e-6）重算。分位数用线性插值。
- 单消息：agent in p50 1,668 / p90 4,324，out p50 32 / p90 149；user simulator in p50 757 / p90 1,344，out p50 31 / p90 73。
- 单任务（agent + user simulator，USD）：**p50 0.0334 / mean 0.0350 / p90 0.0533 / max 0.1124**；消息数 p50 26 / p90 34 / max 56，assistant 轮数 p50 12。
- judge 另计：轨迹 content p50 ≈2,700 tokens，judge 只在 40/114 题上跑（最多 4 条断言），摊到全任务 ≈$0.0013。
- 结论：上表 **$0.0445/任务** 属保守估计，实测锚点均值 **≈$0.035/任务**，两者同量级；5 任务 mean ≈$0.18、p90 ≈$0.27、最坏（5×max）≈$0.56，均远低于 M0 上限 ¥20。
- 外推（仅量级参考，M1 规模未批）：50 题 × 4 组 × 3 trials = 600 条 ≈ **$21**（mean），乘 V2 §8.1 的 1.3 安全系数 ≈ **$27**；不含消融与 D 组迭代。
- 误差来源：字符/4 的 token 估计、gpt-4.1 与 GLM-5 的分词差异、user simulator 实际换模型；量级可信，不应当作逐任务精确值。

### 5.12.2 真实标定实测（M0-4 ④，2026-11-24，**M1 预算以此为准**）

上面 5.12.1 是从上游 shipped results 反推的锚点；M0-4 ④ 已经用真实 GLM-5 跑完 5 条 smoke 标定（task 3/46/67/76/99，`max_steps=200`、1 trial、seed=0），实测比锚点**高约 2.7 倍**，M1 规模估算必须用本节数字。

- 产物：`experiments/m0-calib/task3/frozen.json`、`experiments/m0-calib/rest/frozen.json`（trace 按 ADR-0009 不入库），两条 `validate_trace` 均 OK（`trace_sha256=b0bbeb99…` / `45e7d05d…`）。
- 单任务 `cost_total_usd`：sum **0.470354**、mean **0.094071**、p50 **0.1029**、p90 **0.1064**（线性插值，n=5）⇒ 约 **¥0.75/任务**（按 7.25 汇率）。
- 分角色 sum：agent 0.396518（84%）、user_simulator 0.055827（12%）、judge 0.018011（4%）；judge 只在有 `nl_assertions` 的任务上跑（5 条里 4 条命中，task 99 无断言 → 0 次调用）。
- tokens sum：agent 373,512 in / 7,189 out、user 49,136 / 2,091、judge 16,347 / 520，**cached 全 0**（网关不回 prompt cache，故 §5.12 表里假设的 0.10× 缓存折扣在 M0 标定里没有兑现）。
- latency：wall（首末消息时间差）p50 **47.3s**、p90 **55.46s**；单任务 agent 生成时间合计 21–35s。
- 与 5.12.1 的差异来源：① 锚点的 out tokens 用「字符/4」估，偏低；② 锚点假设有 prompt cache；③ GLM-5 实际输出更长（agent 每任务 out 645–2,108 tokens）；④ 上游 gpt-4.1 轨迹的对话轮数分布与本项目 user simulator 不同。
- 结论：**M1 规模估算用 mean $0.094/任务、p90 $0.106**；`scripts/cost_anchor.py` 保留为「不花 API 的粗估工具」，与实测对照使用，**不得**作为预算依据。


## 5.13 Trace v2（M1-7，ADR-0018）

- **形态**：additive sidecar。v1 `trace.jsonl` 与 `frozen.json` 不改；v2 记录写在 `trace_v2.jsonl`，
  `run_meta.schema_version="m1-7/2"`，`validate_trace` 按版本分支（旧 trace 仍走 V1–V14）。
- **七类**：`model_call` / `context` / `tool_event` / `environment` / `verification` /
  `correction` / `evaluation`；字段表见 `trace.py:FIELD_TABLE_V2` 与 `docs/M1-7-TRACE-V2.md`。
- **哈希**：`record_sha256 = sha256(canonical_json(record 去掉 record_sha256))`；
  `evidence_refs=[{record_sha256, record_kind, locator}]`，只允许后向引用（E-V15）。
- **推理正文**：只存 `reasoning_sha256`/`reasoning_chars`；出现 `reasoning`/`thinking` 等正文报 E-V16。
- **覆盖**：每 `task_id×trial` 至少 context/model_call/environment/verification/evaluation，
  全 run 至少 1 条 tool_event（E-V17）；`correction` 无真实事件可缺省。
- **导出**：`scripts/export_trace_v2.py --trace … --frozen … --out …`，只读、拒绝覆盖输入。

## 6. judge 运行时覆盖（M0-3b ⑧，ADR-0008）

为什么不打文件 patch：`ensure_locked()` 要求上游工作树干净（ADR-0006），「patch 登记后豁免脏树」会自己削掉门禁。上游调用点允许纯运行时替换：`src/tau2/evaluator/evaluator_nl_assertions.py:3` 按值导入常量，但 `:118`/`:121` 是调用时查模块全局，所以覆盖模块属性即生效（`tau2.config` 同名常量同步改）。

| 关注点 | 取值 |
|---|---|
| 实现 | `src/retail_lab/judge.py`：`apply_judge_override()` / `require_judge_override()` / `judge_record()` / `judge_calls()` / `install_generate_hook()` / `reset_for_tests()`；`scripts/judge_boot/sitecustomize.py`（子进程引导） |
| 生效位置（5 处） | `tau2.config.DEFAULT_LLM_NL_ASSERTIONS(_ARGS)`、`tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS(_ARGS)`、`tau2.evaluator.evaluator_nl_assertions.generate`（包装） |
| 生效值 | `anthropic/zai.glm-5`、`api_base=http://127.0.0.1:8787`、**args 沿用上游** `{"reasoning_effort": "low"}`；env `RETAIL_LAB_JUDGE_MODEL`/`_BASE_URL`/`_REVISION` 可覆盖 |
| 网关协议 | 8787 是 **Anthropic Messages** 协议：`POST /v1/messages` 200、`/v1/chat/completions` 404 ⇒ 必须 `anthropic/` 前缀（2026-11-24 实测） |
| 上游默认 | `gpt-5.4-mini-2026-03-17` + `{"reasoning_effort": "low"}`（`config.py:49-50`）⇒ `is_upstream_default=false`（只换模型、不改判分参数） |
| 密钥 | 依次读 `RETAIL_LAB_JUDGE_API_KEY` / `KARE_GATEWAY_KEY` / `RETAIL_LAB_JUDGE_API_KEY_FILE`，导出到 `ANTHROPIC_API_KEY`；记录只写 `api_key_source` 与布尔 |
| generate 包装 | 剥 ```json 围栏（上游 `evaluator_nl_assertions.py:123` 直接 `json.loads`）＋逐次记账（`response_model`/tokens/`upstream_cost_usd`/`fence_stripped`/`prompt_sha256`）；幂等且可卸载 |
| 记录补全 | `judge_record()` 带 `revision`（网关回传或 `unknown`，**不编造**）与 `prompt_sha256`（首次调用的 system prompt canonical sha256；未调用为 null） |
| worker 传播 | benchmark 模式强制 `workers>=1`（`cli.py:284-296`）→ `controller.py:375-389` 起独立解释器；`run_tau2.py` 把 `scripts/judge_boot` 前插 `PYTHONPATH` 并设 `KARE_JUDGE_CONFIG`，`sitecustomize.py` 在子进程里 `apply_judge_override()`；无该 env 时什么都不做 |
| 子进程失败策略 | `KARE_JUDGE_CONFIG` 非法、非 JSON object、`retail_lab` 不可导入、`apply_judge_override()` 抛错 → 写 stderr 后 **`os._exit(78)`**（`EX_CONFIG`）。**不能靠 `raise`**：CPython 的 `site.execsitecustomize()` 会吞异常，进程照样 rc=0 跑下去（2026-11-24 实测），那等于静默回落到上游默认 judge |
| 入口 | `scripts/run_tau2.py` 在 `tau2.cli.main()` 之前调用，并 `require_judge_override()` 兜底（未覆盖即失败） |
| 门禁失败退出码 | `run_tau2.py` 返回 2（与 `check_upstream.py` 一致） |

`frozen.json` 的 judge 块直接嵌 `judge_record()`（字段见 §5.6），`file_patch` 恒为 `null`。`configs/patches/0001-judge-glm5.patch` 只留档，不 apply。

**M0-3b ⑥（真实路径验证）的状态**：按 PC-014 / QA Q14 降级为「**机制通过，M1-1 首冒烟关闭**」。理由：⑥ 要求 `experiments/<run>/` 真实落盘，而仓库按纪律不提交 `experiments/` 产物，零付费阶段也没有评测预算；已有的机制证据是 ①入口注册顺序单测 ②`_run_save_paths` → `data/simulations/<name>/results.json` 静态解析＋`collect_new_runs` 回拷单测 ③worker 覆盖回归（父/子进程常量一致）。M1-1 首次 benchmark 冒烟后必须补一条真实 `experiments/<run>/trace.jsonl` 证据再关 ⑥，不得提前记 DONE。

## 7. 指标计算（M0-5b）

代码：`src/retail_lab/metrics.py`（计算）＋ `scripts/metrics.py`（入口），单测 `tests/test_metrics.py`。

**与官方 Evaluator 的关系（验收项①：逻辑零修改）**

- 判定与公式**直接调用**上游 `tau2.metrics.agent_metrics`：`is_successful(reward)`（`:12`，容差 `1-1e-6 ≤ r ≤ 1+1e-6`）与 `pass_hat_k(num_trials, success_count, k)`（`:113`）。本项目不复制、不改写、不加自己的容差；gate reward 的仍然是 τ²-bench 官方 Evaluator，本模块只**读 trace 复算**。
- 不调用 `AgentMetrics.compute_metrics` 整条管线：它的入参是上游 `Results`（`SimulationRun` 列表），而我们的数据是 M0-4 的 trace 记录（官方 `reward` 记录里已带 `reward`/`reward_basis`/`reward_breakdown`）。等价性由单测 `test_mixed_matches_official_pass_hat_formula` 对拍：TSR == `mean(pass_hat_k(n_trials, success_count, 1))`。
- 与官方一致的两条口径来自 `agent_metrics.py:129-145`：只剔 `INFRASTRUCTURE_ERROR`；`max_k = min(各任务 trials)`，`num_trials < k` 时官方 raise，本模块记 **N/A 不记 0**。

| 层 | 指标 | 口径 |
|---|---|---|
| 结果（gate） | TSR | ≡ 官方 `pass_hat_1` 的**任务 macro**（逐任务 `success_count/num_trials`，再对在场任务取均值）；不是 pooled |
| 结果（gate） | `pass^k` | 只用官方 `pass_hat_k`；trials<k 不报（官方 `get_metrics_df` 在管线里把 `max_k` 收紧到 `min(trials)`，不 raise、不记 0），本模块记 `N/A` 并写明理由 |
| 结果（诊断） | `avg_reward` / `pooled_success_rate` | 有效轨迹均值 / 成功率；**附注字段，不得当 TSR 报** |
| 结果（诊断） | DB / NL 分量、`communicate_checks_null` | 通过条数；COMMUNICATE 不单列成指标，只报 null 条数 |
| 过程 | 成本 | `cost_by_role_usd`（agent/user_simulator/judge）＋ `cost_total_usd`；**judge 0 次调用且 0 条断言评估 ⇒ judge 成本记 `0.0`**（确实没花钱）、token 记 null；只有「本该有 judge 数据却缺失」才 null。其它角色缺数据 ⇒ 总价与单价 null，不补 0；`cost_per_success_usd` 在 successes=0 时写 `"N/A（successes=0）"` |
| 过程 | Token | 按角色求和（逐消息 `usage`，judge 侧用 M0-4 记账）；cached/cache_write 缺失记 null；成本分三段：uncached×input + cached×cache_read + write×cache_write + output（ADR-0017）；缺 cache 单价退回已知单价最大值（保守近似，非严格上界） |
| 过程 | 工具调用 | 总次数、按名分布、每轨迹 mean/p50/p90、每步均值 |
| 过程 | 工具执行成功 | **分母只算 `execution_status="executed"` 的调用**（成功调用数 / executed 数）；`rejected` 不计入分母、单列；`tool_error` 非空记 `executed_error` |
| 过程 | 延迟 | wall = 同 trial 首末消息时间差（首末消息在 trace 里都有 `timestamp`；`SimulationRun.duration` 不入 trace，见 §5.5）；百分位线性插值；n<100 不报 P95 |
| 未测 | judge 类 6 项 | `tool_semantic_accuracy` / `policy_violation_rate` / `false_promise_rate` / `over_refusal_rate` / `response_quality` / `judge_flip_rate`——`unmeasured` 字段逐条写原因，报告里显式打「未测」，不留空、不补 0 |

**构造样本（验收项③）**：`tests/test_metrics.py` 里三条样本 + 边界，`pytest tests/test_metrics.py -q` 13 passed：

| 样本 | 构造 | 断言 |
|---|---|---|
| `sample_mixed` | 3 任务 × 2 trials：a 2/2、b 1/2、c 1 真失败 + 1 infra | TSR=0.5（macro）、pooled=0.6（刻意不同，证明非 pooled）、infra 不进分母、`pass^2` 因 c 只有 1 trial 记 N/A |
| `sample_all_infra` | b 的 2 条全是 infra | `excluded_tasks=["b"]`、b 的 `pass_hat_1=null`、TSR=0.5（若记 0 会是 0.25） |
| `sample_no_k` | 1 任务 1 trial，含 rejected/error/ok 三种 tool 消息 | `pass^3` 为 `"N/A（…）"` 不是 0；缺角色成本 ⇒ 总价为 null；`rejected` 单列；未测 6 项齐全 |

**真实 trace 复算（验收项②，数字可对账）**

- `experiments/m0-calib/task3/trace.jsonl` → `TSR=1.0000`、`cost_total=0.1057`（agent 0.0927 / user 0.0077 / judge 0.0053）、`tool_calls=11`（executed_ok 11、rejected 0）、wall 43.31s。
- `experiments/m0-calib/rest/trace.jsonl` → `TSR=0.7500`（46/67/99 成功、76 失败）、`cost_total=0.3646`（0.3039 / 0.0481 / 0.0127）、`tool_calls=31`（executed_ok 28、executed_error 3、rejected 0）、wall p50 50.32s / p90 55.85s。
- 成本与 §5.12.2 的标定逐任务数字相加一致（0.105732+0.106837+0.062958+0.102888+0.091939 = 0.470354），说明指标层与记账层同源。

**有意偏离官方的一处**（M-2，Evaluator 核验）：空集或全部被 infra 剔除时本模块给 `null`/`N/A`，官方 `AgentMetrics` 同输入给 `avg_reward=0.0`。理由是「没有可评估样本」≠「确实全错」。报告引用官方数字时必须声明该差异，不得把 `null` 与官方 `0.0` 混排在同一张表而不说明。

**前置条件**：`compute_metrics` 的输入必须已过 `retail_lab.trace.validate_trace()`（V1–V14）；它只统计、不重复校验结构。P95 的代码路径保留但 `n≥100` 才启用（当前 smoke 样本 n=1–5，一律只报 p50/p90，M2 前补足）。

**已知限制**：trace 里没有 `SimulationRun.duration`，wall 用消息时间差近似（不含 judge 时间，故比标定脚本报的 43.3s/56.9s 略小的差异属于口径差异）；`agent` 的写操作工具在 `rejected` 时同样计入 `tool_calls`（拒绝是模型行为的一部分，不是执行失败）。

## 8. judge 鲁棒性与 trace 持久化（M1-10 熔断修复，ADR-0019）

- judge hook：只对「`json.loads` 解析失败」的 judge 响应重试 1 次，`kwargs` 不变；两次调用都进 `judge_call`，带 `attempt` / `judge_retry` / `retry_reason` / `json_valid` / `response_sha256`。第二次仍非法时原样返回，由上游抛 `JSONDecodeError`，不生成 verdict。
- `run_trace`：先断言本 cell 最后一次 judge 调用 `json_valid is False`，否则按普通异常中止；确认后单 cell 记 `judge_error`（`termination_reason=judge_json_invalid`），不计 `n_scored`，run 继续；`n_infra_error` 只算真 infra，`run_end` 另记 `n_judge_errors/n_judge_retries/n_judge_calls`，V11 把 `judge_error` 计入覆盖与 `n_not_evaluated`。
- 持久化：每条 simulation 完成即写 `trace.partial.jsonl`（flush+fsync）；`SIGTERM/SIGINT` 转 `KeyboardInterrupt`，`finally` 写 `aborted=true` 的 `run_end`、seal 后落 `trace.jsonl` 与 frozen，写 `ABORTED.txt`，退出码 4。aborted trace 不做 V11 严格校验。
- frozen：judge block 增 `retry_policy{max_retries,retry_on,patch_sha256,is_upstream_default=false}`；judge 重试率 >5% 写 `RETRY_RATE_EXCEEDED.txt` 并停跑复审。
- 单测：`tests/test_judge.py::test_generate_hook_retries_invalid_json_once`、`tests/test_run_trace.py::test_interrupt_persists_aborted_trace` 等；全量 `pytest` 172 passed。

## 9. M2-1 Enhanced 模块与配置骨架（ADR-0020）

- **7 模块固定顺序**：`dynamic_context → skills → rag → tool_routing → state_tracking → policy_guard → self_check`；顺序只影响提示词拼装，不影响启用集合。
- **配置单一来源**：`configs/m2/modules.yaml`（模块描述、Dev/Regression Bad Case、来源、选项）与 `configs/m2/groups.yaml`（B0–B4 启用集合 + `group_options` 组级选项覆盖）；`configs/enhanced.yaml` 只是人读入口，不参与运行时解析。`run_trace.py --agent enhanced --enhanced-group B0..B4` 在启动时读取前两份与 `skills.yaml`，计算 `config_sha256`（含 `skills.yaml` 的 sha），并把 `skills.yaml` 的原文与解析快照写进 frozen 的 `agent_features.skills_text` / `skills_snapshot`；`from_frozen` 校验 `sha256(skills_text)==skills_sha256` 且解析结果与快照逐项一致，运行时 `SkillsModule` 只读快照、不再读盘，因此仅凭 frozen 即可复现 B1+ 的 skills 注入，篡改会直接报错。
- **B0 等价性**：模块全关时 `EnhancedLLMAgent._generate_next_message` 与上游 `LLMAgent` 的模型输入逐字一致（system + messages + tools + 生成参数），唯一差异是 assistant 的 `raw_data.retail_lab_features={enabled_modules: []}`，不进入模型。
- **只读边界**：模块只消费对话、工具回执、`domain_policy`、`configs/m2/**`；不读 task 的 `evaluation_criteria`/reward/gold actions，不读 `experiments/**` 轨迹，不读 Test/Holdout。配置校验 `validate_feature_config()` 强制所有 Bad Case 落在 `data/splits/retail50/dev.json` 或 `regression.json`，与 test/holdout 交集必须为空，否则 run 启动前 exit 2。
- **trace 契约**：assistant `message` 记录新增可选 `features`（`enabled_modules`、`context_sources`、`addendum_sha256`、`addendum_chars`、`skills`、`tool_routing`、`state_tracking`、`policy_guard`、`self_check`）；`addendum_sha256` 是本轮写入 state 的增强 addendum 的 sha256（B0 为空时为 `null`），`addendum_chars` 是字符数，用于事后核对模型实际看到的增强提示；`skills` 带命中的 `matched` 与 `triggers`，`policy_guard`/`self_check` 的每个 issue/violation 带 `trigger`（金额、承诺词或工具名），`self_check` 另带 `feedback_sent`/`released`。`run_meta.agent_features` 与 frozen 同源，含 group、enabled modules、两份配置 sha、`skills_sha256`、`skills_text`/`skills_snapshot`、逐模块 Bad Case 与选项。旧 trace 不带该字段仍通过 V1–V14；v2 导出不受影响。
- **提示词拼装与缓存（2026-11-27 第二次修复）**：增强 addendum 作为 SystemMessage **持久化写回 `state.messages`**，位置在本轮 incoming message（user 或多条 tool）之前；`state.messages` 只追加，最后一条始终是本轮 user/tool，下一轮 prompt 以上一轮完整 prompt 为前缀（assistant 已由上游追加），因此 provider 的自动前缀缓存可以跨轮延伸。B0 模块全关时不追加，输入仍与上游逐字一致。网关 `services/kare_ai/llm_gateway.py` 不写显式 `cachePoint`，实际命中依赖 Bedrock 自动前缀缓存；`cached_input_tokens` 必须由真实探针逐轮验证单调不减，单测只能验证消息布局，不能替代探针。
- **addendum 的代价**：历史 addendum 会留在 prompt 中（append-only 的必然结果），长对话的输入 token 会累积；M2-3 探针需同时记录 prompt 总量与 cached 比例，若累积导致成本不可接受，M2-4 前再评估“每 trial 固定 addendum”或压缩策略，不在标定中途改布局。
- **安全默认**：`policy_guard`/`self_check` 的 `enforce` 默认 `false`（只记录、不改模型输出）；`tool_routing.strict` 默认 `false`（只给提示、不裁剪工具）。是否开启由 B1–B4 的预注册配置决定：B3 的 `group_options` 打开 `policy_guard.enforce`（拦截未认证/未确认写调用），B4 再打开 `self_check.enforce`（发现未获回执的**动作承诺**时，把问题写进下一轮的临时反馈，**不覆写**模型原文）；`max_feedback` 默认 2，连续命中达到上限后停止反馈并放行，避免固定句死循环。
- **认证判定**：`find_user_id_by_name_zip`、`find_user_id_by_email` 与 `get_user_details` 的成功回执都算完成认证；此前只认 `get_user_details`，会让按官方 policy 用 name+zip 认证的轨迹在 `policy_guard` 里一直显示未认证。
- **金额支撑集与反馈边界（2026-11-27 修复）**：`self_check` 待检金额取用户可见文本里带 `$` 的数字，支撑集对工具/用户原文用**裸数字正则**提取（工具回执是 JSON，金额通常不带 `$`）；两侧都去掉千分位后比对，`$1,234.56` 与回执里的 `1234.56` 视为同一金额。金额类告警只记 `features.self_check.issues`，`feedback_required=false`、不进入下一轮反馈——计算得出的差额/合计无法从回执逐字验证，让它触发反馈会给每笔报价多烧两轮。只有 `claim_without_receipt`（声称已执行写操作但无写回执）才反馈。
- **面向用户的文案**：M2 所有 run 的 user simulator 都是 `language="en"`；`policy_guard` 拦截语为英文且不含内部诊断串；`self_check` 不再改写 assistant content，诊断只写 `features.self_check` 与下一轮临时反馈，不进用户可见文本。
- **B4 已知限制**：`self_check` 的反馈是提示性 system 尾注，模型仍可能忽略并重复；金额类问题现在只诊断不反馈，报告需统计 `feedback_sent`/`released` 与 `feedback_suppressed_reason=number_is_diagnostic_only` 的比例。
- **未评估 cell 与 `max_errors`（2026-11-27 B1 预检暴露）**：`run.reward_info is None` 的 cell（`max_steps`、`too_many_errors` 等）不再生成 `judge_missing_assertion`——它没有发生 judge 调用，由 reward 的 `evaluated=false` / 后续 `error` 覆盖；只有真正进入评估、judge 回显条数少于任务定义时才记 `judge_missing_assertion`。`frozen.run.max_errors` 与 `run_meta.max_errors` 记录该参数，默认 10；`--max-errors 1` 是单条 simulation 的工具错误上限，不是 infra 熔断，不能拿来当基础设施停跑开关。
- **入口**：`scripts/run_trace.py` 在 `ensure_locked()` 后、构建 orchestrator 前调用 `register_all()`（修 TASKS §4.2 #8）；`scripts/run_tau2.py` 原有注册保留。

### 9.1 Runtime 可移植性（2026-11-27 初稿，2026-11-28 补边界与验收事实）

**结论（事实）**：7 个模块的**判断逻辑**只依赖对话文本、工具回执、`domain_policy` 与显式配置，不读 τ² 的 task 金标、reward、gold actions 或私有状态；但**接线仍是 τ² 专用**——`features.py` 直接 import 并使用 `AssistantMessage`、`ToolMessage`、`Tool` 等 τ² 类型，`FeatureContext` 持有 τ² 消息/工具对象，`EnhancedLLMAgent` 挂在 τ² 的 `_generate_next_message` 前后（`src/retail_lab/agents/__init__.py:37,69-109`）。因此当前实现不能直接搬到 DSH 的 TypeScript loop；M3 必须先抽出中性核心，再补两侧薄适配。

**为什么先做 `policy_guard`**：它是 7 个模块中唯一会**改模型输出**的模块（删除被拦截的写调用、必要时替换 `content`，`features.py:653-678`），且有可判定的安全负向用例；`dynamic_context`/`skills` 等模块只生成提示、没有可直接验证的强制动作。先证明最难的「决策在核心、执行在 runtime」链路，再评估其余模块。

#### 9.1.1 模块 × τ² 依赖边界

| 模块 | 当前代码事实（依赖） | 判断逻辑是否 runtime 无关 | M3 适配动作 |
|---|---|---|---|
| `dynamic_context` | `features.py:433-464`；`_text()` 通过 `getattr(message,"content")` 取文本，`isinstance(message, SystemMessage)` 跳过 addendum，读 `ctx.messages` | 是：只拼最近消息与确定性状态 | 把 `MessageView.role/content` 传入；`system` 角色的 addendum 用 `role=="system"` 跳过，不依赖 τ² 类 |
| `skills` | `features.py:467-513`；只读 `ctx.state["last_user_text"]` 与 frozen `skills_snapshot` | 是：纯字符串/配置规则 | 无 τ² 依赖；直接复用 |
| `rag` | `features.py:516-564`；`_text()` 取 `UserMessage` 文本拼 query，按 `##` 切 `domain_policy` | 是：只做文本检索 | 把用户消息转成中性文本；按 `role=="user"` 过滤，不 import τ² |
| `tool_routing` | `features.py:567-620`；读 `last_user_text` 与 `tool.name`，`strict` 时按工具名裁剪 | 是：意图规则 + 工具名集合 | 接收 `ToolView.name`，返回保留的工具名/`ToolView` 列表 |
| `state_tracking` | `features.py:623-637`；只读 `ctx.state` 的确定性字段 | 是：纯状态汇总 | 无 τ² 依赖；直接复用 |
| `policy_guard` | `features.py:653-678`；遍历 `assistant.tool_calls`，读 `call.name`、`ctx.state`，命中时改 `assistant.tool_calls` 与 `assistant.content` | 是：规则只依赖工具名/认证/确认状态；**只有副作用是 τ² 专用** | 核心返回 `{status,violations,enforced,kept_call_ids,fallback_text}`；τ²/DSH 适配器各自把决定落到自己的消息结构 |
| `self_check` | `features.py:681-743`；读 `_text(assistant)`、`ToolMessage/UserMessage` 文本、`assistant.tool_calls`；只诊断/记事件，不覆写 | 是：金额/动作承诺的文本核对 | 接收中性 `MessageView` 文本与 `tool_calls[].name`；返回事件，不改 runtime 消息 |
| 接线 | `src/retail_lab/agents/__init__.py:17-25,37,69-109`；`EnhancedLLMAgent(LLMAgent)`、`_generate_next_message`、`FeatureRuntime.prepare/select_tools/post` | 否：整体是 τ² 适配器 | M3 只保留薄适配；核心放 `retail_lab.agents.core`，不 import τ² |

补充事实：
- `_collect_state`（`features.py:338-378`）用 `AssistantMessage.tool_calls[].id/name/arguments` 和 `ToolMessage.id/error` 建状态；它不读 task 金标/reward，但字段形状是 τ² 的，M3 要改成 `ToolCallView(id,name,arguments)` / `ToolResultView(id,error)`。
- `FeatureContext`（`features.py:297-311`）当前字段 `messages: list`、`tools: list[Tool]`、`selected_tools: Optional[list[Tool]]`；M3 核心版必须改为中性 `MessageView/ToolView`，`selected_tools` 存工具名或 `ToolView`，不再出现 τ² 类型。
- `FeatureRuntime.prepare/select_tools/post`（`features.py:774-871`）是模块编排与 trace 事件组装；事件字段（`enabled_modules/context_sources/addendum_sha256/addendum_chars` 及各模块结果）与 runtime 无关，M3 直接复用。
- B0 全关时 `EnhancedLLMAgent` 的模型输入与原生 `LLMAgent` 逐字一致（`tests/test_m2_features.py` 的 `test_b0_input_is_identical_to_upstream`），说明模块未暗中改变模型调用；M3 抽取不得破坏这条性质。

#### 9.1.2 M3 最小中性接口（落地约束）

核心层只接受普通数据类（建议放 `src/retail_lab/agents/core/`，M3 实现）：

```python
@dataclass(frozen=True)
class ToolCallView:
    id: str
    name: str
    arguments: dict

@dataclass(frozen=True)
class MessageView:
    role: str                 # system / user / assistant / tool
    content: str
    tool_calls: tuple[ToolCallView, ...] = ()
    tool_call_id: str | None = None
    is_error: bool = False

@dataclass(frozen=True)
class ToolView:
    name: str
    description: str = ""
    parameters: dict = field(default_factory=dict)
```

`FeatureContext` 改为持有 `list[MessageView]` / `list[ToolView]`，模块核心不出现 `AssistantMessage`、`ToolMessage`、`ToolCall`、`Tool`。

两侧适配器的最小职责：
- **τ² 侧**：`orchestrator`/`LLMAgent` 消息 → `MessageView`，`Tool` → `ToolView`；`policy_guard` 返回的 `kept_call_ids`/`fallback_text` 写回 `AssistantMessage.tool_calls`/`content`；后续工具执行仍归 τ² orchestrator（ADR-0011）。
- **DSH 侧**：loop 的 assistant/tool 消息与 MCP 工具 → 同样的 view；guard 决定映射为「放行/删除 tool-call」，由 DSH loop 继续；不得在 DSH 适配器里执行零售 DB 写操作（ADR-0020 方案 A：DSH 拥有 loop，τ² 环境经 MCP 暴露工具，DB 只在一边执行）。
- 两侧只允许做字段映射与事件写回，不允许复制模块规则；同一输入必须产出同一 `status/violations/kept_call_ids/fallback_text/trace event`。

#### 9.1.3 M3 可执行验收清单

1. **静态边界**：`rg -n "from tau2|import tau2" src/retail_lab/agents/core` 必须为 0；τ²/DSH 适配器之外不得 import 对方 runtime 类型。
2. **单模块 parity**：同一组合成对话（未认证写调用、已认证未确认写调用、已认证已确认写调用、读工具调用、多工具调用）分别过 τ² 适配器与 DSH 适配器，`policy_guard` 的 `status`、`violations` 顺序、`kept_call_ids`、`fallback_text`、trace event 必须逐字段相等。
3. **负向安全测试**：未认证写调用必须被拦截且不执行；已认证但未确认的写调用必须被拦截；全部调用被拦截时 `content == _GUARD_BLOCKED_MESSAGE`；读工具不受影响；多调用中只删除违规写调用、保留合法调用。
4. **执行归属**：bridge spike 用 fake executor，断言没有任何订单/DB 变更；τ² 的 B 组仍由 orchestrator 执行工具，DSH 的 C/D 组由 DSH MCP 执行，禁止双执行（ADR-0011/ADR-0020）。
5. **M3 隔离**：DSH profile 只挂 Retail MCP 工具、禁用 shell/file 工具；负向测试「agent 尝试读 `data/` 必须失败」，白名单入 trace（TASKS §6 M3 隔离）。
6. **不破坏 M2**：M2 的 B0–B4 frozen 字段、trace 契约、现有单测不变；本次抽取只改 import/适配层，不改模块判定语义。

#### 9.1.4 M3 验收事实（与 TASKS 对齐）

- 模型后端写定 Bedrock GLM-5 网关（`127.0.0.1:8787`、`zai.glm-5`、`us-west-2`），Agent/User/Judge 统一；两套 Runtime 同网关同参数，M3 开工前交参数对照表（`docs/TASKS.md:199`）。
- 工具归属以 ADR-0020 方案 A 为准：DSH 拥有完整 loop，τ² 零售环境经 MCP 暴露为工具，DB 只在一边执行；禁止两个 Runtime 重复执行同一业务工具（`docs/TASKS.md:200`、ADR-0020）。
- 模块可移植性硬验收：7 模块核心判断不得依赖 τ² 类型；τ² 侧只留薄适配，DSH 侧只写薄适配；先 `policy_guard` 单模块 bridge spike，负向测试证明未认证/未确认写调用在 DSH 侧同样被拦截，判定与 trace 事件与 τ² 一致；**验收 = 核心代码不 import τ² 类型 + 单模块可移植验证通过**（`docs/TASKS.md:201`）。
- 隔离验收含「agent 尝试读 `data/` 必须失败」的负向测试与白名单 trace（`docs/TASKS.md:202`）。
- 并发默认 `--workers 0`（实际 1 个 worker 进程），多进程须先证明进程内 MCP 与 per-task DB 路由不失效（`docs/TASKS.md:203`）。

**非目标（本次）**：不重构已 DONE 的 M2-1，不新增付费调用；M2-2/M2-3 仍按已批预算由 Evaluator 执行。M3 的抽取与 bridge spike 另开任务，不在 M2-6 内改代码。

### 9.2 M3-1 Retail MCP bridge（τ² 工具经 MCP 暴露给 DSH，2026-11-28，零成本）

**结论**：bridge 机制可行（G1 只判机制，不判 M0-2 终决）。实现为 `src/retail_lab/mcp_bridge/`（server.py + `__main__.py` stdio 入口），测试 `tests/test_mcp_bridge.py` 26 条，全套 257 passed，未调任何模型。

**方案与理由**：
- **工具暴露**：`RetailBridge.list_tools()` 枚举 `tau2.domains.retail.environment.get_environment().get_tools()` 的 16 个工具（上游 `environment.py:77`），schema 取 `Tool.openai_schema` 同源数据（`tool.py:140-147`）；mutating 分类用 `ToolKit.tool_mutates_state()`（`toolkit.py:202-209`），实测写工具恰 7 个（cancel/exchange/return + 4 modify），`calculate`/`transfer_to_human_agents` 为 GENERIC 不落库。
- **执行归属（ADR-0020 方案 A）**：所有调用走 `Environment.get_response(ToolCall)`（`environment.py:473-490`）——与 τ² orchestrator `_execute_tool_calls`（`orchestrator.py:327-339`）同一条执行路径，异常由上游转 `error=True`。DB 只在 τ² environment 侧写一次，bridge 不复制任何写逻辑。
- **per-task DB 路由**：每个 `(task_id, trial)` 一个独立 `Environment`（`get_environment()` 每次 fresh `RetailDB.load`，`retail/environment.py:22-30`），task 初始状态复刻 orchestrator `initialize()` 的 `set_state` 调用（`orchestrator.py:507-528`）。实测跨 task/跨 trial 无泄漏（测试 `test_negative_1_per_task_db_routing_isolation`）。
- **MCP 协议**：自实现 JSON-RPC over stdio（`handle_request` 与 stdio 循环解耦便于单测）；只注册 MCP 标准方法 + tools/*，其余 method 一律 `method not found`——协议层没有「直调环境方法」的逃生通道（负向测试 ③）。
- **写操作台账（M3-0b 口径）**：`write_count(task,trial)` = 写类工具（mutates_state=True）成功调用数；失败调用（ok=False）不计写。每条调用记 `mcp_tool_call`（task_id/trial/call_seq/arguments_sha256/mutates_state），拒绝记 `mcp_denied_call`，供 M3-3 与 DSH trace 对齐（负向测试 ④）。

**负向测试 ①–⑤（ADR-0020）落地方式**：
- ① 单次 DB 写：前后 `db_canonical_sha256` 对比，一次写工具恰变一次、读工具不变、失败写不计（`test_negative_1_*`）。真实路径双写测试按 charter 留 M3-2。
- ② 隔离：白名单只有 16 个零售工具；路径分隔符/盘符/`..`/保留名（shell、bash、read_file 等 12 个）一律拒绝且入 `mcp_denied_call` 台账（`test_negative_2_*`）。
- ③ 直调环境函数：协议层 method-not-found + 工具名层 `set_state`/`make_tool_call`/`sync_tools`/`get_db_hash` 显式在拒绝名单（`test_negative_3_*`）。
- ④ 对齐不重复计费：mcp_tool_call 全带 task_id/trial/call_seq 可对齐；write_count 按 (task,trial) 分桶（`test_negative_4_*`）。
- ⑤ 方案 B：降为静态断言（未执行的工具调用记录 ok=False 且不计 write_count，不存在「未执行记为已执行」路径），不实测 DSH（`test_negative_5_plan_b_static_assertion`）。

**边界（M3-2 前须注意）**：`_context.task_id` 与 `_context.trial` 路由由 DSH 侧每次调用携带，任一缺失即拒绝并记 `mcp_denied_call`；未知 task_id 拒绝。`db_canonical_sha256` 复用 `retail_lab.trace.sha256_canonical`（`separators=(",", ":")`），与 `scripts/run_trace.py` 的 `db-canon-v1` **同口径**（复核 54-1 修正，含 parity 测试 `test_db_canonical_sha256_parity_with_run_trace`），M3-3 DB 三级判定直接复用。`tools/list` 返回里的 `mutates_state` 为扩展字段：M3-2 smoke 验证 DSH 客户端是否接受；若不接受则从 `list_tools` 移除、仅内部保留（复核 54-3）。

**双通道路由 + 冲突即拒 + route_source 审计（M3-2 阻塞修复，2026-11-28）**：DSH dsh-mcp-client 调工具只发 `{name, arguments}`（`@deepseek-ai/dsh-mcp-client/lib/index.js:492`，MCP SDK callTool 原样透传 `@modelcontextprotocol/client/dist/index.cjs:4213`），`params._context` 永远到不了 bridge。修复（Chief 拍板 A+B）：

- **A（协议正道）**：tools/call 解析优先级 `arguments._context` > `params._context`（兼容旧客户端）> 进程 env（B）；`list_tools` 给 16 个工具 inputSchema 各加 optional `_context` 属性（object: `{task_id: string, trial: integer}`，不进 required），description 写明每次调用必须带，用于单执行者 DB 路由。`_context` 是路由信使：`call_tool` 在进上游 `Environment.get_response` 前从 arguments 剥掉，不作为工具参数。
- **B（驱动兜底）**：`__main__.py` 读环境变量 `RETAIL_MCP_TASK="task_id:trial"`（trial 必须整数，启动时解析校验），stdio 子进程由 DSH `buildChildEnv` 注入。C0 驱动每个 (task,trial) 起一个 DSH 进程，env 固定。调用方完全没带 `_context` 时用 env 兜底；带残缺 `_context`（缺 task_id 或 trial）不静默用 env 补——按缺路由拒绝；env 与调用方 `_context` 指向不同 (task,trial) → 拒绝并记 `mcp_denied_call`（reason=`context_conflict`），不静默择一。
- **审计**：`mcp_tool_call`/`mcp_denied_call` 新增 `route_source` 字段（`"arguments_context"`/`"params_context"`/`"env"`），供 trace 对齐与复核（`test_arguments_context_routes_call` 等 6+1 条）。

**M3-3 task0 失控事故根因修复（2026-11-28）**：事故：schema description「每次调用必须携带」诱导 K3 编造 `_context`，与 env 0:0 冲突 → 按设计拒绝 → 模型 166 次死循环（$1.9812，Evaluator `experiments/m3-3/INCIDENT_task0_runaway.md`）。修复三点：① description 改为 optional 措辞「不传时由进程环境变量 RETAIL_MCP_TASK 提供路由；不要自行编造 task_id/trial」，16 工具统一；② `context_conflict` 拒绝文本可自纠——带 env 实际 `(task_id, trial)` 与两条改法（去掉 _context 重试 / 改用正确值），仍拒绝不静默择一（`test_conflict_error_text_is_self_correcting`）；③ MINOR 54-6：`env_context` 改为 dataclass 显式字段（默认 None），getattr 兼容保留（`test_env_context_is_dataclass_field`）。description 措辞断言见 `test_context_description_no_must_carry_wording`。

**对外响应按 MCP CallToolResult（M3-2 阻塞 #2 修复，2026-11-28）**：DSH 的 MCP SDK 对 tools/call 结果做 zod 校验：`CallToolResultSchema = ResultSchema.extend({ content: z.array(ContentBlockSchema).default([]), structuredContent: unknown().optional(), isError: boolean().optional() })`，text block 为 `{ type: "text", text: string }`（`@modelcontextprotocol/core/dist/auth-D1CeV_Jr.cjs:787-791` 与 `:647-651`，Evaluator 实测内部形状被拒：`expected array, received string`）。因此：**对外 MCP 响应按规范 CallToolResult**（`content` 为 text block 数组、`isError` 布尔、`ok`/`error`/`mutates_state` 放可选 `structuredContent`），**内部台账结构不变**——`handle_request`/`call_tool` 保持内部 dict 形状（单测口径与 trace 记录不受影响），由 `server.py:to_call_tool_result()` 在 stdio 边界（`__main__.py` serve 循环）统一包装；错误路径（执行失败/缺路由/冲突/白名单外）也走 isError=true 的 text block，MCP 层不抛协议错。`structuredContent` 若被 DSH 客户端拒收，smoke 实测后再决定去留。

**per-(task,trial) 状态落盘（M3-5 infra 缺陷修复，方案 A，2026-11-28）**：缺陷：bridge 的 env 缓存是进程内的（`server.py` 原 `env_for` 的 `self.envs`），而 DSH 每次调用新起一个 MCP bridge 子进程 → **跨调用（每 turn）所有写状态丢失**，agent 每个新 turn 看到 fresh DB（Evaluator 零付费两进程实证；M3-5 21 格作废）。修复（Chief 方案 A 拍板）：① 状态目录由 env `RETAIL_MCP_STATE_DIR` 指定（默认 `<repo>/experiments/m3-5/state/<default>`），文件名 `task-<id>-trial-<n>.json`，键组件 `_safe_key_component` 拒路径分隔符/盘符/../冒号/空串（防注入路径）；② `env_for` 锁内查状态文件：存在 → `RetailDB.model_validate` 回灌（`get_environment(db=…)` 深拷贝，同上游语义）；不存在 → fresh + `set_state`（原行为）。**fail-closed**：状态文件损坏或 `state_sha256` 对不上 → `BridgeStateError` 报错退出，绝不静默 fresh（`_load_persisted_state`）；③ 每次 mutating 写成功后原子落盘（`_atomic_write_json`：tmp+fsync+rename，不留半文件），记录 `state_sha256` 与单调 `state_seq` 到状态文件与 `ExecutedCall` 审计字段；只读调用不写盘；④ per-(task,trial) `fcntl.flock` 锁（`_state_lock`，等待 10s 超时抛错，不并发写）；⑤ `reset_task_state(task_id, trial)` 清进程缓存+删状态文件，新 (task,trial) 必须先 reset（driver 按 run_id 隔离目录）；trial 本身是文件名组件，天然不跨 trial 泄漏。协议与 16 工具不变。测试 6+1 条：`test_state_persistence_across_processes`（两进程 A 写 → B 读回可见 + 同进程正常 + 只读不落盘）、`test_state_atomic_write_no_partial_file`、`test_state_corrupt_file_fail_closed`、`test_state_lock_serializes_same_key`、`test_state_trial_isolation`、`test_state_seq_and_audit_fields`；两进程复现脚本实测：proc A write ok → proc B 读回 `CrossProc St` match=True，篡改状态文件 → `BridgeStateError` REJECTED。

### 9.3 C1 中性 core（DSH 侧 7 模块移植，G3 零成本段，2026-11-28）

**结论**：C 组（DSH Runtime）与 B4 的等价性前提是 7 模块判定逻辑同一份。实现为 `src/retail_lab/dsh_core.py`：**核心零 tau2 import**（`rg "from tau2|import tau2"` = 0），以中性数据类重述 `features.py` 的判定语义；τ² 侧 `features.py` 一行不改（M2-2/M2-3 frozen 不受影响），DSH 侧由 `DshRuntime` 驱动。

**边界（决策在核心、执行在 runtime，ADR-0020 方案 A）**：
- **搬入核心**（纯函数，输入中性 view）：`_collect_state`/`_empty_state`/`_has_confirmation`（状态抽取）、`dynamic_context`/`skills`/`rag`/`tool_routing`/`state_tracking` 的 prepare 文本与 source、`tool_routing.select_names`（按名裁剪）、`policy_guard` 判定（返回 `{status,violations,enforced,kept_call_ids,fallback_text}`，不直接改消息）、`self_check` 判定（issues/feedback_required/金额诊断）。模块编排顺序沿用 `MODULE_ORDER`，self_check 反馈计数/attempts/max_feedback 逻辑同 `FeatureRuntime.post`。
- **留在 runtime 适配层**：消息对象 ↔ `MessageView` 映射、`kept_call_ids` 写回各自的消息结构（τ² 改 `AssistantMessage.tool_calls`；DSH 由 loop 放行/删除 tool-call）、工具执行（B 组 τ² orchestrator；C 组 DSH 经 bridge MCP，见 §9.2）、addendum 持久化策略（τ² `SystemMessage`；DSH 侧 system 消息）。
- **不搬**：`load_feature_config` 的 YAML 加载与 frozen 序列化（两 runtime 各自调用同一函数即可，配置读取属基础设施，非判定逻辑）。

**与 bridge 对接**：C1 不内嵌 MCP client；产出中性请求结构 `{name, arguments(+_context 或 env)}`，由 Evaluator 的 C 组驱动转 JSON-RPC（B4 等价已由 §9.2 `_context`/env 双通道保证）。**state/messages 归属**：状态由核心从 `MessageView` 全历史重建（每轮 `_collect_state` 重算，无跨轮隐藏态），消息列表归 DSH loop。**_context 路由**：C0 驱动每 (task,trial) 一起进程、`RETAIL_MCP_TASK` 固定，模型按 §9.2 修复后的 optional 措辞不带 `_context`。**生命周期**：一个 `DshRuntime` 实例 = 一个 (task, trial) 会话。

**与 B4 逐项等价表**（差异 0 项；逐项有单测）：

| 项 | B4（τ² 侧） | C1（DSH 侧） | 等价手段 |
|---|---|---|---|
| 模块开关 | groups.yaml B4：7 模块全开 | `load_feature_config("B4")` 同一函数 | `test_core_b4_loads_all_seven_modules` |
| 模块参数 | group_options：policy_guard.enforce=true、self_check.enforce=true/max_feedback=2 | 同上 | 同 |
| 提示词 addendum | `FeatureRuntime.prepare` | `DshRuntime.prepare` 同序拼装 | `test_core_prepare_output_matches_tau2_runtime`（同输入逐字段） |
| policy_guard | 改 `AssistantMessage` | 返回 kept_call_ids/fallback_text | `test_policy_guard_matches_tau2` |
| self_check 反馈 | `FeatureRuntime.post` attempts 逻辑 | `DshRuntime.post` 同逻辑 | `test_self_check_feedback_matches_tau2` |
| 工具集 | tool_routing.select_tools | select_names 按名 | `test_tool_routing_names_match_tau2` |
| B0–B4 开关矩阵 | groups.yaml | `load_feature_config` 同源 | `test_core_group_switches_match_groups_yaml` |
| tau2 依赖 | 允许（适配层） | 核心 0 import | `test_core_does_not_import_tau2` |
| tool call 路由 | — | `_context` 或 env | `test_tool_call_request_includes_context` |

**guard→self_check 顺序契约（复核 60 MAJOR C1-1，2026-11-28）**：τ² 侧 `FeatureRuntime.post` 先 guard（原位移除 blocked、必要时换 content）再 self_check，self_check 看清理后消息；C1 的 `DshRuntime.post` 在进 self_check 前把 guard 决定应用到**本地视图副本**（按 kept_call_ids 过滤、全拦时 content=fallback_text），输入 `MessageView`（frozen）永不变异，驱动按 `event["policy_guard"]` 的 kept_call_ids/fallback_text 写回实际消息。事件逐字段与 τ² 一致由 `test_post_guard_then_self_check_matches_tau2`（Reviewer 混合批次场景）与 `test_guard_blocked_then_self_check_event_fields` 保证。

**已测**（`tests/test_dsh_core.py`，假输入零模型）：277+2=279 passed。
