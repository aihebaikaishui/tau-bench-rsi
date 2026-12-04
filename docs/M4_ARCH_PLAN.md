# M4 架构调整 A2：B4 渐进式增强最小补强方案（B0 修订版）

- 日期 2026-12-04；作者 Dev（基于 `M4_ARCH_GAP.md` 1c688c5 与 `M4_ARCH_GAP_EVAL.md` 80132c3）；零付费只设计；τ² 环境与评估机制不动
- **本版**：方案已获用户原则批准（2026-12-04，PC-026 APPROVED）；按 ChatGPT 独立审查五点补充修订（§1.2 状态恢复机制、§1.1 模型替换、§1.3 P0 三缺陷修复、§2 假模型测试矩阵；第 5 点 V3 §1 笔误由 PM 修，不在本文件）
- 设计总则（用户四・原则）：增强版以 feature-flag 挂在 B4 旁路；**未启用干预时保持 B4 原执行语义**；不提前建设与研究无关的通用 Harness 功能

## 1. 缺失能力设计要点

### 1.1 三个干预层（进程内单点 hook，feature-flag 默认关）

| 层 | 落点（file:line） | 设计 | 记录 |
|---|---|---|---|
| 上下文干预 | `FeatureRuntime.prepare`（`features.py:820`）入口前查 step 索引 | `InterventionRegistry`：`(task,trial,step,type) → {inject/replace/delete}`；inject 复用 addendum 通道；replace/delete 只作用于发给模型的上下文构造，**不改 agent state 消息史**（干预是观测行为不是剧情改写） | trace_v2 `correction` 类新增生产者：`before_sha256/after_sha256/reason="intervention"/made_by` + 位置（step, kind） |
| 工具结果干预 | 装饰 `environment.get_response`（`orchestrator.py:339` 调用点包装，不改上游文件：构造 env 后包一层） | `(task,trial,call_id 或 tool_name+seq) → replacement`；**只替换返回 agent 的 ToolMessage，DB 不动**；断言测试「替换后 db_sha256 与未替换一致」（手法迁 `test_fi_state_corrupt`/G4 双臂对照） | 同 correction 类；另记 `result_replaced=true` 于 ToolMessage raw_data |
| 执行流程干预 | 生成侧短路起步：`EnhancedLLMAgent` 内按 step 查 registry 返回预置 AssistantMessage（不调模型）；loop 级（skip step/短路重放）留 `BaseOrchestrator` 子类方案为二期 | 短路 = 干预后对照的核心手段：同一前缀下跳过某步看下游变化 | correction 类 + run 级 `flow_interventions` 清单 |
| **模型替换**（用户五点之 2） | `EnhancedLLMAgent` 的 `generate` 调用点（`agents/__init__.py:93`）可插拔：registry 按 `(task,trial,step[, actor])` 替换为另一模型配置或**确定性剧本响应**（假模型，按 step/call 键控） | 覆盖 V2.1:218/397 四类根因验证的第 4 类（前三类：Oracle Context=§1.1 上下文注入、前缀重放=§1.2 replay、工具结果替换=§1.1 工具层）；**假模型替换属 P0–P3 零付费**，真实模型替换（换 agent/user/judge 模型配置）**留 P4 付费另立项**，边界写死：P3 只验机制，不验真实语义 | correction 类（`made_by="model_replacement"`）+ model_call 记录实际所用模型标识 |

**受控重放**：复用 `evaluate_simulation(strict_replay)` + db_snapshot 思路新增 `replay_runner`（只读工具）：从 trace.jsonl 重建 step-k 上下文/状态（initial DB 由 upstream env 确定性重建 + 逐步 strict 重放校验到 step-k 锚），供 fork 前缀。**依赖 1.3 的 step 级锚点**。

### 1.2 可靠性：checkpoint 真实状态恢复 + 断点续跑（用户五点之 1）

**边界**：哈希只**校验**、不恢复；恢复靠 checkpoint 存的**真实状态载体**。每 step 落 `checkpoint/<task>-<trial>/ck-<step>.json`，内容四件：

| 恢复对象 | 载体 | 恢复方法 |
|---|---|---|
| Agent 消息史 | 逐条序列化的 System/User/Assistant/Tool 消息（含 raw_data）+ `messages_sha256` | 重建 `LLMAgentState`（`llm_agent.py:44`）：system_messages + 消息列表逐条回放构造 |
| User Simulator 状态 | user sim `UserState` 序列化 + 对话位置（最近 incoming、是否停机） | 传回 `generate_next_message(incoming, state)` 续跑 |
| Environment/DB | **完整 DB dump**（不只 sha；正文才是恢复载体）+ `db_sha256` 校验值 | `RetailDB.model_validate(dump)` 载入 env；sha 先校验后载入，不符 fail-closed 拒续 |
| 执行位置 | step 索引 + turn 游标（下一动作：agent 生成 / user 生成 / tool 结果待处理） | loop 从游标处继续，不重放已完步 |

**replay 与 checkpoint 的依赖顺序**：replay（从 initial DB 逐步 strict 重放记录的工具调用到 step-k）是**推导原语**，可独立重建任意 step 状态，但 O(k) 且依赖记录完备；checkpoint 是**快照原语**，O(1) 恢复但只恢复已存点。依赖关系：① checkpoint 写盘时用 replay 无关（直接取活对象 dump）；② 恢复优先读最近 ck-k，**用 replay 从 ck-k 重放到崩溃点补齐**（ck 之后 ≤1 step）；③ P3 fork 前缀重建用 replay（从 initial 或最近 ck 起点，二选一记录在 fork 产物里）；④ replay 重放结果与 ck sha 对账——两者独立算出同 sha 才可信（互为校验）。`manifest.marker.phase=ckpt_pending|ckpt_complete`（沿用复核 73 M73-2 命名）：pending=可续跑、complete=拒绝续跑（防重复计费）；原子写 + flock 纪律沿用，**不引入跨进程状态目录**。
- 验收：注入中断（kill -9 于 step-k）后续跑 reward 与一次性跑全等（假模型口径）；ck sha 与 replay 重算 sha 一致。

### 1.3 可观测性：trace_v2 在线产出 + step 级锚点 + P0 三缺陷修复（用户五点之 3）

- 三个现成挂点在线发 v2 记录：`prepare`→`context`（含 system_prompt_sha256——补 Evaluator 缺件 ③：enhanced prompt 不再记 N/A）、`generate` 返回→`model_call`、`select_tools`+工具结果→`tool_event`；`environment` 每 step 落 `db_sha256` 轻锚（**不落 db 正文**，final 才落 db，控制体量）——补「step 级 DB 锚点」缺件。
- `correction` 类由干预层成为生产者（§1.1）；零断言格显式 N/A、无纠正 missing 声明随 v2 在线化一并补（关闭 §2.3 GAP ⑤⑥）。
- **P0 三缺陷修复**（ChatGPT 独立审查发现，`check_trace_completeness.py` 96cf212 版实存）：
  1. **verification 一一对应**：现判据⑤对 assertion_eval↔verification 仅 PASS 不断言（「见①③同源」是空引）；修为按 locator（task,trial,assertion_index）与源记录 1:1 逐条对账，缺/多即 INCONSISTENT；
  2. **orphan_result**：现判据③只把 call↔result 不匹配算进未配对 call，孤儿 result（无 call）未参与 FAIL 判定；修为孤儿 result 即 INCONSISTENT（导出器对断链 result 显式 unknown 语义除外，须带 missing 说明）；
  3. **后向可达含顺序**：现判据⑦只验 ref 可解析（unresolved），未验「目标记录在引用者之前」；修为 `sha_index[target] < 发出序号` 才算后向可达。
- **在线/离线一致性**：同 run 的在线 v2 记录与 `export_from_v1` 离线导出按**共有字段**逐条对账（共有字段 canonical sha 相等；在线独有字段如 step 锚另列差异表，不算不一致但须显式）。
- **新证据独立验收**：逐 step db_sha 锚（live env dump 复算 sha vs 锚，独立单测）与 prompt sha（实际 system prompt 复算 vs 记录）不依赖判据脚本自证，各配独立测试。
- 验收：三缺陷修复各配篡改负向测试（对 96cf212 版是新增检出能力）；completeness 对在线 v2 实跑 `RESULT PASS`（0 GAP）或 GAP 显式列明。

### 1.4 实验状态管理：分叉 runner + 配对对照

- `fork_runner`：读 checkpoint step-k 锚 → 注入干预 → 续跑到终局 → 双臂产物（baseline/candidate）按 G4 同构协议落盘。
- **paired_keys B4 配方定稿**（对表分歧 ①）：`input_sha256 = sha256(canonical_json(消息前缀))` 于干预锚点 step（复用 `trace_v2._history_sha` 语义，非 DSH 的 build_task_text）；`model_config_sha` 复用 M31_MODEL_CONFIG 式 canonical（不含密钥）。
- **单格墙钟口径定稿**（对表分歧 ③）：统一用 v1 reward 记录 `duration_seconds`（两臂同源），G4 的 wall_s 是 DSH driver 口径不沿用。
- 采样非确定性（Evaluator 缺件）：fork 不追求逐 token 重放；对照判定用配对 Bootstrap（stats_plan 直接迁移，r_i 换 reward/指标即可）；gateway seed 透传**未测**，列 A3 待验项。

## 2. feature-flag 与语义等价保证

| 机制 | flag | 默认 | 等价性验证 |
|---|---|---|---|
| 干预 registry（三层） | `RETAIL_INTERVENTION_CONFIG`（路径） | 关（不设 env 零行为，同 G4 marker 门） | 假输入对照：同一 trace 输入跑 flag 开/关，逐条 diff `retail_lab_features` 事件与消息序列，须逐字节等价 |
| checkpoint/断点续跑 | `RETAIL_CHECKPOINT_DIR` | 关 | 开而不崩溃时只增 ck 文件，run 产物 sha 不变；关时磁盘零工件（断言测试，同 `test_expected_state_off_keeps_legacy_behavior` 手法） |
| trace_v2 在线产出 | `--trace-v2-out` | 关 | v2 记录与 `export_from_v1` 离线导出对同 run 逐条 sha 对账 |

三级测试纪律沿用 M3.1（正负向单测 + 故障注入 8 类手法迁移），测试矩阵按用户五点之 4 **扩展**：

| 测试类 | 内容 | 阶段 |
|---|---|---|
| 假模型工具读写 | 剧本化假模型发出真实工具调用（读+写），工具真的打到 τ² env、DB 真的变化，db_sha 锚校验 | P0/P1 |
| 工具失败注入 | env 报错路径（非法参数→ToolMessage error）、连续失败→max_errors 终止 | P1 |
| 多轮交互 | 剧本多轮（≥5 轮、含 tool 往返与 user 追问），消息史/前缀游标正确 | P1 |
| 状态恢复 | kill -9 于 step-k 续跑 reward 全等（§1.2 验收） | P2 |
| 干预前后行为对照 | 同前缀 baseline/candidate 双臂：上下文注入/工具结果替换/流程短路/模型替换四类各跑对照，行为差异**恰为干预设计效果**（delta 断言） | P1–P3 |
| 46 格固定响应等价 | 原 G4 口径，**降级为传输层/等价回归测试**，不再是唯一验收 | 每阶段回归 |

语义等价验证保持三层：flag 关=磁盘零工件断言；flag 开无干预=消息序列逐字节等价（对照真实 features 事件）；干预开=delta 断言（差异恰为干预效果，不多不少）。

## 3. LangGraph 正式结论：**不引入**

1. B4 七模块为固定顺序 pipeline（`features.py:802`），三类干预是单点 hook——**无图结构需求**，LangGraph 的核心抽象（节点/边/条件路由）在本需求下是冗余复杂度。
2. LangGraph 唯一相关能力 checkpoint+time-travel：B4 需要的是「step 锚点 + fork 重放」，自建成本（§1.2/§1.4，估 3–5 人日）**低于**引入图框架（loop 所有权迁移→与「保持 B4 原语义、不改上游」直接冲突；额外依赖/学习/回归成本）。
3. 与 Deep Agents/Pi Agent Core 对表：它们的 checkpoint 同样绑定自身 loop 所有权，结论同上。
4. **再评估触发条件**（如实标出）：若 M5 出现「多 Agent 协作编排」或「复杂条件流程实验」需求（预注册后），届时单独立项重评；本轮不预建设。

## 4. 实施阶段划分（全零付费，供 PM 出实施计划）

| 阶段 | 内容 | 依赖 | 验收标准 | 风险 |
|---|---|---|---|---|
| P0 trace_v2 在线产出 + step 锚 + **判据三缺陷修复** | §1.3 三挂点 + db_sha 轻锚 + verification 1:1 / orphan_result / 后向可达顺序（含各篡改负向测试） | 无 | completeness 实跑 GAP 显式清零/列明；与离线导出共有字段对账；三缺陷负向测试可检出 | db_sha 逐 step 计算开销（需实测，>5%/step 则降频采样并记口径） |
| P1 干预 registry 三层 + **模型替换** | §1.1（含模型替换可插拔点，假模型剧本） | P0（correction 记录） | 三层+替换各 ≥2 正向 + ≥2 负向；flag 关逐字节等价；「替换不改 DB」断言；假模型矩阵工具读写/失败/多轮类全绿 | 上下文 replace/delete 对 prefix-cache 的破坏（记 addendum 序列变化，如实标注为干预副作用） |
| P2 checkpoint + 真实状态恢复 | §1.2（含完整 DB dump 载体 + replay 对账） | P0 | kill 注入续跑 reward 全等（假模型）；状态恢复类测试全绿；ck sha 与 replay 重算一致；fail-closed 三态测试 | checkpoint 写完整 DB dump 放大 IO（每 step dump 体量实测，超阈值则隔步快照 + replay 补齐，§1.2 依赖顺序已支持） |
| P3 fork_runner + 配对对照 | §1.4 | P1+P2 | 46 条假模型配对 reward 全等复现 G4 结论（回归口径）；四类根因验证机制各跑通一次假模型对照；paired_keys 冻结清单 B4 版 | 采样非确定性使同前缀分叉不逐 token 可比（配对协议已覆盖，标注边界） |
| P4 真实模型语义验收（含真实模型替换） | 预注册 + 付费审批 | P0–P3 全过 + 用户批 | 干预前后语义对照 + 真实模型替换对照（另行立项） | 付费（不在本轮，不预设额度） |

预计成本：P0–P3 全零付费（本地开发+假模型）；人日估 P0 2.5d / P1 3.5d / P2 2.5d / P3 3d（含五点补充增量）。主要风险总览：① 逐 step 锚点与 DB dump 开销未实测（P0/P2 内实测决定采样率）；② 干预对 provider prefix-cache 的副作用（如实记录不掩盖）；③ gateway seed 透传未测（列待验）；④ 上游 orchestrator 子类化（二期）与「不改上游」边界的张力——一期全部避开 loop 改写。

## 5. 与 Evaluator 清单对表结果

- **一致**：最大缺口=状态恢复/轨迹分叉/配对开关三件套；三类干预单点 hook；统计/判据层直接迁移。
- **分歧已定稿**：① input_sha256 配方 → B4 用消息前缀 sha（§1.4）；② expected-state 落盘机 → Evaluator 判「不迁」，本方案折中为「规则形状迁给 checkpoint、落盘机不迁」（§1.2）；③ 墙钟口径 → duration_seconds（§1.4）；④ enhanced prompt in-trace 锚 → P0 补 system_prompt_sha256（§1.3）。
- **待验清单**（进 A3）：gateway 采样 seed 透传、逐 step db_sha 开销、`duration_seconds` 与 token 级延迟分解的口径衔接。
