# M3.1 G4 Evaluator 独立复跑记录（pair46_eval）

- 日期：2026-12-04；执行 Evaluator；零付费（假模型/假用户，驱动强制清 `KARE_GATEWAY_KEY`，无网关调用）
- 复跑对象：Dev G4 交付（提交 `a417992` + `514c822`，feat/M0-4）

## 方法（为什么用 detached worktree）

`run_group.py` 的 `M31_OUT_DIR` 由 `__file__` 推导、无 env 覆盖，且 baseline 臂会
**覆写** `experiments/m31-rework/paired_keys.json`（Dev 已入库的证据）。为不改 Dev
产物，复跑在 `/tmp/m31-eval-wt`（`git worktree add … 514c822 --detach`）进行，
`.venv` 与 `upstream/tau2-bench`（gitignored）以软链接入主仓库。

## 命令（原样）

```
.venv/bin/python experiments/m3-5/run_group.py --m31-pair46 --m31-arm baseline
.venv/bin/python experiments/m3-5/run_group.py --m31-pair46 --m31-arm candidate
.venv/bin/python -m pytest -q -o addopts='' tests/test_m31_expected_state.py \
  tests/test_mcp_bridge.py tests/test_m31_clock_markers.py \
  tests/test_dsh_core.py tests/test_trace_v2.py
.venv/bin/python experiments/m31-rework/stats_plan.py --validate \
  --baseline-dir experiments/m31-rework/pair46_eval/baseline \
  --candidate-dir experiments/m31-rework/pair46_eval/candidate \
  --arm-json experiments/m31-rework/pair46_eval/pair46-baseline-20261204T024510Z-m3-5-c-group.json \
             experiments/m31-rework/pair46_eval/pair46-candidate-20261204T025252Z-m3-5-c-group.json
```

## 结果（全部实测）

1. **复跑配对**：我的 baseline（`20261204T024510Z`）46/46 reward ok；
   candidate（`20261204T025252Z`）reward_equal=46/46、db_sha_equal=46/46、
   mismatches=0。与 Dev 的两臂做**四方逐格对比**（46 格 ×
   input_sha256/model_config_sha/task_text_sha256/db_sha256/reward）：
   **0 mismatch**；我的 paired_keys 键元组与 Dev 的完全一致。
2. **reward 形态**（修正 Dev G4 报告 §4 措辞）：四臂均为 **4 格 reward=1.0
   （task 12/24/57/67）+ 42 格 0.0**，非「全部 0.0」。无工具调用下这 4 题
   env 断言由初始 DB 满足（n_tool_calls=0、每臂 db_sha 仅 1 个唯一值）。
   等式跨臂逐格成立、跨任务非常量。
3. **sidecar 单进程**：我的 candidate run marker `bridge_start=1`、唯一 pid
   87911、`http_request=460 / initialize_ok=138 / tools/list_ok=138`——与
   Dev run（pid 85689）同构，零 spawn 复现。
4. **测试**：`81 passed, 1 warning in 31.59s`（与 Dev 报告一致；含 §6 故障
   注入 8 类 + expected-state 7 条）。
5. **复跑一致性材料**（n=92 invocations/臂；只是复跑事实，非 30% 判定）：
   e2e [t0,t7] p50：baseline 3.73s（Dev 4.01s）/ candidate 1.04s（Dev 1.05s）；
   单格墙钟 mean：8.86s（Dev 9.55s）/ 2.24s（Dev 2.20s）。

## 产物清单（本目录）

- `baseline/`、`candidate/`：我的复跑 46+46 格 cell JSON
- `pair46-baseline-20261204T024510Z-*.json`、`pair46-candidate-20261204T025252Z-*.json`：两臂汇总（92 invocation 逐条时间戳）
- `paired_keys_eval.json`：我的 baseline 生成的配对键冻结清单（与 Dev 的键一致，run_id 不同）
- `20261204T025252Z-*-sidecar.jsonl`：candidate 臂 sidecar marker 原文
- 30% 判定材料：`../stats_plan.py`（预注册脚本，validate 模式两套臂均通过前置校验）

## 局限

- 假模型固定响应、无工具调用：只证明传输层等价与计时确定性，不证明真实语义
  （§5.3；真实语义验收须单独付费立项，本轮未跑未声称）。
- 单 trial（trial=0）：无法估计格内方差；CI 只反映跨格分布。
- 复跑在主仓库同一台机器：机器噪声与 Dev run 不独立，复跑一致性是必要证据、
  非独立环境的泛化证明。
