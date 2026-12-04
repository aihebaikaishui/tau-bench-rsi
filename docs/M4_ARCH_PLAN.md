# M4 架构调整 A2：B4 渐进式增强最小补强方案（草稿）

- 日期 2026-12-04；作者 Dev（基于 `M4_ARCH_GAP.md` 1c688c5 与 `M4_ARCH_GAP_EVAL.md` 80132c3）；零付费只设计；τ² 环境与评估机制不动
- 设计总则（用户四・原则）：增强版以 feature-flag 挂在 B4 旁路；**未启用干预时保持 B4 原执行语义**；不提前建设与研究无关的通用 Harness 功能

## 1. 缺失能力设计要点

### 1.1 三个干预层（进程内单点 hook，feature-flag 默认关）

| 层 | 落点（file:line） | 设计 | 记录 |
|---|---|---|---|
| 上下文干预 | `FeatureRuntime.prepare`（`features.py:820`）入口前查 step 索引 | `InterventionRegistry`：`(task,trial,step,type) → {inject/replace/delete}`；inject 复用 addendum 通道；replace/delete 只作用于发给模型的上下文构造，**不改 agent state 消息史**（干预是观测行为不是剧情改写） | trace_v2 `correction` 类新增生产者：`before_sha256/after_sha256/reason="intervention"/made_by` + 位置（step, kind） |
| 工具结果干预 | 装饰 `environment.get_response`（`orchestrator.py:339` 调用点包装，不改上游文件：构造 env 后包一层） | `(task,trial,call_id 或 tool_name+seq) → replacement`；**只替换返回 agent 的 ToolMessage，DB 不动**；断言测试「替换后 db_sha256 与未替换一致」（手法迁 `test_fi_state_corrupt`/G4 双臂对照） | 同 correction 类；另记 `result_replaced=true` 于 ToolMessage raw_data |
| 执行流程干预 | 生成侧短路起步：`EnhancedLLMAgent` 内按 step 查 registry 返回预置 AssistantMessage（不调模型）；loop 级（skip step/短路重放）留 `BaseOrchestrator` 子类方案为二期 | 短路 = 干预后对照的核心手段：同一前缀下跳过某步看下游变化 | correction 类 + run 级 `flow_interventions` 清单 |

**受控重放**：复用 `evaluate_simulation(strict_replay)` + db_snapshot 思路新增 `replay_runner`（只读工具）：从 trace.jsonl 重建 step-k 上下文/状态（initial DB 由 upstream env 确定性重建 + 逐步 strict 重放校验到 step-k 锚），供 fork 前缀。**依赖 1.3 的 step 级锚点**。

### 1.2 可靠性：run 级断点续跑

- **checkpoint manifest**（expected-state 状态机规则形状迁移，落盘机不迁）：每 step 后写 `checkpoint/<task>-<trial>/ck-<step>.json`（messages_sha、db_sha、seed、model_config_sha）+ `manifest.marker.phase=fresh|complete`；崩溃重启时 fresh=可从最近 ck 续跑、complete 后不再接受续跑（防重复计费）；sha 校验 fail-closed 拒续。R24 纪律保留（fail-closed/flock/原子写），**不引入跨进程状态目录**（B4 单进程，checkpoint 只是观测+恢复产物）。
- 验收：注入中断（kill -9 于 step-k）后续跑 reward 与一次性跑全等（假模型口径）。

### 1.3 可观测性：trace_v2 在线产出 + step 级锚点

- 三个现成挂点在线发 v2 记录：`prepare`→`context`（含 system_prompt_sha256——补 Evaluator 缺件 ③：enhanced prompt 不再记 N/A）、`generate` 返回→`model_call`、`select_tools`+工具结果→`tool_event`；`environment` 每 step 落 `db_sha256` 轻锚（**不落 db 正文**，final 才落 db，控制体量）——补「step 级 DB 锚点」缺件。
- `correction` 类由干预层成为生产者（§1.1）；零断言格显式 N/A、无纠正 missing 声明随 v2 在线化一并补（关闭 §2.3 GAP ⑤⑥）。
- 验收：`check_trace_completeness.py` 对在线 v2 实跑 `RESULT PASS`（0 GAP）或 GAP 显式列明。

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

三级测试纪律沿用 M3.1：正负向单测 + 故障注入（8 类矩阵手法直接迁移）+ 假模型配对（46 条 fixed input，reward 全等）。

## 3. LangGraph 正式结论：**不引入**

1. B4 七模块为固定顺序 pipeline（`features.py:802`），三类干预是单点 hook——**无图结构需求**，LangGraph 的核心抽象（节点/边/条件路由）在本需求下是冗余复杂度。
2. LangGraph 唯一相关能力 checkpoint+time-travel：B4 需要的是「step 锚点 + fork 重放」，自建成本（§1.2/§1.4，估 3–5 人日）**低于**引入图框架（loop 所有权迁移→与「保持 B4 原语义、不改上游」直接冲突；额外依赖/学习/回归成本）。
3. 与 Deep Agents/Pi Agent Core 对表：它们的 checkpoint 同样绑定自身 loop 所有权，结论同上。
4. **再评估触发条件**（如实标出）：若 M5 出现「多 Agent 协作编排」或「复杂条件流程实验」需求（预注册后），届时单独立项重评；本轮不预建设。

## 4. 实施阶段划分（全零付费，供 PM 出实施计划）

| 阶段 | 内容 | 依赖 | 验收标准 | 风险 |
|---|---|---|---|---|
| P0 trace_v2 在线产出 + step 锚 | §1.3 三挂点 + db_sha 轻锚 | 无 | completeness 实跑 GAP 显式清零/列明；与离线导出 sha 对账 | db_sha 逐 step 计算开销（需实测，>5%/step 则降频采样并记口径） |
| P1 干预 registry 三层 | §1.1 | P0（correction 记录） | 三层各 ≥2 正向 + ≥2 负向测试；flag 关逐字节等价；「替换不改 DB」断言 | 上下文 replace/delete 对 prefix-cache 的破坏（记 addendum 序列变化，如实标注为干预副作用） |
| P2 checkpoint + 断点续跑 | §1.2 | P0 | kill 注入续跑 reward 全等（假模型）；fail-closed 三态测试 | checkpoint 写入放大 IO（只存 sha 不存 db 正文） |
| P3 fork_runner + 配对对照 | §1.4 | P1+P2 | 46 条假模型配对 reward 全等复现 G4 结论；paired_keys 冻结清单 B4 版 | 采样非确定性使同前缀分叉不逐 token 可比（配对协议已覆盖，标注边界） |
| P4 真实模型语义验收 | 预注册 + 付费审批 | P0–P3 全过 + 用户批 | 干预前后语义对照（另行立项） | 付费（不在本轮，不预设额度） |

预计成本：P0–P3 全零付费（本地开发+假模型）；人日估 P0 2d / P1 3d / P2 2d / P3 3d。主要风险总览：① 逐 step 锚点性能开销未实测（P0 内实测决定采样率）；② 干预对 provider prefix-cache 的副作用（如实记录不掩盖）；③ gateway seed 透传未测（列 A3 待验）；④ 上游 orchestrator 子类化（二期）与「不改上游」边界的张力——一期全部避开 loop 改写。

## 5. 与 Evaluator 清单对表结果

- **一致**：最大缺口=状态恢复/轨迹分叉/配对开关三件套；三类干预单点 hook；统计/判据层直接迁移。
- **分歧已定稿**：① input_sha256 配方 → B4 用消息前缀 sha（§1.4）；② expected-state 落盘机 → Evaluator 判「不迁」，本方案折中为「规则形状迁给 checkpoint、落盘机不迁」（§1.2）；③ 墙钟口径 → duration_seconds（§1.4）；④ enhanced prompt in-trace 锚 → P0 补 system_prompt_sha256（§1.3）。
- **待验清单**（进 A3）：gateway 采样 seed 透传、逐 step db_sha 开销、`duration_seconds` 与 token 级延迟分解的口径衔接。
