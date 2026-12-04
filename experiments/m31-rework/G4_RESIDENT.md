# M3.1 G4 交付报告：常驻 bridge 原型 + expected-state + 46 条配对

- 日期 2026-12-04；执行 Dev；零付费（假模型/假用户，全程无网关凭证，驱动强制清 `KARE_GATEWAY_KEY`）
- 实现提交 `a417992`（feat(M3.1-G4)）；配对跑提交见下
- 分支 feat/M0-4；C1 core 语义零改动；Test50/Holdout18 未碰

## 1. 交付物

| 项 | 位置 |
|---|---|
| expected-state 状态机（§2.4 六条，marker.phase fresh/expected） | `src/retail_lab/mcp_bridge/server.py`（`write_fresh_marker`/`_read_marker`/`BridgeStateMissing`；`env_for`/`_persist_after_write`/`reset_task_state` 接线） |
| 常驻 sidecar HTTP 传输层 | `src/retail_lab/mcp_bridge/http_server.py`（streamable-http，POST /mcp/<task>/<trial> 路由 + /admin/reset 管理面）；`__main__.py --serve-http` |
| driver 配对跑 | `experiments/m3-5/run_group.py --m31-pair46 --m31-arm baseline\|candidate`（feature-flag 默认关；同钟打点沿用） |
| 单测/故障注入 | `tests/test_m31_expected_state.py`（expected-state 5 指定测试 + 2 补充 + 故障注入 8 类） |
| 配对产物 | `experiments/m31-rework/paired_keys.json`（46 键 + 配方）、`pair46/{baseline,candidate}/<run>-<tid>-0.json`（46×2 格）、`pair46-{baseline,candidate}-<RUN_ID>.json`（汇总+92 invocation 逐条时间戳） |
| 口径差注（复核 70 R1） | `input_sha256` 实现为 **sha256(canonical_json({n_steps, texts}))**（`run_group.py::_m31_canonical_sha`，键排序紧凑分隔）——§5.2 字面写的是对文本逐字 UTF-8 做 sha256；包装差使两者数值不同但确定性等价，配方已随 `paired_keys.json` 的 `input_sha256_recipe` 字段冻结，两臂同一实现故配对有效性不受影响 |
| 归档差注（复核 70 R5） | sidecar marker jsonl（`clock-markers/<RUN_ID>-sidecar.jsonl`）是调试/观测产物，与正式 run 的 per-cell marker 并存于同一目录；公开归档时须按用途区分，不得混入正式实验证据集 |

## 2. expected-state 六条规则 → 测试映射（全绿）

| 规则 | 测试 |
|---|---|
| 1+2 fresh 首次/首写后 expected | `test_first_use_with_fresh_marker_initializes` |
| 3 expected+state 校验回灌 | 同上（b2 回灌段） |
| 4 expected+state 缺失禁 fresh | `test_expected_state_missing_fails_closed`（+子进程 rc≠0 版 `test_fi_expected_state_missing`） |
| 5a fresh 后崩溃重试仍 fresh | `test_reset_clears_marker`（重建 fresh）+ `test_first_use_…` |
| 5b state 在/marker 仍 fresh → 回灌补 expected | `test_state_exists_with_fresh_marker_recovers` |
| 6 reset 删 state+marker 重建 fresh | `test_reset_clears_marker` |
| 补充：expected 模式缺 marker 拒绝 / 默认关时零行为 | `test_expected_state_missing_marker_rejected` / `test_expected_state_off_keeps_legacy_behavior` |

R24 语义保持：per-(task,trial) 落盘、fail-closed sha、flock、reset_task_state 全部原路径未动；marker 是**增量门**（默认关 = m3-5 正式 150 格路径零变化，`test_expected_state_off_keeps_legacy_behavior` 断言无 marker 工件）。

## 3. 故障注入矩阵（报告 v1.4 §6，Chief 点名 8 类全绿）

| 场景 | 测试 | 断言要点 |
|---|---|---|
| ① LLM 调用上限 | `test_fi_llm_calls_guard` | guard.py:104 严格 `>`：第 41 次 usage 事件触闸 `llm_calls_exceeded`、不可恢复、不再喂 |
| ② 墙钟 | `test_fi_wall_clock_guard` | `wall_clock_exceeded`；构造时刻起算（:83/:89），负阈值注入即触 |
| ③ 单格成本 | `test_fi_cell_cost_guard` | `cell_cost_exceeded`（假 usage 超额即停） |
| ④ 批量 cap | `test_fi_batch_cap` | `can_start_next` False、`budget_exceeded_record`、已跑格保留 |
| ⑤ 跨 trial 隔离 | `test_fi_cross_trial_isolation` | trial1 从 initial DB 起，db_sha 不等于 trial0，state 分文件 |
| ⑥ 预期状态丢失 | `test_fi_expected_state_missing` | 子进程 rc≠0、错误含 expected、无新 DB |
| ⑦ 状态损坏/SHA | `test_fi_state_corrupt`（+`test_expected_state_corrupt_fails_closed`） | BridgeStateError，不 fresh |
| ⑧ 锁竞争 | `test_fi_lock_contention` | 两进程各 5 写 flock 串行、文件恒可解析、sha 校验通过 |

§6 表第 9 行 attach 失败已有既有路径（`mcp_preflight_failed` abort，本轮 candidate 臂实测同款：probe 不过 0 成本 abort）。
已知口径差（供 Reviewer）：guard 触闸名实际为 `llm_calls_exceeded`（§6 表写 max_calls）；墙钟/成本类用构造参数注入小阈值（Reviewer 复核 65 认可）。

## 4. 46 条配对结果（devreg46 × trial 0，同受控 harness）

- **baseline**（`20261204T022805Z`，flag 关，stdio per-invocation）：46/46 reward ok；落 `paired_keys.json`（n=46，model_config_sha `9ce07f55…`，input_sha256 配方随文件冻结）。
- **candidate**（`20261204T024024Z`，常驻 sidecar streamable-http）：起跑前静态键核验（n/model_config_sha）通过；逐格比对 input_sha256 与逐 step task_text_sha256（任一不匹配即中止）——**0 mismatch**。
- **reward 46/46 全等（跨臂逐格）；db_sha256 46/46 全等**。`reward_equal_46: true`。分布（两臂一致，Evaluator MINOR 修正）：**4 格 reward=1.0（task 12/24/57/67）+ 42 格 0.0**——无工具调用下这 4 题的 env 断言由初始 DB 满足；等式跨臂逐格成立、跨任务非常量。
- 诚实披露：假模型固定回文本、无工具调用，故 46 格 task_text 完全一致（build_task_text 输出不含 task_id，input_sha256 全同是**真实结果**非 bug；配对键含 task_id 字段仍逐格对位）。该结论只证明传输层等价，不证明真实语义（真实语义验收须单独付费阶段，本轮未跑未声称）。

## 5. 常驻下 per-invocation 冷启动变化（与 P1/baseline 同钟对照）

| 区间（n=92/臂） | baseline p50 / p90 | candidate p50 / p90 |
|---|---|---|
| invocation 端到端 [t0,t7] | 4.007s / 4.359s | **1.047s / 1.097s** |
| node [t0,t1] | 3.55s / 3.83s | 0.923s / 0.965s |
| bridge 段 [t2,t3] | 1.324s / 1.454s（stdio serving attach） | 0.031s / 0.035s（HTTP init→tools/list） |
| 单格墙钟（46 格） | mean 9.55s / p50 9.5s | mean 2.20s / p50 2.2s |

- **sidecar 进程数：整 run 1 个**（`bridge_start` marker ×1，pid 85689；46 格 × 2 invocation 零进程 spawn）。sibling 探针在 streamable-http 下不 spawn 进程——era 协商（server/discover）以 in-place HTTP 请求完成（http_request marker 460 = 138 initialize + 138 tools/list + 184 discover 探针），即 P1 发现的双 spawn 在常驻 HTTP 下**整体消失**。
- 边界提醒：假模型 harness 的格墙钟降幅（9.5→2.2s）**不是 30% 目标的达成证据**——30% 分母钉死为「同受控 harness 不启用复用的 baseline T_total」（§5.2），本表正是该口径下的配对实测，r_i 全等为正；但假模型 run 无真实 turn/model 时间，30% 的 G5 判定须按预注册口径跑齐统计（bootstrap/CI），本报告不提前宣称。

## 6. 环境与复现

- 命令：`.venv/bin/python experiments/m3-5/run_group.py --m31-pair46 --m31-arm baseline`（先）、`--m31-arm candidate`（后）。
- DSH profile：baseline `/tmp/dsh-home-m31-clock`（stdio）、candidate `/tmp/dsh-home-m31-clock-res`（streamable-http url=process.env.M31_MCP_URL），由 run_group.py 自动生成；假模型 127.0.0.1:18731、sidecar 127.0.0.1:18732。
- 测试：`pytest tests/test_m31_expected_state.py tests/test_mcp_bridge.py tests/test_m31_clock_markers.py tests/test_dsh_core.py tests/test_trace_v2.py` → **81 passed**。
- 未测项：跨进程崩溃恢复路径 5a 的进程级实测（单测覆盖 marker 语义）；真实模型下的语义等价（须付费授权）。
