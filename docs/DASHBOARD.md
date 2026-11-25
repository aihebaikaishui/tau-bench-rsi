# Human Dashboard

> 数据截止：2026-11-25 12:40；代码/报告基线 `13ae473`。M1-2 已经 Reviewer（`6dd01fe`）与 Evaluator（`13ae473`）双侧独立复核；指标与口径证据见 `docs/EXPERIMENTS.md`、`docs/REVIEW.md`。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审通过（0/0/4 MINOR），4 条 MINOR 已修 |
| M1 | 进行中 | M1-2 已 DONE；M1-3 暂不开跑，等 frozen 哈希补齐 |
| M2–M4 | 未启动 | 须待 M1 验收及用户确认 |

当前阶段：M1-2 收口完成，M1-3 前置补齐中（不计为开工）。

## 2. 当前阶段进度

- **已完成 12/16**：M0 9/10（M0-3a、M0-1、M0-3b、M0-6、M0-4、M0-5a、M0-5b、M0-7、M0-8）；M1 3/6（M1-0、M1-1、M1-2）。
- **暂缓 3 项**：M1-3（等哈希）、M1-4（等 M1-3）、M1-5（等前序），均 DRAFT。
- **阻塞/后置**：M0-2（DSH 能力 spike）；不阻塞 M1，C/D 方案前须重决。
- M1-2 的 221MB trace 不入库，以 `trace_sha256` 固定；报告与复算证据已入 docs。

## 3. 最新变化

- M1-2 双侧复核 **PASS**：Reviewer 0 BLOCKER / 0 MAJOR / 5 MINOR；Evaluator 0 差异。M1-2 已置 **DONE**。
- 主结果：TSR **76.67%（115/150）**，任务级 Bootstrap 95% CI **[66.67, 85.33]**；pass^3 **60.0%（30/50）**，CI **[46.0, 74.0]**；成本 **$14.9218（¥108.18）**，低于 $18.4。
- **口径警示**：judge 用 `anthropic/zai.glm-5`，与 agent 同源（官方默认 `gpt-5.4-mini`），**不能与上游榜单横比**；同源 judge 的 NL 96% 也不得当准确率。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| judge 与 agent 同源 | 三者统一用 zai.glm-5，官方 judge 默认不同 | 报告只作内部基线，写清 judge 三元组 | 已写入 EXPERIMENTS 限制节 | 持续约束 |
| frozen 哈希为 null | `prompt_sha256`、`verdicts_sha256` 缺失 | Dev 用旁证补齐，不改已验收 frozen/trace | 补齐前 M1-3③ 无法证明同口径 | 阻塞 M1-3 |
| task18/task59 口径 | 18 t1 为 user-sim 提前终止；59 t1 为 judge 条件句假阳性 | 保留 reward/分母，M1-4 失败分类单列并抽检 | 两侧复核已定位 | 转入 M1-4 |
| DSH 能力未实测 | M0-2 NO-GO | 后置；最迟 M2-1 前做 spike | 尚无实测证据 | 阻塞 C/D |
| Q7 消融范围未定 | 影响后续比较口径 | Evaluator 在 M1-3 前给结论 | 尚无结论 | OPEN |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M0-calib | 5 任务 × 1 trial | TSR=0.8（任务 macro） | 标定链路可用 |
| M1-smoke-a | 5 任务 × 1 trial | TSR=0.8；infra=0；成本 $0.4469794（¥3.2406） | Smoke 通过，非全量结论 |
| M1-A-001 | 50 任务 × 3 trials = 150 | TSR=76.67% [66.67, 85.33]；pass^3=60.0% [46, 74]；成本 $14.9218；0 error/infra | 双侧复核 PASS，DONE；仅内部基线 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；Wilson 区间仅作对照。分 trial 80/68/82%，单 trial 不作结论。trace_sha256=`a9220740…a8381`；证据：`experiments/m1-A-001/`、`docs/EXPERIMENTS.md`、`docs/REVIEW.md`。

## 6. 下一步计划

1. **补 frozen 哈希｜Dev**：用旁证补 `prompt_sha256` / `verdicts_sha256`，注明来源；不重写已验收文件、不擅自重跑。
2. **M1-3 零成本准备｜Evaluator**：三档复算脚本 + Q7 结论；不调用付费 judge。
3. **M1-3 开工｜Evaluator**：哈希补齐并获放行后跑三档；judge 重评 ≤$0.54；完成后再进 M1-4。

## 7. 待用户决策

- **当前无立即待决事项**：M1-2 已收口，M1-3 仅做零成本准备。
- 记录：若补哈希必须重跑，Dev 先报 Chief/用户，不得擅自花第二笔；Test 失败轨迹只用于报告分类，不得回流 B/C/D 调参。

> 无法核实：DSH 实际能力（未测）；M1-3/M1-4 尚未运行；M1-A-001 仅为 judge 同源的内部基线。
