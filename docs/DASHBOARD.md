# Human Dashboard

> 数据截止：2026-11-26 05:40；代码基线 `5f6c1c8`（本文件提交前）。M1-2 冻结为 `legacy-glm5`；M1-3 仅保留历史 BLOCKED；M1-6 结构探针通过、第二次 smoke 未通过（judge 证据 null），仍 DEVELOPING。证据：`experiments/m1-smoke-a2/`、`experiments/m1-model-probe/structured_output.json`、提交 `5f6c1c8`。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6 第二次 smoke 未通过、预算超单笔 cap；M1-7…M1-10 待启动 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：M1-6 第一次 A1 5 条 smoke 为 5/5；第二次单条 smoke（task 3）reward=0，且 `judge_call.gateway`、frozen 的 judge model/region/max_tokens 均为 null，第②条不通过。结构探针通过（JSON 有效、usage 158/23、wire `8487e6a7…`、估算 $0.000819）。本轮计价器 $0.3567 > $0.15 cap，已写 `BUDGET_EXCEEDED` 并停止；总 ≤$2 未破，但余量待账单汇总。

## 2. 当前阶段进度

- **已完成 12/21**：M0 9/10（M0-2 后置）；M1 3/11（M1-0、M1-1、M1-2）。
- **进行中 1 项**：M1-6（Dev），judge 捕获/frozen judge 字段修复中，价目/fail-closed 仍待收口。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 6 项**：M1-4/5、M1-7/8/9/10；M1-9 **不提交**。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**；M1-6 总 ≤$2 未破；第二次 smoke $0.3567 > $0.15 单笔 cap，已停付费；M1-8/9/10 预算未批。

## 3. 最新变化

- **结构探针通过**：exit 0，`parsed.valid=true`，payload `{"status":"ok","task_id":"6","confidence":90}`；usage 158/23；wire `8487e6a7…`；估算 $0.000819。
- **第二次 smoke 未通过**：task 3、1 trial、38 records、validate OK、error/infra=0；reward=0；`judge_call.gateway=null`，frozen judge 的 model/region/max_tokens 均为 null；15 条 agent 消息带 wire 头。
- **命令更正**：task 3 应使用 `--subset dev`；用 `--subset retail_50` 会在启动前被拒（exit 2、$0、未建目录）。
- **预算超单笔 cap**：本轮计价器 $0.3567，超 $0.15 硬上限；CLI 在任务结束后报 `¥2.59 > ¥1.08` 并写 `BUDGET_EXCEEDED.txt`，未重跑。按官方缓存价重算约 $0.0827，差异来自 `message_cost` 不做缓存折扣；以账单为准。
- **A1 第一次 5/5**：task 3/46/67/76/99 全 reward=1.0，167 records；n=5 只证明链路，不是成绩。
- **M1-6 保持 DEVELOPING**：第②条未通过，judge 证据未闭环；M1-9 不提交、M1-10 未启动。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| judge 证据链断裂 | `judge_call.gateway=null`；frozen judge model/region/max_tokens 全 null | Dev 修 judge 捕获与 frozen judge 字段，补测试；Reviewer 复核 | 单条 smoke 的 judge gateway/frozen 非 null | **OPEN（第②条不通过）** |
| 本轮超单笔 cap | CLI 任务结束后才判定；$0.3567 > $0.15；缓存折扣未计 | 记 `BUDGET_EXCEEDED`；不再追加付费；后续按计价器上界预批、从 M1-6 余量扣 | 账单/余量汇总；重跑前报 Chief | **OPEN（已停止付费）** |
| K3 成本口径不可核 | pricing.yaml 角色映射仍为 GLM-5；K3 无官方价目，$0.5323374 只是代理价 | 按 AWS Bedrock 官方价补 K3/K3.1，升 pricing version；实际成本先记 null | 价目表 + 重算 + 对账 | **OPEN（预算合规待对账）** |
| 价目 fail-closed 未做 | 现有 `price_of()` 按角色取价，不校验实际模型 | 角色映射≠实际模型或无价目时启动即拒绝；补单测 | 单测覆盖两条拒绝路径 | **OPEN（M1-9/10 前必须）** |
| K3.1 全项未测 | 仅单次 32-token 文本探针，未测多轮/工具/结构化/缓存 | M1-6/M1-7 按 Model Profile 全项取证 | 各项证据 + wire 哈希 | **未验证** |
| 新旧基线不可比 | 旧 GLM-5 三角色；新 GLM-5 User + K3 Agent + K3.1 Judge | 旧标 legacy；新 K3 另立 run_id | 新 A 基线冻结后才可比 | **冻结中** |
| Judge 同源 | K3.1 判 K3 属同厂 | 10% GLM-5 交叉判 + 人工盲评 | 只报一致性/翻转，不称独立 | 持续约束 |
| D7 组别 | PM A/C 与 Evaluator A/B 曾冲突 | 已定 B 计分；A/D N/A，C 到 M3 再核 | 写入 M1-8 协议 | **已定** |
| Q7 / DSH | Q7 预算未批；DSH 能力未实测 | Q7 重报价暂不启动；M0-2 最迟 M2-1 spike | 新 Baseline 后另报；M2-1 实测 | **DEFERRED / 阻塞 C/D** |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M0-calib | 5 任务 × 1 trial | TSR=0.8（任务 macro） | 标定链路可用 |
| M1-smoke-a（legacy） | 5 任务 × 1 trial | TSR=0.8；成本 $0.4469794 | 只证明链路，非基线 |
| M1-A-001（legacy-glm5） | 50 × 3 = 150 | TSR=76.67% [66.67, 85.33]；pass³=60.0% [46, 74]；$14.9218；0 error/infra | 历史基线，不与新栈横比 |
| M1-6 A1 smoke | 5 任务 × 1 trial | **5/5**；167 records；工具成功率 95.65%；代理价 $0.5323374，K3 实际 `null` | 链路通过，不是成绩 |
| M1-6 结构探针 | 1 次 | valid JSON；usage 158/23；wire `8487e6a7…`；$0.000819 | **通过** |
| M1-6 smoke-a2 | 1 任务 × 1 trial | 38 records；reward=0；judge gateway/frozen null；计价器 $0.3567 > $0.15 cap | **未通过；预算超限已停** |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-9 / M1-10 | 48/81；150 | **未跑** | M1-9 不提交；预算未批 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-6 smoke-a2 的 trace_sha256=`c21ba14c…`；证据见 `experiments/m1-smoke-a2/`、`experiments/m1-model-probe/structured_output.json`。

## 6. 下一步计划

1. **M1-6｜Dev**：修 judge 捕获与 frozen judge model/region/max_tokens；同步 `--subset dev` 文档；补测试；Reviewer 复核后再决定是否用余量重跑 1 条。验收=judge gateway/frozen 非 null、命令正确、无静默 null。
2. **M1-6｜Dev**：补 K3/K3.1 AWS Bedrock 官方价目 + 升 pricing version；角色不匹配/无价目 fail-closed，补单测。验收=价目可追溯、两条拒绝路径有测试、对账可重算。
3. **M1-7｜Dev**：M1-6 后建 Trace v2/九维契约。验收=七类字段齐全、evidence_refs/哈希可核、旧 trace 只读兼容、`validate_trace` 通过。

## 7. 待用户决策

- **暂无新增待拍板事项**。已确认：V2.1、legacy 基线、A1 路由、≤$2 探针、D7 只 B、Q7 不启动。
- **已记账**：第二次 smoke 按实际 $0.3567 记 `BUDGET_EXCEEDED`；不再追加，后续从 M1-6 余量扣。
- **未批不启动**：M1-9 不提交；M1-10、M1-8 预算未批；Q7 不启动；M0-2 最迟 M2-1 重决。

> 无法核实：judge 修复后能否通过、task 3 重跑结果、M1-6 总余量/真实账单、K3.1 全项、M1-9/M1-10 未跑、DSH 实际能力。
