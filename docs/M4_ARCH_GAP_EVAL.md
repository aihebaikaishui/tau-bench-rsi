# M4 架构调整 A1 · Evaluator 独立核查（评估/实验侧差距）

- 日期：2026-12-04；执行 Evaluator；零付费（只读 + 本地校验命令，无模型调用）
- 范围：B4 基线可复现性、评估/实验侧七项能力差距（状态恢复/轨迹分叉/干预前后对照为主）、M3/M3.1 成果适用边界。与 Dev 盘点交叉比对用；本文只核查与判断，不写实现。

## 1. B4 基线可复现性核查（全部实测）

| 项 | 现状 | 证据 |
|---|---|---|
| 150 格正式产物 | 在位：`experiments/m2-4-b4/`（4522 条记录） | `validate_trace.py` → `OK … trace_sha256=8b9e6501…`（canonical-lines 契约过） |
| 46 格 Dev/Reg 产物 | 在位：`experiments/m2-5-b4-rollout/`（1383 条） | `validate_trace.py` → `OK … trace_sha256=762e0387…` |
| frozen.json 完整性 | 逐字节复现命令、任务清单（retail_50 × 3 trials）、seed 20261124、agent_features 组配置、预算批准记录全在档 | `frozen.json` `frozen.run.command` |
| 复现入口 | 命令在档但为**付费**（run_trace.py --agent enhanced --enhanced-group B4，网关 8787）；本轮零付费只核到「产物 + sha 契约 + 命令在档」，**未重跑** | 本表 |

v1 trace 记录覆盖（m2-4-b4 / m2-5-b4-rollout 实测计数）：`run_meta` 1、`message`（assistant/user/tool 三角色全记，actor=agent/user_simulator/environment）、`reward`（含 action_checks/env_assertions/db_check/reward_basis/费用全分解）、`db_snapshot`（**仅 final**，1/cell）、`judge_call`、`assertion_eval`、`run_end`。trace_v2 七类经 `export_from_v1` 只读转换可用；§2.3 三 GAP 在 B4 trace 同样成立（④ 仅 final 无 initial 快照、⑤ 零断言格无显式 N/A、⑥ correction=0），复核 71 在 m2-5-b4-rollout 实跑 `10 PASS / 3 GAP / 0 INCONSISTENT`。

## 2. 评估/实验侧能力差距（我的独立判断）

### 状态恢复
- **已有**：per-(task,trial) fresh orchestrator+env（run_trace.py:1936，`build_text_orchestrator(config, task, seed=args.seed+trial)`）——进程内天然隔离，无跨进程状态目录依赖；全角色消息 + tool_calls + 工具结果（含 execution_status/tool_error）逐条记录 → **从初始状态重放整条轨迹在原理上可行**（initial DB 可由 upstream env 构造确定性重建）。
- **缺失**：① 无 step/turn 级 DB 锚点——重建到 step-k 后无记录可校验「与原状态一致」（final sha 只有终点）；② 无 replay 工具（从 trace.jsonl + task_id 重建 step-k 上下文/状态的可执行件不存在）；③ enhanced agent 的 system prompt 无 in-trace 锚（frozen 记 `prompt_sha256=N/A`）——上下文重建只能靠代码+配置复算，无记录锚可校验。

### 轨迹分叉
- **缺失**：无 fork 入口（前缀重放 + 干预注入 + 后缀续跑）；采样非确定性使「逐 token 精确重放」不可得，分叉对照须配对设计（同输入重跑/多 trial）——gateway 是否支持采样 seed 透传**未测**。
- **可迁移**：paired_keys 四元组配方（task_id, trial, input_sha256, model_config_sha）与任务级 Bootstrap（stats_plan.py 已是 46 任务版、无 DSH 依赖）。

### 干预前后对照
- **已有**：判定层全链可复用（stats_plan 预注册 + validate/judge 两模式；r_i 口径可换为 reward/指标对照）；reward 记录全分解支持三层评估复算（M1-3 档③口径已在 B4 trace 上落地过）。
- **缺失**：B4 无 paired-run 驱动开关（G4 `--m31-pair46` 等价物）；input_sha256 冻结需 B4 侧配方（`build_task_text` 在 m3-5 driver，须适配 run_trace）；单格墙钟字段须核（reward 记录有 `duration_seconds`，口径与 wall_s 是否可比未核）。

## 3. M3/M3.1 成果对 B4 主线的适用边界

- **直接可用（运行时无关）**：`check_trace_completeness.py`（已在 B4 v1 trace 实跑）、7→8 映射表（PUBLIC_TRACE_SCHEMA.md）、三层评估复算口径、46 任务版配对 Bootstrap（stats_plan.py）、故障注入 8 类测试方法论（测试设计层）。
- **适配后可用**：paired_keys 冻结清单（改 B4 侧 input 定义）、stats_plan 输入源（改用进程内打点或 duration_seconds）、轨迹重放逻辑（m3-5 `segment_turns`/strict 重放思路，去掉 MCP/HTTP 层）。
- **DSH 特有、B4 进程内不再需要**：t0–t7 跨进程同钟打点、expected-state 状态落盘/fail-closed marker 机（fresh env 天然覆盖，但 fail-closed 测试纪律保留）、常驻 sidecar/streamable-http 传输、DSH 双前缀错误剥层（run_group.py `_normalize_error_text`）。

## 4. 结论

B4 基线**零付费级可复现**：产物在位、sha 契约实测通过、复现命令在档（付费级重跑未做、未测）。评估侧最大缺口是「根因验证三件套」的可执行件：**step 级状态锚点、replay/fork 工具、paired-run 开关**；判据与统计层（完整性校验、7→8 映射、配对 Bootstrap、三层复算）可直接复用 M3.1 成果。三项缺件均为新增只读观测或驱动开关，不触碰 C1 语义与官方评估——符合「最小补强」边界。

---

核查命令（原样）：`.venv/bin/python scripts/validate_trace.py experiments/m2-4-b4/trace.jsonl`、`… m2-5-b4-rollout/trace.jsonl`（输出见 §1 表）；记录计数与角色分布由本人对两份 trace.jsonl 逐行统计（python3 json 解析）。
