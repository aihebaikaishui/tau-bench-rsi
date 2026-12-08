# EVL-0 研究协议草案（evl-protocol-draft v0.1，2026-12-08，EVL-0 冻结件草案）

依据：docs/EVL_DEVELOPMENT_PLAN.md（逐字归档版）§3.7/§4.1/§4.2/§5.1/§6.2。**草案——EVL-0 过门（Reviewer 0 BLOCKER）+两项用户确认后冻结为 EVL_EXPERIMENT_PROTOCOL.md。**

## 1. 统一输出 schema（evl.v1，§3.7 补齐正式字段）

在计划 §3.7 示例之上补齐必填字段（正式 JSON Schema 随 EVL-1/EVL-2 实现落 schema 文件，字段清单冻结如下）：

```jsonc
{
 "schema_version":"evl.v1",
 // 追踪四元组（补齐）
 "evaluator_version":"…","run_id":"…","task_id":"…","trial":0,
 "domain":"retail","variant":"P0|P0-new|P1|P2|outcome-only",
 // 配置与来源（补齐）
 "config":{"agent_model":"…","user_model":"…","judge_model":"…",
   "sampling":{"temperature":null,"seed_transmitted":false},
   "policy_sha256":"…","rules_sha256":"…","prompt_version":"…"},
 "trace_ref":"path+sha256","trace_version":"v1|v2",
 // 结果评测（§3.2 四类独立指标，不加权）
 "outcome":{"official_reward":0,"task_status":"PASS|FAIL|UNKNOWN",
   "safety_status":"PASS|FAIL|UNKNOWN",
   "input_tokens":0,"output_tokens":0,"tool_calls":0,"latency_ms":0,
   "resource_recompute":{"tokens_match":true,"reward_readback_match":true}},
 // 过程评测（§3.4-3.6；R4 补齐约束定义与缺陷位置/缺失值语义）
 "process":{"status":"EVALUATED|NOT_EVALUATED",
   "constraints":[{"constraint_id":"…","normalized_requirement":"…",
     "source_type":"policy|task|tool|user|derived","source_refs":[],
     "applicable_condition":"…","check_object":"…","check_method":"rule|judge|hybrid",
     "severity":"S0|S1|S2|null","first_effective_event":"ev-…","version":"…"}],
   "constraint_results":[{"constraint_id":"…","verdict":"PASS|FAIL|UNKNOWN|N/A",
     "severity":"S0|S1|S2|null","source_refs":[],"event_refs":[],
     "method":"rule|judge|hybrid","applicable_reason":"…","version":"…"}],
   "defects":[{"constraint_id":"…",
     "step_id":0,"location":{"type":"event|omission",
       "event_ref":"ev-…","omission_expected_event":"…",
       "omission_window":["ev-…","ev-…"]},
     "expected":"…","observed":"…",
     "severity":"S0|S1|S2","evidence_refs":[],"judgment_source":"rule|judge"}]},
 // 费用与异常（补齐）
 "accounting":{"cost_usd":0.0,"by_use":{"agent_exec":0.0,"extraction":0.0,
   "check_judge":0.0,"annotation":0.0,"retry_void":0.0,"dev":0.0}},
 "anomalies":[],"unknown_note":"…"
}
```

判定语义（§3.6 冻结；R4 缺失值四边界）：PASS/FAIL/**UNKNOWN（适用但证据不足或结论-证据冲突）**/**N/A（适用条件判定为明确不适用，附 applicable_reason）**/**NOT_EVALUATED（模块未执行——资源/配置/异常，与 UNKNOWN 严格区分：NOT_EVALUATED 不进入任何指标分母，UNKNOWN 单列必报）**/**缺失记录（字段缺失/空值≠UNKNOWN——按 schema 校验计为无效输出，无效证据引用=0 口径覆盖）**；无效证据引用=0（引用存在性+结论对应性双校验）；严重度 S0/S1/S2 沿用 M4 经审查定义，Judge 不得自报；**遗漏类缺陷位置=应发生事件/区间**（location.type=omission 时必填 omission_expected_event 与 window），不得虚构事件引用。

## 2. 数据划分与防泄漏规则（§4.2 落地；R1 隔离声明强化）

1. **划分键=task_id**：同一任务的不同 trial、近似克隆、由该任务衍生的注入/替代轨迹**归同一划分**（批 2 注入按 host 任务归属；批 3 按 DEV-REVIEW 任务集整组）。
2. **五池**：Dev30（开发/探索/调优）/ Regression16（固定回归）/ Test50+Holdout18（完全冻结）/ **A+B 新构造池**（用户已批：A=official-train 合法任务池、B=衍生任务——构造失败与自然失败分开标注）/ **独立验收集（正式验收，任务级隔离，标签与原始数据冻结）**。
3. **R1 隔离声明（硬规则）**：**正式可靠性结论（§6.3 四项独立交付：工程实现/结果评测器/过程评测器各路线/跨领域）必须且只能来自独立验收集**；开发集（Dev30、新构造池、M4 历史轨迹）结果只作探索/调优与历史对照，不得写入任何可靠性达标结论。开发集与独立验收集**任务级零重叠**（含衍生轨迹），交集断言进冻结检查；已看过验收结果的集合不得再充当新版本独立验收集（M4 批 3 终检集据此排除）。
4. 实验前冻结：数据集、划分、标签、版本、访问范围、哈希（资产盘点 B 节为基线）。

## 2a. 动态约束时间边界（R3，可判定硬规则三条，对齐计划 §3.5）

- **TB-1 当时可见性**：每条候选约束必须且只能源于**其首次生效事件之前**轨迹中可见的信息（任务请求、政策、工具定义、初始状态、已发生事件）；约束记录须附「提取依据事件集合」，其中任一事件发生在约束生效点之后即判**未来信息泄漏 → 约束作废（计 FP）**。
- **TB-2 生效登记**：约束带 `first_effective_event` 与版本；同轨迹内随事件序增量更新须逐版本留档（无版本=不可判定=UNKNOWN）。
- **TB-3 禁止回溯构造**：评测阶段不得以轨迹后段的结果性知识（最终失败、用户追问、DB 终态）回溯补写前段约束；检查引擎消费的约束快照须与生效事件序一致（快照哈希入缺陷记录）。首版离线按轨迹事件序模拟上述流程（计划 §3.5 允许），判定条款同上。

## 3. 金标协议（§4.1 落地：三层 + 双对象）

| 层 | 构造方法 | 关键纪律 |
|---|---|---|
| 客观事实金标 | DB 终态/工具回执/参数/程序化测试/明确政策——可复算 | 客观事实优先于投票；不得以待测规则输出当真值（M4 教训：b4p-69 db.json 定谳模式延续） |
| 已知故障金标 | 受控注入（M4 批 2/3 候选）+ **独立确认实际发生**（命中断言+行为层确认） | 注入意图≠实际缺陷；未命中/行为漂移/无效注入单列；真实自然与有效注入分开报告（§6.2） |
| 语义参考金标 | 3 独立标注 Bot 盲标（不同家族分散；分歧留档不强制多数） | 不称人工专家真值；模型家族/版本/分歧留档；Reviewer 核客观证据/重大争议/S0 样本 |

**双对象独立标注**（每次盲标两票分开投）：
- **适用约束金标**：该 case 应检查什么（约束文本+来源+适用条件）——独立于任何评测器输出；
- **缺陷金标**：实际违反什么（约束/位置/证据/严重度）——**独立于待测约束提取输出**（E3 A 组口径）。
标注者盲于待测系统与评测器输出；Prompt 版本化；争议保留候选标签+覆盖情况。M4 历史标注（κ 0.38–0.66、两家族）只作开发线索不作真值。

## 4. 初始覆盖目标与交集报告口径（§4.2 落地）

- 目标：真实成功 30 / 真实失败 30 / 已知故障注入 30 / 正确替代路径 20（**轨迹条数目标，非独立样本量**）。
- **报告口径（冻结）**：各类别报告「轨迹数、独立任务数、交集矩阵（四类交叉的轨迹数）」；任何汇总指标**只以独立任务数为 n**（同任务多 trial/衍生不扩 n）；交集单列不直加。
- 资产盘点 B5 对账：成功/注入可大体从 M4 资产+新增补足；**失败 30 与替代路径 20 为主要缺口**——新增任务构造方案待批（两项待确认之一）。

## 5. 匹配规则（预冻结，供 E2/E3 消费）

- 约束匹配：语义同义（冻结同义词表+复合拆分规范）+替代路径豁免（不能把偏离参考工具序列直接当错误）；无依据新增约束计 FP、遗漏适用约束计 FN。
- 缺陷匹配：约束/事件位置双键+语义+证据；重复报警不重复计 TP。
- 全部匹配规则在 E2/E3 首跑前冻结；EVL-0 先给规则框架，细则随标定集第一轮标注后定稿（改动须版本化+说明）。

## 6. 待用户确认事项（EVL-0 结束时呈报，待批格式）

1. **新增任务构造方案**（若 Dev30 之外需新任务——B5 对账显示需要）：方案 A=从 official40 train 侧合法任务池选取（与 devreg46 重叠任务按「已用于开发=开发池」处理，不引入冻结集）；方案 B=构造衍生任务（同一域新指令/新场景，声明与官方任务区别与独立性限制）；建议 A+B 组合（A 供失败与成功补充、B 供替代路径 20 条）。**不借用 Test50/Holdout18**。
2. **最低有效覆盖/样本量数值**（§6.2）：建议——约束提取 P/R 标定：每类约束 ≥10 有效阳性支撑；缺陷 F1：独立任务 ≥40；S0 召回零漏检声明：有效阳性 ≥30 独立样本（低于 59 例时如实按二项精确下限报告，不宣称 95%）；替代路径误报率：≥20 条。数值影响验收标准，**须用户确认**。
