# Human Dashboard

> 数据截止：2026-11-26 05:20；代码基线 `0c6b9f8`（本文件提交前）。M1-2 冻结为 `legacy-glm5`；M1-3 仅保留历史 BLOCKED；M1-6 A1 路由 5 条 smoke 已跑通，但成本待对账、仍 DEVELOPING。证据：`experiments/m1-smoke-a1/`（`4da9dfb`、`0c6b9f8`）、`docs/EXPERIMENTS.md:666`、`docs/M1-6-OPENAI-ROUTE.md`。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6 A1 链路已通、成本/价目未收口；M1-7…M1-10 待启动 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：M1-6 A1 路由已用 5 条 smoke 跑通，5/5 success、167 records、`validate_trace OK`；n=5 只证明链路，不是成绩。K3 `reasoning_tokens=0`、per-role base 正确；K3.1 仍未全项测试。成本 $0.5323374 是按 GLM-5 代理价计算的，K3 实际成本 `null`，预算合规性 `PENDING_RECONCILIATION`；M1-6 仍 **DEVELOPING**。

## 2. 当前阶段进度

- **已完成 12/21**：M0 9/10（M0-2 后置）；M1 3/11（M1-0、M1-1、M1-2）。
- **进行中 1 项**：M1-6（Dev），A1 路由已通，价目/成本核对与 fail-closed 待收口。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 6 项**：M1-4/5（重设）、M1-7/8/9/10（V2 新增）；未开跑。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**；≤$2 探针 + 5 条 smoke 已批并已跑，但**成本未对账，不能声称在 ≤$2 内**；M1-8/9/10 预算未批。

## 3. 最新变化

- **A1 smoke 5/5**：task 3/46/67/76/99 全 reward=1.0，TSR=100%；工具 46 次、成功 44（95.65%）；judge 4 次/5 条 assertion；n=5，不与 legacy 76.67% 横比。
- **Model Profile 实测**：agent K3 + `/v1` + effort=none + temperature=null；user GLM-5 + base 无 `/v1`；judge GLM-5/low；key 来源只记 `env:KARE_GATEWAY_KEY`。
- **成本映射过期**：`configs/pricing.yaml` 的 `roles.agent.model` 仍是 `zai.glm-5`，K3 token 被 GLM 单价计价；代理价 $0.5323374，K3 实际 `null`，`prices_reconciliation.json` 已随附。
- **K3 512 诊断**：32 token 不足；512 token 出 `PROBE_OK` 但含 thinking，Converse 不执行 `none`；A1 路由下 smoke 的 K3 `reasoning_tokens=0`。
- **K3.1 仅文本通过**：单次 32-token 探针返回 `PROBE_OK`；多轮、工具、结构化输出、缓存未测，不等于完整可用。
- **M1-6 保持 DEVELOPING**：价目补入 + 角色模型不一致/无价目时 fail-closed 未完成；M1-9/M1-10 预算未批、不启动。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| K3 成本口径不可核 | pricing.yaml 角色映射仍为 GLM-5；K3 无官方价目，$0.5323374 只是代理价 | 按 AWS Bedrock 官方价补 K3/K3.1 input/output/cache，升 pricing version；实际成本先记 null | 价目表 + 重算 + 对账记录 | **OPEN（预算合规待对账）** |
| 价目 fail-closed 未做 | 现有 `price_of()` 按角色取价，不校验实际模型 | 角色映射模型≠实际模型或无价目时启动即拒绝；补单测 | 单测覆盖两种拒绝路径 | **OPEN（M1-9/10 前必须）** |
| K3.1 全项未测 | 仅单次 32-token 文本探针，未测多轮/工具/结构化/缓存 | M1-6/M1-7 按 Model Profile 全项取证 | 各项证据 + wire 哈希 | **未验证** |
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
| M1-6 A1 smoke | 5 任务 × 1 trial | **5/5**；167 records；工具成功率 95.65%；代理价 $0.5323374，K3 实际 `null` | 链路通过，不是成绩；成本待对账 |
| M1-6 探针（非正式） | K3 4 次；K3.1 1 次 | K3 1×400、2×200 空、1×512 出文本但含 thinking；K3.1 200/PROBE_OK；成本 `null` | 仅文本/路由探针；`none` 在 Converse 未生效 |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-9 / M1-10 | 48/81；150 | **未跑** | 新预算未批 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-6 smoke 的 trace_sha256=`10edb8f6…`，成本对账见 `experiments/m1-smoke-a1/prices_reconciliation.json`；路由契约见 `docs/M1-6-OPENAI-ROUTE.md`。

## 6. 下一步计划

1. **M1-6｜Dev**：补 K3/K3.1 AWS Bedrock 官方价目 + 升 pricing version；角色映射模型≠实际模型或无价目时 fail-closed，并补单测。验收=价目可追溯、两条拒绝路径有测试、成本对账可重算。
2. **M1-7｜Dev**：M1-6 后建 Trace v2/九维契约。验收=七类字段齐全、evidence_refs/哈希可核、旧 trace 只读兼容、`validate_trace` 通过。
3. **M1-8｜Evaluator**：D7 按 B 组计分，做九维协议与小标定集。验收=D1–D9/Gate/金标/κ/P/R/F1 可执行，且不碰 Test/Holdout。

## 7. 待用户决策

- **暂无立即待拍板事项**。V2.1、legacy 基线、A1 路由、≤$2 探针 + 5 条 smoke、D7 只 B、Q7 不启动均已确认（2026-11-25）。
- **待后续报批**：M1-9 Judge 复评、M1-10 新 Baseline、M1-8 人工标定；均须先给分项预算。M1-9/M1-10 在 K3 价目与 fail-closed 完成前不得启动。
- **已排期但不启动**：Q7 12 配置按新模型重报价，待新 Baseline 后另报；M0-2 最迟 M2-1 重决。

> 无法核实：K3 真实账单/单价、K3.1 多轮/工具/结构化/缓存、M1-9/M1-10 未跑、5 条 smoke 不能外推；DSH 实际能力未测。
