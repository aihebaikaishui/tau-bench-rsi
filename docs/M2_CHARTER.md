# M2 立项草案 — Enhanced Agent（B0–B4 消融）

状态：**DRAFT v0.3（2026-11-26，PM 起草；已并入 Evaluator 复核 `d2efadc` 与 Reviewer 复核 `05dad98`；待 Reviewer 终审、用户批预算）**
依据：`docs/DEVELOPMENT_PLAN.md` §5、`docs/DEVELOPMENT_PLAN_V2.md` §5/§8.5、`docs/TASKS.md` M1 收口。范围：计划 V2 的「Enhanced Agent：增强模块 + B0–B4 消融 + 效应量/CI 报告」。本草案**不授权任何付费调用**。

## 1. 目标与预注册

在不更换基础模型（kimi-k3）与原生 Runtime 的前提下，用 7 个可开关的增强模块提升任务成功率与业务合规性，并量化 **B0–B4 的累计效应 + 单模块探索性信号**。不要求正向结果，负结果照实报告。

**预注册主比较：B4 vs A**（任务级配对）。B1/B2/B3 vs A 标「探索性、不做显著性宣称」；Dev 单模块移除只生成假设，不进报告结论；不写「X 模块贡献 Y」。以效应量 + 任务级配对 Bootstrap CI 下界 >0 作为方向性判据，不设 5pp 门槛。

## 2. 实验设计

| 组 | 配置 | 轨迹数 | 用途 |
|---|---|---|---|
| A | 原生 Baseline（复用冻结基线 `m1-k3-A-002`，不重跑） | 50×3=150 | 配对对照 |
| B0 | 原生 Agent + M2 骨架（模块全关） | 10×1=10 | 冒烟/回归检查（非等价证明） |
| B1 | B0 + Dynamic Context / Skills | 50×3=150 | 探索性消融 |
| B2 | B1 + Agentic RAG / Tool Routing | 50×3=150 | 探索性消融 |
| B3 | B2 + State Tracking / Policy Guard | 50×3=150 | 探索性消融 |
| B4 | B3 + Self-check | 50×3=150 | 主对照（vs A） |

- 7 个模块必须配置化、可独立开关；启用须由 M1 真实 Bad Case 驱动，逐模块写明对应失败任务 ID。
- RAG/Skills 只来自合法业务政策与开发经验，**不得读取 Test/Holdout 金标或失败轨迹**。
- **B0 判据**：先跑 `A-002` 同 5 个任务（`3/46/67/76/99`）+ 5 个 Dev 任务。前 5 个任务的 **DB 分量逐任务全等（`1e-6` 容差）**，NL 分量差异逐条列出断言与原因；任一 DB 不一致且无法解释即 B0 不通过、立即停。若证明采样不可复现，停止并报告，不得改判据放行。
- **Test 前冻结**：B1–B4 配置在第一组 Test 运行前冻结（`project_commit` + 配置 sha 写入 frozen）；之后任何配置改动必须新 run 并单列成本，结果不得回流。
- **A 可比性**：M2 首次全量前，用 `A-002` trace 做一次离线确定性重评（DB 分量差异必须为 0、缓存 judge 复用），存证据；eval/评分路径有改动即按此重验。
- 模块 trace 必含：启用模块、context/RAG 来源 id、self-check 结论，否则 M2-5/6 无法复算。

## 3. 任务拆分（M2-0…M2-8）

| ID | 任务 | 负责人 | 前置 | 验收标准 |
|---|---|---|---|---|
| M2-0 | M0-2 DSH 工具执行归属 go/no-go 决策 | 用户（Chief 组织） | M1 验收 | 书面结论；$0 或 ≤¥20；或经用户同意重定至 M3 前并记 `PLAN_CHANGES` |
| M2-1 | 增强模块与配置骨架：7 模块实现、开关、逐模块 Bad Case 依据 | Dev | M2-0、M1 验收 | 单测通过；每模块有对应失败任务 ID；不读 Test/Holdout；trace 含模块/来源/self-check；`register_all()` 覆盖 enhanced 且 `run_trace.py --agent enhanced` 冒烟回归通过；TASKS §4.2 #8 已修 |
| M2-2 | B0 冒烟/回归检查：固定 5 个 A-002 任务 + 5 个 Dev 任务×1 | Dev | M2-1 | 10/10 无 infra；前 5 任务 DB 1e-6 全等、NL 差异逐条解释；不作等价性证明；成本 ≤$1.0 |
| M2-3 | 成本标定：5 任务实测单价（min–max、最坏任务；task 3 单列上界），报 Chief 后放行 | Evaluator | M2-2 | 实测单价 × 计划量 ≤ 分项上限；不报 CI；超预估 20% 重报；未批不得全量 |
| M2-4 | B1–B4 全量运行（各 50×3），配置冻结与出账 | Evaluator | M2-3 放行 | 每组 150/150 scored、0 infra/judge error；trace 过 `validate_trace`；frozen 完整；触顶即停并报 Chief；Dev 只修代码缺陷、不得自行重跑 |
| M2-5 | 九维诊断：B1–B4 各 46 条（Dev 30 + Regression 16），共 184 次新调用 | Evaluator | M2-4 | 184/184；A 复用 M1、B0 不做；与 Test 交集为 0；不做 Test 九维 |
| M2-6 | 统计与报告：效应量、配对 Bootstrap、Wilson CI、稳定性、成本收益；至多 2 个模块 leave-one-out（Dev 30×1） | Evaluator | M2-5 | 报告含 CI、pass^k、per-success 成本；leave-one-out 只作归因、不进 Test、不写单模块贡献；负结果照实写 |
| M2-7 | 独立复核 | Reviewer | M2-6 | 0 BLOCKER；数字可复算；数据隔离与配置冻结有证据 |
| M2-8 | M2 验收 | 用户 | M2-7 | 用户确认后进 M3 |

## 4. 验证口径

- **数据隔离**：开发/调参/九维只用 Dev 30 + Regression 16；Test（retail_50）只用于最终确认性对比；**Holdout 全程禁用**，只在 M6 最终报告启用；Test 失败轨迹不得回流优化。
- **配对设计**：A 与 B1–B4 使用同一 50 任务、同一 trials 与 seed；A 直接复用冻结的 `m1-k3-A-002`，只有 M2-3 证明环境漂移时才重跑并单列成本。
- **指标表头**：TSR（`pass_hat_1`）与 pass³（`pass_hat_3`）各报 **Wilson 95% CI**（p=.5 时半宽 ±13.4pp）；表内 **DB/NL 分量分列**，`error_trials` 单列；效应量 = 绝对 pp 差 + 相对提升。
- **主统计**：任务级配对 Bootstrap 10,000 次、seed=20261124，报 95% CI 与下界是否 >0；pass³ 另报分布（3/3、2/3、1/3、0/3）。
- **统计限制**：配对 McNemar、α=.05、power=.8、n=50 时，不一致率 20%/30%/40% 对应 MDE 约 **17.3/21.2/24.5pp**，统一写 **MDE≈17–25pp**；12.5pp 只在 10% 不一致率下成立；5pp 不可判定，不写「显著提升 5pp」。
- **过程与合规**：tool error 率、违规办理、虚假承诺、轮次；DB 与 NL 分量分列，不给 DB accuracy 单列；九维只作诊断不改官方分。
- **Judge**：沿用 M1 冻结的 kimi-k3.1 与 prompt；如需换 judge 必须重新冻结并全量复评，不在 M2 中途切换。
- **frozen 字段**：独立 `run_id`、`project_commit`+`dirty=false`、agent/user/judge 三角色参数、`pricing` 版本、judge `retry_policy`、`prompt_sha256`。
- **停止条件**：任一子项触顶；**scored 单元 infra = 0**（1% 仅作评估质量告警）；数据泄漏；配置冻结后漂移；B0 DB 不一致无法解释——任一出现即停并报。

## 5. 预算分项与硬上限建议（建议值，待批）

单任务成本：A-002 实测 **$0.0692634** × **1.4 增强开销估计**（注意：不是 V2 §8.2 的 ≥1.3 工程安全系数）= **$0.0969687**；600 条 = **$58.1812**（单组 = $14.5453）。M2-3 标定后按「实测 × ≥1.3」重算，超 20% 重报。

| 分项 | 内容 | 上限 |
|---|---|---|
| M2-2/3 | B0 冒烟 10 任务 + 5 任务标定 | **≤$1.5** |
| M2-4 | B1–B4 各 150 条（1.4×） | **≤$58.4**（单组 ≤$14.6） |
| M2-5 | 九维 B1–B4 各 46，共 184 次（按 1.4×；B 组更长会推高 judge 成本） | **≤$8.6** |
| M2-6 | judge 稳定性探针（1 组 16 任务，可选） | **≤$1.4** |
| M2-6 | leave-one-out：至多 2 个模块 × Dev30×1 | **≤$6.0** |
| 储备 | 经批准的重跑/补跑 | **≤$4.1** |
| **合计** | | **硬上限 ≤$80.0** |

- **备选（不推荐）**：不做 leave-one-out，硬上限 **≤$74.0**，并在 `docs/PLAN_CHANGES.md` 记「单模块移除后移至 M3」。
- 分项不挪用；任一子项触顶立即停并报。全量前必须先过 M2-3 标定。

## 6. M2 验收标准

1. M2-0 决策已有书面结论；B0 10 条通过（前 5 任务 DB 1e-6 全等、NL 差异逐条解释）；
2. B1–B4 各 150/150 计分、0 infra/judge error，trace 完整（含启用模块、context/RAG 来源 id、self-check 结论）可复算，frozen 含 commit、配置 sha、三角色参数与定价版本；
3. 预注册主对照 B4 vs A：配对效应量、Bootstrap 95% CI、Wilson CI、pass³ 稳定性与 per-success 成本；B1–B3 标为探索性；
4. 九维 184 次完成，失败分类可核查；leave-one-out（如做）只作归因、不进 Test；
5. 成本 ≤$80（或备选 $74）且对账自洽；无 Test 九维、Holdout 零接触；
6. Reviewer 0 BLOCKER；报告如实呈现正/负结果，不写单模块贡献；
7. 用户确认验收。

## 7. 交付物

- 代码与配置：`src/**`、`configs/m2/**`（模块开关与消融矩阵、配置 sha）；
- 运行产物：`experiments/m2-B1…B4/`（frozen、trace、报告）；
- 报告：`reports/m2-enhanced.md`、`docs/EXPERIMENTS.md` 新增 M2 节；
- 审核：`docs/REVIEW.md` M2 复核；任务：`docs/TASKS.md` M2 看板（批准后写入）。

## 8. 风险与停止条件

| 风险 | 处理 |
|---|---|
| 增强模块叠加导致成本超预估 | 先标定再全量；超 20% 重报批（上限 $80） |
| 在 Test 上调参或读金标 | 配置首跑前冻结 + 代码审查 + 路径隔离 + Reviewer 证据核查 |
| 多重比较夸大单模块效果 | 预注册 B4 vs A；B1–B3 探索性；leave-one-out 只生成假设 |
| 负结果 | 照实报告，不隐藏、不调参凑正向 |
| 计划漂移 | 任何范围/预算变更记入 `docs/PLAN_CHANGES.md` |

## 9. 待确认事项

1. 预算硬上限：推荐 **≤$80**（含 leave-one-out ≤$6）；备选 **≤$74**（不做单模块移除，记 PLAN_CHANGES）。
2. M2-0：M0-2 的 go/no-go 放在 M2-1 前，还是经你同意重定至 M3 前（记 PLAN_CHANGES）。
3. B0 改为 10 任务冒烟、前 5 任务 DB 1e-6 判据、不宣称等价性，是否接受。
4. 单模块移除限定 Dev 30、至多 2 个模块，是否接受。
5. 是否保留 judge 稳定性探针（≤$1.4）。
6. 新增预算约 **$44.3**（$80 − 现有余量 $35.66），需单独批准。
