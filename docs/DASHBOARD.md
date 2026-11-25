# Human Dashboard

> 数据截止：2026-11-26 05:45；代码基线 `265726e`（本文件提交前）。M1-2 冻结为 `legacy-glm5`；M1-3 仅保留历史 BLOCKED；M1-6 结构探针 JSON 通过但缺请求体/schema 证据，第二次 smoke 未通过（judge 证据 null；task 3 为 judge 假阴性），仍 DEVELOPING。证据：`experiments/m1-smoke-a2/`、`experiments/m1-model-probe/structured_output.json`、`docs/REVIEW.md`（`e039797`）。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6 第二次 smoke 未通过（judge 证据），计价器误报超 cap、实际 $0.0827 在 cap 内；M1-7…M1-10 待启动 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：M1-6 第一次 A1 5 条 smoke 为 5/5；第二次单条 smoke（task 3）reward=0，`judge_call.gateway=null`、frozen judge `max_tokens=null`（model/region 已为非 null：`anthropic/zai.glm-5`/`us-west-2`），且 6 条 user_simulator 消息 gateway 全 null，第①/②条不满足。结构探针 JSON 有效（usage 158/23、wire `8487e6a7…`、估算 $0.000819），但缺请求体/schema 证据。本轮计价器 $0.3567 因漏缓存折扣触发 `BUDGET_EXCEEDED`；按官方缓存价实际 $0.0827106，在 $0.15 cap 内，高估 4.31×。总 ≤$2 未破，但余量待账单汇总。

## 2. 当前阶段进度

- **已完成 12/21**：M0 9/10（M0-2 后置）；M1 3/11（M1-0、M1-1、M1-2）。
- **进行中 1 项**：M1-6（Dev），按 Reviewer 3 MAJOR 修 judge 头捕获/frozen `max_tokens`、缓存计价、user_sim gateway、请求体/schema 证据；价目/fail-closed 仍待收口。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 6 项**：M1-4/5、M1-7/8/9/10；M1-9 **不提交**。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**；M1-6 总 ≤$2 未破；第二次 smoke 计价器事件 $0.3567，但缓存价 $0.0827106 在 $0.15 cap 内；`BUDGET_EXCEEDED` 保留为事件；M1-8/9/10 预算未批。

## 3. 最新变化

- **结构探针部分通过**：exit 0，`parsed.valid=true`，payload `{"status":"ok","task_id":"6","confidence":90}`；usage 158/23；wire `8487e6a7…`；估算 $0.000819；请求体/schema 证据缺失（MINOR）。
- **第二次 smoke 未通过**：task 3、1 trial、38 records、validate OK、error/infra=0；reward=0 已确认是 judge 假阴性（DB 通过，agent 原文含“Available (in stock): 10 options”），不计路由失败；`judge_call.gateway=null`，frozen judge `max_tokens=null`，model/region 非 null；user_simulator 6 条真实消息 gateway 全 null。
- **Reviewer 不通过**：`e039797` 结论 0 BLOCKER / 3 MAJOR / 3 MINOR；3 个 MAJOR 为 judge 证据链、缓存计价、task 3 假阴性；Dev 零成本修复后再复审。
- **命令更正**：task 3 应使用 `--subset dev`；用 `--subset retail_50` 会在启动前被拒（exit 2、$0、未建目录）。
- **成本为计价器误报**：本轮计价器 $0.3567，漏 `cached_input_tokens`，触发 `BUDGET_EXCEEDED`；按官方缓存价重算 $0.0827106，在 $0.15 cap 内，**高估 4.31×**。事件保留，但不得当作实际超限；不启动新付费。
- **A1 第一次 5/5**：task 3/46/67/76/99 全 reward=1.0，167 records；n=5 只证明链路，不是成绩。
- **M1-6 保持 DEVELOPING**：judge 证据、缓存计价、user_sim gateway、结构探针证据四项未收口；M1-9 不提交、M1-10 未启动。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| judge 证据链断裂 | `judge_call.gateway=null`；frozen judge `max_tokens=null`；model/region 已非 null；user_sim 6 条 gateway 全 null | Dev 修真实调用处头捕获/frozen `max_tokens`/user_sim gateway，补测试；Reviewer 复核 | 单条 smoke 的 judge gateway、frozen `max_tokens`、user_sim gateway 均非 null | **OPEN（第①/②条不满足）** |
| 计价器误报超 cap | `message_cost` 只算 input/output，漏 `cached_input_tokens`；$0.3567 是虚高值 | 记 `BUDGET_EXCEEDED` 事件但不认超限；Dev 加 cache read/write 并重算；不再追加付费 | 官方缓存价 $0.0827106 < $0.15；修复后按计价器上界报 smoke 预算 | **OPEN（计价修复中）** |
| K3 成本口径不可核 | pricing.yaml 角色映射仍为 GLM-5；K3 无官方价目，$0.5323374 只是代理价；trace 高估 4.31× | 按 AWS Bedrock 官方价补 K3/K3.1，升 pricing version；实际成本先记 null | 价目表 + 重算 + 对账 | **OPEN（预算合规待对账）** |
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
| M1-6 结构探针 | 1 次 | valid JSON；usage 158/23；wire `8487e6a7…`；$0.000819；缺请求体/schema | **部分通过** |
| M1-6 smoke-a2 | 1 任务 × 1 trial | 38 records；reward=0（task 3 judge 假阴性）；judge gateway/frozen `max_tokens` null；计价器 $0.3567，缓存价 $0.0827106 | **未通过；不计超预算** |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-9 / M1-10 | 48/81；150 | **未跑** | M1-9 不提交；预算未批 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-6 smoke-a2 的 trace_sha256=`c21ba14c…`；证据见 `experiments/m1-smoke-a2/`、`experiments/m1-model-probe/structured_output.json`。

## 6. 下一步计划

1. **M1-6｜Dev**：零成本修 judge 真实调用处头捕获、frozen judge `max_tokens`、user_simulator gateway；补 `--subset dev` 与结构探针请求体/schema 证据。验收=假网关测试中 judge gateway、frozen `max_tokens`、user_sim gateway 均非 null；Reviewer 复核后再谈重跑。
2. **M1-6｜Dev**：`message_cost` 加 cache read/write 与官方 K3 价，重算 $0.0827106/4.31×；补角色不匹配/无价目 fail-closed 单测。验收=价目可追溯、对账可重算；修完按计价器上界报一条 smoke 预算，不自行跑。
3. **M1-9｜Evaluator**：task 3 假阴性纳入 judge 抽检；M1-6 收口前不提交、不启动付费。M1-7 待 M1-6 后再建 Trace v2/九维契约。

## 7. 待用户决策

- **暂无新增待拍板事项**。已确认：V2.1、legacy 基线、A1 路由、≤$2 探针、D7 只 B、Q7 不启动。
- **已记账**：第二次 smoke 保留 `BUDGET_EXCEEDED` 事件，但缓存价 $0.0827106 在 $0.15 cap 内；计价器高估 4.31×，修复前不再追加付费，修复后按上界报一条 smoke 预算。
- **未批不启动**：M1-9 不提交；M1-10、M1-8 预算未批；Q7 不启动；M0-2 最迟 M2-1 重决。

> 无法核实：judge 修复后能否通过、task 3 重跑结果、M1-6 总余量/真实账单、K3.1 全项、M1-9/M1-10 未跑、DSH 实际能力。
