# M4/P4 前置门禁评估（C1 · Dev · 零付费只评估不实现）

- 日期 2026-12-04；依据用户 2026-12-04 有保留接受的四条保留点（ChatGPT 基于 e301993 独立审查）；本文只做可行性/改动范围/风险评估，实现待 P4 批准
- 锚点：上游锁定版 `upstream/tau2-bench @ 768f3d8`；P0–P3 交付 `7fb1975…ce2f10b`

## ① sim_runtime 与 B4 原生 Orchestrator 语义一致性 + 正式链路接入

**现状语义差异面**（run_sim 是 P2/P3 测试用自建循环，非正式链路）：

| 维度 | 原生 Orchestrator | run_sim 现状 | 风险 |
|---|---|---|---|
| 消息机 | 角色-角色状态机（from/to_role，`step()` :168；agent/user 侧文本-工具调用合法性校验 :740-753） | 简化 user→agent 循环 | agent 纯文本轮、非法消息等边界行为不同 |
| 工具执行 | `_execute_tool_calls` :327-343，**error 计数 → max_errors=10 → TOO_MANY_ERRORS** | 不计数 error，不因错误终止 | 连续工具失败时终局不同 |
| termination | AGENT_STOP(:576 等)/USER_STOP/MAX_STEPS/TOO_MANY_ERRORS/USER_ERROR/AGENT_ERROR/timeout（`_check_termination` :755-772） | 仅 user_stop/max_steps | evaluator 只认官方 termination_reason 集合 |
| 环境初始化 | `initialize()` :156 → task.initial_state 的 initialization_data/actions + message_history | fresh `get_environment()` | 带 initial_state 的 task 行为不同 |
| 产物 | `_finalize` 构造官方 `SimulationRun`（stop 信号、成本、evaluator 消费对象） | 返回 dict | 官方 evaluate_simulation 无法直接消费 |

**验证方法（可零付费）**：同一无状态假模型 + 同剧本 + 3–5 条 Dev 任务，双循环（run_sim vs `build_text_orchestrator` 原生 run）逐消息 diff：消息序列/工具调用与结果/termination/db 终态 sha；差异面按上表白名单断言（1.5 人日）。

**正式链路接入路线取舍**：
- **推荐 B：增强功能挂回原生 Orchestrator**——正式链路 = run_trace 原生 orchestrator；agent 侧干预/在线 trace 已在 `EnhancedLLMAgent` 天然生效；env 侧 `wrap_get_response` 是 env 级装饰不进 loop；checkpoint 需在 **step 边界**挂钩（现为 agent 生成后保存，边界差一拍，须在一致性验证里显式对齐——子类 `BaseOrchestrator` 只 override `step()` 包装，不改上游文件，与「不改上游」约束兼容）。官方 Evaluator 直接消费 `_finalize` 的 SimulationRun，零额外接入。sim_runtime/run_sim **降级为离线分析/根因验证工具**，不再充当正式链路。
- 备选 A（sim_runtime 收敛进 run_trace）：需复刻全部上表语义 → 成本高于 B 且永远追着上游走，不推荐。
- 工作量：B 路线机制实现+零付费一致性测试约 2.5 人日；**端到端真实 UserSim/judge 链路只能付费验证**（机制可零付费就绪），纳入付费探针的探针 1（正式链路兼容）。

## ② 逐步 Context 记录：模型原始输出 / Policy Guard 决策 / 实际执行三分

**现状**：三分数据其实都已在线产出，**缺的是关联键与显式标记**——
- 模型原始输出：`model_call.response_sha256`（post 裁剪**前**的 assistant，含全量 tool_calls）；
- Policy Guard 决策：`retail_lab_features` 事件（status/violations/kept_call_ids/fallback_text，已入 raw_data 与 v1 trace）；
- 实际执行：tool_event（call 侧=原始 tool_calls，result 侧=env 真实返回）。
**缺口**：三者无互相引用（correction/tool_event 无 model_call_ref；被 Policy Guard 拦下的调用无「未执行」显式标记，须从 kept_call_ids 差集推）。

**方案要点（可零付费）**：model_call 增 `policy_guard_ref`/`all_call_ids`/`kept_call_ids` 三字段；tool_event call 侧增 `executed: true|false`（按 kept 差集）；correction 增 `model_call_ref`；在线 emitter 三挂点扩展 + 单测 + 在线/离线对账更新。约 1 人日。风险：低（纯增量字段）；注意 features 事件在 raw_data 的既有 v1 契约不变。

## ③ 干预精确隔离：task/trial/step/call_id 定位

**现状**：registry 顶层单 `task_id`、`(task_id, step)` 查表、call_id 精配；fork/resume 经 CheckpointStore 的 task-trial 目录天然隔离；**trial 不在 registry 键内**；B3 为 fork 便利加了 `call_id:"*"` 通配（Evaluator FINDING-1 修复时引入）——正是「可能影响非目标调用」的风险点。

**方案要点（可零付费）**：registry 键扩为 `(task_id, trial, step[, call_id])`（trial=-1 表通配，必填化）；通配收紧为**显式 opt-in 且一次性消费**（`call_id:"*"` → 须配 `once: true`，首次匹配即失效并写记录；默认仍精配）；干预记录补定位四元组与 once 消费标记。约 1 人日。风险：低；现有测试全部用精配（仅 P3 类③用通配，改 once 后断言不破）。

## ④ Checkpoint 完整性校验补齐

**现状**：四要素恢复 + db_sha fail-closed + marker pending/complete + replay 对账。
**缺口**：a) **配置一致性**——恢复时 agent 的 model/feature 配置与 ck 生成时不一致则轨迹不可比（现无校验）；b) 恢复后 **invariants 断言**（消息角色交替合法性、incoming 与消息史末条一致性）；c) marker 与 ck 文件集一致性（complete 但缺末 step ck 的情况）；d) ck 的 system_prompt sha 与在线 context 锚对账。

**方案要点（可零付费）**：ck 增 `config_sha`（model_config_sha + feature groups_sha 同 M31_MODEL_CONFIG 式 canonical）；restore 校验 config_sha 不符 fail-closed（允许显式 override 供模型替换实验，须记 override 标记）；invariant 断言进 restore；marker/ck 一致性检查进 CheckpointStore。约 1 人日。风险：低；注意 fork 只读通道同样过校验（只读不改但校验不减）。

## 工作量与零付费汇总

| 门禁 | 零付费可否 | 改动范围 | 人日 | 需付费验证的残余 |
|---|---|---|---|---|
| ① 语义一致性验证 | **可**（假模型双循环） | sim_runtime 一致性测试 + BaseOrchestrator 子类 step 钩（src/retail_lab/orch_adapter.py 新文件 + run_trace 接线） | 1.5 + 2.5 | 真实 UserSim/judge 端到端（探针 1） |
| ② 三分 Context | **可** | online_trace/trace_v2 字段 + 测试 | 1 | 无 |
| ③ 干预隔离 | **可** | interventions + 测试 | 1 | 无 |
| ④ ck 完整性 | **可** | sim_runtime + 测试 | 1 | 无 |
| 合计 | 四项机制全可零付费就绪 |  | **7** | 端到端语义留付费探针 |

主要风险：① 子类化 Orchestrator 与「不改上游」的张力——override 只包 `step()`/`_finalize` 外壳，内部仍调 super()，上游升级面小；② step 边界 vs agent 生成边界的 ck 语义差一拍——一致性验证中显式对齐并写入文档；③ 一致性验证若发现 run_sim 有真实 bug，按发现如实上报（预期内，正是该门禁的目的）。

*本文件不写实现；P4 批准后按上表实施，付费探针方案与成本由 Evaluator 另出。*
