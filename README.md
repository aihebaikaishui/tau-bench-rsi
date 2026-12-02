# tau-bench-rsi

**Recursive self-improvement (RSI) for tool-using retail agents on τ²-bench.**
A controlled, cost-audited research lab that asks one question: when an agent gets better, *what* made it better — the algorithm, the harness, or the self-improvement loop?

Experiments run on [τ²-bench](https://github.com/sierra-research/tau2-bench) Retail (return/refund customer service) with pre-registered A/B/C/D arms, frozen configs, per-run cost ledgers and failure attribution.

> Status: research preview. M3 accepted; M4 has not started. M3 results and limitations are being prepared for public release. Not production software.

## Why this repo

Most "self-improving agent" claims mix together three different changes: prompt/algorithm tweaks, a stronger agent runtime, and the evolution loop itself. This repo separates them:

| Arm | Agent | What it isolates |
|---|---|---|
| **A** | τ²-bench native LLM agent | Baseline |
| **B** | Native agent + algorithmic enhancements | Value of algorithm design (A vs B) |
| **C** | DSH agent + the same enhancements | Value of the harness (B vs C) |
| **D** | C + automatic evaluation & self-improvement | Value of the evolution loop (C vs D) |

Each comparison is pre-registered, run on the same task set, same models, same judge, same budget accounting. Negative or null results are reported as such.

## Headline results (M1, accepted 2026-11-26)

New Kimi-K3 baseline on the frozen 50-task `retail_50` test set, 50 tasks × 3 trials:

| Metric | Value |
|---|---|
| Task Success Rate (TSR, official `pass^1`) | **80.00%** (120/150), 95% CI [72.67, 86.67] |
| `pass^3` (all three trials pass) | **56.0%** (28/50) |
| Trial-level TSR | 78 / 84 / 78 per trial (no trend) |
| Known cost (M1) | $21.64 (range with estimates $23.64–24.34) |

M2 evaluated a seven-module enhanced agent (dynamic context, skills, RAG, tool routing, state tracking, policy guard, self-check) and runs groups B1–B4 as cumulative ablations.

## Evaluation stack

- **Native scoring** is never replaced: official reward, TSR and `pass^k` stay the headline numbers.
- **Nine-dimension diagnostic** (D1 task resolution; D2–D7 process: tool execution, rule compliance, privacy/security, factual reliability, promise–action consistency, verification/correction; D8–D9 quality) is reported *alongside*, on Dev/Regression splits only.
- **Failure attribution** uses the C/T/V/M/O taxonomy (context, tool, verification, model, other), with first-error localisation and evidence references.
- **Judge calibration**: human-labelled subsets, precision/recall/F1, plus paired judge re-scoring to report conclusion-flip rates.

## Data isolation

| Split | Size | Use |
|---|---|---|
| Test (`retail_50`) | 50 (frozen) | Final numbers only; never used for tuning |
| Dev | 30 | Development |
| Regression | 16 | Regression checks |
| Holdout | 18 | Only in the final report; never used for development |
| Smoke | 5 (⊂ Dev) | Non-frozen smoke tasks |

## Repository layout

```
docs/          plan, tasks, dashboard, design, decisions, experiments, reviews
src/           agents / adapters / context / skills / rag / tools / evaluation / evolution
configs/       group and module configs, model profiles, pricing
data/          splits and calibration sets
experiments/   per-run frozen config, trace, ledger (large traces are gitignored)
reports/       formal experiment reports
scripts/       single entry points (run_trace, validation, cost recompute)
tests/         pytest
upstream/      τ²-bench checkout, pinned by commit (gitignored)
```

## Quickstart

Requires git, [uv](https://docs.astral.sh/uv/) ≥ 0.11, Python 3.12.

```bash
# 1) pinned upstream (not vendored in this repo)
git clone https://github.com/sierra-research/tau2-bench upstream/tau2-bench
git -C upstream/tau2-bench checkout 768f3d8fe8528b4f32a5096f9ed008ae50f48ead

# 2) install
uv sync

# 3) offline self-check
uv run python scripts/check_upstream.py
uv run pytest -q
```

Model calls go through a local gateway (`127.0.0.1:8787`) that exposes Anthropic Messages and an OpenAI-compatible route; credentials are read from environment variables only and never stored in this repo.

## Docs

- Plan (latest): [`docs/DEVELOPMENT_PLAN_V2_1.md`](docs/DEVELOPMENT_PLAN_V2_1.md)
- Task board: [`docs/TASKS.md`](docs/TASKS.md) · Dashboard: [`docs/DASHBOARD.md`](docs/DASHBOARD.md)
- Experiments & cost ledgers: [`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md)
- Design: [`docs/DESIGN.md`](docs/DESIGN.md) · Decisions: [`docs/DECISIONS.md`](docs/DECISIONS.md)
- Reviews: [`docs/REVIEW.md`](docs/REVIEW.md)

## Roadmap

- **M2 (current)**: enhanced agent, B1–B4 ablations, cost calibration, portability boundary.
- **M3**: DSH-based arm C, tool-execution ownership bridge spike.
- **M4**: nine-dimension evaluation + failure attribution at scale.
- **M5**: evolution loop (evaluate → attribute → plan → patch → regression → release).
- **M6**: full A/B/C/D comparison, pre-registered statistics, generalisation checks.

## 中文摘要

本项目以 τ²-bench Retail 电商售后场景为统一环境，把「算法增强 / Agent Harness / 持续进化」拆成 A/B/C/D 四组对照实验，用冻结配置、逐次 trace、成本台账和失败归因回答「到底是什么让 Agent 变强」。M1 新 K3 基线已验收（TSR 80.00%，pass³ 56.0%），M2 增强模块消融进行中。仓库同时保留完整的计划、审核、实验与决策记录，供复现与审计。

## License

[MIT](LICENSE) © 2026 aihebaikaishui. If you cite this work or build on it, see [CITATION.cff](CITATION.cff).

## Public materials and independent review

Raw experiment logs remain local. Curated traces require source, license, privacy, frozen-set and human review; the public materials policy and proposed trace schema are in [PUBLIC_MATERIALS.md](docs/PUBLIC_MATERIALS.md) and [PUBLIC_TRACE_SCHEMA.md](docs/PUBLIC_TRACE_SCHEMA.md). Codex coordinates delivery and records the commit for independent ChatGPT review. Availability and coverage of real public traces are not yet verified.

Research overview and limitations: [research index](docs/RESEARCH_INDEX.md) and [evidence summary](docs/RESEARCH_EVIDENCE.md).

Offline trace quarantine prototype and limitations: [TRACE_QUARANTINE.md](docs/TRACE_QUARANTINE.md).
