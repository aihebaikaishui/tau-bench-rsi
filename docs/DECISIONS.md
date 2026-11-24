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
