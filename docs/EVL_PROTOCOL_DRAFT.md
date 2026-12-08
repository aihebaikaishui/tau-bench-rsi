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
 // 过程评测（§3.4-3.6）
 "process":{"status":"EVALUATED|NOT_EVALUATED",
   "constraint_results":[{"constraint_id":"…","verdict":"PASS|FAIL|UNKNOWN|N/A",
     "severity":"S0|S1|S2|null","source_refs":[],"event_refs":[],
     "method":"rule|judge|hybrid","applicable_reason":"…","version":"…"}],
   "defects":[{"constraint_id":"…","step_id":0,"expected":"…","observed":"…",
     "severity":"S0|S1|S2","evidence_refs":[],"judgment_source":"rule|judge"}]},
 // 费用与异常（补齐）
 "accounting":{"cost_usd":0.0,"by_use":{"agent_exec":0.0,"extraction":0.0,
   "check_judge":0.0,"annotation":0.0,"retry_void":0.0,"dev":0.0}},
 "anomalies":[],"unknown_note":"…"
}
```

判定语义（§3.6 冻结）：PASS/FAIL/UNKNOWN（适用但证据不足或冲突）/N/A（明确不适用）；未执行模块 NOT_EVALUATED 单列；无效证据引用=0（沿用 M4 机械校验+结论对应关系检查）；严重度 S0/S1/S2 沿用 M4 经审查定义，Judge 不得自报。

## 2. 数据划分与防泄漏规则（§4.2 落地）

1. **划分键=task_id**：同一任务的不同 trial、近似克隆、由该任务衍生的注入/替代轨迹**归同一划分**（批 2 注入按 host 任务归属；批 3 按 DEV-REVIEW 任务集整组）。
2. **五池**：Dev30（开发/探索/调优）/ Regression16（固定回归）/ Test50+Holdout18（完全冻结）/ 新建独立验收集（正式验收，任务级隔离，标签与原始数据冻结）。
3. **已看过验收结果的集合不再充当新版本独立验收集**：M4 批 3 held-out 终检集、M4 E1/E2/E3 全部消费过的开发池任务只能作开发/历史对照；EVL 独立验收集若需新增任务→构造方案报用户（§6 待批）。
4. 实验前冻结：数据集、划分、标签、版本、访问范围、哈希（资产盘点 B 节为基线）。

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
