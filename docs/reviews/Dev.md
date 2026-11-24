# 开发计划技术可行性审查 — Dev

日期：2026-11-24
审查依据：`docs/DEVELOPMENT_PLAN.md`（542 行）、`AGENTS.md`、`docs/TASKS.md`；
上游对照版本：tau2-bench main@`768f3d8`（committer date 2026-11-21）、deepseek-harness master（python/sdk 目录）。
**本文件所有上游行号/数字为对 main 的读取结果，M0-1 锁 commit 后必须重核。**

## 结论一句话

方案整体可落地，但计划里的数据规模（50/600）、自定义 Agent 接入方式、DSH 与 Orchestrator 的工具执行边界三处与上游现状不符，需在 M0 内先做 3 个最小验证再进入编码。

## 关键发现

### BLOCKER

- **B1 数据规模口径与上游不符。** 计划 §8.1/§8.2 写「官方冻结 Retail 50 任务」「四组 ×50×3 = 600 条轨迹」；main 实测 `data/tau2/domains/retail/tasks.json` = **114 条任务**，`split_tasks.json` = base 114 / train **74** / test **40**。锁版本后成本、样本量、splits 全部要重算（40×3×4=480 或 74 为 Dev/Regression 上游池）。
- **B2 DSH 与 τ²-bench 的工具执行语义冲突。** τ²-bench 要求 Agent 返回 `AssistantMessage`，工具调用由 Orchestrator/Environment 执行（`examples/agents/README.md`、`src/tau2/agent/AGENTS.md`）；DSH Python SDK 是 `session.run()` 跑完整个内部 Agent Loop（`python/sdk/README.md`），工具只能走 MCP。二者不能都执行工具。唯一自洽路径：DSH 经 MCP 调用**绑定当前 Task 的同一个 Environment**，Adapter 只回文本，工具由 DSH 侧执行一次。这要求进程内 MCP server（HTTP）按 session 路由到 per-task env，计划 §6.4/§6.5 未写此关键约束。
- **B3 进程模型与「进程内共享 DB」冲突。** `--workers > 0` 时 controller 起独立 worker 进程（`src/tau2/runner/cli.py:174`、`batch.py:1072`），进程内 MCP/Environment 不共享；默认 `workers=0` 走本进程 ThreadPool（`batch.py:1072-1075`）。M3 前必须锁定单进程，或用跨进程 DB 代理，成本/并发能力要写进预算。

### MAJOR

- **自定义 Agent 注册路径必须绕开 `tau2 run` 直调。** `registry.register_agent_factory(factory, name)`（`src/tau2/registry.py:112`），而 CLI 的 `--agent` 候选在 parser 构造时固定为 `get_options().agents`（`src/tau2/cli.py:79-83`）。外部 agent 若未在 parser 构造前注册，`--agent enhanced` 直接报 invalid choice。建议新增 `scripts/run_tau2.py`：import 我们的 agents → 注册 → `tau2.cli.main()`；**不改 upstream registry.py**（避免每次同步冲突）。
- **CLI 参数以 `tau2 run --help` 为准，计划示例已偏。** main 有 `--task-split-name`（cli.py:124）、`--task-ids`、`--max-steps`、`--max-concurrency`、`--workers`；`--save-to` 实际写 `data/simulations/<save_to>/results.json`（cli.py:160-164），不是项目 `experiments/`。统一 Trace 入口应在「调 `tau2 run` 再读 results.json」与「直调 `run_simulation()`（`examples/agents/custom_agent_eval.py`）」中二选一，后者更适合自定义 trace 与过程指标。
- **目录与依赖边界缺口。** §9 骨架缺 agent 注册入口、缺 `scripts/run_tau2.py`；upstream 若用 submodule + uv path 依赖，数据路径是包内相对路径（`data/tau2/domains/retail/...`，见 `retail/environment.py` 的 `RETAIL_TASK_SET_PATH`），`data/splits` 不要覆盖/搬移官方数据。`src/` 下不得出现与 `tau2` 同名的顶层包。
- **DSH SDK 运行前提未写。** 需 `pip install deepseek-harness-sdk`（携带 runtime bin）、显式 `dsh_home`、`provider/model`、`DEEPSEEK_API_KEY` 环境变量；本机 DSH app 是 `.app/.../app.asar`（非 Python 包），不能直接 import。M0-2 的 demo 需单列环境准备步骤与可复现命令。
- **成本标定缺输出定义。** §4.2 要求先跑 5 任务标定，但未定义标定产物。建议 M1-1 强制每条 trace 记录 token/工具轮/时延/重试，并输出单任务成本的均值与区间，才够资格谈 600（或修正后的）条预算。

### MINOR

- `Tool Semantic Accuracy`、`False Promise Rate` 依赖 LLM Judge，M1 阶段不稳定；建议 M1 只落可从 trace 机械计算的子集，Judge 类指标明确标「M4 前未测」。
- `pass^3` 需每任务 ≥3 次；M1 Baseline 计划只跑 1 次，报告中该指标只能写「未测」，不要留空或占位数字。
- 冒烟 5 任务建议用 `--task-ids` 固定 ID + `--seed`，否则「冒烟」不可复现。

## 建议改动（按优先级）

1. M0-1 锁 commit 后，用真实任务数重写 §8.1/§8.2 的 50/600 及 splits 来源（与 Evaluator 对齐）。
2. M0-2 增加「DSH SDK ↔ MCP ↔ Environment」最小 spike（单个 mock/retail 任务，不跑评测），产出工具执行归属、trace 字段、go/no-go 结论。
3. M0-4 统一入口定为包装脚本（注册 agent + 直调 `run_simulation`），在 DESIGN 里写死模块边界与调用图。
4. M0-3 补 uv path 依赖 + 注册入口方案，并在 README 写「新机器可复现」步骤。
5. M1-1 验收补 token/cost/latency 字段与单任务成本统计口径。

## 不确定项（需 M0 源码核实）

- 是否允许对 upstream `registry.py` 做最小 patch；若不允许，`--workers > 0` 时子进程不继承注册，必须 `--workers 0` 或 sitecustomize 注入。
- DSH SDK profile 能否按 session 动态注入 MCP server 配置（需读 `packages/sdk/server` 与 profile MCP 配置源码）。
- 官方 Evaluator 是否只校验最终 DB + 通信内容；若是，Adapter「只回文本 + DSH 内部执行工具」才合规；否则方案 B2 需重设计。
- τ²-bench 是否存在隐藏的 tool-call 合法性校验（如 step 内必须来自 agent 的 tool_calls）。
