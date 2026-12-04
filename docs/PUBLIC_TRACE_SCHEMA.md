# 公开轨迹格式（候选 v1）

每条记录为一个 JSON 对象，所有字段必须存在；确实未知用 null，必须在 missing 字段说明原因。文本经脱敏及人工复核，不得提交未经审核的原始内容。完整链路以 event 顺序表示，因缺失或筛选的事件须明确记入 missing。事件和任务 ID 可用稳定的匿名映射，但映射表只保留本地。

必需字段：schema_version（字符串 retail-trace-v1）、trace_id、task_id、experiment_group、code_commit（40 位 Git SHA）、model、events（非空数组）、evaluation、usage、missing（对象）。事件必需 seq（从 1 连续）、kind、content；kind 为 input、model_output、tool_call、tool_result、state_change、decision、error、evaluation 之一。usage 至少包括 input_tokens、output_tokens、cost_usd、latency_ms，未知可为 null 并说明。evaluation 为对象；内容、状态变化与结果在安全和来源许可允许时保留。若未覆盖完整输入、工具返回、状态或评价依据，应明确局限，不能将结构校验通过称为分析充分。

自动检查对凭据、邮箱、绝对路径和私网地址等仅作有限探测；误报/漏报均可能。运行脚本仅检查指定候选 JSON，发布前还需检查全部可达历史、其他文件、压缩内容、许可与人工审查。

## 内部七类记录 → 公开八类事件映射（M3.1 G5，2026-12-04）

内部 trace_v2 是 **7 类记录**（`model_call/context/tool_event/environment/verification/correction/evaluation`），公开格式是 **8 类事件**（上文 `kind` 枚举）。两者不是同一 schema；发布前必须按下表逐条映射，**映射未完成或存在未解释的不可映射项时，不得宣称「同一 schema」，不得发布**。

| 内部 kind | 公开 kind | 字段对应 | 不可映射时的处理 |
|---|---|---|---|
| `model_call`（agent/user） | `input` + `model_output`（1→2 展开） | `input`：`messages_sha256`→`content` 引用 + `context_ref` 展开；`model_output`：`response_sha256`/`response_content_sha256`→`content`、`usage`/`latency_ms`→`usage` | 字段为 null 时公开侧也写 null 并在 `missing` 写原因（如 `latency_ms`：v1 源无观测点）；**不得用 null 冒充实测值** |
| `model_call`（judge） | `input` + `model_output` | 同上，`messages_sha256`=prompt sha；无 `context_ref` | judge 无 context 记录：公开侧 `input` 的上下文字段记 null + `missing` 注明（报告 §2.3 挂账） |
| `context` | 并入 `input`（1→1 收拢） | `system_prompt_sha256`/`history_sha256`/`retrieved_refs`/`skill_refs` → `input.content` 的结构化引用 | `system_prompt_sha256=null` 时公开侧显式 null（同上） |
| `tool_event`（call 侧：`arguments`/`selected` 非空） | `tool_call` | `call_id`→`content.call_id`、`tool_name`、`arguments_sha256`（正文经脱敏后放 `content.arguments`） | call 侧无对应 result 侧：导出器必须补显式 `error` 事件（见 error 行），不得静默丢 |
| `tool_event`（result 侧：`result` 非空） | `tool_result` | `result_sha256`（脱敏正文）、`duration_ms`、`error` | 孤儿 result（call 侧缺失，如上游 v1 tool_call_id 断链）：`tool_name=unknown` 显式保留 + `missing` 说明 |
| `environment`（`phase`=initial/final） | `state_change` | `phase`、`db_sha256`（**不放 db 正文**，公开侧只放引用）、`task_sha256` | v1 仅有 final 快照：缺 initial 时公开 `state_change` 少一条，**必须在 `missing` 记**，不得视为无变化（§2.3 判据④ GAP） |
| `verification` | `decision` | `verdict`/`score`/`severity`/`confidence`/`object`/`dimension`→`content` | 零断言格：无 verification 记录时不得以无记录表示通过；公开侧须显式 N/A 语义（当前导出缺，§2.3 判据⑤ GAP，发布前补） |
| `correction` | `decision` | `before_sha256`/`after_sha256`/`reason`/`made_by`→`content`（与 verification 的 decision 以 `content.type` 区分） | 无可观察纠正时：公开 trace 必须在 `missing` 写「无 correction（本 run 类型无纠正动作）」，不得伪造空事件（§2.3 判据⑥ GAP） |
| `evaluation` | `evaluation` | `case_label`/`gate`/`dimensions`/`native`/`evidence_refs`→`content`；`evidence_refs` 后向可达性由 `scripts/check_trace_completeness.py` 判据⑦校验 | refs 不可达：导出即失败，不得发布 |
| （内部无对应 kind） | `error` | 由导出器从 run 级错误事实显式生成（run_end 的 `n_errors`/infra-error 记录、V11 规则口径），映射到 `error` 事件 | **内部七类没有 error 记录**：无错误时 `error` 事件不出现、`missing` 不需要声明；有任何 run 级错误而公开 trace 无 `error` 事件 = 映射不完整，禁止发布 |

规则（写死）：
1. 映射是**发布前置**：`7→8` 表未按本节实现成导出器 + 判据脚本双通过之前，任何对外材料不得写「公开 schema 与内部 trace 同构/同一」。
2. 可执行判据：`scripts/check_trace_completeness.py` 对七类内部记录跑 §2.3 判据①–⑦（RESULT PASS/PARTIAL/FAIL，PARTIAL=有已挂账 GAP、0 INCONSISTENT）；导出器另行按本表生成公开 8 类，再过 `scripts/check_public_trace.py` 结构/敏感检查。两级都过才可进入人工复核。
3. 所有 GAP（initial 快照缺失、judge 无 context、零断言 N/A、correction missing 声明）在补齐前**随每次发布显式列出**，不接受静默关闭。
