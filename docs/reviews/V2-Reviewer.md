# V2 变更影响分析 — Reviewer（2026-11-25）

## 结论

方向可保留，但**本轮不能批准进入实施**：模型/网关可行性、新旧可比性、Test 隔离三项尚未闭合（3 BLOCKER）。先做零成本能力核验并重定新基线，再谈九维、归因和预算。以下只读分析，未调付费模型、未改共享文档。

## BLOCKER

**B1 模型与网关能力未证明，预算/排期不能承诺。**
- 现有网关实测是 **Anthropic Messages 协议**，`/v1/chat/completions` 返回 404（`src/retail_lab/judge.py:36-39`）；V2 要求“优先 OpenAI-compatible”，当前不成立。
- 截至 2026-11-24，网关/价目表只有 `zai.glm-5`（`configs/pricing.yaml:38-59`，注释写明 `GET /v1/models` 只暴露该模型）；K3/K3.1 的实际 Region、Inference Profile、模型 ID、单价均未落证。
- `reasoning_effort` 目前只在 agent 侧有注入点（`scripts/run_trace.py:846-858`）；user simulator 只传 temperature（`upstream/tau2-bench/src/tau2/config.py:35`），judge 默认 `low`（`src/retail_lab/judge.py:47`）。V2 要求三角色统一 `none`，代码上尚未接通。
- `judge.py:45-46` 明确记录：网关只转已知字段，**未知 `reasoning_effort` 会被忽略**。因此“显式配置 none”不能只看 YAML/环境变量，必须抓到最终请求；若网关不支持，只能 BLOCKED，不得静默删除或 fallback。

**B2 新旧结果不可比，模型变化会冒充算法/Harness 收益。**
- 旧 `m1-A-001` 是 agent/user 均为 GLM-5、judge 为 GLM-5(`low`)；V2 改为 user GLM-5(`none`)、agent K3(`none`)、judge K3.1(`none`)。三个角色全变，旧 TSR=76.67%、pass³=60.0%、$14.9218 **只能作历史基线**。
- 必须在新组合下重跑 A 组，再跑 B/C/D；不得拿旧 A 与新 B/C/D 比，也不得把差异解释为算法或 Harness 收益（附件 §8 自己也写了）。
- Judge 配对复评同时换了模型和 reasoning effort，只能叫“组合配置敏感性”，不能说成纯模型消融；翻转率也不能反推新 TSR。

**B3 九维评测/归因的 Test 隔离尚未定义。**
- Test=retail50 只可用于测量；一旦用 Test 失败轨迹设计 rubric、阈值、attributor few-shot 或 judge prompt，Test 即被污染。
- 附件只写“独立人工金标标定集”，未写来自哪个 split。**标定、阈值、条件句修复、归因器示例只能来自 Dev（30）或合成故障；Holdout 18 只在最终报告启用；D 组进化只能用授权开发数据。**
- `experiments/m1-A-001/trace.jsonl` 是 Test trace，且 reward 记录含 `db_check`/`action_checks` 等金标信息；原样喂给 Attributor/Optimizer 等于给答案。需 blinded trace 导出（去 reward/db_check/action_checks/gold），并做文件级访问控制 + 负向测试。

## MAJOR

**M1 现有 Trace 不足以支撑九维与首错归因。** 当前 schema 只有 message/judge_call/assertion_eval/db_snapshot/reward（`src/retail_lab/trace.py:190-260`），没有 system prompt 原文、候选工具与 Schema、检索结果/Skill、verifier/corrector 记录、九维 verdict/Case 分类。附件 §6 的 Trace 契约需先出 v2 schema，并保证旧 trace 可校验、哈希口径不变。

**M2 九维验收标准还不可执行。** D1–D9 的适用条件、金标、severity、UNKNOWN 处理、硬门禁清单未定义；Good/Bad/Improvable/Uncertain 的操作化边界、人工 κ、裁决流程、Precision/Recall/F1 的 CI 与样本量也未写。没有这些，九维数字不可复现，更不能替代原生 TSR（附件 §3.5 已要求分账）。

**M3 归因有效性没有独立验证设计。** C/T/V/M/O 可作假设语言，但“归因准确率、首错定位、多标签 F1”必须有**人工首错标注 + 受控故障注入 + 盲评**；否则只是 LLM 叙事。Attributor 若用 K3.1（与 agent K3、judge K3.1 同厂），存在相关偏差，需独立抽检；证据不足不得默认归 Model，hypothesis 与 supported 必须分开。

**M4 Gate 聚合与失败分类口径未定。** 硬门禁（越权、隐私、虚假办理承诺）的具体判定规则、Improvable 的严重度阈值、D7 在无 verifier 组的 N/A 分母都要写死；否则 Good/Bad 率不可比。M1-4 必须把 agent / environment / user-sim / evaluator 四类失败分列（task18 t1、task59 t1 已证明现有二分会误判）。

**M5 预算不能沿用旧批准。** 新模型没有价目表，旧 `≤$21`、M1-3 `≤$0.54` 不能自动继承；Smoke、Judge 复评、Baseline 要分项重估并重新报批。M1-3 档③仍是 **BLOCKED、0 判定、$0**，不得因换 judge 就标 DONE；新复评应新任务 ID、新预算。

## 不能直接承诺

1. 不能承诺新组合 TSR ≥ 旧 76.67%，也不能承诺 M1 时间表。
2. 不能承诺 `reasoning_effort=none` 被网关/Bedrock 真正接受；先验证，失败即 BLOCKED。
3. 不能承诺 OpenAI-compatible Chat Completions 可用；当前网关是 Anthropic Messages。
4. 不能承诺九维 evaluator 的准确率/F1、归因器准确率或 D 组进化收益；这些都要标定后才能说。
5. 不能承诺新 Judge 翻转率可解释为“模型更好”；它是组合配置差异。
6. 不能承诺预算数字；K3/K3.1 单价与 Region 未落证前只能给范围/待测。

## 需要 Chief 先拍板的红线

1. **先零成本 Spike，后预算**：只验证模型可见性、协议、`none` 是否到达最终请求、工具调用/结构化输出；任一不成立就停，不接受静默 fallback。
2. **新 A 基线强制前置**：新组合下重跑 A 组并冻结，之后才允许 B/C/D；旧 A 只归档，不参与新对比。
3. **隔离协议先签字**：标定/阈值/归因示例只准 Dev 或合成数据；Test 只测量；Holdout 最终一次；D 组进化只读授权开发数据；blinded trace + 访问负向测试。
4. **Judge 复评按组合实验立项**：预注册 judge 三元组、prompt/rubric hash、reasoning effort；48 calls/81 assertions 只报翻转率 + FP/FN 抽检 + 人工裁决，不改 reward，不继承旧预算。
5. **九维/归因验收先定标**：κ≥0.6、P/R/F1 带 CI、UNKNOWN≠PASS、D7 无 verifier 记 N/A；未达标只能标“实验性”，不能进 Release Gate。
6. **原生指标优先**：TSR/pass^k/成本/异常率继续单独报告；九维只做扩展诊断，不得覆盖或重算官方 reward。

## MINOR

- 统一 Model Profile，逐调用记录 provider/region/revision/api/temperature/max_tokens/effective_args/request_id；`frozen` 补 `effective_args`，避免再出现 M1-2 那种“只从 upstream_original 推断采样值”。
- Judge 复评前把 prompt/rubric/verdicts hash 与条件句 FP 抽检方案写死；翻转样本按 assertion 分层抽，不按任务。
- Q7 的 12 组配置可保留，但按新模型重报价、重排依赖，暂不启动。
- 221 MB trace 不入库；EXPERIMENTS 记归档路径 + `trace_sha256`，frozen 保持不可变。
- 报告每个数字带 frame/集合/n/CI 方法/judge 三元组；新旧表分开，不合并排名。

## 不确定项

- K3/K3.1 在 8787 的实际可用性与单价：**未测**。
- `none` 在 Anthropic Messages → Bedrock Converse 的映射：**未测**，仅代码注释提示未知字段会被忽略。
- 九维金标由谁标、多少条、κ 目标：**未定**。
- D 组“授权开发数据”的具体文件清单与访问控制实现：**未定**。
