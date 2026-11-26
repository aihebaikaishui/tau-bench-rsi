# Human Dashboard

> 数据截止：2026-11-26 08:48；**Stage 3 开工**：M1-8/M1-9/M1-10 均 DEVELOPING；M1-10 run_id **`m1-k3-A-001`**（≤$42，未跑）。M1-6/M1-7 DONE；M1-2 冻结 `legacy-glm5`；M1-3 仅历史 BLOCKED。证据：`docs/TASKS.md`、`docs/REVIEW.md`（`3585d4c`）。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中（goal）** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6/M1-7 **DONE**；M1-8/9/10 **DEVELOPING**；$60 总盘 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：**Stage 3｜M1-10 新 K3 基线 + M1-8/M1-9 并行**（2026-11-26）。M1-10 由 Dev 跑 A 组 50×3=150，独立 run_id `m1-k3-A-001`，硬上限 $42；M1-8 九维协议+标定、M1-9 Judge 配对复评由 Evaluator 并行，合计 ≤$16。M1-10 完成后交 Reviewer 抽查，再 M1-4 报告 → M1-5 验收。

## 2. 当前阶段进度

- **已完成 14/21**：M0 9/10（M0-2 后置）；M1 5/11（M1-0、M1-1、M1-2、M1-6、M1-7）。
- **进行中 3 项**：M1-8、M1-9（Evaluator）；M1-10（Dev，run_id `m1-k3-A-001`）。
- **历史阻塞 1 项**：M1-3（Evaluator），2026-11-25 缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 2 项**：M1-4、M1-5；待 M1-8/9/10 完成后启动。
- **后置 1 项**：M0-2（DSH 能力 spike），不阻塞 M1，C/D 方案前须重决。
- **预算状态**：goal 新盘 **$60 硬上限**；M1-6 已花 $0.1556326（smoke-a3 $0.0647 + smoke-a4 $0.0909326）；Stage 3 当前 $0；M1-10 ≤$42、M1-8/9 合计 ≤$16；分项不挪用。旧 M1 ≤$21、M1-3 ≤$0.54 **不继承**。

## 3. 最新变化

- **Stage 3 开工**：M1-10 由 Dev 跑新 K3 A 组 50×3，run_id **`m1-k3-A-001`**，硬上限 $42、当前 $0，未产出；M1-8/M1-9 由 Evaluator 并行，合计 ≤$16、当前 $0。M1-8/9/10 均为 **DEVELOPING**。
- **M1-7 终审通过**：Dev `370e9d3` 修复 1 BLOCKER（V17 对 reward-only task 强制 verification）+ 3 MAJOR（v1 扁平 tool、frozen model/provider、evidence_refs）；Reviewer `3585d4c` **0 BLOCKER / 0 MAJOR / 4 MINOR**；166 passed；a1 213 条、a4 44 条、a2/a3 48/40 条；旧 v1 167/38/30/34 条 validate 全过，零付费。M1-7 **DONE**。
- **M1-7 4 MINOR 转 M1-8**：`tool_event.call_id` 仍用上游原始 id 跨 task 撞键；`context.system_prompt_sha256` 仍 null；`assertion_count` 漏填会静默关闭 verification；回执 `arguments_sha256=sha256({})` 语义误导。均不阻塞 DONE。
- **M1-6 后续已确认**：`67717fd` 修 frozen 链接和 header 大小写，158 passed；Reviewer `33d2a02` **0/0/0**（`docs/REVIEW.md:1552`），无挂起项。smoke-a4 全头通过、$0.0909326，frozen `be890e7`。
- **A1 5/5 仍只是链路**：167 records；n=5 不构成成绩或基线。task 3 假阴性纳入 M1-9 抽检；结构探针通过，$0.000819。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| Anthropic 非流式头缺失 | LiteLLM 非流式分支不写 `_response_headers` | `4f4702f` 包 `transform_response` 补原名头 | smoke-a4 agent 11/11、user 6/6、judge 1/1 | **CLOSED（smoke-a4）** |
| M1-6 MINOR | 3 code + 2 记录；已由 `07562ef`/`ebce4b4` 修复 | Dev + PM，Reviewer 终审 | `af8d073` 0/0/2；158 passed | **CLOSED（2 非阻塞 follow-up）** |
| M1-7 4 MINOR | `call_id` 撞键、`system_prompt_sha256` null、`assertion_count` 静默、`arguments_sha256` 语义 | 转 M1-8 修复，不改 M1-7 验收 | M1-8 单测 + 导出复核 | **OPEN（M1-8）** |
| cache write 未计价 | `cache_write_tokens` 未入 `message_cost` | `1b96d1e` 三段公式 + 非零 write 单测 | Reviewer `91f9ea8` 放行 | **CLOSED** |
| 计价器曾误报超 cap | 旧 `message_cost` 漏 cached input，$0.3567 虚高 | 已修 cache read；cache write 一并补 | 官方缓存价 $0.0827106 < $0.15 | **MITIGATING（对账继续）** |
| K3 成本口径不可核 | pricing.yaml 角色映射仍为 GLM-5；K3 无官方价目 | 按 AWS Bedrock 官方价补 K3/K3.1；实际成本先记 null | 价目表 + 重算 + 对账 | **OPEN（M1-9/10 进行中）** |
| 价目 fail-closed 未做 | `price_of()` 按角色取价，不校验实际模型 | 角色映射≠实际模型或无价目时启动即拒绝 | 两条拒绝路径单测 | **OPEN（M1-9/10 进行中）** |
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
| M1-6 smoke-a4 | 1 任务 × 1 trial | **agent 11/11、user 6/6、judge 1/1**；$0.0909326；34 records；reward=1.0；frozen `be890e7` | **头修复通过；M1-6 DONE** |
| M1-7 Trace v2 | a1 213 / a4 44 / a2 48 / a3 40 条 | 0/0/4；v1 167/38/30/34 全过；166 passed | **通过；4 MINOR 转 M1-8** |
| M1-3③（历史） | 计划 48 calls/81 assertions | **0 判定、$0** | 历史 BLOCKED，不再续跑 |
| M1-10（`m1-k3-A-001`） | 50×3=150 | **未跑（0/150）** | Stage 3 开工；≤$42；独立于 legacy |
| M1-8 / M1-9 | 九维标定；48/81 | **未跑** | Stage 3 并行；合计≤$16 |

M1-A-001 的 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-6 smoke-a4 证据见 `experiments/m1-smoke-a4/`；M1-7 复核见 `docs/REVIEW.md` `3585d4c`。

## 6. 下一步计划

1. **M1-10｜Dev**：`m1-k3-A-001` 跑 A 组 50×3=150；验收=150/150 scored、0 infra、frozen/trace/成本/失败清单齐全，≤$42；完成交 Reviewer 抽查。
2. **M1-8｜Evaluator**：九维协议+小标定集；承接 M1-7 4 MINOR；D7 只 B，Test 九维不做；与 M1-9 合计 ≤$16。
3. **M1-9｜Evaluator**：K3.1 vs GLM-5 Judge 配对复评，48 calls/81 assertions；只换 judge，报翻转/FP/FN/成本；随后 M1-4 报告 → M1-5 验收。

## 7. 待用户决策

- **暂无新增待拍板事项**。goal 已确认：全 M1、$60 硬上限、Test 九维不做、M1-6 头修复零付费、Reviewer 0 BLOCKER 后才跑最后 smoke。
- **已记账**：M1-6 $0.1556326；Stage 3 当前 $0；M1-8/9 合计 ≤$16、M1-10 ≤$42；旧 ≤$21/≤$0.54 不继承。
- **未启动**：Q7 不启动；M0-2 最迟 M2-1 重决；M1-4/5 待 Stage 3 完成。

> 无法核实：M1-8/9/10 未跑（0/150）、K3.1 全项未测、M1-6 真实账单待对账、DSH 实际能力未验。M1-7 已按 `3585d4c` 复核。
