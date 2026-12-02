# Research index: Retail Agent Evolution Lab

This index describes the locally recorded M0–M3 research at source commit `33bf9dc2272fab224f242a0cb25513fb62fa7874`. It is a guide to reported evidence, not a claim that all historical artifacts have been published or independently reproduced. [Research evidence](RESEARCH_EVIDENCE.md) gives the experimental results and limitations, including the unresolved M3 cost discrepancy.

## Research question and architecture

Using τ²-bench Retail, the project separates four possible contributors to agent performance: A is the native baseline; B adds algorithmic modules; C uses the DSH runtime with the B4 enhancement configuration; D is the proposed self-evolution stage and has no established result. M0 established the evaluation frame, M1 measured A, M2 compared B variants, and M3 compared C with B4. These are research experiments, not a production system.

The chosen M3 architecture has DSH run the agent loop and schedule calls while the τ² Retail environment owns domain rules and per-task state; an MCP bridge exposes Retail tools. Five-task parity checks supported the selected integration, but cannot establish full behavioral equivalence or production isolation. For the initial architecture, see [design](DESIGN.md), [decisions](DECISIONS.md) and [upstream setup](M0-UPSTREAM.md). These public-baseline documents predate some M3 work; use the evidence summary for later status.

## Reading order

1. [Evidence summary](RESEARCH_EVIDENCE.md): stage results, methods, known failures and limitations.
2. [Baseline report](../reports/baseline.md) and [cost reconciliation](../reports/m1-cost-reconciliation.md): M1 methods and costs.
3. [Development plan](DEVELOPMENT_PLAN_V2_1.md), [M2 charter](M2_CHARTER.md) and [design](DESIGN.md): planned comparisons and implementation. Plans do not prove experiments were completed.
4. [Public materials policy](PUBLIC_MATERIALS.md) and [trace schema](PUBLIC_TRACE_SCHEMA.md): publication boundaries and review expectations.

The historical source reports used for the M2/M3 summary are not necessarily present in this public snapshot. Their local source paths and publication status are listed in the evidence summary. Absence limits independent reproduction. Older dashboard, task and experiment pages reflect earlier points in time, not necessarily current status.

## Reproducibility and review

The upstream τ²-bench dependency is pinned to `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`; see [README](../README.md) for setup and offline checks. Network model runs require separate authorization and cost controls. The project uses a fixed `retail_50` test set distinct from the upstream official test40; Dev30 and Regression16 support development and diagnostics, while Holdout18 is reserved for the final report. Never tune against frozen-test failures.

A code snapshot alone does not reproduce paid model runs. Detailed experiment inputs, logs, model outputs and task-level artifacts require separate safety, license and frozen-set review. No full public event-chain coverage is claimed here. When evidence cannot be released, a reviewer may request a narrowly scoped, reviewed redacted extract with provenance and limitations. Future M3.1/M4 work remains subject to user direction and is not started by this document.
