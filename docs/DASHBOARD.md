# Human Dashboard

> 数据截止：2026-11-26 07:39；代码基线 `2f22afe`（本文件提交前）。M1-2 冻结为 `legacy-glm5`；M1-3 仅保留历史 BLOCKED；M1-6 仍 DEVELOPING：smoke-a3 实花 $0.0647，user_simulator 4 条/judge 1 条 gateway 仍 null；Reviewer `2f22afe` 判 Anthropic 非流式头 1 MAJOR。证据：`experiments/m1-smoke-a3/`、`docs/REVIEW.md`（`2f22afe`）。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中（goal）** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6 仍 DEVELOPING：smoke-a3 $0.0647，user/judge 头 null，Anthropic 非流式头待修；$60 总盘，M1-8/9/10 未启动 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：goal「完成 M1」已启动，$60 硬上限，Test 九维不做。M1-6 的 smoke-a3 实花 **$0.0647**；agent 9/9 有 wire 头，但 user_simulator 4 条、judge 1 条 `gateway` 仍 null。Reviewer `2f22afe` 判 **1 MAJOR**：LiteLLM Anthropic 非流式分支未挂响应头；Dev 包 `AnthropicConfig.transform_response` + 三类真实非流式集成测试。M1-6 保持 DEVELOPING，Reviewer 0 BLOCKER 前不跑最后 smoke，置 DONE 需该 smoke 的 user 4/4、judge 1/1 有头。

## 2. 当前阶段进度

- **已完成 12/21**：M0 9/10（M0-2 后置）；M1 3/11（M1-0、M1-1、M1-2）。
- **进行中 1 项**：M1-6（Dev），补 Anthropic 非流式 `transform_response` 头捕获 + agent/user/judge 真实集成测试；Reviewer 0 BLOCKER 前不跑最后 smoke。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 6 项**：M1-4/5、M1-7/8/9/10；M1-8/9/10 已纳入 $60 goal，M1-6 收口前不启动。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：goal 新盘 **$60 硬上限**；M1-6 最后一条 smoke ≤$0.36（已用 $0.0647，余量不自动挪用）；M1-10 ≤$42；M1-8/9 合计 ≤$16；分项不挪用。旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**。第二次 smoke 缓存价 $0.0827106 在 $0.15 cap 内。

## 3. 最新变化

- **smoke-a3 已跑，头仍缺**：task 3、1 trial，实花 **$0.0647**；agent 9/9 有 wire 头，user_simulator 4 条、judge 1 条 `gateway` 仍 null；judge `max_tokens=1024` 已补齐。M1-6 不判 DONE。
- **Reviewer 最新 1 MAJOR**：`2f22afe` 判定 LiteLLM Anthropic 非流式分支未挂响应头，不是 `_response_headers` 取错；需包 `AnthropicConfig.transform_response`，补三类真实非流式集成测试，零付费。
- **cache_write 已修**：`1b96d1e` 补三段计价 + 非零 write 单测 + recompute frozen 价目 sha；`91f9ea8` 放行 smoke。此前 `e9953a9` 的 cache write MAJOR 已关闭。
- **结构探针通过**：exit 0，`parsed.valid=true`；payload `{"status":"ok","task_id":"6","confidence":90}`；usage 158/23；wire `8487e6a7…`；$0.000819；request/schema 已补，sha `a0538969…`。
- **A1 5/5 仍只是链路**：task 3/46/67/76/99 全 reward=1.0，167 records；n=5 不构成成绩或基线。
- **task 3 假阴性**：smoke-a2 的 reward=0 是 judge 假阴性（DB 通过，agent 原文含“Available (in stock): 10 options”），纳入 M1-9 抽检，不作路由失败证据。
- **M1-6 保持 DEVELOPING**：Reviewer 放行前不跑最后 smoke；M1-9/M1-10 不启动。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| user/judge 头仍缺失 | smoke-a3 中 agent 9/9 有 wire 头，user 4 条/judge 1 条为 null；根因 LiteLLM Anthropic 非流式分支不挂响应头 | Dev 包 `AnthropicConfig.transform_response` + 三类真实非流式测试 | Reviewer 0 BLOCKER → 最后 smoke user 4/4、judge 1/1 有头 | **OPEN（M1-6 blocker）** |
| cache write 未计价 | `cache_write_tokens` 未入 `message_cost` | `1b96d1e` 三段公式 + 非零 write 单测 | Reviewer `91f9ea8` 放行 smoke | **CLOSED** |
| 计价器曾误报超 cap | 旧 `message_cost` 漏 cached input，$0.3567 虚高 | 已修 cache read；cache write 一并补 | 官方缓存价 $0.0827106 < $0.15 | **MITIGATING（对账继续）** |
| K3 成本口径不可核 | pricing.yaml 角色映射仍为 GLM-5；K3 无官方价目，$0.5323374 只是代理价 | 按 AWS Bedrock 官方价补 K3/K3.1，升 pricing version；实际成本先记 null | 价目表 + 重算 + 对账 | **OPEN（预算合规待对账）** |
| 价目 fail-closed 未做 | `price_of()` 按角色取价，不校验实际模型 | 角色映射≠实际模型或无价目时启动即拒绝；补单测 | 两条拒绝路径单测 | **OPEN（M1-9/10 前必须）** |
| K3.1 全项未测 | 仅单次 32-token 文本探针，未测多轮/工具/结构化/缓存 | M1-6/M1-7 按 Model Profile 全项取证 | 各项证据 + wire 哈希 | **未验证** |
| 新旧基线不可比 | 旧 GLM-5 三角色；新 GLM-5 User + K3 Agent + K3.1 Judge | 旧标 legacy；新 K3 另立 run_id | 新 A 基线冻结后才可比 | **冻结中** |
| Judge 同源 | K3.1 判 K3 属同厂 | 10% GLM-5 交叉判 + 人工盲评 | 只报一致性/翻转，不称独立 | 持续约束 |
| D7 组别 | A/C 与 B 计分范围曾冲突 | 已定 B 计分；A/D N/A，C 到 M3 再核 | 写入 M1-8 协议 | **已定** |
| Test 九维 | 预算与泛化风险 | Test 只报原生；九维只用 Dev/Regression | M1-4 验收 | **已定（2026-11-26 goal）** |
| Q7 / DSH | Q7 预算未批；DSH 能力未实测 | Q7 重报价暂不启动；M0-2 最迟 M2-1 spike | 新 Baseline 后另报；M2-1 实测 | **DEFERRED / 阻塞 C/D** |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M0-calib | 5 任务 × 1 trial | TSR=0.8（任务 macro） | 标定链路可用 |
| M1-smoke-a（legacy） | 5 任务 × 1 trial | TSR=0.8；成本 $0.4469794 | 只证明链路，非基线 |
| M1-A-001（legacy-glm5） | 50 × 3 = 150 | TSR=76.67% [66.67, 85.33]；pass³=60.0% [46, 74]；$14.9218；0 error/infra | 历史基线，不与新栈横比 |
| M1-6 A1 smoke | 5 任务 × 1 trial | **5/5**；167 records；工具成功率 95.65%；代理价 $0.5323374，K3 实际 `null` | 链路通过，不是成绩 |
| M1-6 结构探针 | 1 次 | valid JSON；usage 158/23；wire `8487e6a7…`；$0.000819；request/schema sha `a0538969…` | **通过** |
| M1-6 smoke-a2（历史） | 1 任务 × 1 trial | 38 records；reward=0（judge 假阴性）；计价器 $0.3567，缓存价 $0.0827106 | **未通过；judge 假阴性** |
| M1-6 smoke-a3 | 1 任务 × 1 trial | 实花 **$0.0647**；agent 9/9 有头；user 0/4、judge 0/1 有头 | **未通过（头缺失）；不重跑** |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-9 / M1-10 | 48/81；150 | **未跑** | M1-6 后启动；M1-8/9≤$16、M1-10≤$42 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-6 smoke-a3 证据见 `experiments/m1-smoke-a3/`；smoke-a2 trace_sha256=`c21ba14c…`。

## 6. 下一步计划

1. **M1-6｜Dev**：包 `AnthropicConfig.transform_response` 补非流式头；补 agent/user/judge 三类真实集成测试；零付费。验收=三类均有 wire 头证据 + 单测通过。
2. **M1-6｜Reviewer → Evaluator**：Reviewer 判 0 BLOCKER 后，Evaluator 再跑 1 条 task 3 smoke；`$0.36` 已用 $0.0647，重跑须重新确认预算、不自动挪用；验收=user 4/4、judge 1/1 有 wire 头。
3. **M1-7 → M1-8/9/10 → M1-4 → M1-5**：M1-6 收口后先建 Trace v2/九维契约；M1-8/9 并行，M1-10 跑新 K3 A 基线；M1-4 报告、M1-5 验收。M1-9/M1-10 预算已纳入 $60，但 M1-6 前不启动。

## 7. 待用户决策

- **暂无新增待拍板事项**。goal 已确认：全 M1、$60 硬上限、Test 九维不做、M1-6 头修复零付费、Reviewer 0 BLOCKER 后才跑最后 smoke。
- **已记账**：M1-6 最后 smoke **$0.36 已批、已用 $0.0647**，余量不自动挪用；M1-8/9 合计 ≤$16、M1-10 ≤$42；旧 ≤$21/≤$0.54 不继承。
- **未启动**：Q7 不启动；M0-2 最迟 M2-1 重决；M1-8/9/10 待 M1-6 收口。

> 无法核实：`transform_response` 修复能否通过、最后 smoke 的头/成本、M1-6 真实账单、K3.1 全项、M1-8/9/10 未跑、DSH 实际能力。
