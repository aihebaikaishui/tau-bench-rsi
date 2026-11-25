# Human Dashboard

> 数据截止：2026-11-26 07:52；M1-6 **DONE**（`07562ef`/`af8d073`；smoke-a4 frozen `be890e7`），M1-7 **DEVELOPING**（Trace v2 + 九维契约）。M1-2 冻结为 `legacy-glm5`；M1-3 仅保留历史 BLOCKED。证据：`experiments/m1-smoke-a4/`、`docs/REVIEW.md`（`af8d073`）。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中（goal）** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6 **DONE**；M1-7 **DEVELOPING**：Trace v2 + 九维契约；$60 总盘 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：**M1-7 DEVELOPING**（2026-11-26）。Dev 实现 Trace v2 schema/recorder 与 `docs/M1-7-TRACE-V2.md`，要求覆盖 Model Call/Context/Tools/Environment/Verification/Correction/Evaluation，带 evidence_refs/哈希，旧 trace 只读兼容；用 smoke-a4 trace + 合成数据补单测，零付费。Evaluator 从 D1–D9、Gate、D7 只 B、分母/Test 隔离角度出字段缺口。两份产出到齐后转 REVIEW。

## 2. 当前阶段进度

- **已完成 13/21**：M0 9/10（M0-2 后置）；M1 4/11（M1-0、M1-1、M1-2、M1-6）。
- **进行中 1 项**：M1-7（Dev）Trace v2 + 九维契约；零付费。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 5 项**：M1-4/5、M1-8/9/10；M1-8/9/10 已纳入 $60 goal，M1-7 后启动。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：goal 新盘 **$60 硬上限**；M1-6 smoke-a3 $0.0647 + smoke-a4 $0.0909326（a4 单笔 ≤$0.36、无重试；两单合计 $0.1556326）；M1-10 ≤$42；M1-8/9 合计 ≤$16；分项不挪用。旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**。

## 3. 最新变化

- **smoke-a4 全头通过**：agent 11/11、user_simulator 6/6、judge 1/1 都有 `x-kare-wire-sha256`；34 records、validate OK、error/infra=0、reward=1.0；trace `90bbb54e…`；frozen commit **`be890e7`**（`project_dirty=false`，status_n=0），不是 `4f4702f`。user 6 条是对话轮次增加，不是漏计。
- **成本与预算**：$0.0909326（agent 0.0754686/user 0.0097288/judge 0.0057352），低于 $0.36；cache_write=0，`cached+write ≤ input` 成立。记录瑕疵：`budget.approved_at=07:45:00+08` 晚于 `finish 07:44:14+08` 46 秒，不影响花费与验收。
- **Reviewer 终判 0/0/2**：`07562ef` 修完 3 code MINOR（uninstall 恢复、judge 真实 `AssistantMessage` 端到端、allowlist 合并），158 passed；`9d95708` 的 2 记录 MINOR 已修。`af8d073` 终判 **0 BLOCKER / 0 MAJOR / 2 MINOR 通过**，M1-6 **DONE**。
- **M1-6 后续已修**：Dev `67717fd` 把 `docs/M1-6-OPENAI-ROUTE.md:85` frozen 改为 `be890e7`、`_merge_gateway_headers` 统一 `key.lower()`，158 passed；待 Reviewer 快确认，不影响 DONE。
- **M1-7 已开工**：Dev 写 Trace v2/recorder + 设计文档；Evaluator 写 `docs/reviews/M1-7-Evaluator.md`；双方均零付费，产出到齐后转 REVIEW。
- **A1 5/5 仍只是链路**：task 3/46/67/76/99 全 reward=1.0，167 records；n=5 不构成成绩或基线。
- **task 3 假阴性**：smoke-a2 的 reward=0 是 judge 假阴性，纳入 M1-9 抽检，不作路由失败证据。
- **结构探针通过**：valid JSON；usage 158/23；wire `8487e6a7…`；$0.000819；request/schema sha `a0538969…`。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| Anthropic 非流式头缺失 | LiteLLM 非流式分支不写 `_response_headers` | `4f4702f` 包 `transform_response` 补原名头 | smoke-a4 agent 11/11、user 6/6、judge 1/1 | **CLOSED（smoke-a4）** |
| M1-6 MINOR | 3 code + 2 记录；已由 `07562ef`/`ebce4b4` 修复 | Dev + PM，Reviewer 终审 | `af8d073` 0/0/2；158 passed | **CLOSED（2 非阻塞 follow-up）** |
| cache write 未计价 | `cache_write_tokens` 未入 `message_cost` | `1b96d1e` 三段公式 + 非零 write 单测 | Reviewer `91f9ea8` 放行 | **CLOSED** |
| 计价器曾误报超 cap | 旧 `message_cost` 漏 cached input，$0.3567 虚高 | 已修 cache read；cache write 一并补 | 官方缓存价 $0.0827106 < $0.15 | **MITIGATING（对账继续）** |
| K3 成本口径不可核 | pricing.yaml 角色映射仍为 GLM-5；K3 无官方价目 | 按 AWS Bedrock 官方价补 K3/K3.1；实际成本先记 null | 价目表 + 重算 + 对账 | **OPEN（M1-9/10 前必须）** |
| 价目 fail-closed 未做 | `price_of()` 按角色取价，不校验实际模型 | 角色映射≠实际模型或无价目时启动即拒绝 | 两条拒绝路径单测 | **OPEN（M1-9/10 前必须）** |
| K3.1 全项未测 | 仅单次 32-token 文本探针 | M1-6/M1-7 按 Model Profile 全项取证 | 各项证据 + wire 哈希 | **未验证** |
| 新旧基线不可比 | 旧 GLM-5 三角色；新 GLM-5 User + K3 Agent + K3.1 Judge | 旧标 legacy；新 K3 另立 run_id | 新 A 基线冻结后才可比 | **冻结中** |
| Judge 同源 | K3.1 判 K3 属同厂 | 10% GLM-5 交叉判 + 人工盲评 | 只报一致性/翻转，不称独立 | 持续约束 |
| D7 组别 | A/C 与 B 计分范围曾冲突 | B 计分；A/D N/A，C 到 M3 再核 | 写入 M1-8 协议 | **已定** |
| Test 九维 | 预算与泛化风险 | Test 只报原生；九维仅 Dev/Regression | M1-4 验收 | **已定（2026-11-26 goal）** |
| Q7 / DSH | Q7 预算未批；DSH 能力未实测 | Q7 重报价暂不启动；M0-2 最迟 M2-1 spike | 新 Baseline 后另报；M2-1 实测 | **DEFERRED / 阻塞 C/D** |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M0-calib | 5 任务 × 1 trial | TSR=0.8（任务 macro） | 标定链路可用 |
| M1-smoke-a（legacy） | 5 任务 × 1 trial | TSR=0.8；成本 $0.4469794 | 只证明链路，非基线 |
| M1-A-001（legacy-glm5） | 50 × 3 = 150 | TSR=76.67% [66.67, 85.33]；pass³=60.0% [46, 74]；$14.9218；0 error/infra | 历史基线，不与新栈横比 |
| M1-6 A1 smoke | 5 任务 × 1 trial | **5/5**；167 records；工具成功率 95.65%；代理价 $0.5323374，K3 实际 `null` | 链路通过，不是成绩 |
| M1-6 结构探针 | 1 次 | valid JSON；usage 158/23；wire `8487e6a7…`；$0.000819 | **通过** |
| M1-6 smoke-a2（历史） | 1 任务 × 1 trial | 38 records；reward=0（judge 假阴性）；计价器 $0.3567，缓存价 $0.0827106 | **未通过；judge 假阴性** |
| M1-6 smoke-a3（历史） | 1 任务 × 1 trial | $0.0647；user 0/4、judge 0/1 有头 | 未通过；已由 `4f4702f` 修 |
| M1-6 smoke-a4 | 1 任务 × 1 trial | **agent 11/11、user 6/6、judge 1/1**；$0.0909326；34 records；reward=1.0；frozen `be890e7` | **头修复通过；M1-6 待 3 code MINOR + 2 记录 MINOR** |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-9 / M1-10 | 48/81；150 | **未跑** | M1-6 后启动；M1-8/9≤$16、M1-10≤$42 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-6 smoke-a4 证据见 `experiments/m1-smoke-a4/`；trace `90bbb54e…`。

## 6. 下一步计划

1. **M1-7｜Dev**：完成 Trace v2 schema/recorder、smoke-a4 兼容单测、`docs/M1-7-TRACE-V2.md`；验收=六类字段、evidence_refs/哈希、不存内部推理、旧 trace 只读、`validate_trace` 通过。
2. **M1-7｜Evaluator**：交 `docs/reviews/M1-7-Evaluator.md`（≤60 行）列 D1–D9、Gate、D7 只 B、分母/Test 隔离缺口；不跑付费任务。
3. **M1-8/9 → M1-10 → M1-4 → M1-5**：M1-7 后启动；M1-8/9 ≤$16、M1-10 ≤$42；旧 GLM-5 只作附录。

## 7. 待用户决策

- **暂无新增待拍板事项**。goal 已确认：全 M1、$60 硬上限、Test 九维不做、M1-6 头修复零付费、Reviewer 0 BLOCKER 后才跑最后 smoke。
- **已记账**：smoke-a3 $0.0647，smoke-a4 $0.0909326（本单 ≤$0.36、无重试）；M1-8/9 合计 ≤$16、M1-10 ≤$42；旧 ≤$21/≤$0.54 不继承。
- **未启动**：Q7 不启动；M0-2 最迟 M2-1 重决；M1-8/9/10 待 M1-7 后启动。

> 无法核实：M1-7 产出未到、M1-8/9/10 未跑、K3.1 全项未测、M1-6 真实账单待对账、DSH 实际能力未验。
