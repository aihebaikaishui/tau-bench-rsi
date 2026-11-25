# Human Dashboard

> 数据截止：2026-11-26 05:50；代码基线 `933d7ca`（本文件提交前）。M1-2 冻结为 `legacy-glm5`；M1-3 仅保留历史 BLOCKED；M1-6 仍 DEVELOPING：`de8d4e0` 修复后 Reviewer `e9953a9` 仍以 cache_write 计价 1 MAJOR 暂停最后一条 smoke。证据：`experiments/m1-smoke-a2/`、`experiments/m1-model-probe/structured_output_request.json`、`docs/REVIEW.md`（`e9953a9`）。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6 修复后仍因 cache_write 计价被 Reviewer 暂停 smoke；$0.36 已批未支出；M1-7…M1-10 待启动 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：M1-6 的 `de8d4e0` 已修复 judge 头、frozen `max_tokens=1024`、user_sim gateway、cache read 分账、结构请求体/schema；Reviewer `e9953a9` 复核 **0 BLOCKER / 1 MAJOR / 2 MINOR，不通过**，最后一条 $0.36 smoke 暂停。MAJOR：`cache_write_tokens` 未入 `message_cost`；本 run write=0，$0.0827106 仍正确，冷缓存会按 input $3.00 低估。M1-6 仍 DEVELOPING；本轮修复未产生新付费。

## 2. 当前阶段进度

- **已完成 12/21**：M0 9/10（M0-2 后置）；M1 3/11（M1-0、M1-1、M1-2）。
- **进行中 1 项**：M1-6（Dev），补 `cache_write_input_tokens` 三段计价 + 非零 write 单测；修 `recompute_costs` frozen `file_sha256` 校验与 `judge_call.cached_tokens` 落盘；Reviewer 放行前 smoke 不跑。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 6 项**：M1-4/5、M1-7/8/9/10；M1-9 **不提交**。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**；M1-6 总 ≤$2；最后一条 smoke 已批 **$0.36 硬上限但暂停、未支出**；第二次 smoke 缓存价 $0.0827106 在 $0.15 cap 内；M1-8/9/10 预算未批。

## 3. 最新变化

- **结构探针部分通过**：exit 0，`parsed.valid=true`，payload `{"status":"ok","task_id":"6","confidence":90}`；usage 158/23；wire `8487e6a7…`；估算 $0.000819；请求体/schema 证据缺失（MINOR）。
- **smoke-a2 历史失败已定位**：task 3、1 trial、38 records、validate OK、error/infra=0；reward=0 是 judge 假阴性（DB 通过，agent 原文含“Available (in stock): 10 options”），不计路由失败；当时 judge gateway、frozen `max_tokens`、user_sim gateway 为 null 的问题已在 `de8d4e0` 修复。
- **Reviewer 最新不通过**：`e9953a9` 复核 `de8d4e0` 为 **0 BLOCKER / 1 MAJOR / 2 MINOR**：MAJOR 是 `cache_write_tokens` 未入计价；MINOR 是 `recompute_costs` 未校验 frozen `file_sha256`、`judge_call.cached_tokens` 未落盘。最后一个 $0.36 smoke **暂停**。
- **已核通过**：judge 头两种前缀/fallback、`--judge-max-tokens 1024` 进 frozen 与 judge_call、user_sim gateway、结构请求体/schema + sha 对拍、cache read 4.3124×、`--subset dev` 文档。
- **缓存计价仍不完整**：`message_cost` 已按 `(input−cached)×input + cached×read + output×output`；缺 `cache_write_input_tokens`，冷缓存 write≠0 会按 input $3.00 计，低估预算。本 run write=0，$0.0827106 仍正确，但不能推广。
- **A1 第一次 5/5**：task 3/46/67/76/99 全 reward=1.0，167 records；n=5 只证明链路，不是成绩。
- **M1-6 保持 DEVELOPING**：仅剩 cache write 计价 + 2 MINOR；Reviewer 放行前不跑 smoke；M1-9 不提交、M1-10 未启动。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| judge 证据链断裂 | smoke-a2 时 `judge_call.gateway=null`、frozen `max_tokens=null`、user_sim 6 条 gateway 全 null | `de8d4e0` 修头前缀/fallback、`max_tokens=1024`、user_sim gateway；Reviewer 已核 | 假网关单测 + smoke-a3 实测 | **CODE FIX VERIFIED；a3 未跑** |
| cache write 未计价 | `cache_write_tokens` 未入 `message_cost`，pricing 的 K3 `$3.75/1M` 从未使用 | Dev 加 `cache_write_input_tokens`、三段公式、非零 write 单测；Reviewer 放行前 smoke 暂停 | 非零 write 单测 + 冷缓存重算 | **OPEN（当前 MAJOR）** |
| 计价器曾误报超 cap | 旧 `message_cost` 漏 `cached_input_tokens`，$0.3567 虚高；已修 cache read | 加 cache write 后一并重算；`BUDGET_EXCEEDED` 仅保留事件 | 官方缓存价 $0.0827106 < $0.15；新公式对账 | **MITIGATING（read 已修，write 待修）** |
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
| M1-6 结构探针 | 1 次 | valid JSON；usage 158/23；wire `8487e6a7…`；$0.000819；request/schema 已补，sha `a0538969…` | **通过** |
| M1-6 smoke-a2（历史） | 1 任务 × 1 trial | 38 records；reward=0（judge 假阴性）；当时 judge gateway/frozen `max_tokens` null；计价器 $0.3567，缓存价 $0.0827106 | **未通过；已由 de8d4e0 修** |
| M1-6 smoke-a3 | 1 任务 × 1 trial | **未跑（暂停）**；$0.36 已批未支出 | 等 cache_write 修复 + Reviewer 放行 |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-9 / M1-10 | 48/81；150 | **未跑** | M1-9 不提交；预算未批 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-6 smoke-a2 的 trace_sha256=`c21ba14c…`；证据见 `experiments/m1-smoke-a2/`、`experiments/m1-model-probe/structured_output.json`。

## 6. 下一步计划

1. **M1-6｜Dev**：零成本补 `cache_write_input_tokens` 三段计价 + 非零 write 单测；修 `recompute_costs` frozen `file_sha256` 校验、`judge_call.cached_tokens` 落盘。验收=公式 `(input−cached−write)×input + cached×read + write×write + output×output`、单测/对账通过。
2. **M1-6｜Reviewer → Evaluator**：Dev 修完后 Reviewer 先复审放行；Evaluator 再跑 1 条 task 3 smoke（$0.36 硬上限、不重试、带 `--subset dev --allow-partial --judge-max-tokens 1024`）。放行前不跑。
3. **M1-9｜Evaluator**：task 3 假阴性纳入 judge 抽检；M1-6 收口前不提交、不启动。M1-7 待 M1-6 后再建 Trace v2/九维契约。

## 7. 待用户决策

- **暂无新增待拍板事项**。已确认：V2.1、legacy 基线、A1 路由、≤$2 探针、D7 只 B、Q7 不启动。
- **已记账**：最后一条 smoke **$0.36 已批、暂停未支出**；第二次 smoke 保留 `BUDGET_EXCEEDED` 事件，缓存价 $0.0827106 在 $0.15 cap 内；cache_write 修复前不跑，修复后由 Reviewer 放行。
- **未批不启动**：M1-9 不提交；M1-10、M1-8 预算未批；Q7 不启动；M0-2 最迟 M2-1 重决。

> 无法核实：cache_write 修复后能否通过、task 3 smoke-a3 结果、M1-6 总余量/真实账单、K3.1 全项、M1-9/M1-10 未跑、DSH 实际能力。
