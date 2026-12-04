# M4 架构调整 A1：B4 实现盘点 + 可复用成果 + 七项能力差距（初稿）

- 日期 2026-12-04；作者 Dev；零付费只读核查（上游以 `upstream/tau2-bench @ 768f3d8` 锁定版源码为准）；分支 feat/M0-4（基线 `719c19b`）
- 范围：仅核查与设计，不改 src 行为；结论供 A2/A3（补强方案与计划书更新）引用

## 1. B4 执行架构盘点（file:line）

**执行循环**：上游 `Orchestrator.run_loop`（`orchestrator.py:293` while 循环，`:765` max_steps 判定）拥有 loop；B4 只覆盖生成侧——`EnhancedLLMAgent._generate_next_message`（`src/retail_lab/agents/__init__.py:69-107`），每步 `prepare → 追加 addendum/incoming → select_tools → generate → post`，事件写进 `assistant.raw_data.retail_lab_features`（`:105-107`）。

**状态管理**：上游 `LLMAgentState`（`llm_agent.py:44`，消息列表 + system prompt）；环境状态在**进程内存**（每 simulation `Orchestrator.initialize` :156 新 env，`_execute_tool_calls` :337-343 直接改 DB）；addendum 持久化在 agent state（`__init__.py:85-91`，为 prefix-cache 顺序设计）。**无磁盘 checkpoint、无跨进程状态**。

**工具调用链路**：`orchestrator.py:339` `environment.get_response(tool_call)` 直调，无包装层；error 计数 `:340-342`（num_errors→max_errors 停止）。

**trace/日志（B4 路径实际覆盖）**：`scripts/run_trace.py` 落 8 种 record（message :911、judge_call :964、assertion_eval :1025、error :1043、reward :1089、db_snapshot :1128、run_meta :1166、run_end）+ frozen.json + `trace_sha256` 回填；写前过 `validate_trace`（`src/retail_lab/trace.py:527` E-V3 等，E-V1 空文件 :562）；重试率门禁（`RETRY_RATE_EXCEEDED.txt`）。**trace_v2 七类记录不在线产出**，仅有离线 `export_from_v1`（`src/retail_lab/trace_v2.py:433`）；correction 类**无生产者**。

**异常处理与重试**：上游 `generate` 结构化响应重试（`llm_utils.py:554,579-610`）；网关 5xx 由 litellm 层；B4 无 run 级断点续跑（崩溃即废，靠重跑）；成本护栏 = run_trace budget 块（:364-435）+ frozen 锁定（`ensure_locked`）。

**七模块挂点**：`FeatureRuntime`（`features.py:792`）固定顺序 `prepare(:820)/select_tools(:855)/post(:861)`；模块类：DynamicContext :479、Skills :513、Rag :562、ToolRouting :613、StateTracking :669、PolicyGuard :699、SelfCheck :727；配置冻结+sha 校验（:182-205）。

## 2. M3/M3.1 框架无关可复用成果

| 成果 | 来源 commit | 框架相关性 | 迁移成本 |
|---|---|---|---|
| expected-state 状态机（marker fresh/expected、fail-closed sha、flock） | `a417992`/`f8a26b9`（`mcp_bridge/server.py`） | 判定规则纯逻辑，仅磁盘目录耦合 | **适配**：抽 rule core（~150 行）为 `state_store` 模块，目录参数化；B4 用 checkpoint 目录替代 `RETAIL_MCP_STATE_DIR` |
| 故障注入测试手法（8 类：构造参数小阈值、子进程 rc 断言、双进程 flock、篡改注入） | `a417992`（`tests/test_m31_expected_state.py`） | 框架无关 | **直接复用**（改被测对象） |
| `scripts/check_trace_completeness.py`（判据①–⑦、PASS/GAP/INCONSISTENT） | `96cf212` | 只读 trace 记录，与运行时无关 | **直接复用** |
| 7→8 公开映射表 + 发布前置规则 | `96cf212`（PUBLIC_TRACE_SCHEMA.md） | 纯规范 | **直接复用** |
| `paired_keys.json` 配对键配方 + `stats_plan.py`（r_i/任务级 bootstrap/判定口径） | `514c822` + Evaluator G5 | 框架无关（B4 是 wall_s 语义不同但配对协议同构） | **适配**：B4 单进程无 invocation 层，input_sha 直接对构建消息序列取 |
| 同钟打点法（同一时钟、per-invocation 边界） | `39fa231`/`aba8700` | DSH 侧 marker 不迁；方法论迁 | **部分复用**：单进程退化为 perf_counter 分段（t_replay 概念消失） |
| `guard.py` CellGuard/BatchBudget（llm_calls/wall/cost 三闸） | m3-3（`experiments/m3-3/guard.py:73-135`） | 事件级喂入接口通用 | **适配**：喂 B4 的 message/generate 事件 |
| DSH bridge / DshRuntime / streamable-http sidecar | `a417992` 等 | DSH 主线停用 | **不迁移**（保留为历史对照） |

## 3. 七项能力差距清单（按用户三·表逐项）

| 能力 | B4 已有（证据） | 缺失 | 可迁移（来源） |
|---|---|---|---|
| 运行效率 | 单进程零跨进程（`__init__.py:72`，无 MCP/DSH/Node）；addendum prefix-cache 顺序（:85-91）；B4 54.8s vs C 组 121s 已有 2.2× 优势 | 无冷启动问题需治；需防新增干预层引入开销（要求：未启用干预时零额外模型调用/序列化） | 无需 |
| 运行可靠性 | 任务级隔离（每 simulation 新 env+state，`orchestrator.py:156`）；异常处理（`llm_utils.py:579` 重试、max_errors）；可复现（frozen+seed+`ensure_locked`，run_trace:47） | **run 级崩溃恢复/断点续跑不存在**（进程内存态，崩溃即重跑） | expected-state 状态机 → checkpoint manifest（§2 第 1 行，适配） |
| 可观测性 | trace.jsonl 8 种 record + E-V 校验 + features 事件（run_trace:911-1166）；db_snapshot + strict replay | trace_v2 七类**在线**产出（correction 无生产者、context/system_prompt_sha 为 null）；「应有数 vs 实际数」完整性判据未挂进 run 时 | check_trace_completeness（直接用）；trace_v2 recorder 挂 prepare/post/select_tools 三个现成点（适配，~1 天量级） |
| 上下文干预 | **天然落点已存在**：`FeatureRuntime.prepare` 即上下文注入点（addendum 注入已实现，报告 §2.4 I1）；tool_routing 即工具集干预 | 「指定步骤」的 replace/delete 与干预记录（位置/内容/结果）尚无 registry；in-process 模型下无需跨进程序，直接在 prepare 入口查 step 索引 | 干预记录格式可复用 trace_v2 `correction` 类（before/after sha + made_by） |
| 工具结果干预 | 严格区分「返回值 vs 真实状态」的先例：C 组 bridge 返回 ToolMessage 而 DB 只在一处写；B4 侧 `environment.get_response`（:339）**无包装层** | 缺一个 env 包装（装饰 get_response）：替换只作用于返回 agent 的 ToolMessage，DB 不动；in-process 装饰无 C 组双前缀/归一化问题（cf07 口径仅 C 组历史） | 干预记录 + 「替换不改 DB」断言测试手法（§2 第 2 行） |
| 执行流程干预 | strict replay 底座已有：`evaluate_simulation(strict_replay)` + `db_snapshot` = 事后受控重放可复现 | 跳过/替换/短路需 loop 级控制；B4 用上游 orchestrator 不改上游 → 两条路：a) 子类化 BaseOrchestrator（工作量中）；b) 生成侧短路（EnhancedLLMAgent 内覆盖一步生成，工作量小，覆盖 80% 场景） | 受控重放复用 strict replay；skip/short-circuit 走 b 起步 |
| 实验状态管理 | per-message sha（trace_v2 `_message_sha`）、db_snapshot 终态、frozen 配置 = 状态快照的现成材料 | 状态恢复（中途 checkpoint）、轨迹分叉（同前缀改后缀）、干预前后对照 runner 不存在 | expected-state → checkpoint；paired_keys/对照协议 → 干预前后同前缀配对（§2 第 5 行） |

**三类干预的进程内优势**：无需跨进程请求序/状态落盘/fail-closed 回灌——干预 hook 是同步函数调用，step 索引天然全局单调；唯一要补的是 checkpoint（否则长任务中断仍丢）。

## 4. LangGraph 初步笔记（A2 正式讨论）

- B4 七模块是**固定顺序 pipeline**（`features.py:802` 顺序表），无动态路由/分支需求；三类干预是**单点 hook**，不需要图结构。
- LangGraph 对 M4/M5 的潜在收益只在 checkpoint + time-travel（轨迹分叉重放）；但 B4 单进程内存态 + 已有 strict replay + db_snapshot，自建「message 序列 + env 终态」checkpoint 的成本**低于**引入图框架的迁移/学习/依赖成本（LangGraph 会替换 loop 所有权 → 与「保持 B4 原语义、不改上游」约束冲突）。
- **初步倾向：不引入**；以「in-process intervention registry + 轻量 checkpoint」满足三·表。A2 与 Deep Agents/Pi Agent Core 的 checkpoint 机制对表后再定稿。
