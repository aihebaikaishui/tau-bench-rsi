# M3 立项草案：DSH Runtime 对照（C 组）

- 版本：v0.2 DRAFT（2026-11-28，PM；并入 Reviewer 复核 53 与 Evaluator 复核意见）
- 状态：**APPROVED（用户 2026-11-28「批」；预算 $35、judge 探针 $1.4 用 M2 余款、主比较 C vs B4）**
- 依据：`docs/DEVELOPMENT_PLAN_V2_1.md` §9、ADR-0020（ACCEPTED，方案 A）、`docs/DESIGN.md` §9.1、M2 验收保留点（PC-023）、`docs/TASKS.md` §6
- 预算：**建议新增 ≤$35.00**（独立盘，不与 M1/M2 余额混用）；M2 余 $4.74 不自动结转，其中 $1.4 仅供 judge 探针且需用户点头

## 0. 一页摘要（给人看）

**要做什么**：把 M2 验证过的同一套增强（B4 七模块、同模型参数）搬到 DSH Runtime 上跑，得到 C 组；与 A、B4 在同一 Test50（50×3）对照，测量「换 Harness」值多少。

**怎么做**：先用 $0 的 bridge spike 证明 DSH 拥有 loop、τ² 零售环境经 MCP 暴露、DB 只在一边写；再单条 smoke + 5 条 Dev 等价、并把模块抽成中性 core 后复跑一次 parity；确认后才跑 C 组。

**花多少**：C 组 150 格按 **$0.18/cell 上界** 估 **$27**（M2 实测 $0.127–0.129，留 MCP 与缓存失效余量），加 smoke/等价 $2、九维 $2、储备 $3，硬上限 **$35.00**；分阶段报批。

**不看什么**：不改 M2 数据、不碰 Test 九维、不跑 M4+、不做 D 组。

**最大风险**：双写；缓存失效导致单价翻数倍；模块移植判定漂移。前两项各有硬门与实测门槛。

**要用户拍板**：① 立 M3 与 $35 预算；② judge 探针 $1.4 是否补跑；③ 主比较 C vs B4 是否认可。

## 1. 目标与非目标

### 1.1 目标

1. **C 组**：DSH Runtime 承载与 B4 完全相同的七个增强模块与**同一模型配置**（agent K3 / user GLM-5 / judge GLM-5，见 §2），在 Test50（50×3）与 A、B4 公平对照。
2. **B→C 的 Harness 增量**：主比较 **C vs B4**（同增强、同模型、不同 Runtime），次比较 C vs A；预注册，不事后挑组。
3. **bridge spike 可复用**：MCP 工具暴露、单执行者、DB 单边写、隔离白名单形成可复现结论，供 D 组与 M6 使用。
4. **M0-2 收口**：机制可行性在 M3-1 判定；最终 GO/NO-GO 在 G2（M3-3 之后）由用户确认。

### 1.2 非目标

- 不做 M4/M5/M6；不启动 Q7；不改 M2 frozen、trace 契约与已 DONE 产物。
- 不做 D 组；不做跨 Runtime 的 Test 九维；不碰 Holdout。
- 不重构 τ² 上游；不修改 DSH 源码（只写适配层与配置）。
- 不用 M3 结果反推修改 M2 结论。

## 2. 已定事实（不再讨论）

- **ADR-0020 方案 A（用户 2026-11-27 拍板）**：DSH 拥有完整 loop 与工具执行；τ² 零售环境经 MCP 暴露为工具；DB 只在 τ² environment 侧执行一次；τ² 只提供 task/DB/user-sim；评估器读 DSH 侧 trace。
- **模型配置以 B4 frozen 为准**（`experiments/m2-4-b4/frozen.json`）：**agent** `openai/global.moonshotai.kimi-k3`、reasoning effort `none`、max_tokens 4096；**user** `anthropic/zai.glm-5`/1024；**judge** GLM-5/1024、effort `low`。C 组必须同此配置；不得用 GLM-5 当 agent（否则 Runtime 与模型混在一起，主比较失效）。
- **M0-2 旧结论**：DSH 作「纯决策 Agent」NO-GO（ADR-0020）；M3 以 bridge spike 延续 M0-2。最终 GO/NO-GO 时点在 G2（见 §8，记 PLAN_CHANGES PC-024）。
- **DESIGN §9.1**：7 模块判断逻辑与 τ² 类型解耦；`policy_guard` 先做单模块 parity；核心层不 import τ²。
- **M2 保留点（PC-023）**：B2 需更大样本；LOO 仅探索；B4 6.25% 重试与 3072 截断留 M3 观察。
- **数据隔离**：开发/标定只用 Dev30+Regression16；Test50 只做最终对照；Holdout 不启用。

## 3. 任务拆解

| ID | 任务 | 负责人 | 付费 | 验收 |
|---|---|---|---|---|
| M3-0a | 立项文档：charter 定稿、PC-024（M0-2 时点）、报批材料 | PM | $0 | 文档与决议入库；用户批预算 |
| M3-0b | 设计落地：ADR-0020 实施设计、两 Runtime 参数对照表（逐项「上游默认→本实验取值」） | Dev | $0 | 参数表覆盖 §3.1 全部控制变量；Reviewer 0 BLOCKER |
| M3-1 | τ² 工具 MCP 暴露 bridge + 零成本单测：Retail MCP server（工具白名单、per-task DB 路由）、DSH 侧适配、fake executor 负向测试 | Dev | $0 | ADR-0020 负向测试 ①–④ 全过：单次 DB 写、读 `data/`/shell/file 失败、直调环境函数被拒、trace 可对齐不重复计费；⑤（方案 B 断言）降为单测/静态断言，不实测；Reviewer 0 BLOCKER |
| M3-2 | 单条 smoke：C 路径 1 条 Dev 任务×1 trial 打通 MCP→DSH→DB→评估 | Dev | ≤$1.0，需批 | 1/1 scored、0 infra；**真实路径双写测试：一笔退款只产生一条退款记录**；报告 `cache_read/input` 与 `$/cell`；DB 终态与 B4 参考一致或差异按 §4 三级判定解释 |
| M3-3 | 等价性：同 5 条 Dev×1 trial，B4 参考**复用 `experiments/m2-5-b4-rollout` 的 trial0，不重跑 B4**；只新增 C0 侧 5 格，测 `cache_read/input`、`$/cell`、MCP p50/p95 | Evaluator | ≤$2.0，需批 | 5 条按预注册选（§4.1）；DB 三级判定；**实测 $/cell ≤$0.16 且 cache_read ≥60%** 才可进 C 组，否则停并重报 |
| M3-4 | 模块移植：抽 `retail_lab.agents.core` 中性层 + τ²/DSH 两侧薄适配；C0→C1 | Dev | $0 | DESIGN §9.1.3 第 1/2/3/5/6 条全过；`rg "from tau2\|import tau2" src/retail_lab/agents/core` = 0；pytest 全绿；C1 与 B4 同 5 条 parity 复跑（C 侧 5 格，计入 M3-3 cap）——**同一组合成对话下 `policy_guard` 的 `status`、`violations` 顺序、`kept_call_ids`、`fallback_text`、trace event 逐字段相等**（不做两次采样逐字节比对） |
| M3-5 | C 组 50×3 Test50 正式对照（**必须用 C1**） | Evaluator | ≤$27.0，单独批 | 150/150 scored、0 infra/error；初始 DB sha == frozen、终态 == trace `db_snapshot`；`validate_trace` OK；触顶即停 |
| M3-6 | C 组九维诊断（Dev30+Reg16，46 条，1 trial） | Evaluator | ≤$2.0，需批 | 46/46、0 error；只诊断不改判；Test 不做九维；与 M2 同口径（K3.1/3072/effort none） |
| M3-7 | C 组报告：C vs B4 主比较、C vs A 次比较、效应量 + 配对 Bootstrap CI、成本分账、MDE、per-success、MCP 延迟与工具错误率 | Evaluator | $0 | 预注册比较；CI 与 MDE 并列；成本 = Σ三角色 + judge；不写「显著/不显著」 |
| M3-8 | 复核与验收 | Reviewer / 用户 | $0 | Reviewer 0 BLOCKER；用户验收；`REPORT_STATE` 由 Chief 更新 |

顺序：M3-0a/0b → M3-1（零成本门 G1）→ M3-2 → M3-3 → M3-4 → G2（M0-2 终决）→ M3-5（G3）→ M3-6（可选）→ M3-7 → M3-8。
M3-4 可在 M3-2/M3-3 后并行推进；但 M3-5 前必须完成 C0→C1 与 parity 复跑。

### 3.1 公平对照控制变量（M3-0b 参数表逐项写死）

同一 Test50 task 集与 task sha；`num_trials=3`；`seed=20261124`；`max_steps=200`；`max_errors=10`；per-task user prompt sha；judge 的 model/prompt sha/max_tokens/effort/revision；七模块 `module_options`、skills sha、config sha；pricing 快照与汇率；addendum 语义；官方 reward + `nl_assertions`；`--workers 0`。
B4 复用已跑 150 格不重跑；C 用相同 (task,trial) 集合；C 组同样报 judge 重试率并按同一判据决定保留或重跑。

**C0/C1 frozen 字段**（M3-0b 写死）：`runtime=dsh`、DSH 版本 + commit、`group`、`enabled_modules`、`module_options`、`groups_sha256`、MCP server 版本 + config sha、两侧适配层 sha；C0 记「τ² 侧模块最小适配」、C1 记「中性 core 版本」。

**写操作记录来源**（M3-0b 写死）：一级 = **DSH trace 中写类工具调用（`*_refund`/`*_exchange` 等白名单）的成功落库次数**；二级 = τ² 侧 DB diff 交叉校验；两者不一致视为判定失败，停机并记录，不静默。

## 4. 等价性与 DB 判定

### 4.0 C0 与 C1 的定义（frozen 必记）

- **C0**：DSH loop + **τ² 侧七模块**（最小适配层直接复用 M2 实现、不改判定语义），用于 M3-3 等价性与 M3-4 移植基线。frozen 记 `group=C0`、`enabled_modules`（= B4 七模块）、DSH 版本 + commit、适配层 config sha；不记中性接口。
- **C1**：M3-4 抽出 `retail_lab.agents.core` 后的版本，判定语义必须与 C0 相同；M3-5 正式 C 组**只用 C1**。frozen 记 core 版本 + 两侧适配 sha。

### 4.1 M3-3 的 5 条怎么选（预注册）

在 B4 `m2-5-b4-rollout` 的 trial0 中选：reward **1.0 / 1.0 / 0.0 各至少 1 条 + 2 条混合场景**，全部落在 Dev30；选择规则与 task_id 在开跑前写入 frozen，不按结果挑选。

### 4.2 三级判定（替代「差异即停」）

1. DB 终态完全相同 → **通过**。
2. DB 不同，但 reward 相同且**写操作台账一致**（每 task 的 DB 写次数、退款/换货条目数逐条相等）→ 记「采样差异」，**继续**。
3. DB 不同，且 reward 不同或写次数不等 → **立即停**，回 M3-1。

## 5. 预算建议

| 项 | 上限 | 依据 |
|---|---|---|
| M3-2 smoke | $1.00 | 1 条任务 1 trial，含双写测试 |
| M3-3 等价 + C1 parity | $2.00 | C 侧 5+5 格 + 开销；B4 侧复用不重跑 |
| M3-5 C 组 150 格 | $27.00 | 150 × $0.18 上界（B4 实测 $0.12739，留缓存失效余量） |
| M3-6 C 九维 46 条 | $2.00 | M2 实测 $0.027–0.034/call，46 条约 $1.3–1.6 |
| 储备（重跑/补格/异常） | $3.00 | 约 9% |
| **合计硬上限** | **$35.00** | 新增预算，独立报批；分项不挪用 |

规则：付费阶段单独报批；触顶立即停并报；只按实花记账；**smoke 后按实测单价重算 C 组 cap 并重报**。M2 余 $4.74 不自动结转。

## 6. 阶段门与停止条件

- **G1（零成本门）**：M3-1 完成、负向测试 ①–④ 有证据、Reviewer 0 BLOCKER；否则不进付费阶段。
- **G2（链路门 + M0-2 终决）**：M3-2 与 M3-3 通过、DB 三级判定可解释、实测 $/cell 与 cache 门槛达标 → 用户确认 M0-2 GO/NO-GO；NO-GO 则 C 组缺席。
- **G3（正式门）**：M3-4 可移植验收 + C1 parity 复跑通过 + Reviewer 0 BLOCKER + 用户批 M3-5 预算。
- **停止条件**：`infra_error > 0`、触顶、双写、无法解释的 DB 差异、Test/Holdout 被用于开发或九维、未批付费调用——立即停并报 Chief。
- **失败处置**：bridge spike 失败 → C 组缺席，报告只给 A/B 并写明 M0-2 NO-GO；parity 失败 → 回 M3-4，不带病跑 C。

## 7. judge 稳定性探针（M3-0 可选项，$1.4）

- **口径**：取 M2 B4 native judge 的 48 个 assertion 调用，用**同一 model/prompt/max_tokens/effort/版本**重判一次，比较 verdict 翻转；不重跑 Agent。
- **判据（按 n=48，1 flip = 2.08pp）**：≤2 flips 记「稳定」；3–4 flips 记「报告须注明 judge 噪声」；≥5 flips 触发 M3-7 前追加判据复核。
- **参照**：M1-9 的 1.23%（48 calls/81 assertions、1 翻转）仅在 judge 配置与版本一致时可作基线，否则只作量级参考。
- **费用**：约 $1.4（M2 余 $4.74 内），**需用户单独点头**；未点头不做，不影响主线。

## 8. 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 双写/漏写 | DB 与评分不可信 | ADR-0020 负向测试 + M3-2 真实路径退款单写测试；单执行者写死 |
| 缓存失效导致单价翻倍 | C 组触顶/超预算 | M3-3 实测 `$/cell` 与 cache_read；门槛 ≤$0.16/cell 且 ≥60%，不达标停 |
| MCP 延迟/超时 | infra>0 | 超时预算与重试上限入 frozen；smoke/等价测 p50/p95 |
| 模块移植判定漂移 | C 不是「同一增强」 | 中性层 + 合成对话 parity；C1 parity 复跑；τ² 回归全绿 |
| 等价性证明边界 | 5 条不能证明全等价 | 只声明「5 条 Dev 上可比」；三级判定；差异即停 |
| Test 被工具暴露污染 | 隔离失效 | MCP 白名单只读零售业务 API，禁 shell/file；负向测试入 trace |
| 结论过度解读 | 误报 Harness 价值 | 预注册 C vs B4；MDE 披露；CI 跨 0 只写「未检出」 |

## 9. 与 M0-2 的结论

M0-2「DSH 作纯决策 Agent」在 M2 内判 NO-GO（ADR-0020）。M3 按方案 A 让 DSH 拥有完整 loop、τ² 环境经 MCP 暴露。**M3-1 只收口「机制可行（可行性 GO）」；M0-2 最终 GO/NO-GO 放到 G2（M3-3 之后）由用户确认**——因为 5 条负向测试在 fake executor 上跑，不能证明真实 MCP 传输、schema 保真、延迟与评估器对齐。若 G2 判 NO-GO，C 组缺席，报告只给 A/B 并说明。

## 10. 待用户决策

1. 是否立 M3、批准硬上限 **$35.00**（分阶段报批）。
2. 是否用 M2 余 $4.74 补跑 judge 探针 **$1.4**。
3. 预注册主比较 **C vs B4** 是否认可（次比较 C vs A 仅报告）。
