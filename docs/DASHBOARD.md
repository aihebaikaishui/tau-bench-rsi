# Human Dashboard

> 数据截止：2026-11-25 18:10；代码/报告基线 `53a0434`（本文件提交前）。M1-2 已双侧复核但冻结为 `legacy-glm5`；M1-3 仅保留历史 BLOCKED；V2 变更待用户确认。V2 报告见 `docs/V2_CHANGE_REPORT.md`（`b358e7c`）。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2 变更待确认** | 旧 M1-2 冻结为 legacy；M1-3 历史 BLOCKED；M1-4/5 重设；M1-6…M1-10 仅 DRAFT |
| M2–M6 | 未启动 | 须待 M1 V2 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：只做 V2 计划与网关能力准备，**0 次新付费调用**；M1-3 仍 0 判定/$0。

## 2. 当前阶段进度

- **已完成 12/21**：M0 9/10（M0-2 后置）；M1 3/11（M1-0、M1-1、M1-2）。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 `KARE_GATEWAY_KEY`/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 7 项**：M1-4/5（重设）、M1-6/7/8/9/10（V2 新增）；均未开跑、未派单实施。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**；V2 小项 $5.28–15.85、Baseline $14.92–42.47、Test 九维 $5.49–17.40 均为估算、未批准。

## 3. 最新变化

- **V2 变更报告落地**：`b358e7c`，本轮 0 付费调用、M1-3 仍 BLOCKED；结论是“方向保留，但不能直接开跑”。
- **旧基线冻结**：M1-2 的 150 trials、TSR 76.67%、pass³ 60.0%、$14.9218 标为 `legacy-glm5`，只作历史，禁止与新栈横比。
- **M1 重排**：新增 M1-6 Model Profile/兼容性、M1-7 Trace v2/九维契约、M1-8 九维协议/标定、M1-9 Judge 配对复评、M1-10 K3 新 Baseline；M1-4/5 改名并重设验收。
- **待决冲突**：D7 适用组别 PM 写 A/C、Evaluator 写 A/B，须在 M1-8 前由 Chief 钉死。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| V2 版本未定 | 既有 V2 已过 PLAN-004，新指令仍叫 V2 | 保留原件，升 V2.1 或 V3 | 用户确认后改计划 | **待决策** |
| `reasoning_effort=none` 不可证 | LiteLLM 丢弃 `thinking=None`；网关不转发 reasoning | 扩网关写 `additionalModelRequestFields`，回显 wire 哈希 | 单测断言 none 进 wire | **BLOCKER** |
| 网关协议/凭据 | 仅有 Anthropic Messages；`/v1/chat/completions` 404；key 缺失/401 | 扩展原网关；key 用安全方式补 | 零成本检查 + ≤$2 探针待批 | **BLOCKER** |
| 新旧基线不可比 | 旧 GLM-5 三角色；新 GLM-5 User + K3 Agent + K3.1 Judge | 旧标 legacy；新 K3 另立 run_id | 新 A 基线冻结后才可比 | **冻结中** |
| Judge 同源 | K3.1 判 K3 属同厂 | 10% GLM-5 交叉判 + 人工盲评 | 只报一致性/翻转，不称独立 | 持续约束 |
| D7 组别冲突 | PM A/C vs Evaluator A/B | Chief 在 M1-8 前定 | 写入 EVAL-PROTOCOL v1 | **待决策** |
| Q7 预算未批 | 12 配置 1800 条，旧价 $232.78 失效 | 按新模型重报价、暂不启动 | 新 Baseline 后另报 | **DEFERRED** |
| DSH 能力未实测 | M0-2 NO-GO | 最迟 M2-1 做 spike | 尚无实测证据 | **阻塞 C/D** |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M0-calib | 5 任务 × 1 trial | TSR=0.8（任务 macro） | 标定链路可用 |
| M1-smoke-a（legacy） | 5 任务 × 1 trial | TSR=0.8；成本 $0.4469794 | 只证明链路，非基线 |
| M1-A-001（legacy-glm5） | 50 × 3 = 150 | TSR=76.67% [66.67, 85.33]；pass³=60.0% [46, 74]；$14.9218；0 error/infra | 历史基线，不与新栈横比 |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-9 / M1-10 | 48/81；150 | **未跑** | 新预算未批 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`，证据在 `experiments/m1-A-001/`、`docs/EXPERIMENTS.md`、`docs/REVIEW.md`。

## 6. 下一步计划

1. **先拍板｜用户/Chief**：V2.1 还是 V3；legacy 基线；扩网关还是重写；是否批 ≤$2 wire 探针 + 5 条 smoke；D7 组别；Q7 暂不启动。验收=六项都有书面结论。
2. **M1-6/7｜Dev**：扩网关并回显 wire 哈希，建 Model Profile、Trace v2/九维契约；先零成本单测。验收=`none` 到达最终请求、无静默 fallback、旧 trace 可读。
3. **M1-8｜Evaluator**：EVAL-PROTOCOL v1 + Dev 30 标定方案；D7 组别按 Chief 结论冻结。验收=D1–D9/Gate/金标/κ/P/R/F1 可执行，且不碰 Test/Holdout。

## 7. 待用户决策

- **版本名**：建议 V2.1（保留已批 V2 原件，增量修订）；若认为模型栈变化足够大，用 V3。需确认是否重走 Full Review。
- **旧基线定位**：M1-1/M1-2 保留 DONE、标 `legacy-glm5`，不重验收、不横比；新 K3 基线另立 run_id。
- **网关路线**：建议扩展现有 Anthropic Messages 网关，不重写 OpenAI-compatible 第二套协议。
- **付费探针**：是否批准“网关扩展后 ≤$2 的 wire 探针 + 5 条 smoke”；Baseline 预算待单价和 smoke 结果后再报。
- **D7 组别**：PM 建议 A/C 无在线质检记 N/A；Evaluator 写 A/B。请在 M1-8 前钉死，避免九维分母不可比。
- **Q7**：保留 12 组配置，按新模型重报价、重排依赖，**本轮不启动**。

> 无法核实：K3/K3.1 的 Model ID/Region/单价/缓存/结构化输出未实测；`none` 未到 wire；M1-9/M1-10 未跑；M1-3 仍 0 判定。DSH 实际能力未测。
