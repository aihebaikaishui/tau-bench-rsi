# Human Dashboard

> 数据截止：2026-11-25 22:35；代码基线 `9736bd4`（本文件提交前）。M1-2 冻结为 `legacy-glm5`；M1-3 仅保留历史 BLOCKED；V2.1 已确认；M1-6 进入 DEVELOPING。证据：`docs/V2_CHANGE_REPORT.md`（`b358e7c`）、`experiments/m1-model-probe/`（`f6d02f8`）、`docs/M1-6-OPENAI-ROUTE.md`（`9736bd4`）。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6 A1 路由实现中；M1-7…M1-10 待启动 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：M1-6 A1 路由实现。K3 512-token 探针 200/`PROBE_OK`，usage 92/79，输出含 305 字符 thinking；`none` 未关 thinking。Converse 不适合正式多轮 Agent；K3.1 仅单次文本通过。累计 5 次 HTTP（4 次有 usage），Kimi 单价未确认，成本 `null`；M1-3 仍 0 判定/$0。

## 2. 当前阶段进度

- **已完成 12/21**：M0 9/10（M0-2 后置）；M1 3/11（M1-0、M1-1、M1-2）。
- **进行中 1 项**：M1-6（Dev），A1 OpenAI-compatible 路由与三角色兼容性。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 6 项**：M1-4/5（重设）、M1-7/8/9/10（V2 新增）；未开跑。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**；≤$2 wire 探针 + 5 条 smoke 已批；新 Baseline、Judge 复评、九维标定预算均未批；探针实耗成本 `null`。

## 3. 最新变化

- **V2.1 已确认**：保留已批 V2 原件、只改变更节；旧 M1-1/M1-2 标 `legacy-glm5`，不重验收、不横比；新增 K3 OpenAI-compatible `/v1/chat/completions`，保留 `/v1/messages` 给 GLM-5/K3.1；Q7 不启动。
- **D7 组别已定**：只 B 组计分；A/D 记 N/A，C 到 M3 再核。
- **K3 512 诊断**：32 token 预算不足；512 token 出 `PROBE_OK`，但输出仍含 thinking，`none` 未抑制推理，不能按“无思考”估成本。
- **K3.1 仅文本通过**：单次 32-token 探针返回 `PROBE_OK`；多轮、工具、结构化输出、缓存未测，不等于完整可用。
- **A1 路由设计通过**：Bedrock OpenAI 端点透传、不做 schema 翻译；Kare 实现 `/v1/chat/completions` + 8 条 mock 单测，复核前不重启、不付费探针。
- **M1-6 保持 DEVELOPING**：等 Kare diff 与单测证据；不跑 Baseline，不改 frozen。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| K3 文本可用但 `none` 不生效 | Converse 不校验/执行 effort；K3 始终推理，32 token 被 thinking 吃满 | A1 OpenAI-compatible 路由；客户端显式 allow；1 次付费探针 | 512 文本 + reasoning_tokens + body effort + 8 单测 | **BLOCKER（A1 待验证）** |
| K3.1 仅文本通过 | 单次 32-token 探针，未测多轮/工具/结构化/缓存 | M1-6/M1-7 按 Model Profile 全项取证 | 各项证据 + wire 哈希 | **未验证** |
| K3/K3.1 参数差异 | 均不接受 temperature；K3 effort=none 仍 thinking | Model Profile 省 temperature；显式 allow effort；禁用 drop_params | 请求 body/响应全文 | **已知约束** |
| 新旧基线不可比 | 旧 GLM-5 三角色；新 GLM-5 User + K3 Agent + K3.1 Judge | 旧标 legacy；新 K3 另立 run_id | 新 A 基线冻结后才可比 | **冻结中** |
| Judge 同源 | K3.1 判 K3 属同厂 | 10% GLM-5 交叉判 + 人工盲评 | 只报一致性/翻转，不称独立 | 持续约束 |
| D7 组别 | PM A/C 与 Evaluator A/B 曾冲突 | 已定 B 计分；A/D N/A，C 到 M3 再核 | 写入 M1-8 协议 | **已定** |
| Q7 预算未批 | 12 配置 1800 条，旧价 $232.78 失效 | 按新模型重报价、暂不启动 | 新 Baseline 后另报 | **DEFERRED** |
| DSH 能力未实测 | M0-2 NO-GO | 最迟 M2-1 做 spike | 尚无实测证据 | **阻塞 C/D** |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M0-calib | 5 任务 × 1 trial | TSR=0.8（任务 macro） | 标定链路可用 |
| M1-smoke-a（legacy） | 5 任务 × 1 trial | TSR=0.8；成本 $0.4469794 | 只证明链路，非基线 |
| M1-A-001（legacy-glm5） | 50 × 3 = 150 | TSR=76.67% [66.67, 85.33]；pass³=60.0% [46, 74]；$14.9218；0 error/infra | 历史基线，不与新栈横比 |
| M1-6 探针（非正式） | K3 4 次；K3.1 1 次 | K3 1×400、2×200 空、1×512 出文本但含 thinking；K3.1 200/PROBE_OK；成本 `null` | 仅文本/路由探针；`none` 未生效 |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-9 / M1-10 | 48/81；150 | **未跑** | 新预算未批 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-6 证据在 `experiments/m1-model-probe/`，提交 `f6d02f8`、`9736bd4`；路由契约见 `docs/M1-6-OPENAI-ROUTE.md`。

## 6. 下一步计划

1. **M1-6｜Dev**：Kare 完成 A1 路由 + 8 条 mock 单测；Dev 扩 `_gateway_args`，显式 allow effort、禁用 drop_params。验收=diff/单测复核、body 可见 `reasoning_effort`、无静默 fallback。
2. **M1-7｜Dev**：M1-6 后建 Trace v2/九维契约。验收=七类字段齐全、evidence_refs/哈希可核、旧 trace 只读兼容、`validate_trace` 通过。
3. **M1-8｜Evaluator**：D7 按 B 组计分，做九维协议与小标定集。验收=D1–D9/Gate/金标/κ/P/R/F1 可执行，且不碰 Test/Holdout。

## 7. 待用户决策

- **暂无立即待拍板事项**。V2.1、legacy 基线、A1 路由、≤$2 探针 + 5 条 smoke、D7 只 B、Q7 不启动均已确认（2026-11-25）。
- **待后续报批**：M1-6 A1 路由后的 1 次付费探针 + 5 条 smoke、M1-9 Judge 复评、M1-10 新 Baseline、M1-8 人工标定；均须先给分项预算。
- **已排期但不启动**：Q7 12 配置按新模型重报价，待新 Baseline 后另报；M0-2 最迟 M2-1 重决。

> 无法核实：A1 路由是否真正关闭 thinking、K3/K3.1 多轮/工具/结构化/缓存/单价、M1-9/M1-10 未跑、5 条 smoke 未跑；DSH 实际能力未测。
