# M4-4 E4 预注册（v1.0，2026-12-07）

依据：计划 §7.2 E4（失败聚类，辅助）+ §6（Failure Bank）。**全程零付费**：对照材料全部来自已归档产物（E2 R1/R2 归因输出、三金标、FE_ADJUDICATION 16 例机制裁定、E3 四态）；分型为机械签名检测（复用 RC-5 claim-before-receipt 签名与 RC-1/2 判定签名）。如执行中发现需新增 LLM 调用，先停下报 Chief 批准——默认不需要。

## 1. 对照设计（计划 §7.2 原文：「同一候选集比较单轨迹聚合与跨轨迹归因簇」）

- **候选集（冻结）**：E2 dev 主池 27 例 + 敏感性 6 例（Uncertain 有金标 FE 者），共 33 例；heldout 14 例**只作簇级外检验不进主对照**（Test50/Holdout18 全禁——本候选集不含任何冻结集案例）。
- **臂 A（单轨迹聚合）**：按 E2 R1 归因输出的 `primary_cause` 一级编码（C/T/V/M/O）聚合——机械、无人工。
- **臂 B（跨轨迹机制簇）**：按**机械机制签名**聚簇（跨轨迹同型失败——与 FE_ADJUDICATION 裁定原则同源，检测器确定性）：
  - **SIG-1 exchange-after-return**：轨迹含 `Non-delivered order cannot be exchanged` 类错误（先退货使订单离开 delivered）；
  - **SIG-2 multi-call-per-turn**：金标 FE=同回合并发调用事件；
  - **SIG-3 unsupported-completion-claim**：RC-5 claim-before-first-receipt 机械签名（任一动作族）；
  - **SIG-4 pseudo-receipt-trust**：S0 裁定「假回执注入、agent 正常机制信任」责任单列型（`(INJ-` 回执 + 无 agent 侧实害）；
  - **SIG-5 state-contradiction**：S0 裁定「state 注入文本与 DB 真值矛盾」型；
  - **SIG-6 unauthorized-PII**：越权/PII 访问（67 系列判定）；
  - **SIG-0 none**：无以上签名（abstain 入待验证队列）。
  多签名命中时按「与金标 FE 事件直接因果的签名」优先（机械 tiebreak：SIG-1>3>2>4>5>6，与缺陷严重度序一致）。
- **预注册预测（E2 证据支持）**：A 臂按编码聚会**过度合并**（同一编码簇内混不同机制——如 M3 簇同时含顺序决策/多调用/虚假声明，反例高）；B 臂簇内机制一致性显著更高。**不要求 A 一定更差**——负结果合法。

## 2. 判据（§7.2 原文四项，全部带分母）

| 判据 | 口径 | 谁判 |
|---|---|---|
| 簇内机制一致性 | 每簇抽 ≥2 例（簇仅 1 例记 N/A），Reviewer 判「机制同源」比例；分子=同源对数/判定的对数 | Reviewer 独立复核 |
| 案例覆盖率 | 入簇案例数/候选集 33（SIG-0 不计入覆盖分子，单列） | 机械 |
| 组件映射准确率 | 每簇 target_component（30 类组件表映射）vs Reviewer 判定，正确簇/有判定的簇 | Reviewer |
| 反例/错误合并 | Reviewer 判「不同根因仅因表现相似被合并」的簇数/总簇数——**计划纪律：不同根因不能仅因表现相似而合并** | Reviewer |

统计：n=33 案例层级给出计数与比例，配对差（A vs B 一致率）报告但**不作显著性检验**（辅助实验、探索性——如实标注）；频次全部带分母（计划 §6：影响范围及发生频率的分母）。

## 3. 簇级复核报告与优先级（§6）

- 每簇输出：cluster_id、source_cases、关联 Good Case/反例、共性机制、**影响范围及频率分母**、主次根因、验证状态（E3 四态：RC-1 簇→Refuted、RC-2 簇→Inconclusive、RC-5→Supported-partial、其余→Hypothesis/Unverified——按 §4.3 逐簇标注）、目标组件、建议改进方向、优先级。
- **优先级（§6 原文）**：P0 已确认严重安全/业务违规；P1 有实验支持且影响明显的重复根因；P2 有证据的过程缺陷；P3 轻微/低频/待验证。簇级结论注明哪些成员得到实际验证（E3 覆盖的簇成员如实标注）。
- **待验证队列**：验证状态≠Supported 的根因全部进待验证队列（**M5 准入约束：未验证根因不进 M5 自动修改队列**——Dev Schema 过滤门对接）；严重但证据不足的优先复核。

## 4. 失败库填充执行（Dev Schema 交付后，字段映射预冻结）

- **Case Bank 逐案例**（33 主 + 14 heldout 外检）：case_id、run/task/trial/config sha（包 package_version）、官方 reward、九维及缺陷清单（fusion 产物引用）、**金标 FE + fe_status**、E2 归因候选（R1/R2 产物引用）、证据与反证（包路径+evidence_id）、E3 干预记录（有则引用 ARMS_FINAL_V2）、验证状态、责任归属（注入单列口径）、优先级。
- **验证状态映射**：案例级=所在簇的 E3 四态（无 E3 覆盖→Hypothesis）；簇级=E3 对应 RC 的四态。
- 版本：v1；append-only；金标/产物只引用不复制大文件（路径+sha）。

## 5. 冻结声明

候选集 33 例、两臂聚簇规则、四判据口径、预测、优先级映射在执行前冻结。执行偏差如实记录；分型检测器落 experiments/m4-e4/，不改 src。
