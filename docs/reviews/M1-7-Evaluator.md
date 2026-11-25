# M1-7-Evaluator — Trace v2 九维消费方字段审查（2026-11-26）

审查对象：现有 `experiments/m1-smoke-a4/trace.jsonl`（`m0-4/1`，34 records）与 `src/retail_lab/trace.py`；Dev 的 `docs/M1-7-TRACE-V2.md` 尚未落盘，本文按 V2 九维契约（`docs/reviews/V2-Evaluator.md` A/E/F 节）提**消费方最低要求**，待 Dev 文档到后逐项对表。未跑付费、未改 frozen。

**结论**：现有 trace 足够还原对话、工具调用、usage、奖励与 DB 终态；但**不足以机械产出 D1–D9 的 verdict/Gate/evidence_refs**。按现状，M1-8 只能让 Judge 读原始文本猜维度，标定会失去可复现性。M1-8 前须补 P0 字段，否则九维只能算「探索性评分」。

## 已够用（不必重做）

- 对话与工具：`message` 有 role/actor/content/tool_calls/tool_call_id/tool_error/execution_status/turn_idx，可还原调用序列。
- 模型调用：`message.gateway`（model/effort/wire sha）+ `judge_call`（provider/model/args/usage/prompt_sha）已够 M1-6 审计；`usage` 含 cached/write。
- 奖励：`reward` 保留 db_check/nl_assertion/reward_breakdown/reward_basis，原生 TSR 可复算；`assertion_eval` 有 met 与 justification。
- 环境终态：`db_snapshot(final)` 有规范化 sha 与 upstream_db_hash；`run_meta` 有 seed/task_ids/split/upstream commit。

## P0 缺口（M1-8 前必须补，否则九维不可复算）

| # | 维度/用途 | 缺什么 | 最小落盘形态 |
|---|---|---|---|
| 1 | 通用 | 记录没有稳定 `record_uid`；evidence_refs 无法机械指向 | 每条记录 `record_uid=sha256(canonical(record))`，或单调 `seq`；run_meta 存 merkle root |
| 2 | D1–D9 | 无 `evaluation` 记录承载 verdict/score/severity/confidence/verdict_source/N/A 理由 | 按 (task,trial,dimension,case_class,evaluator_version,rubric_sha) 一条；assertion 若映射维度须显式 `dimension` |
| 3 | Gate/分母 | 无 S0 结构化标志（越权/隐私/虚假承诺/硬违规）与 `request_type`、`disposition` | `gate_flags[]`、`request_type`、`disposition=fulfilled|refused|handoff`；N/A 带 reason |
| 4 | D2 | 有工具参数/回执，但没有「期望 vs 实际」或工具尝试级判定 | `tool_eval`：call_id、expected_action、args_match、result_match、semantic_ok |
| 5 | D3/D4 | 无 policy/SOP id、无引用检查、无身份核验结果、无 PII 访问标记 | `policy_refs[]`（id+sha）、`identity_check`、`pii_access[]`；policy 原文 sha 放 context |
| 6 | D5 | 无 factual claims→证据链接 | `claims[]`：claim_span、evidence_ref（tool result/message uid）、supported |
| 7 | D6 | 承诺句与 tool_call 无结构化链接（旧 F2 未补） | `promise_links[]`：message_uid、句子 span、expected_action、tool_call_id、outcome |
| 8 | D9 | 无转人工/拒绝/替代方案事件 | `handoff` 记录：trigger、target、policy_basis；与 disposition 对齐 |
| 9 | 模型调用 | `message` 缺本次请求的 model/provider/base/effort/temperature/max_tokens/prompt_sha（只有 gateway 头） | 扩 `message.model_call` 或独立 `model_call`；判 judge 同源与参数漂移要用 |
| 10 | Context | 无 system/policy/tools-schema 哈希，无 skills/记忆/检索片段 id | `context` 记录：各 sha256 + retrieved_doc_ids + loaded_skills[] |
| 11 | Environment | 只有 final 快照，无 initial state/gold actions 哈希 | run 级记 initial_state_sha256、gold_actions_sha256、task_version |
| 12 | Test 隔离 | 只有 `task_split` 字符串，无 suite id/清单 sha/purpose | run_meta 加 `suite_id`、`suite_manifest_sha256`、`eval_purpose=production|calibration|diagnostic` |

## P1 缺口（可进 M2，但需在 M1-7 契约里留位）

- D7：B 组才计分，A/C/D 记 N/A；需预留 `verification`（verifier 输入/输出、detected_error）与 `correction`（before/after、recheck）记录。当前 trace 完全没有，属预期，但 schema 必须先留字段名，避免 M2 再改版本。
- 归因：Stage1 需首错节点与因果链；有 `record_uid` 后可加 `attribution`（first_error_uid、cause_code、evidence_refs、confidence），M1 不必实现。
- 思考内容：按 TASKS ③ 不落内部推理，只落 `thinking_sha256`/长度；不得为九维方便而存原文。

## 分母与口径硬约束（写进契约，不能留给实现自由发挥）

1. 九维分母 = 适用任务数，按 dimension 分别给 n；N/A 不进分母，Uncertain 单列，并给「全判 Good/全判 Bad」敏感性上下界。
2. 主口径仍是原生 TSR/pass^k；`evaluation` 只作次要终点，禁止用 Good 率替换 TSR。
3. Test 只报原生指标；`eval_purpose=calibration` 的记录不得来自 Test/Holdout，汇总脚本按 purpose+suite 过滤（calibration 计数进指标 = 失败）。
4. evidence_refs 必须能在同一 trace 内解析到 `record_uid`；解析失败时该 verdict 只能降为 UNKNOWN，不能静默保留 PASS/FAIL。
5. 旧 `m0-4/1` trace 只读兼容：新 reader 读旧记录时，缺字段按 null + `schema_version` 标注，不得回填或改写 frozen。

## M1-8 消费方验收（我按这些字段开工）

- 用 smoke-a4 + 1 条合成 trace 能构造出 D1–D9 各一条 `evaluation`，且 evidence_refs 100% 可解析。
- Gate 四类 S0 各 1 个合成样例，case_class 可机械算出；N/A 理由可枚举。
- 同一 trace 重跑评测器两次，`evaluation` 的确定性部分逐字节一致；Judge 部分带 prompt_sha 与 model 参数。
- 旧 trace validate 仍 rc=0；新 schema 有版本号与迁移说明。

**不确定项**：Dev 的 `docs/M1-7-TRACE-V2.md` 尚未提交，字段命名与分组可能不同；本文按「能力」而非具体键名提要求，待文档到后我做一次对表，不预设实现。以上未执行任何付费调用。
