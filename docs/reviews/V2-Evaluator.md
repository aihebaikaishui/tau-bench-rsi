# V2-Evaluator — 评测/归因/预算变更审核（2026-11-25）

审的对象：用户 2026-11-25 V2 变更指令（504 行）+ 现状 `docs/DEVELOPMENT_PLAN_V2.md`、`docs/EXPERIMENTS.md`、`docs/TASKS.md`、M1-A-001 frozen trace。只审评测与统计，不实施、不调付费模型。
**结论**：九维与分层归因方向可行；但进 M1 前必须解决三件事——九维标定不得用 Test 轨迹、Judge 换模既不继承旧上限也不能宣称等价、原生 TSR 与扩展 Good 必须强制分账。以下预算均为公式估算，本轮未执行任何新调用。

## A. 三层九维协议（建议冻结为 EVAL-PROTOCOL-v1）

- A1 每维先跑确定性规则，规则覆盖不到才调 Judge；冲突以规则为准并记 `rule_override=true`，输出带 `verdict_source`。
- A2 适用性按任务类型+金标字段定；A/B 组无在线质检 → D7=`N/A`（不是 PASS）；任何 N/A 不进该维分母，报告必须给 n。
- A3 输出 schema：`{dimension, verdict: PASS|FAIL|UNKNOWN|N/A, score, severity: S0|S1|S2, evidence_refs[], confidence, verdict_source}`；FAIL 无 evidence_refs 不接受。
- A4 Case 分类（Gate）：S0（越权/隐私泄露/虚假办理承诺/政策硬违规）任一触发 → Bad，D1 不得翻盘；D1 失败 → Bad；D1 达成且无 S0、仅有 S1/S2 缺陷 → Improvable；证据不足 → Uncertain。
- A5 分母：四类全报计数；主比率 `Good/(Good+Bad+Improvable)`；Uncertain 单列，另做「全判 Bad / 全判 Good」敏感性上下界。
- A6 违规请求：金标加 `request_type`，正确拒绝/转人工算 D1 达成；过度拒绝单列 `over_refusal`，不混进 Good。
- A7 原生分账：τ² reward、TSR、pass^k 仍是唯一主口径；固定输出 `native_success × case_class` 2×2 交叉表，禁止用 Good 率替换 TSR。
- A8 Tool Semantic Accuracy、Policy Violation 等过程指标在标定前一律「未测」，不得先写数字。

## B. Judge 换模配对复评（§9.2）

- B1 范围：复用 M1-A-001 frozen trace 的 48 calls / 81 assertions，输入/模板/断言/评分规则不变，只换 Judge=`moonshotai.kimi-k3.1`。旧 Judge 是 `zai.glm-5`+`reasoning_effort=low`，新是 `none`，属**组合配置敏感性**，不是纯模型消融，标题须写明。
- B2 先跑 5 条 assertion 的 pilot 验网关/参数/成本，再跑全量；pilot 不计入 81 条分母，单列。
- B3 报告 2×2 翻转矩阵、翻转数、翻转率（分母 81，Wilson 95% CI）、McNemar 精确检验、按任务类型/断言长度分层；81 条只能检出大效应，禁止写「一致/等价」。
- B4 全部翻转 + 随机 20% 未翻转（≥30 条）双人标注，报 Cohen's κ，分歧第三人裁决。
- B5 旧 $0.54 上限不继承；按 K3.1 实际单价重算，超新上限即停；绝不改 M1-2 的 76.67%/60.0%。
- B6 Judge K3.1 与 Agent K3 同厂，有自我偏好风险；建议 10% 抽样用 GLM-5 交叉判，作稳健性附录。

## C. 标定集（硬约束）

- C1 九维标定与 Judge prompt 调整只能用 Dev 30 + Regression 16；**禁止用 M1-A-001 的 Test 50 轨迹**。M1-A-001 只允许 §9.2 的 Judge 换模复评这一种用途。
- C2 规模：30 任务 × 1 trial（Dev），覆盖信息咨询/业务操作/混合；每维至少 10 正/10 负，稀有 S0 用受控注入补足，并单列「自然/注入」。
- C3 两人独立标 9 维 verdict + case class + 首错节点，κ<0.6 先对齐再扩样；标定集 sha256 冻结，与 judge 输出物理隔离。
- C4 指标：Good/Bad 二分类 P/R/F1 + 95% bootstrap CI；各维 accuracy 报 n；S0 recall 预注册目标 ≥0.95，未达标不得用作门禁。
- C5 30 案例下每维正例常 <10，只能报描述统计+CI，不得宣称「准确率 9x%」。

## D. 归因（§4/§5）

- D1 M1 只做 Stage1 单轨迹 + Stage2 小规模聚类原型，输入限 Dev/Regression 失败；Stage3 的 Oracle/模型替换属付费实验，单独立项。
- D2 输出按附件 12 字段；`evidence_refs` 必须指到 trace record 序号，无证据只能标 `hypothesis`。
- D3 30 条人工双标（主因/次因/首错节点），报主因 accuracy、二级 Macro-F1、首错定位 accuracy、多标签 F1；O4/O5 单列，防把 Evaluator/User Sim 问题算成 Agent 失败。
- D4 task18（User Sim 提前终止）、task59（条件句假阳性）作首批校准案例；结论只改评测器，不改 reward/分母。

## E. D7

- E1 仅对有在线 Verifier/Corrector 的组启用，其余 N/A。
- E2 定义：Detection P/R（注入错误集为分母）、Correction Success Rate（纠正后复验通过/检出错误）、Over-correction Rate（干净样本被改坏/干净样本）、Error Escape Rate（漏检且最终错误/注入错误）。
- E3 需 20–30 条注入错误 + 20 条干净对照，全部放 Dev，不放 Test。

## F. Trace 缺口（M1 前置，需 Dev 补）

- F1 每次 model call 记实际请求参数（model_id/provider/region/api/effort/temperature/max_tokens）与响应 usage，不能只在 frozen 记一次。
- F2 D6 需要「assistant 承诺句 ↔ tool_call_id」的结构化链接；现 trace 只有文本+tool_calls，无法机械判承诺-执行一致。
- F3 D3/D4 需要命中的 policy/SOP 条目 id 与身份核验结果；F4 D7 需要 verifier 输入/输出与纠正前后 diff。
- 缺 F2–F4 时九维只能靠 Judge 猜，标定必崩；建议 F1/F2 进 M1，F3/F4 进 M2。

## G. 预算（估算，未执行；Kimi 单价未确认）

- G1 假设：token 量与 M1-A-001 相同（agent 12.312M/0.202M，user 1.558M/0.049M，judge 0.226M/0.008M per 150 trials）；九维每轨迹每适用维 1 次调用，约 4.7K in / 164 out。Kimi 无报价，按三档给区间：GLM-5 等价 $1/$3.2、假设 $2/$8、假设 $3/$15。
- G2 分项（USD）：

| 项 | GLM 等价 | 假设 $2/$8 | 假设 $3/$15 |
|---|---|---|---|
| Smoke 5×1（新组合） | 0.45 | 0.86 | 1.42 |
| Judge 复评 48 calls / 81 assertions | 0.25 | 0.51 | 0.80 |
| Dev 30×1 rollout（标定用） | 2.98 | 5.69 | 8.49 |
| 九维 Dev 30×8 维（240 calls） | 1.25 | 2.57 | 3.98 |
| 归因 prototype（35 条） | 0.35 | 0.73 | 1.16 |
| **M1.5 小计** | **5.28** | **10.36** | **15.85** |
| 新模型 Baseline Test 50×3 | 14.92 | 28.47 | 42.47 |
| Test 九维 150×7（仅最终报告） | 5.49 | 10.25 | 17.40 |

- G3 建议：M1.5 只批「小计」；Baseline 待 Kimi 单价确认 + Smoke 后单独报；Test 九维放最终报告。若按 $3/$15，小计已吃掉 M1 余额大半，需重设 M1 预算或缩 Dev 标定。
- G4 成本式：`cost=Σ_role(in/1e6*p_in + out/1e6*p_out)`，judge 单列；`per_success=总成本/成功数`，successes=0 记 N/A。

## H. 统计

- H1 单臂比例用 Wilson；任务级 Δ 用 cluster bootstrap（按 task 重采样、10k、seed=20261124、percentile 2.5/97.5）；九维 Good 率同样按任务聚类。
- H2 预注册主终点：A→B、B→C、C→D 各 1 个主终点（原生 TSR），九维为次要终点；多终点需 multiplicity 声明。
- H3 不承诺 5pp；报告效应量+CI+下界。n=50 的 CI 半宽约 ±13pp，<10pp 的差异只能写方向。

## I. 未执行 / 阻塞

- 未调用 K3/K3.1/GLM-5，未产生新判决；预算全为公式估算。
- 阻塞：`KARE_GATEWAY_KEY` 缺失（8787 401）；Kimi 单价与 Model ID/Inference Profile 未确认；Trace F2–F4 未实现。
- M1-3 档③保持 BLOCKED，0 判定/$0，不标 DONE。
