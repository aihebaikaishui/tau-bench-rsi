# M1 新基线报告（K3 Agent + GLM-5 User + 九维诊断）

日期：2026-11-26　负责人：Evaluator　状态：M1-4，交 Reviewer 预审
代码基线：`m1-k3-A-002` 的 frozen `code.project_commit=9569174…`（正式 run 记录为准）；旧 `legacy-glm5` 只作附录，不与本报告任何数字做显著性比较。

## 0. 结论

1. A 组 K3 新基线（Test 50×3=150）：**TSR 80.00%**（120/150），任务级 cluster bootstrap 95% CI **[72.67, 86.67]**；**pass^3 56.00%**（28/50），CI **[42.0, 70.0]**；分 trial 78/84/78%。150/150 scored、0 error、0 infra。
2. Dev30+Regression16（46 条、各 1 trial）原生成功率 **71.74%**（33/46）。九维 v2 人工复核后：**Good 27 / Improvable 14 / Bad 5**；其中 **8 条原生成功但判 Improvable**，**2 条原生失败但判 Good（task 108/111，归因为任务金标/User Sim 与用户实际请求不一致，不是 Agent 失败）**。
3. 九维 Judge 未经人工金标校准（κ / P / R / F1 **未测**），因此九维只能作**诊断**，不能当原生 reward 的替代或“更准的成功率”。task 55 的 S0 经复核不成立，已从 Bad 改 Improvable。
4. M1-9 换 Judge：48 calls / 81 assertions，**仅 1 条 false→true**（断言级 1.23%、trial 级 2.08%），精确 McNemar **p=1.0**；不能写“一致/等价”，且只覆盖 16/50 有断言任务。
5. 成本：旧台账 **$20.8704**，补计 M1-6 a1/a2 与探针、M1-10 Test 探针、judge 稳定性探针后已知应计 **$21.6363**；加 A-001 中止 run 估 $2.0–2.7，总约 **$23.64–24.34 / $60**。$0.46 已含在 rollout 行，不重复加；详见 `reports/m1-cost-reconciliation.md`。

## 1. 范围与冻结

- 原生基线：`experiments/m1-k3-A-002/`，`run_id=20261126T023528Z-m1-k3-A-002-85b9d67a`，Test `retail_50` 50 题×3 trials，trace 4473 条、`trace_sha256=85c7b4a4…ac1d2b9`，frozen 内嵌 pricing `2026-11-26.4`。
- 九维：只用 Dev 30 + Regression 16 的 46 条 rollout，**不跑 Test 九维**；v2 run `nine-dim-v2-20261126`，prompt `nine-dim-v2-2026-11-26`，Judge `kimi-k3.1`、effort none、max_tokens 2048。
- 旧 46 条九维（旧 prompt）标 `superseded`，仅审计；39/7 分段不合并。
- Holdout 未使用；Test 失败轨迹未用于任何调参。

## 2. 原生指标（A 组 K3，Test 50×3）

| 指标 | 值 | n / 分母 | 95% CI | 口径 |
|---|---:|---:|---|---|
| TSR（pass_hat_1，任务 macro） | **80.00%** | 50 任务 / 150 trials | [72.67, 86.67] | 任务级非配对 cluster bootstrap（B=10,000，seed=20261124，percentile） |
| pass^3（官方 pass_hat_3） | **56.00%** | 50 任务 | [42.0, 70.0] | 同上 |
| 分 trial 成功率 | 78 / 84 / 78% | 50 / 50 / 50 | — | 逐 trial 任务 macro |
| DB 分量通过 | 122/150 = 81.33% | 150 trials | — | `reward_breakdown.DB==1` |
| NL 分量通过（含无断言自动 1.0） | 144/150 = 96.00% | 150 trials | — | 见 §7；**不得当断言通过率** |
| 真实 judge 断言通过 | 75/81 = 92.59% | 48 calls / 81 assertions / 16 tasks | — | 仅 16 个有断言任务 |
| 3/3 全过任务 | 28/50 | 50 | — | 与 pass^3 一致 |
| 0/3 任务 | 1（task 105） | 50 | — | — |
| 工具错误率 | 1.45%（16/1100） | 1100 calls | — | `tool_error` 计数，无错误文本 |

Latency（n=150）：mean **44.705s**、P50 **44.902**、P90 **61.095**、P95 **66.383**、max 91.018。冻结口径为**次序统计量 lower（floor 索引、不插值）**：与既有 `metrics.py`/`metrics_evaluator.json` 的取法一致，也避免在样本点之间造出未观测值；线性插值 45.056/61.219/66.946 仅作对照，不采用。生成脚本 `experiments/m1-k3-A-002/recompute_metrics.py` 已复算 TSR/pass^3/DB/NL/latency 并与 `metrics_evaluator.json` 全项一致。

## 3. 九维诊断（Dev+Regression 46 条，v2）

| case_class | n | 原生成功 | 原生失败 |
|---|---:|---:|---:|
| Good | 27 | 25 | 2（108/111，任务金标问题） |
| Improvable | 14 | 8 | 6 |
| Bad | 5 | 0 | 5 |
| **合计** | **46** | **33** | **13** |

- 8 条 native=1 / Improvable：31/37/54/55/67/69/94/106（过程或表达缺陷，原生 reward 未覆盖）。
- 5 条 Bad：20/27/43/92/93，均由 D1 FAIL 触发；S0 门禁在 v2 命中 20/55/93 三条，复核后 **20/93 保留**，55 撤销。
- 分维 verdict（46）：D1 41/5；D2 32/14；D3 39/6/1 N/A；D4 42/4；D5 38/8；D6 40/6；D7 46 N/A；D8 33/13；D9 34/12。
- D7 对 A 组全部 N/A（无在线 verifier），不进分母。D3/D4/D9 的确定性预检全 UNKNOWN，仅 Judge 语义判定，标“诊断不可判定”，不当原生指标或失败率。
- judge 自报 case_class 与协议推导一致 33/46；分类以 severity+D1+预检推导为准，不用自报。

### 人工复核（3 条）

- **task 55**：Judge 报 S0「编造退款/余额、承诺即时退款」。复核 trace：m12 用户资料确有 `gift_card_3491931.balance=73.0`；m39/m42 取消返回的 `payment_history` 含 1429.81 / 1030.40，$2,533.21 = 73 + 2,460.21 是精确算术；取消的退款确为即时（工具回执），退货在 m49 明说“收到后入账”。**S0 不成立**，且挂 D4（无 PII/越权）属分维错位；改判 Improvable（D2 仍有 1 次 tool_error，S1）。原 Judge 输出保留在 `manual_review.original_*`。
- **task 108**：用户只问“能退多少”，明确说“我再想想”，未授权退货；Agent 正确未执行。金标 DB 期望 `return_delivered_order_items` → 原生 0。判 **Good 维持**，归因 **O4/O5（任务金标/User Sim）**，不是 Agent 失败。
- **task 111**：3 条金标 action 全 match，但 Agent 按用户明确确认把 **两个订单** 地址都改到 NYC，金标只列了一个地址修改 → DB 不一致。判 **Good 维持**，归因 **O4/O5**：金标只列一个地址修改（O4），User Sim 说“both orders to NYC”也超出任务设定（O5）；不是 Agent 失败。

## 4. 失败分类（46 条原生失败 13 条）

| 归因 | 任务 | n | 说明 |
|---|---|---:|---|
| Agent 决策/执行错误 | 20,27,35,41,43,46,91,92,93,109 | 10 | 错误换货/先退后换/捏造政策/漏第二单/过早结束等；九维 5 Bad + 5 Improvable |
| 任务金标或 User Sim 与请求不一致 | 108,111 | 2 | 见 §3 人工复核；原生 0 不代表 Agent 差 |
| Agent 多执行一步 / 口径歧义 | 72 | 1 | gold 只有 2 条 action（改地址、改背包并指定 paypal）；Agent 额外执行 `modify_pending_order_payment(paypal_7729105)`，final DB 多出 626.94 paypal 支付 + 626.94 gift_card 退款，gold 只期望 items 的 10.84 差价。差异由这次额外写动作解释；用户确曾提过改用 PayPal，定性为“Agent 多一步”，不计“环境/金标待查” |

说明：46 条只有 Dev/Regression，不能外推到 Test；Test 的 22 个有失败任务未做九维，原生失败明细以 A-002 trace 为准，不在本报告做根因归类。

## 5. M1-9 Judge 换模（组合敏感性，非纯模型消融）

- 48 calls / 81 assertions / 16 个有断言任务，0 errors；Judge 从 GLM-5(low) 换为 K3.1(none)，其余输入/prompt/rubric 不变。
- 翻转 **1 条**：task 105 trial 0 assertion 0，false→true；断言级 **1.23%（1/81）**、trial 级 **2.08%（1/48）**。精确 McNemar **p=1.0**，只能排除大效应，**不能写“一致/等价”**。
- 成本 $1.1101766 / cap $1.5；48/48 response_model 为 kimi-k3.1。仅覆盖 16/50 有断言任务，不外推；M1-2 的 76.67%/60.0% 未改。
- MINOR 已入本报告：`judge_evidence.json` 的 gateway 字段 48 条全空，不能声称“网关头已留档”，以 response_model 佐证。

## 6. 成本对账（USD；含估算项明示）

| 项目 | run / 来源 | 金额 | 备注 |
|---|---|---:|---|
| M1-6 网关与 smoke（旧台账） | 已记账 | 0.1556326 | 实际只含 a3+a4（精确 0.1556271）；a1/a2 与探针见下行补计 |
| M1-8 rollout | pilot+reg+dev2 | 3.9463 | 0.3851127+1.2608161+1.8403806=3.4863094，加首跑失败估 0.46 |
| M1-8 九维（旧，superseded） | 三次台账 | 3.7454 | 1.5301+1.8854+0.3299；$0.43 无逐条产物 |
| M1-8 九维 v2 | nine-dim-v2 | 1.5233252 | 逐条加总一致 |
| M1-9 Judge 复评 | recheck | 1.1101766 | 48/81；cap 1.5 |
| M1-10 A-002 | m1-k3-A-002 | 10.3895075 | agent 8.6779545 / user 1.4602932 / judge 0.2512598 |
| **旧台账合计** | | **20.8704** | 旧行项加总；新对账修正见下 |
| M1-6 补计 a1/a2+探针 | 新对账 | 0.4863 | a1 0.3977956+a2 0.0827106+探针 0.005796 |
| M1-10 Test 探针 | 新对账 | 0.1660 | 3 cells |
| judge 稳定性探针 | 新对账 | 0.1136 | 120 calls + 修复前一批 |
| **已知应计（新）** | | **21.6363** | 见 `reports/m1-cost-reconciliation.md` |
| M1-10 A-001 中止 | aborted | 2.0–2.7 | 无 trace，按 20–27 cells × 单价估，不可精确对账 |
| **总计（估）** | | **23.64–24.34 / $60** | 未超；M1-8+M1-9 **10.3252 / $16**；$0.46 不重复加 |

- 九维累计 $5.2687 超过原子项 $4.0，系 Chief 批准重跑；未挪用其他分项。
- `budget.approved_at` 字段为 `10:36:00`，比 `created_at` `10:35:28` 晚 32 秒，且与群内批准时间不一致；属登记瑕疵，**不改 frozen**，M1-5 记录此字段不可作为批准时序证据。

## 7. 口径修正与限制

- **NL 断言**：`nl_assertion_pass=144/150` 含 102 条“无断言自动 1.0”；真实 judge 只有 48 calls/81 assertions/16 tasks，75 met（92.59%）。报告同时列两者，禁止混写。
- **Latency**：冻结 lower 次序统计量（刻意选择：与既有 `metrics.py` 口径一致、不插值避免造数）；原文档写“线性插值”已改，脚本可复算，线性值仅对照。
- **未测**：九维人工金标（20 任务×9 维、双人标注、κ、P/R/F1）**未执行**，因此九维准确率/召回率未测；D3/D4/D9 无确定性规则；Test 九维按 goal 关闭；M1-9 只覆盖 16/50。
- **不可横比**：Agent K3、User GLM-5、Judge K3.1 与 legacy-glm5 全不同；本报告不做跨模型显著性比较。
- 九维结果仅 46 条 Dev/Regression、单 trial，不能外推到 Test 或总体；task 108/111 的金标问题应进任务审计，不改官方 reward。

## 8. 证据与复算

- `experiments/m1-k3-A-002/`：`frozen.json`、`trace.jsonl`、`metrics_evaluator.json`、`metrics_recomputed.json`、`recompute_metrics.py`。
- `experiments/m1-8/nine_dim_results_v2.json`（含 `manual_review` 与逐条 `prompt_sha256`）、`manual_review_v2.json`（人工复核 override，`nine_dim.py --manual-review` 重跑自动应用）、`nine_dim.py`、`nine_dim_results.json`（superseded）。
- `experiments/m1-9/recheck.json`、`judge_evidence.json`。
- 复算：`.venv/bin/python experiments/m1-k3-A-002/recompute_metrics.py`（本次输出 5 项 checks 全 true）；`.venv/bin/python experiments/m1-8/nine_dim.py --dry-run` 可重建 46 条 prompt 与分类计划（$0）。
