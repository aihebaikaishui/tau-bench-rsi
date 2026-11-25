# M1-7 Trace v2 设计（2026-11-26）

**结论**：Trace v2 采用「additive、sidecar、单记录哈希 + 后向 evidence_refs」方案。
v1 `trace.jsonl` 与 `frozen.json` **一个字都不改**；v2 作为同一冻结 run 的**只读导出物**
（`trace_v2.jsonl`）落盘，由 `validate_trace` 按 `run_meta.schema_version="m1-7/2"` 分支校验。
旧 trace 继续按 `m0-4/1` 读；新 trace 可以选择只写 v2（recorder 路径）。

实现：`src/retail_lab/trace.py`（常量、字段表、V15/V16）、`src/retail_lab/trace_v2.py`
（recorder + `export_from_v1`）、`scripts/export_trace_v2.py`（只读导出 CLI）。

## 1. 目标 / 非目标

目标（对应 TASKS:112 验收）：

1. 覆盖 Model Call / Context / Tools / Environment / Verification / Correction / Evaluation 七类；
2. 每个判定带 `evidence_refs`，所有记录带可复算哈希；
3. 不存内部推理正文，只存 `reasoning_sha256` / `reasoning_chars`；
4. 旧 trace 只读兼容，不覆盖 frozen；
5. 新字段能被 `validate_trace` 校验。

非目标：不改官方 reward / 指标口径；不做九维自动判定（M4）；不把 v1 的 message 逐条重写成
v2 的「真实 model call」以外的新语义；不记录不可观察的内部状态。

## 2. 七类记录

| kind | 必填核心字段（另含 task_id/trial/record_sha256/evidence_refs） | 说明 |
|---|---|---|
| `model_call` | call_id, actor, model, provider, messages_sha256, response_sha256, response_content_sha256, usage, cost_usd, latency_ms, gateway, reasoning_sha256, reasoning_chars, context_ref | actor ∈ agent/user_simulator/judge；输入/输出只存哈希与 usage，完整 prompt 仍留在上游 litellm 日志（不入 trace） |
| `context` | context_id, system_prompt_sha256, history_sha256, retrieved_refs, skill_refs, policy_version | v1 导出时 system prompt 不可见 → null；retrieved/skill 为 evidence_ref 数组 |
| `tool_event` | call_id, tool_name, candidates, selected, schema_sha256, arguments, arguments_sha256, result, result_sha256, error, duration_ms | 参数/结果存规范化 JSON；错误记 `{type,message}` |
| `environment` | environment_id, phase, db_sha256, db, task_sha256, upstream_db_hash, env_sha256 | phase ∈ initial/final/…；db 快照与 v1 `db_snapshot` 同源 |
| `verification` | verification_id, object, dimension, verdict, score, severity, confidence, note | dimension ∈ D1–D9 或 `native`；verdict ∈ PASS/FAIL/UNKNOWN/N/A |
| `correction` | correction_id, before_sha256, after_sha256, reason, made_by | 只记可观察的纠正动作；没有就不写（V16 不强制） |
| `evaluation` | case_label, gate, dimensions, native, evaluator, model, created_at | case_label ∈ Good/Bad/Improvable/Uncertain；gate 必须含 bool `hard_gate_hit`；dimensions 的键 ∈ D1–D9，每条含 verdict/score/severity/confidence/evidence_refs |

## 3. evidence_refs 契约

```json
{"record_sha256": "<64 hex>", "record_kind": "model_call", "locator": {"task_id":"3","trial":0,"call_id":"msg-0-4"}}
```

- **只允许后向引用**（被引记录必须更早出现，V15 用已见 hash 表检查）；
- `record_kind` 必须与目标一致，`locator` 中每个键值必须与目标记录一致；
- 引用只含哈希与定位，不含正文（避免重复存储上下文）；
- 顶层记录与 `evaluation.dimensions[*]` 都必须过同一套检查。

## 4. 哈希规范

- `record_sha256 = sha256(canonical_json(record 去掉 record_sha256 字段))`；
- canonical JSON：键排序、紧凑分隔符、`ensure_ascii=False`；沿用 v1 的 `sha256-canonical-lines-v1` 口径；
- `evidence_ref` 里用 `record_sha256`，不是行号——行序变化不影响引用有效性，内容变化必然破坏引用；
- `run_meta.trace_sha256` 仍按 v1 规则（剔除自身后对全部行哈希），因此 v2 也受 E-V2 完整性保护；
- `frozen_sha256` 不因 v2 变化：v2 是 sidecar，frozen 不记录它。

## 5. 校验（V15/V16）

- **E-V15**：单条 hash 重算不符；引用了未来/不存在记录、kind 或 locator 不符；
  九维条目 verdict/confidence 非法；`evaluation.gate` 缺 bool `hard_gate_hit`；
  `verification.dimension` 越界。
- **E-V16**：任何记录出现 `reasoning` / `reasoning_text` / `thinking` / `chain_of_thought` /
  `scratchpad` 的非空字符串正文（只允许 `reasoning_sha256`/`reasoning_chars`）。
- **E-V17**：每个 `task_id × trial` 至少覆盖 context、model_call、environment、evaluation；
  仅当该 trial 的 `native.assertion_count > 0`（有 NL 断言）才要求 `verification`
  ——纯 DB reward 的 trial（a1 task 99）合法地没有 verification。整个 run 至少 1 条 `tool_event`；
  `correction` 合法缺省（没有真实纠正事件就不写）。

## 6. 兼容与导出

- 旧 trace：`validate_trace(path, frozen)` 保持不变（schema `m0-4/1`，V1–V14）；
- v1 → v2：`export_from_v1(records, frozen)`；
  - `message` + usage → `model_call`（user/agent 由 actor 区分；model/provider 从 frozen 的
    `agent` / `user_simulator` / `judges.nl_assertions.model` 映射取，不写 unknown）；
  - `message.tool_calls`（v1 是扁平 `{id,name,arguments}`）→ `tool_event`；`role=tool` 回执
    按 `tool_call_id` 配到同一 tool_name，落 `result={"content":...}`；
  - `judge_call` → `model_call(actor=judge)`；`assertion_eval` → `verification(dimension=native)`；
  - `db_snapshot` → `environment`；`reward` → `evaluation(case_label=Good/Bad, dimensions={}, native)`；
  - v1 没有可观察的纠正事件 → 不生成 `correction`（不伪造）。
- CLI：只读并拒绝覆盖输入：

```bash
.venv/bin/python scripts/export_trace_v2.py \
  --trace experiments/m1-smoke-a4/trace.jsonl \
  --frozen experiments/m1-smoke-a4/frozen.json \
  --out experiments/m1-smoke-a4/trace_v2.jsonl
```

## 7. 实测覆盖（m1-smoke-a4，$0）

- v1：34 条（message 28、judge_call 1、assertion_eval 1、reward 1、db_snapshot 1、run_meta/run_end），
  `trace_sha256=90bbb54e8e4bf7ef5ce401f72c5070e103d097dd43c7f08b86e6f721f99936e3`；
- v2：44 条（model_call 18、tool_event 20、context 1、environment 1、verification 1、evaluation 1、
  run_meta/run_end），`trace_sha256=8c3bd9f9786701d9b99154ba2cc5c07fb6214c565f4529d9c96224e71ff3a5eb`；
- `validate_trace(trace_v2)` 通过；旧 trace 校验仍返回 `n_records=34` 且无 `schema_version` 字段。
- 回归：`m1-smoke-a1`（167 条、5 task，含 task 99 纯 DB reward）导出 213 条并通过，
  `trace_sha256=9c4656447ebd8a9100d151deacccdf0c54332704697542136dc0fca3e79ef872`。

## 8. 已知限制 / 待办

- v1 的 message 不落 system prompt 正文，故导出 `context.system_prompt_sha256=null`；新 recorder 路径应显式传入。
- `context.history_sha256` 取「首次模型调用前的消息」；v1 每次 model_call 的 `messages_sha256`
  取该时刻历史，导出后 call_id 带 task/trial 前缀、`run_meta.source_run_id` 指向 v1 run_id。
- v1 没有纠正事件与候选工具列表，`correction` 缺省、`tool_event.candidates` 在导出时为空数组；
  新 recorder 路径由 agent 适配层填。
- 九维 `dimensions={}` 的导出只是占位：D1–D9 判定属 M4；M1-7 只保证 schema 与 evidence_refs 可承载。
- Evaluator 的消费方字段评审（D1–D9/Gate/分母）到齐后，若有字段缺口按变更流程追加，不改已冻结的 v1。
