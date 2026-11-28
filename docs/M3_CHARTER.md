# M3 立项草案：DSH Runtime 对照（C 组）

- 版本：v0.1 DRAFT（2026-11-28，PM 起草）
- 状态：**DRAFT，未经用户批准不派任何付费单**
- 依据：`docs/DEVELOPMENT_PLAN_V2_1.md` §9、ADR-0020（ACCEPTED，方案 A）、`docs/DESIGN.md` §9.1、M2 验收保留点（PC-023）、`docs/TASKS.md` §6
- 预算：**建议新增 ≤$35.00**（独立盘，不与 M1/M2 余额混用）；M2 余 $4.74 只够 judge 探针 $1.4，需用户单独点头

## 0. 一页摘要（给人看）

**要做什么**：把 M2 验证过的同一套增强（B4 七模块）搬到 DSH Runtime 上跑，得到 C 组；与 A（原生 Baseline）、B4（τ² 原生 Runtime 同一增强）对照，测量「Harness 值多少」。

**怎么做**：先用 $0 的 bridge spike 证明 DSH 拥有 loop、τ² 零售环境经 MCP 暴露、DB 只在一边写；再用 1 条 smoke + 5 条 Dev 等价性确认链路；确认后才跑 C 组 50×3。

**花多少**：C 组 150 格按 M2 实测单价 $0.127–0.129/cell 约 **$19.4**，加 20% 上界（MCP 工具描述会增加 token）与九维/冒烟/储备，建议硬上限 **$35.00**；分阶段报批，不一次放款。

**不看什么**：不改 M2 数据、不碰 Test 九维、不跑 M4+、不做 D 组自进化。

**最大风险**：工具执行归属与双写；MCP 延迟/超时；模块移植后判定漂移。三项都有零成本负向测试先挡。

**要用户拍板**：① 是否立 M3 与 $35 预算；② 是否用 M2 余 $4.74 补跑 judge 探针 $1.4。

## 1. 目标与非目标

### 1.1 目标

1. **C 组**：DSH Runtime 承载与 B4 完全相同的七个增强模块与同一模型后端（Bedrock GLM-5 网关），与 A、B4 在同一 Test50（n=50×3）上公平对照。
2. **B→C 的 Harness 增量**：主比较 **C vs B4**（同增强、不同 Runtime），次比较 C vs A；预注册，不做事后挑组。
3. **bridge spike 可复用**：MCP 工具暴露、单执行者、DB 单边写、隔离白名单形成可复现的工程结论，供 D 组与 M6 使用。
4. **M0-2 收口**：以 bridge spike 的负向测试结果给 M0-2 最终结论。

### 1.2 非目标

- 不做 M4/M5/M6；不启动 Q7；不改 M2 的 frozen、trace 契约与已 DONE 产物。
- 不做 D 组（自进化）；不做跨 Runtime 的 Test 九维；不碰 Holdout。
- 不重构 τ² 上游；不修改 DSH 源码（只写适配层与配置）。
- 不用 M3 结果反推修改 M2 结论。

## 2. 已定事实（不再讨论）

- **ADR-0020 方案 A（用户 2026-11-27 拍板）**：DSH 拥有完整 loop 与工具执行；τ² 零售环境经 MCP 暴露为工具；DB 只在 τ² environment 侧执行一次；τ² 只提供 task/DB/user-sim；评估器读 DSH 侧 trace。
- **M0-2 旧结论**：DSH 作「纯决策 Agent」NO-GO（ADR-0020）；M3 以 bridge spike 延续 M0-2，不再另开决策点。
- **DESIGN §9.1**：7 模块判断逻辑与 τ² 类型解耦；`policy_guard` 先做单模块 parity；核心层不 import τ²。
- **M2 保留点（PC-023）**：B2 需更大样本；LOO 仅探索；B4 6.25% 重试与 3072 截断留 M3 观察。
- **模型与参数**：Agent/User/Judge 统一 Bedrock GLM-5 网关（`127.0.0.1:8787`、`zai.glm-5`、`us-west-2`）；两套 Runtime 同网关同参数，M3-1 交参数对照表。
- **数据隔离**：开发/标定只用 Dev30+Regression16；Test50 只做最终对照；Holdout 不启用。

## 3. 任务拆解

| ID | 任务 | 负责人 | 付费 | 验收 |
|---|---|---|---|---|
| M3-0 | 立项与设计落地：本 charter 定稿、ADR-0020 落地设计、M0-2 结论句、两 Runtime 参数对照表 | Dev（设计）/ PM（立项） | $0 | Reviewer 0 BLOCKER；参数表逐项列「上游默认→本实验取值」；用户批预算 |
| M3-1 | τ² 工具 MCP 暴露 bridge + 零成本单测：Retail MCP server（工具白名单、per-task DB 路由）、DSH 侧适配、fake executor 负向测试 | Dev | $0 | ADR-0020 负向测试 5 条全过：单次 DB 写、读 `data/`/shell/file 失败、直调环境函数被拒、trace 可对齐不重复计费、方案 B 的 tool-call 不被当已执行；Reviewer 0 BLOCKER |
| M3-2 | 单条 smoke：C 路径 1 条 Dev 任务×1 trial 打通 MCP→DSH→DB→评估 | Dev | ≤$1.0，需批 | 1/1 scored、0 infra、DB 终态与 B4 参考一致或差异逐条解释、trace 含工具白名单与执行归属 |
| M3-3 | C0 等价性 5 条 Dev×1 trial：同 5 条任务分别过 B4 与 C0（模块全开） | Evaluator | ≤$1.0，需批 | 5/5 scored、0 infra；DB 终态逐条比对，差异须解释到字段；无法解释即停 |
| M3-4 | 模块移植到 DSH：抽 `retail_lab.agents.core` 中性层 + τ²/DSH 两侧薄适配，`policy_guard` 先 parity | Dev | $0 | DESIGN §9.1.3 第 1/2/3/5/6 条全过；`rg "from tau2\|import tau2" src/retail_lab/agents/core` = 0；pytest 全绿 |
| M3-5 | C 组 50×3 Test50 正式对照 | Evaluator | ≤$24.0，单独批 | 150/150 scored、0 infra/error；DB 与冻结一致；trace 完整、`validate_trace` OK；触顶即停 |
| M3-6 | C 组九维诊断（Dev30+Reg16，46 条，1 trial） | Evaluator | ≤$7.0，需批 | 46/46、0 error；只诊断、不改判；Test 不做九维 |
| M3-7 | C 组报告：C vs B4 主比较、C vs A 次比较、效应量+配对 Bootstrap CI、成本分账、MDE 披露 | Evaluator | $0 | 预注册比较；CI 与 MDE 并列；成本 = Σ三角色 + judge；不写「显著/不显著」 |
| M3-8 | 复核与验收 | Reviewer / 用户 | $0 | Reviewer 0 BLOCKER；用户验收；`REPORT_STATE` 由 Chief 更新 |

顺序：M3-0 → M3-1（零成本门）→ M3-2 → M3-3 → M3-4 → M3-5 → M3-6（可选）→ M3-7 → M3-8。
M3-4 可与 M3-2/M3-3 并行（M3-2/3 用最小适配即可，不依赖全量移植）。

## 4. 预算建议

按 M2 实测：B1 $0.09212、B2 $0.12498、B3 $0.129304、B4 $0.12739/cell；C 组按 **$0.16/cell 上界** 估（MCP 工具描述与适配开销）。

| 项 | 上限 | 依据 |
|---|---|---|
| M3-2 单条 smoke | $1.00 | 1 条任务 1 trial，按长对话上界 |
| M3-3 等价性 5 条 | $1.00 | 5 格 × 2 Runtime 但只新增 C 侧 5 格 |
| M3-5 C 组 150 格 | $24.00 | 150 × $0.16；按 $0.13 约 $19.4 |
| M3-6 C 九维 46 条 | $7.00 | 46 × $0.152 |
| 储备（重试/补格/异常） | $2.00 | 约 6% |
| **合计硬上限** | **$35.00** | 新增预算，独立报批；分项不挪用 |

规则：每个付费阶段单独报批；触顶立即停并报；只按实花记账；M2 余 $4.74 不自动结转，仅 judge 探针 $1.4 经用户点头可用。

## 5. 阶段门与停止条件

- **G1（零成本门）**：M3-1 完成且 Reviewer 判 0 BLOCKER，负向测试 5 条有证据；否则不进任何付费阶段。
- **G2（链路门）**：M3-2 与 M3-3 均通过且 DB 差异可解释；否则停，回 M3-1/M3-4。
- **G3（正式门）**：M3-4 可移植验收通过 + 参数对照表签字 + 用户批 M3-5 预算。
- **停止条件**：`infra_error > 0`、触顶、DB 双写或无法解释的 DB 差异、Test/Holdout 被用于开发或九维、任一阶段出现未批付费调用——立即停并报 Chief。
- **失败处置**：bridge spike 失败 → C 组缺席，报告只给 A/B 对照并写明 M0-2 结论；模块 parity 失败 → 回 M3-4，不带病跑 C。

## 6. judge 稳定性探针（M3-0 可选项，$1.4）

- **口径**：取 M2 B4 native judge 的 48 个 assertion 调用，用同一 model/prompt/参数重判一次，比较 verdict 翻转与理由变化；不重跑 Agent。
- **判据**：翻转率 ≤5% 记「稳定」；5–10% 记「报告须注明 judge 噪声」；>10% 触发 M3-7 前追加判据复核。
- **参照**：M1-9 在 K3 新基线上 48 calls/81 assertions、1 翻转（1.23%）。
- **费用**：实测约 $1.4（M2 余 $4.74 内），**需用户单独点头**；未点头则不做，不影响 M3 主线。

## 7. 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 工具执行归属错（双写/漏写） | DB 与评分不可信 | ADR-0020 负向测试；fake executor 断言 0 DB 变更；单执行者写死 |
| MCP 延迟/超时 | 任务中断、infra>0 | 超时预算与重试上限入 frozen；smoke 先测 p95 |
| 模块移植判定漂移 | C 组不是「同一增强」 | 中性层 + 合成对话 parity 逐字段相等；τ² 侧回归全绿 |
| 等价性证明边界 | 5 条不能证明全等价 | 只声明「5 条 Dev 上可比」，不写全等价；DB 差异即停 |
| C 单价高于 B | 触顶 | 按 $0.16/cell 上界批；先 smoke 实测再定 |
| Test 被工具暴露污染 | 数据隔离失效 | MCP 工具白名单只读 retail 业务 API，禁 shell/file；负向测试入 trace |
| 结论被过度解读 | 误报 Harness 价值 | 预注册 C vs B4；MDE 披露；CI 跨 0 只写「未检出」 |

## 8. 与 M0-2 的结论句

M0-2 的「DSH 作纯决策 Agent」在 M2 内判 NO-GO（ADR-0020）；M3 按方案 A 让 DSH 拥有完整 loop、τ² 环境经 MCP 暴露为工具。**M3-1 负向测试全过即 M0-2 收口为 GO（方案 A 可行）；任一不过则 C 组缺席，M0-2 结论维持 NO-GO，报告只给 A/B 并说明。**

## 9. 待用户决策

1. 是否立 M3、批准硬上限 **$35.00**（分阶段报批）。
2. 是否用 M2 余 $4.74 补跑 judge 探针 **$1.4**。
3. 预注册主比较 C vs B4 是否认可（次比较 C vs A 仅报告）。
