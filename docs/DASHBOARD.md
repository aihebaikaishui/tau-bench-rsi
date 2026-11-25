# Human Dashboard

> 数据截止：2026-11-25 12:30；代码/报告基线 `c20f06a`，实验 frozen 记 project_commit `ded5314`。状态取自 `docs/TASKS.md`、Git、`experiments/m1-A-001/` 与 Dev 报告；独立复核未完成前不写成验收结论。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审通过（0/0/4 MINOR），4 条 MINOR 已修 |
| M1 | 进行中 | M1-1 通过；M1-2 已跑完，独立复核中 |
| M2–M4 | 未启动 | 须待 M1 验收及用户确认 |

当前阶段：M1-2 复核；通过后才开 M1-3。

## 2. 当前阶段进度

- **已完成 11/16**：M0 9/10（M0-3a、M0-1、M0-3b、M0-6、M0-4、M0-5a、M0-5b、M0-7、M0-8）；M1 2/6（M1-0、M1-1）。
- **复核中 1 项**：M1-2（Dev 产出，Reviewer / Evaluator 复核），150/150 scored；不得记 DONE。
- **阻塞/后置**：M0-2（DSH 能力 spike）；不阻塞 M1，C/D 方案前须重决。
- **未开始 3 项**：M1-3、M1-4（Evaluator）、M1-5（Reviewer），均有前置依赖。

## 3. 最新变化

- Dev 报 `m1-A-001` 跑完：150/150 scored、0 error、0 infra，TSR **76.67%（115/150）**，成本 **$14.92**（上限 $18.4），trace 重校验 OK。
- PM 已将 M1-2 由 DEVELOPING → **REVIEW**；Reviewer 抽查 frozen 与失败轨迹，Evaluator 复核指标并落 `docs/EXPERIMENTS.md`。
- M0-8 终审 `9030e16` 通过；4 条 MINOR 已在 `c20f06a` 修复，M0 验收状态不变。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| M1-2 数字仍属自报 | Dev 报告尚未独立复算 | Reviewer 抽查失败轨迹；Evaluator 复算指标与成本 | trace 已落盘；复核未完成 | 待复核 |
| 5 个任务三次全失败 | 18/36/59/74/105 为 0/0/0 | 逐条看失败原因，不删任务、不改分母 | 待 Reviewer 抽查 | 待复核 |
| DSH 能力未实测 | M0-2 NO-GO | 后置；最迟 M2-1 前做 spike | 尚无实测证据 | 阻塞 C/D |
| task46 上游金标算术错误 | 期望值 $1,126.04 / $1,497.65 有误 | 保留真实失败，另登记敏感性 | trace 已证实；敏感性待登记 | 待验证 |
| Q7 消融范围未定 | 影响后续比较口径 | Evaluator 在 M1-3 前给结论 | 尚无结论 | OPEN |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M0-calib | 5 任务 × 1 trial | TSR=0.8（任务 macro） | 标定链路可用 |
| M1-smoke-a | 5 任务 × 1 trial | TSR=0.8；infra=0；成本 $0.4469794（¥3.2406） | Smoke 通过，非全量效果结论 |
| M1-A-001 | 50 任务 × 3 trials = 150 | TSR=76.67%；三次全过 30/50；成本 $14.92；0 error/infra（Dev 报） | **待独立复核**，不作最终结论 |

M1-A-001 为 Dev 自报，尚未验收；`experiments/m1-A-001/trace.jsonl` 4594 records，trace_sha256=`a9220740…a8381`。M0/M1 配置不同，不作能力提升结论。

## 6. 下一步计划

1. **M1-2 复核｜Reviewer + Evaluator**：核 frozen 一致性、5 个失败任务、TSR/分 trial/30 个三次全过/成本/哈希；通过后才 DONE，再开 M1-3。
2. **M1-3｜Evaluator**：三档离线复算；judge 重评成本 ≤$0.54；M1-3 前关闭 Q7。
3. **M1-4｜Evaluator**：出 `reports/baseline.md`；点估计 + n + Bootstrap CI、失败分类、成本分账，并按 `group` 排除 calibration。

## 7. 待用户决策

- **当前无立即待决事项**：M1-2 跑完且在预算内，等独立复核即可，无需追加预算。
- 记录：M0-2 在 C/D 方案前（最迟 M2-1）由用户重新决定；Q7 由 Evaluator 在 M1-3 前先给结论。

> 无法核实：DSH 实际能力（未测）；M1-A-001 指标（待 Reviewer/Evaluator 复核）；M1-3/M1-4 尚未运行。
