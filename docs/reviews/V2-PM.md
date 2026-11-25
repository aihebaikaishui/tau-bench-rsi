# V2-PM 计划管理评审（2026-11-25）

结论：**V2 方向可执行，但不能直接覆盖既有 V2，也不能把旧 GLM-5 基线当新基线；先冻结旧结果、重建 M1 任务与验收，再谈预算。** 本评审只分析，不改共享文档。
证据基线：HEAD `d9eddf8`；M0 ACCEPTED；M1-2 DONE（150 trials，TSR 76.67%，pass³ 60.0%，$14.9218）；M1-3 BLOCKED（0 判定/$0）；M1-4/5 DRAFT；既有 `DEVELOPMENT_PLAN_V2.md` 已过 PLAN-004。
## 1. 关键发现
### BLOCKER
- **B1 新旧基线混账。** 旧 `m1-A-001` 是 GLM-5 三角色；新 V2 是 GLM-5 User + K3 Agent + K3.1 Judge，且改 `reasoning_effort=none`。若沿用 M1-2 作当前基线，模型栈变化会被误读成算法/Harness 收益；必须冻结为 `legacy-glm5`，新基线另立 run_id，禁止横比。
- **B2 版本冲突。** `docs/DEVELOPMENT_PLAN_V2.md` 已存在且经 PLAN-004 定稿；新指令仍叫 V2，直接改会覆盖已批准版本、断审批链。须先定 V2.1/V3、变更索引与批准人，保留 V2 原件。
- **B3 M1 验收对象未定义。** M1-4/5 仍绑定旧 M1-2/M1-3；新 M1 实际包含模型兼容、judge 复评、新 baseline、九维基础/标定四类工作。不拆任务就无法判断“M1 通过”对应哪些产物。
### MAJOR
- **M1-3 预算不可继承。** 旧 $3.92/$0.54 只覆盖 GLM-5 judge 重跑；新 K3.1 价格、调用量、人工抽检未估。新 judge 任务必须重新报批，M1 余额不得挪用。
- **Judge 同源自偏好。** K3.1 判 K3 属同家族，只能做一致性/翻转分析，不能当独立 ground truth；需人工盲评与低置信复核。
- **九维效度未建立。** 无金标、无标注者一致性、D7 未实现；D1–D9 暂不可对外称“准确率”，先做小标定集并允许 UNKNOWN/N/A。
- **D7 会扩 M2。** 无在线 verifier/corrector 的 A/C 组 D7 必须 N/A，不能记 0 或算失败；B/D 有模块才计分，M2 因此新增在线纠正工作。
- **归因不能抢跑。** C/T/V/M/O 两级与四阶段验证成本高；M1 只建 taxonomy/schema/单轨迹样本，根因准确率留 M4 用故障注入+自然失败验收。
### MINOR
- 现有 V2 第 3 行仍写“待 Reviewer/Evaluator”，实际 PLAN-004 已通过；改版本时顺手修正状态行。
- M1-1 仅 n=5，只能证明链路，不能代表新基线；Dashboard 需把 M1-2 标成 legacy。
- Q7 的 $232.78 是旧模型估价，不能写进新 V2 预算表。

## 2. 旧计划/V2 差异矩阵与影响

| 维度 | 既有批准口径 | 新 V2 指令 | 影响/判断 |
|---|---|---|---|
| 角色模型 | 三角色 GLM-5 | User GLM-5 / Agent K3 / Judge K3.1，均 none | 旧 run 全部降为历史；需 Model Profile+请求级核验 |
| Baseline | M1-2 GLM-5 为当前基线 | 新 K3 栈另立 baseline | 必须新 run_id；旧结果只作 legacy 附录 |
| Judge | GLM-5，M1-3 已 BLOCKED | K3.1 配对复评 48/81，只换 judge | 保持 prompt/rubric 才是纯 judge 对照；九维新 prompt 另测 |
| 指标 | 原生 TSR/reward/pass^k + 三层 | 原生保留；新增 D1–D9、gate 分类、分账 | 扩展指标不得替换原生/分母；报告双栏 |
| 归因 | 失败分类较粗 | C/T/V/M/O 两级 + 四阶段验证 | M1 只基础；M4 才验收归因准确率 |
| Trace | model/tool/DB/judge 证据 | 加 Context/Skill/Verification/Correction/Evaluation | schema v2；旧 trace 只读兼容，不覆盖 frozen |
| 进化 | M5 三轮优化 | 独立 8 段引擎 + Root Cause Validator + Release Gate | M5 扩为验证/规划/优化/回归/门禁 |
| 里程碑 | M4 自动评估、M5 进化 | M2 在线纠正、M4 完整九维/归因、M5 引擎、M6 总实验 | M1 变重、M2 扩容、M4/M5 依赖后移 |
| 预算/Q7 | M1≤$21；Q7 $232.78 暂缓 | 新模型价未知；Q7 重估、不启动 | 全部另批，不继承旧额度 |

## 3. M1 任务重排（建议 ID，待 Chief 确认）

| ID | 处理 | 负责人 | 依赖 | 关键验收/说明 |
|---|---|---|---|---|
| M1-0 | 保留 DONE | Dev | — | frozen 语义不回炉；M1-7 只做向后兼容扩展 |
| M1-1 | 保留 DONE，标 legacy | Dev | — | 5 条 GLM-5 smoke 只作历史，不重跑 |
| M1-2 | 保留 DONE，冻结 `legacy-glm5` | Dev | — | 150 trials/哈希/复核原样；不得当新基线 |
| M1-3 | 暂停，保留 BLOCKED | Evaluator | — | 0 判定/$0 历史；不再恢复 GLM-5 judge 重跑 |
| M1-4 | 改名“新基线报告+基础失败分类” | Evaluator | ←M1-8/9/10 | 原生与九维分账；旧基线只作附录 |
| M1-5 | 改名“M1 V2 验收” | Reviewer | ←M1-4 | 只验收新栈；旧 M1-2 不复核为当前基线 |
| M1-6 | 新增 Model Profile+兼容性 | Dev | ←用户批准 | 三角色/真实请求/无静默 fallback；无成本检查先行 |
| M1-7 | 新增 Trace v2+九维契约 | Dev | ←M1-6 | 字段/证据/哈希/无 CoT；旧 trace 可读 |
| M1-8 | 新增九维基础协议+小标定集 | Evaluator | ←M1-7 | D1–D9/gate/人工金标/指标；只用 Dev |
| M1-9 | 新增 Judge 配对复评 | Evaluator | ←M1-6、M1-2 | 48/81；同 prompt 只换 judge；新预算 |
| M1-10 | 新增 K3 新基线 50×3 | Dev | ←M1-6/7、预算 | 独立 run_id；TSR/pass³/CI/成本/异常 |

关键路径：**M1-6 → M1-7 → M1-10 → M1-4 → M1-5**；M1-9 与 M1-8 可并行。M1-3 不得标 DONE。

## 4. M2–M6 重排与依赖

| 里程碑 | 建议任务骨架 | 依赖 | 门禁 |
|---|---|---|---|
| M2 | 先关 M0-2 DSH spike；B 组 Context/Tool/Skill+在线 verifier/corrector；B0–B4 消融；B 报告 | ←M1-5、M0-2 | D7 仅对有在线纠正的组计分 |
| M3 | DSH adapter/MCP；与 B 同能力/隔离；C 组评测 | ←M0-2、M2 | 无 DSH 等价能力不得进 C |
| M4 | 完整 D1–D9+人工标定；归因 Stage1–4；归因器 P/R/F1、首错定位 | ←M1-8、M3 | M4-1/2 可提前并行建，验收仍后置 |
| M5 | Root Cause Validator→Planner→Optimizer→Reviewer→Regression→Release Gate；D0–D3 | ←M4 | 无回归/回滚不得发布 |
| M6 | A/B/C/D 600 条；Q7 12×50×3；Holdout 一次；总报告 | ←M5、预算 | 不拿 Test/Holdout 调参 |

M0-2 仍是最迟 M2-1 的硬前置；新 Agent 模型可能改变 DSH 适配结论，应在 M1-6 一并复检。

## 5. 验收标准重设

- **M1-6**：三角色实际请求均带 model/provider/region/api/reasoning/temperature/max_tokens；`reasoning_effort=none` 到最终请求；多轮/工具/结构化输出通过；禁止静默删参或 fallback；先无成本，付费 Smoke 另批。
- **M1-7**：Trace 覆盖 Model Call/Context/Tools/Environment/Verification/Correction/Evaluation；含 evidence_refs 与哈希；不存内部推理；旧 trace 只读，不覆盖 frozen。
- **M1-8**：D1–D9 定义、任务类型、gate 规则、人工金标与标定指标齐全；D7 无模块记 N/A；只用 Dev，不碰 Test/Holdout。
- **M1-9**：报 48 calls/81 assertions 实际数、翻转数与方向、FP/FN 抽检、一致性、人工复核、成本；M1-2 的 76.67%/60.0% 不变。
- **M1-10**：独立 run_id、50×3、TSR/pass³/CI/成本/异常；frozen 与数据 split 不变；不得与旧基线混合。
- **M1-4/5**：原生指标与九维分栏；失败区分 Agent/环境/User Sim/Evaluator；Reviewer 0 BLOCKER 且可独立复算；旧 M1-2 只作历史记录。

## 6. 文档更新清单

| 文件 | 负责人 | 动作 |
|---|---|---|
| `docs/DEVELOPMENT_PLAN_V2.md` | PM/Chief | 先定 V2.1 或 V3；保留 V2 原件，加变更索引与批准记录 |
| `docs/TASKS.md` | PM | M1-3 历史、M1-4/5 改名、M1-6..10 新任务、依赖与状态 |
| `docs/PLAN_CHANGES.md` | PM | 新增模型栈、九维、归因、里程碑/预算、旧基线冻结条目 |
| `docs/DASHBOARD.md` | PM | 当前/历史分栏；M1-2 标 legacy；M1-3 历史；更新 M1 计数 |
| `docs/PROGRESS.md` / `docs/QA.md` / `docs/RISKS.md` | PM | 记录 V2 变更日；新增版本命名、可比性、D7 边界、预算风险 |
| `docs/EXPERIMENTS.md` / `DESIGN.md` / `DECISIONS.md` | Evaluator/Dev | 九维协议、Model Profile/ADR、trace v2、成本表 |
| `docs/REVIEW.md` | Reviewer | 独立审 V2.1/V3 与 M1-6..10 验收 |

## 7. 需用户拍板

1. **版本名**：建议 `V2.1`（保留已批 V2，增量修订）；若认为模型栈变更足够大，则用 `V3`。需同时确认谁批准、是否重走 Full Review。
2. **旧基线定位**：建议 M1-1/M1-2 保留 DONE 并标 `legacy-glm5`，不重验收、不横比；新 K3 基线另立 run_id。
3. **M1 边界**：建议只做 Model Profile/兼容性、trace v2、九维基础+小标定、judge 复评、新 baseline；完整归因/进化放 M4/M5。
4. **预算**：建议分项重报——M1-6 无成本+付费 Smoke、M1-9 judge、M1-10 baseline、M1-8 人工标定；旧 $21/$3.92 不自动继承。
5. **D7 与 Q7**：D7 仅在 M2 实现在线纠正后计分；Q7 等新 baseline 后重估，当前不启动。
6. **M0-2 时点**：维持最迟 M2-1；若 M1-6 发现 DSH 适配变化，提前重决，不拖到 M3。

## 8. 不确定项

- K3/K3.1 的实际 Model ID、Region/Inference Profile、价格、`reasoning_effort=none`、结构化输出与缓存能力均未实测。
- 旧 48/81 judge prompt/rubric 能否原样用于 K3.1 未知；若改 prompt，只能报组合敏感性，不是纯 judge 对照。
- 九维人工标定的工作量、标注者一致性与成本未估；没有金标前不能给 D1–D9 对外准确率。
- 归因故障注入数据和 M0-2 DSH 能力未验证；相关时点与预算仍是假设。
