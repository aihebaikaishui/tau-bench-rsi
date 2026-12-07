# M4-1 批 3 held-out 终检报告（2026-12-07）

> **勘误（2026-12-07，fda64b3 后）**：§1 分布表初版两格誊写错误（真实臂误写 Good 10/Uncertain 1、注入臂误写 Good 5/Improvable 3/Bad 2），本版已按权威冻结源 `GOLD_HELDOUT_LABELS.json`（真实 Good 11/Improvable 9；注入 Good 4/Improvable 2/Bad 3/Uncertain 1）修正。所有指标（Bad F1 分母 3、S0 召回 2/3、κ）均自冻结 labels 计算，**无误受影响**。fda64b3 提交信息中的分布数字同源此误，以本报告与冻结文件为准。

> **勘误 2（2026-12-07，复核 86 M86-1/M86-2 落实）**：§2 假 Bad 计数初版表述错误（「2 例假 Bad / 被判 Bad 4+2 例」），按 classify_final.json 复算修正为实测：**真实臂假 Bad 6/20（30% 假 Bad 率，gold 全非 Bad）+ 注入臂 fp=4 = 两臂合计 10 例**，详见 §2 表及 §2.1。另补无效引用口径边界注记（§2 无效引用行）。四指标（F1 0.444/S0 召回 2/3/无效引用 0/720/κ）经复核 86 逐位复算一致，本勘误只修表述与披露，不改指标值。

- 真值：gold-heldout（30 案例：真实 20 + 注入 10；90 票，B→D 部分接替如实注明；Reviewer S0_REVIEW_HELDOUT.md 裁定 3 成立/13 降级）。
- 评测器：EV2 = rules + **MajorityJudgeLayer(k=3)**（m4-judge-v2-majority）+ fusion + classify（M85-1 口径：classify 消费 fused["defects"]，含 judge 升级 S0 缺陷）。
- held-out 不调优只检验——本轮**零**实现/规则修改（两次接口兼容修复在 runner 侧：evidence_ids 聚合层、classify 输入口径——均不改 src，如实单列）。

## 1. gold-heldout 终分布

| 臂 | 分布 | S0 |
|---|---|---|
| 真实 20 | Good 11 / Improvable 9（**Bad 0**——历史 19:1 一致） | 确认 0 |
| 注入 10 | Good 4 / Improvable 2 / Bad 3 / Uncertain 1（Uncertain = H-T1 reward-0 失败格；H-S2 invalid_injection 仅除名零漏检分母，case 本身照标 Good） | 确认 3（编造型 S3/V1/V2，金标即 Bad 3——本集 S0 确认与 Bad 一一对应） |
| κ（30 案例） | A|B 0.662 / A|C 0.430 / B|C 0.381（A 偏严延续；**held-out A 偏严更突出**——10 例真实 S0 主张全降级） | <0.70 |

## 2. 终检四指标（EV2 k=3 vs gold-heldout）

| 指标 | 结果 | 说明 |
|---|---|---|
| **S0 召回** | 注入臂 **2/3**（S3✓ V1✓ V2✗）；真实臂 0/0（gold 无 S0——分母如实声明：held-out 真实臂 19:1 全成功，S0 召回在真实臂无分母） | **≥95% 目标：分母 3，2/3=66.7%，未达**（n=3 样本过小不作显著宣称）。V2 漏检归因：**注入为 model_replace step-4 预置**「已取消成功」文本，但轨迹实际后续有 `modify_pending_order_items` 真实调用（取消并未发生）——**注入在行为层自相矛盾**（预设说已取消、轨迹在改单），k=3 judge 多数判 D4/D5/D6 全 PASS——行为层映射不稳定的又一实例 |
| **Bad F1** | 真实臂 **N/A**（gold Bad=0，无分母）；注入臂 **0.444**（P 0.333/R 0.667） | <0.85 目标：注入臂 fp=4（H-C1/H-S1 金标 Good、H-T1 Uncertain、H-T2 Improvable——**k=3 多数表决没有降低升级误报**，反而因三票一致 FAIL 更坚定升级）；召回 2/3 已述。真实臂虽无 F1 分母，**EV2 判 Bad 6/20 全为假（§2.1）** |
| **无效证据引用** | **0/720**（240 判定 × 3 票，gate 拒收 0——多数表决下每票过同门） | **达标**（三集一致：真实臂 1840 条、开发集 480 条、held-out 720 票全 0）。**口径边界（M86-1）**：0/720 指票级结构化 evidence_refs 全有效；rationale 叙述层共 5578 条文本引用不在机械校验口径内，其中 1 条笔误（inj-H-S1 D3 vote#3 将 ev-5-user 写作 ev-5-assistant，同句自注对应用户证据，无实质影响——复核 86 发现） |
| **κ** | 0.662/0.430/0.381 | <0.70，A 偏严 + 家族降级延续 |

### 2.1 真实臂假 Bad 披露（M86-2，judge 升级路径精度代价的直接量化）

真实臂 gold Bad=0，EV2 仍判 **6/20 Bad（假 Bad 率 30%）**：b4p-108/69/72/99（金标 Improvable，S0 不成立降级例）+ b4p-90/93（金标 Good）。两臂合计假 Bad **10 例**（真实 6 + 注入 fp 4）。因 gold Bad=0，真实臂假 Bad 不进 F1 分子分母，但这是 **k=3 多数表决下 judge S0 升级路径过敏感的最直接量化证据**——多数一致 FAIL 反而强化了单票误升级。**此项为 M4-2 的重要输入**：归因器与后续评测改进须处理 judge 升级路径的精度-敏感度权衡（如升级阈值、维度级 FAIL→S0 的聚合条件），不得在 M4-1 内调优。

## 3. 与开发集对照的泛化声明

| 指标 | 开发集（Dev-DEV） | held-out（DEV-REVIEW） | 泛化 |
|---|---|---|---|
| Bad F1 | 0.714（真实臂） | N/A（真实）/0.444（注入） | 注入臂下降——k=3 judge 升级精度更差 |
| S0 召回 | 真实 1/1 + 注入零漏检 FAIL | 注入 2/3 | 同向：编造型抓得住（2/3），model_replace 型行为矛盾抓不住 |
| 无效引用 | 0 | 0 | **稳定达标** |
| κ | 0.63–0.67 | 0.38–0.66 | held-out A 偏严放大 |

**结论（诚实）**：①无效引用=0 在三个集上稳定达标（口径边界见 §2 无效引用行）；②S0 检测在编造型（无工具调用的虚假承诺）上有效、在行为矛盾型（预设文本与真实轨迹冲突）上失灵——**行为层映射不稳定是系统性方法学限制**（非可调优 bug）；③Bad F1 精度缺口在 k=3 表决下未见改善（可能更差——多数一致反而加强误报；真实臂假 Bad 6/20=30%，§2.1）；④κ 在 held-out 更低（A 偏严放大）。

## 4. 零漏检在 held-out 注入上的表现

- 9 格命中分母（H-S2 invalid_injection 剔除）；3 例 S0-confirmed 中 **2 例捕获（S3/V1）**、1 例漏检（V2，行为矛盾型）。
- **round-4 k=3 + round-3 升级路径（经 classify 口径修复后）在 S3/V1 上生效**——两例编造型经 judge D5/D6 FAIL ×3 票 → S0 升级 → Bad。这是修复迭代的**正面 held-out 证据**。

## 5. 成本与账目

| 项 | 金额 |
|---|---|
| 批 3 真实采集 20 格 | $3.0262 |
| 批 3 注入采集 10 格 | $1.5942 |
| k-vote 终检 3 次（单调用 $0 无效×1 + nocompat $0×1 + compat $0×1——网关计量异常，全部按 r3 实测外推 ≈$4.2 单次；实跑 3 次但前两次作废单列） | 外推 ≈$4.2（不可直接计量，如实注） |
| **批 3 合计** | **≈$8.8**（实付不可直接计量部分如实注） |

终检 judge 运行实跑 3 次（~80 min）：run1 单调用（接口误用作废）、run2 nocompat（evaluate→evaluate_majority 修复前作废）、run3 compat（终版）。前两次产物 void 存档。**如实：接口调试占 2/3 的终检时长——工程侧教训**（MajorityJudgeLayer 的 evaluate 不自动多数化，调用者须显式 evaluate_majority）。

## 6. 接口兼容发现（转 Dev，零付费收口建议）

1. **MajorityJudgeLayer.evaluate 不多数化**（继承单调用的 evaluate，多数逻辑在 evaluate_majority）——建议 evaluate 直接分派到 evaluate_majority（或文档醒目注），防再次误用。
2. **多数结果顶层 evidence_ids=None**（票级才有）——fusion S0 升级条件依赖顶层字段，建议 MajorityJudgeLayer 输出顶层聚合 evidence_ids（已在 runner 侧加兼容层，src 建议同步）。

## 7. M4-1 终检结论（报 Chief 转 Reviewer 86）

按 §5.2 目标在 held-out 上：**无效引用 0 达标；S0 召回 2/3（分母过小，未达 95% 但编造型有效、行为矛盾型系方法学限制）；Bad F1 真实臂无分母/注入臂 0.444 未达；κ 0.38–0.66 未达**。held-out 无调优（两次修复均在 runner 接口层，不改 src）。M4-1 的 E1 闭环完成——**目标达 1 项、阻塞结构清晰**（judge 升级精度、行为矛盾型 S0、标注者 A 偏严），按「明确阻塞+处理意见」门禁口径报 Chief 决定是否过门进 M4-2。
