# Retail Agent Evolution Lab

基于李博杰《深入理解 AI Agent——从原理到实践》与 τ²-bench Retail 的电商售后客服 Agent 实验项目。目标是把「Agent 构建 → 自动评估 → 失败归因 → 持续进化」做成一条可复现、可对照、可审计的闭环。

## 四组实验

| 组 | Agent | 作用 |
|---|---|---|
| A | τ²-bench 原生 Agent | 基准 |
| B | 原生 Agent + 算法增强 | 验证算法设计价值（A vs B） |
| C | DSH Agent + 同等增强 | 验证 Harness 价值（B vs C） |
| D | C + 自动评估与持续进化 | 验证进化价值（C vs D） |

## 当前状态

M0（调研与初始化）进行中。M1（Baseline 复现）待 M0 验收后开始。M2 及以后需要用户确认。

## 目录

```
docs/          计划、任务、进度、设计、决策、实验、问答、复盘
src/           agents / adapters / context / skills / rag / tools / evaluation / evolution
configs/       四组实验配置
data/          splits（数据划分）、calibration（校准集）
experiments/   每次实验的配置、原始 trace、指标
reports/       正式实验报告
upstream/      上游源码（τ²-bench 等，子模块或锁定版本）
tests/         pytest
```

## 文档索引

- 计划：`docs/DEVELOPMENT_PLAN.md`
- 任务与验收：`docs/TASKS.md`
- 进度：`docs/PROGRESS.md`
- 设计：`docs/DESIGN.md`
- 决策：`docs/DECISIONS.md`
- 计划变更：`docs/PLAN_CHANGES.md`
- 问答：`docs/QA.md`
- 审核：`docs/REVIEW.md`
- 实验：`docs/EXPERIMENTS.md`
- 学习笔记：`docs/LEARNING_NOTES.md`
- 风险：`docs/RISKS.md`
- 协作规范：`AGENTS.md`

## 运行方式

前置：git、[uv](https://docs.astral.sh/uv/) ≥ 0.11、Python 3.12（uv 会自己装）。

### 1) 拉上游（`upstream/` 已 gitignore，不随主仓分发）

```bash
git clone https://github.com/sierra-research/tau2-bench upstream/tau2-bench
git -C upstream/tau2-bench checkout 768f3d8fe8528b4f32a5096f9ed008ae50f48ead
```

版本只能按 `pyproject.toml` 里 `[tool.retail-lab.upstream] commit` 锁定；升级须先重新核实 `docs/M0-UPSTREAM.md`。

### 2) 安装

```bash
uv sync
```

本机沙箱的两个变通（不改上游、不影响仓库）：`~/.cache/uv` 不可写时用 `UV_CACHE_DIR="$PWD/upstream/tau2-bench/.uv-cache"`；`pypi.org` 直连超时，`uv.lock` 里的 registry 因此解析自 `https://mirrors.aliyun.com/pypi/simple`（可用 `UV_DEFAULT_INDEX` 覆盖，需能访问 pypi.org）。

### 3) 自检（不联网、不调模型）

```bash
uv run python -c "import tau2, retail_lab; print('ok')"
uv run python scripts/check_upstream.py          # commit 与工作树是否符合锁定
uv run python scripts/run_tau2.py run --help     # --agent 里应出现 enhanced
uv run pytest -q
```

### 4) 跑实验（统一入口，参数与 `tau2 run` 完全一致）

```bash
uv run python scripts/run_tau2.py run --domain retail --language en \
    --task-ids 3 46 67 76 99 --save-to m1-1-smoke
```

入口做三件事：注册本项目自定义 Agent（必须在 parser 构造前，`src/tau2/cli.py:79-83`）、把 `TAU2_DATA_DIR` 钉到上游 `data/`、run 结束后把新 run 回拷到 `experiments/<run_name>/`（上游 `data/simulations/` 不入库）。`--language` 必须显式给 `en`：`zh/hi` 会换成语言包人口且任务 id 带 `_<lang>_identity` 后缀，裸 id 会 `Not all tasks were found`。

**冒烟任务口径**：禁止用 `--num-tasks 5` 取任务（它是有序前缀切片，随加载路径漂移：canonical/`--language en` → `0,1,2,3,4`；`--benchmark text` → retail_50 前 5 条 `6,8,11,13,14`，不是随机抽样也不可能挑到代表性子集）；必须用 `--task-ids` 显式指定非冻结任务，当前为 `3,46,67,76,99`。该列表随版本锁定，改动须走 `docs/PLAN_CHANGES.md`。
