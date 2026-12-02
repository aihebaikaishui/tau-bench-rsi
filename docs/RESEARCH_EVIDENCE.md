# Research evidence and limitations

This is a curated summary of project reports at local source commit `33bf9dc2272fab224f242a0cb25513fb62fa7874`. Values below are reported project results unless otherwise stated; source reports and all task-level inputs have not yet been independently published and reproduced in this snapshot. Do not infer publication permission for underlying traces from this summary.

| Stage | Design and reported outcome | Qualification |
|---|---|---|
| M0 | Pinned the upstream Retail environment and evaluation frame. Integration decision M0-2 was later closed after M3 bridge and parity checks. | The five-task checks cover the tested cases, not all tasks or production isolation. |
| M1 | Baseline A on 50 tasks × 3 trials: 120/150 = 0.8000 success, reported 95% CI [0.7267, 0.8667]; all three trials passed on 28/50 tasks. | Nine-dimension judgments are diagnostic and do not replace native reward. |
| M2 | A/B1/B2/B3/B4 reported 0.8000/0.8067/0.8467/0.8133/0.8133 on 50 tasks × 3 trials. | Paired intervals for B groups versus A crossed zero. B2's higher point estimate does not establish superiority. Leave-one-module-out used Dev30 × 1 trial and is exploratory. M2 was accepted with reservations. |
| M3 | C versus B4 on the same 50 tasks × 3 trials: 123/150 = 0.8200 versus 122/150 ≈ 0.8133. Reported task-level paired bootstrap difference +0.0067, 95% CI [−0.0800, +0.0933]. | Interval crosses zero; superiority is not established. Six guard-interrupted C cells are scored zero in the primary result. The user accepted M3 on 2026-11-29; acceptance does not settle the cost evidence gap below. |

## Methods and failure history

M2 compared cumulative enhancement configurations against A. M3 compared the DSH-based C runtime with B4 under the project’s matching setup; task-level paired bootstrap resampled 50 tasks with three-trial averages, 10,000 resamples and seed 20261124. The benchmark’s native reward is the headline measure; nine-dimension judgments on Dev/Regression are supplementary diagnostics. `retail_50` is not the upstream official test40.

M0-2 was deferred over the risk of two runtimes executing tools and later resolved through a single execution path. M3’s initial runtime run had an uncontrolled call loop; subsequent driver-side call, time and cost guards limited the risk, though their thresholds are empirical. C's six interrupted test cells remained failures in the primary analysis. State persistence and cross-task isolation remain relevant for future research. Team latency analysis reported C averaging about 121.0 seconds per cell versus 54.8 for B4; the estimated 30.5 seconds of startup chain overlaps an earlier accounting of inter-call time and must not be added twice. A persistent bridge is a possible optimization, not a verified production result.

## Cost and statistical caveats

The M3 report totals approximately $49.93, including an approximately $0.18 estimate for an aborted run without an original usage/cost entry; the report gives a $0.05–$0.54 estimate range for that item. Supplier billing and actual budget compliance are unverified. The historical acceptance page describes the estimate as precise and includes inconsistent subtotal arithmetic. The report’s interpretation of confidence-interval half-width as a minimum detectable effect is also unsupported; the confidence interval itself does not establish the asserted exclusion threshold. This summary does not repeat those stronger claims.

## Source map and coverage

The summary was prepared against these historical local source paths at the source commit; paths marked **not included** are not links to an available public artifact and require separate review before release:

- M0: `docs/M0-2_FINAL.md` and `docs/M0-UPSTREAM.md` (first not included; [upstream setup](M0-UPSTREAM.md) is included in the public baseline).
- M1: [baseline report](../reports/baseline.md) and [cost reconciliation](../reports/m1-cost-reconciliation.md).
- M2: `docs/M2_ACCEPTANCE.md`, `reports/m2-6-report.md` (not included).
- M3: `reports/m3-7-report.md`, `docs/M3_ACCEPTANCE.md`, `experiments/m3-5/latency_review.md`, `experiments/m3-5/VOID_NOTE.md` (not included).

M3-5 has no complete saved trace in the report's stated format; M3-6 has lightweight traces without full DB snapshots and reward breakdown. Some token fields are not valid statistical sources. The source report identifies cells and run records as authoritative for those quantities. This snapshot does not claim a complete public set of trajectories or enable an independent recalculation of all numbers. A reviewer can request a specifically scoped redacted evidence extract; its provenance, coverage, omitted fields and limitations must accompany it.
