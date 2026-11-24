# DECISIONS — 技术决策记录（ADR）

格式：编号 / 日期 / 决策 / 背景 / 备选 / 理由 / 影响 / 状态

## ADR-0001 文档所有权与单一事实来源

- 日期：2026-11-24
- 决策：Git 文档是唯一共享事实来源；每个文件只有一名 Owner（见 AGENTS.md 第 3 节）。
- 备选：Bot 各自私有记忆 + 口头同步。
- 理由：多 Bot 并发工作时，私有记忆不可审计、无法合并、容易互相覆盖。
- 影响：Bot 的重大结论必须落文件；非 Owner 只读。
- 状态：ACCEPTED

## ADR-0002 官方 Reward 为主口径，过程指标只做诊断

- 日期：2026-11-24
- 决策：不改官方 Reward / 金标 / Test Set；自研过程指标只用于定位问题。
- 备选：自定义综合评分作为主指标。
- 理由：自定义评分不可比、易被优化，会破坏四组实验的可比性。
- 影响：报告同时给官方结果与过程诊断，但不混算。
- 状态：ACCEPTED

## ADR-0003 Git 分支模型

- 日期：2026-11-24
- 决策：`main` 保护，开发在 `feat/<task-id>` 分支或独立 worktree；Chief/PM 合并。
- 备选：全员直接推 main。
- 理由：避免同时改同一文件、便于回滚与审核留痕。
- 影响：Dev 每任务一个分支，Reviewer 按分支审。
- 状态：ACCEPTED

## ADR-0004 上游 τ²-bench 以「本地克隆 + gitignore 排除」引用，不用 submodule

- 日期：2026-11-24
- 背景：M0-1 需要在 `upstream/tau2-bench` 有可读源码与可跑 CLI 的锁定版本；实测该克隆 1.4G（含 `.uv-cache`、数据与示例），不可能进主仓。M0-3a 需明确「上游怎么引用」。
- 决策：`upstream/` 整体写入 `.gitignore`，永不提交；上游版本只通过 40 位 commit SHA 锁定，SHA + clone 日期 + 复现命令记录在 `docs/M0-UPSTREAM.md`（M0-1 产出），并作为 `pyproject.toml` 的 uv path 依赖目标。`data/` 只提交我们自己的 `splits/`、`manifest`、`README`，官方原始数据集（`data/raw/`、`data/datasets/`、`data/tau2/`）一律忽略。
- 备选：① git submodule（只提交 gitlink）；② 直接把上游 vendored 进主仓。
- 理由：① 本项目明确不改上游业务代码（见 `docs/reviews/Dev.md` B2：只做包装脚本注册自定义 Agent，不 patch `registry.py`），锁一个 SHA 已足够审计；submodule 会把 `--recursive` 拉取、1.4G 克隆和 `.uv-cache` 污染成本加到每个 clone/CI 上，收益只是「gitlink 可见」，不划算。② vendored 会把 1.4G 和上游历史塞进我们的仓库，且每次同步产生巨大 diff。
- 影响：新机器 / CI 首次使用需执行 README 里的 `git clone https://github.com/sierra-research/tau2-bench upstream/tau2-bench && git -C upstream/tau2-bench checkout <SHA>`；若 SHA 记录缺失，视为 M0-1 未完成。上游目录不参与 `git status`，不会误提交。
- 状态：ACCEPTED

## ADR-0005 成本记账：单价表外置 + 版本冻结 + judge 调用级补记

- 日期：2026-11-24
- 背景：PC-004/PC-010 要求成本 = Σ(角色 token × 单价) + judge 调用。上游 `get_cost` 只汇总 agent + user（`src/tau2/utils/llm_utils.py:778`），judge 的 token/调用不进 `SimulationRun.reward_info`；若单价写死在代码里，换价/换模型无法追溯旧 run 成本。
- 决策：
  1. 单价表外置为 `configs/pricing.yaml`，带 `version`、`effective_date`、`source.url` + `source.queried_at`，按角色（agent / user_simulator / judge）与 input/output 分列；代码只读表，不写死单价。
  2. 每个 run 把 price table 的 version 与文件 sha256 写进 `experiments/<id>/frozen.json`；`trace.jsonl` 每条 agent / user / judge 调用事件记 `price_table_version`。
  3. 口径：`cost = tokens_in/1e6*price_in + tokens_out/1e6*price_out`，按角色分别汇总到 run 与配置后相加；judge 单列，不与 agent/user 混算。缺失 token 记 `N/A`，不补 0、不估算。
  4. 网关实际计费与价目表不一致时以账单为准，并在 run 目录留 `prices_reconciliation`（差额、采用哪份、日期），不得静默改口径；改价/改口径升 `version` 并同步本节。
- 备选：① 单价硬编码在常量模块（被否：不可追溯、换价即污染历史）；② 直接信上游 `get_cost`（被否：缺 judge 侧，成本系统性低估）；③ 用网关账单做唯一来源（被否：M0/M1 期间拿不到逐调用账单，只能做事后对账）。
- 理由：实验可比性依赖成本口径可复现；外置 + 版本号是同时满足「可审计」与「不改上游」的最小方案。
- 影响：M0-4 的 `frozen.json` / trace schema 必须落 `price_table_version` 与 judge 调用级字段（模型 / prompt hash / tokens / 单价版本）；首次付费前须核对 AWS 官方价目页一次。
- 状态：ACCEPTED（PM 2026-11-24 确认口径；字段表随 M0-4 落地）
