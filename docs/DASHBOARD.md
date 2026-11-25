# Human Dashboard

> 数据截止：2026-11-25 12:49；代码/报告基线 `3d0f0df`。M1-2 已经 Reviewer（`6dd01fe`）与 Evaluator（`13ae473`）双侧独立复核；M1-3 档③预检通过、被网关凭据阻塞；证据见 `docs/EXPERIMENTS.md`、`docs/REVIEW.md`。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审通过（0/0/4 MINOR），4 条 MINOR 已修 |
| M1 | 进行中 | M1-2 DONE；M1-3 档③ **BLOCKED**（缺 `KARE_GATEWAY_KEY`） |
| M2–M4 | 未启动 | 须待 M1 验收及用户确认 |

当前阶段：M1-3 档③停在网关凭据；M1-4/M1-5 未开工。

## 2. 当前阶段进度

- **已完成 12/16**：M0 9/10（M0-3a、M0-1、M0-3b、M0-6、M0-4、M0-5a、M0-5b、M0-7、M0-8）；M1 3/6（M1-0、M1-1、M1-2）。
- **阻塞 1 项**：M1-3（Evaluator）；预检通过，缺 `KARE_GATEWAY_KEY`，**0 判定/$0**。
- **未完成 2 项**：M1-4（等 M1-3）、M1-5（等前序），均 DRAFT。
- **阻塞/后置**：M0-2（DSH 能力 spike）；不阻塞 M1，C/D 方案前须重决。
- M1-2 的 221MB trace 不入库，以 `trace_sha256` 固定；报告与复算证据已入 docs。

## 3. 最新变化

- **M1-3 档③被凭据阻塞**：2026-11-25 首次调用 task16 t0 被 8787 网关 **401**；环境无 `KARE_GATEWAY_KEY`，`OPENAI_API_KEY` 不可复用；**0 判定、$0**，无翻转数据，M1-2 数字未动。
- **预检已通过**：override 已补，48 calls/81 assertions，全 prompt sha **48/48**，system sha 仍 `d657f9a8…`；逐条成本上限与 canonical trace sha 校验已入 `3d0f0df`。
- **Q7 范围已定**：12 配置全进最终报告；confirmatory 1800 条估价 $232.78 不在 M1 的 $21 内，**不启动**；M1-3 后单独报批，可先批 B 组 $96.99。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| judge 与 agent 同源 | 三者统一用 zai.glm-5，官方 judge 默认不同 | 报告只作内部基线，写清 judge 三元组 | 已写入 EXPERIMENTS 限制节 | 持续约束 |
| 档③可能跑成默认 judge | 上游默认 `gpt-5.4-mini`，未覆盖则翻转率不可比 | 跑前补 `apply_judge_override` 到 GLM-5 | 预检 system sha `d657f9a8…`、48/48 | **CLOSED**（`3d0f0df`） |
| 档③缺网关凭据 | 8787 返回 401；无 `KARE_GATEWAY_KEY`，`OPENAI_API_KEY` 不可复用 | 用户在 DS Bot 设置新增 key，或私聊 Chief 弹安全卡 | 首次调用失败；0 判定/$0 | **BLOCKED**（R7） |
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
| M1-3③（未跑） | 计划 48 judge calls / 81 assertions | **0 判定、$0**；无翻转数据 | **BLOCKED**：缺 `KARE_GATEWAY_KEY` |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；Wilson 区间仅作对照。分 trial 80/68/82%，单 trial 不作结论。trace_sha256=`a9220740…a8381`；证据：`experiments/m1-A-001/`、`docs/EXPERIMENTS.md`、`docs/REVIEW.md`。

## 6. 下一步计划

1. **配置 `KARE_GATEWAY_KEY`｜用户/Chief**：在 DS Bot 设置新增，或用户私聊 Chief 说“弹卡”用安全卡；值不发群、不入库。key 到位后通知 Evaluator。
2. **M1-3③ 重跑｜Evaluator**：key 到位后 M1-3 恢复 DEVELOPING，先确认 48/48，再只重跑 judge；验收 judge_calls=48、assertions=81、error=0、成本 ≤¥3.92，报翻转数与翻转率（分母 81）及逐条变化；不得改 M1-2 的 76.67%/60.0%。
3. **M1-3 复核｜Reviewer**：重跑后核 judge 三元组、prompt sha、成本与翻转敏感性；0 BLOCKER 后 M1-3 进 REVIEW/DONE。

## 7. 待用户决策

- **立即待决**：二选一配置 `KARE_GATEWAY_KEY`——1）DS Bot 设置里新增；2）私聊 Chief 说“弹卡”用安全卡。**值不要发群里**。
- M1-3 key 到位后恢复 DEVELOPING，上限仍 **¥3.92**；当前 0 成本、0 判定，不是预算或口径问题。
- **预告（M1-3 后）**：Q7 预算单独报批，推荐先批 B 组 **$96.99（≈¥703）**；全量 $232.78（≈¥1688）不在 M1 的 $21 内，当前不启动。

> 无法核实：DSH 实际能力（未测）；M1-3③ 因凭据 0 判定、无实际翻转率；M1-4/M1-5 尚未运行；M1-A-001 仅为 judge 同源的内部基线。
