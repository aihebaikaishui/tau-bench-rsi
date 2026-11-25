# Human Dashboard

> 数据截止：2026-11-25 12:45；代码/报告基线 `c5e2b1b`。M1-2 已经 Reviewer（`6dd01fe`）与 Evaluator（`13ae473`）双侧独立复核；M1-3 档③获批并进入开发；证据见 `docs/EXPERIMENTS.md`、`docs/REVIEW.md`。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审通过（0/0/4 MINOR），4 条 MINOR 已修 |
| M1 | 进行中 | M1-2 DONE；M1-3 档③获批、DEVELOPING（硬上限 ¥3.92） |
| M2–M4 | 未启动 | 须待 M1 验收及用户确认 |

当前阶段：M1-3 judge 重评进行中；M1-4/M1-5 未开工。

## 2. 当前阶段进度

- **已完成 12/16**：M0 9/10（M0-3a、M0-1、M0-3b、M0-6、M0-4、M0-5a、M0-5b、M0-7、M0-8）；M1 3/6（M1-0、M1-1、M1-2）。
- **进行中 1 项**：M1-3（Evaluator）；零成本三档准备已完成，付费档③待执行。
- **未完成 2 项**：M1-4（等 M1-3）、M1-5（等前序），均 DRAFT。
- **阻塞/后置**：M0-2（DSH 能力 spike）；不阻塞 M1，C/D 方案前须重决。
- M1-2 的 221MB trace 不入库，以 `trace_sha256` 固定；报告与复算证据已入 docs。

## 3. 最新变化

- **M1-3 档③获放行**：2026-11-25 Chief 放行，在用户已批 M1 ≤$21 内；硬上限 **¥3.92（$0.54）**；只重跑 judge、不重跑 agent；状态 DRAFT/HOLD → **DEVELOPING**。
- **Q7 范围已定**：12 配置全进最终报告；confirmatory 1800 条估价 $232.78 不在 M1 的 $21 内，**不启动**；M1-3 后单独报批，可先批 B 组 $96.99。
- **哈希缺口已关**：Dev 旁证 system prompt sha 48/48 匹配；Evaluator 零成本三档全过，档③ dry-run 48 calls/81 assertions，估算 $0.2508，**尚未执行**。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| judge 与 agent 同源 | 三者统一用 zai.glm-5，官方 judge 默认不同 | 报告只作内部基线，写清 judge 三元组 | 已写入 EXPERIMENTS 限制节 | 持续约束 |
| 档③可能跑成默认 judge | 上游默认 `gpt-5.4-mini`，未覆盖则翻转率不可比 | 跑前补 `apply_judge_override` 到 GLM-5 | 须 dry-run 复核 system sha 仍 `d657f9a8…`、48/48 | 进行中 |
| frozen 哈希缺口 | `prompt_sha256`、`verdicts_sha256` 曾为 null | Dev 旁证补齐，不改 frozen/trace；Evaluator 独立复算 | system sha 48/48；canonical verdict sha 两边一致 | **CLOSED**（`b19b7e7`/`c5e2b1b`） |
| task18/task59 口径 | 18 t1 为 user-sim 提前终止；59 t1 为 judge 条件句假阳性 | 保留 reward/分母，M1-4 失败分类单列并抽检 | 两侧复核已定位 | 转入 M1-4 |
| DSH 能力未实测 | M0-2 NO-GO | 后置；最迟 M2-1 前做 spike | 尚无实测证据 | 阻塞 C/D |
| Q7 消融预算未批 | 1800 条 $232.78 超出 M1 总额 | 范围先定，预算待 M1-3 后单独报批 | Chief 已同意范围，未批预算 | ANSWERED，预算 DEFERRED |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M0-calib | 5 任务 × 1 trial | TSR=0.8（任务 macro） | 标定链路可用 |
| M1-smoke-a | 5 任务 × 1 trial | TSR=0.8；infra=0；成本 $0.4469794（¥3.2406） | Smoke 通过，非全量结论 |
| M1-A-001 | 50 任务 × 3 trials = 150 | TSR=76.67% [66.67, 85.33]；pass^3=60.0% [46, 74]；成本 $14.9218；0 error/infra | 双侧复核 PASS，DONE；仅内部基线 |
| M1-3③（待跑） | 48 judge calls / 81 assertions | dry-run 估算 $0.2508，硬上限 $0.54 | **未执行**，无翻转率 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；Wilson 区间仅作对照。分 trial 80/68/82%，单 trial 不作结论。trace_sha256=`a9220740…a8381`；证据：`experiments/m1-A-001/`、`docs/EXPERIMENTS.md`、`docs/REVIEW.md`。

## 6. 下一步计划

1. **M1-3③ judge 重评｜Evaluator**：先补 `apply_judge_override` 到 GLM-5，dry-run 48/48；再只重跑 judge，验收 judge_calls=48、assertions=81、error=0、成本 ≤¥3.92，报翻转数与翻转率（分母 81）及逐条变化；不得改 M1-2 的 76.67%/60.0%。
2. **M1-3 复核｜Reviewer**：核对 judge 三元组、prompt sha、成本与翻转只作敏感性；0 BLOCKER 后 M1-3 进 REVIEW/DONE。
3. **M1-4 Baseline 报告｜Evaluator**：待 M1-3；出指标表（n/CI/分母）、失败分类、成本分账，汇总须过滤 calibration/非 experiment run。

## 7. 待用户决策

- **当前无立即待决事项**：M1-3 在已批 ¥3.92 内执行。
- **预告（M1-3 后）**：Q7 预算单独报批，推荐先批 B 组 **$96.99（≈¥703）**；全量 $232.78（≈¥1688）不在 M1 的 $21 内，当前不启动。
- 记录：Test 失败轨迹只用于报告分类，不得回流 B/C/D 调参。

> 无法核实：DSH 实际能力（未测）；M1-3③ 未执行、无实际翻转率；M1-4/M1-5 尚未运行；M1-A-001 仅为 judge 同源的内部基线。
