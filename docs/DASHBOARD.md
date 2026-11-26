# Human Dashboard

> 数据截止：2026-11-26 19:25；**Stage 4**：M1-4 **DEVELOPING**（Reviewer 预审 1 MAJOR/5 MINOR，修复中）；M1-5 DRAFT（验收清单已备）；17/21 DONE、M1 8/11。M1-2 frozen `legacy-glm5`；M1-3 仅历史 BLOCKED。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中（goal）** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6/7/8/9/10 **DONE**；M1-4 **DEVELOPING**；M1-5 DRAFT；$60 总盘 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：**Stage 4｜M1-4 预审后退回修复，M1-5 验收清单已备**（2026-11-26）。Reviewer 复核 0 BLOCKER 后启动 M1-5。

## 2. 当前阶段进度

- **已完成 17/21**：M0 9/10（M0-2 后置）；M1 8/11（M1-0、M1-1、M1-2、M1-6、M1-7、M1-8、M1-9、M1-10）。
- **进行中 1 项**：M1-4（Evaluator），修复 Reviewer `ae91b41` 的 1 MAJOR + 5 MINOR；只改文本/台账，不重跑、不碰 frozen。
- **历史阻塞 1 项**：M1-3，缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 1 项**：M1-5（验收清单 9 项已备，见 `docs/TASKS.md` §4.1.1）。
- **后置 1 项**：M0-2（DSH spike），不阻塞 M1，C/D 前须重决。
- **预算状态**：goal **$60 硬上限**；按行项 **$20.8704**，其中 M1-8+9 **$10.3252**（报告正文待 Evaluator 改为该值）。M1-6 **$0.1556326**、M1-9 **$1.1101766**、M1-10 **$10.3895075**；M1-8 rollout 复算 **$3.4863094**（原按 $3.95 预留），台账按行项精度；加 A-001 aborted 约 **$22.87–23.57**；M1-8+M1-9 仍 ≤$16；分项不挪用。

## 3. 最新变化

- **M1-4 预审**：Reviewer `ae91b41` **0 BLOCKER / 1 MAJOR / 5 MINOR**，报告退回修复，不进 M1-5。主指标、CI、成本主体、Test 隔离已独立复算：150 reward→120、DB 122、NL 144（48 calls/81 assertions/75 met）、3/3 任务 28、0/3 仅 105、1100 calls/16 tool error=1.45%；`recompute_metrics.py` 5 checks 全 true；46 rollouts 全在 dev30+reg16、与 test50 交集为空；九维 27/14/5，8 条 native=1 Imp 为 31/37/54/55/67/69/94/106，Bad 5 条均含 D1 FAIL。
- **MAJOR｜task72**：§4 写“3 条 action 全 match 的 DB-only 差异”不对。gold 只有 2 条 action（改地址、改背包并指定 paypal），Agent 多执行 `modify_pending_order_payment(paypal_7729105)`，final DB 的 `payment_history` 多出 626.94 paypal 支付 + 626.94 gift_card 退款；gold 只期望 items 调用产生 10.84 差价。应改为“Agent 多一步/口径歧义待定”，不能留在环境/金标待查。
- **5 MINOR**：① 成本行项 **$20.8704**、M1-8+9 **$10.3252**，报告正文待改；② `docs/EXPERIMENTS.md` §16.1 D4 仍 41/5，应 42/4；③ task111 §3 只写 O4，§4 的 O4/O5 更准；④ latency lower 是后验选择，需补与既有口径对齐的理由；⑤ `manual_review` 手写进 JSON，`nine_dim.py` 无 override，重跑会丢。
- **task 55 / 108/111 复核**：task55 S0 撤销（余额 $73 + refund 1429.81/1030.40 = 2533.21；D4 无 PII/越权，保留 D2 tool_error S1）；108/111 维持 Good，归 O4/O5（任务金标/User Sim），不是 Agent 失败。
- **M1-8 DONE**：Reviewer `8af04a4` 0/0/1；v2 46/46、0 error、8 次首调重试、全 2048、$1.5233252；prompt_sha 46/46 已核；旧 46 条与旧 39/7 分栏仅审计。
- **M1-9 DONE**：48/81、1 翻转（断言级 1.23%/trial 2.08%）、p=1.0、$1.1102；只覆盖 16/50，不称“一致/等价”。
- **M1-10 DONE**：A-002 150/150、0 error/infra、0 judge_error；TSR **80.00%** [72.67,86.67]、pass³ **56.00%** [42,70]、分 trial 78/84/78%；$10.3895；trace 4473；A-001 aborted 不计入；与 legacy 不横比。
- **M1-6/7 DONE**：smoke-a4 头修复通过；Trace v2 166 passed，4 MINOR 转 M1-8。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| M1-4 task72 归因 | gold 2 action，Agent 多一步 paypal 支付/退款 | 改“Agent 多一步/口径歧义”；不写 DB-only | Reviewer 复核 | **MAJOR** |
| 成本台账取整 | 行项 $20.8704、M1-8+9 $10.3252；正文旧值待改 | 按逐项精确值重算，保留取整规则 | 台账复算 | **OPEN（M1-4）** |
| D4 分维不一致 | §3 42/4 正确，§16.1 仍 41/5 | Evaluator 同步 `EXPERIMENTS.md` | 文档 diff | **OPEN（M1-4）** |
| task111 归因 | §3 只 O4，User Sim “both orders to NYC”超设定 | 统一 O4/O5 | 报告 §3/§4 | **OPEN（M1-4）** |
| latency lower | 后验选择，未给理由 | 补“与既有口径对齐”说明 | 报告脚注 | **OPEN（M1-4）** |
| manual_review 持久化 | 手写 JSON，脚本无 override | 单独文件或加参数，重跑不丢 | 单测/复跑 | **OPEN（M1-4）** |
| task55 / 108 | S0 撤销；108 归 O4 | 已复核并单列 | M1-4 记录 | **CLOSED** |
| 13 条失败 | 10 Agent、2 O4/O5、1 task72 | task72 改归因后逐条可核 | M1-4 报告 | **修复中** |
| 41/91 D1 翻转 | v1→v2 换 prompt，D1 FAIL→PASS | 不跨版本合并 | 分版本报告 | **CLOSED** |
| prompt_sha 自产 | 原手写，重跑会覆盖 | `main()` 自产；self-test 通过 | 工程项 | **CLOSED** |
| M1-10 3 MINOR | latency、approved_at 晚 32 秒、NL 口径 | 写入报告；approved_at 不作时序证据 | 报告 | **CLOSED（说明）** |
| κ/P/R/F1 | 人工金标未执行 | 不包装为已验证准确率 | 报告标“未测” | **未测** |
| K3.1 全项 / 新旧基线 | 仅文本探针；旧新模型组合不同 | 后续全项取证；旧标 legacy、不横比 | wire/run_id | **未验证/冻结中** |
| Q7 / DSH | Q7 未批；DSH 未实测 | Q7 不启动；M0-2 最迟 M2-1 spike | 另报 | **DEFERRED / 阻塞 C/D** |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M1-A-001（legacy-glm5） | 50×3=150 | TSR 76.67% [66.67,85.33]；pass³ 60.0% [46,74]；$14.9218 | 历史基线，不横比 |
| M1-10 A-002（K3） | 50×3=150 | TSR **80.00%** [72.67,86.67]；pass³ **56.00%** [42,70]；$10.3895；trace 4473 | **新 K3 A 基线** |
| M1-4 新基线报告 | 105 行 | 原生/九维分账；27/14/5；13 失败；行项 $20.8704 | **DEVELOPING；1M/5m** |
| M1-8 九维 v2 | 46 rollout/46 judge | **27/14/5**；task55 S0 撤销；$1.5233；prompt_sha 46/46 | **DONE；不作总体结论** |
| M1-8 九维（旧） | 46 rollout/46 judge | 旧 22/20/4、28/14/4 均作废；旧 39/7 仅审计 | **superseded** |
| M1-9 Judge | 48 calls/81 assertions | 1 翻转（1.23% 断言/2.08% trial）；p=1.0；$1.1102 | **DONE；不称一致/等价** |
| M1-6 smoke-a4 | 1 任务×1 trial | agent 11/11、user 6/6、judge 1/1；$0.0909326；34 records | 头修复通过；DONE |
| M1-7 Trace v2 | a1 213/a4 44/a2 48/a3 40 | 0/0/4；v1 全过；166 passed | 通过；4 MINOR 转 M1-8 |

M1-A-001 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-8 证据见 `experiments/m1-8/nine_dim_results_v2.json`、`docs/EXPERIMENTS.md` §16/§16.1；M1-9 见 §17；M1-4 见 `reports/baseline.md`、`docs/REVIEW.md` `ae91b41`。

## 6. 下一步计划

1. **M1-4 修复｜Evaluator**：改 task72 归因，重算成本台账，补 D4 42/4、111 O4/O5、latency 理由、`manual_review` 持久化；不重跑、不改 frozen。
2. **M1-4 复核｜Reviewer**：只核 1 MAJOR + 5 MINOR 与台账；0 BLOCKER 后 M1-4 DONE。
3. **M1-5 验收｜Reviewer**：按 §4.1.1 九项清单验收；确认新 K3 A 基线冻结、旧 legacy 不混比、Q7 未启动。

## 7. 待用户决策

- **暂无新增待拍板事项**。M1-4 修复中；M1-5 尚未启动。
- **已记账**：M1-6 $0.1556326；M1-8+9 $10.3252；M1-9 $1.1101766；M1-10 A-002 $10.3895075；行项合计 $20.8704；加 A-001 约 $22.87–23.57；旧 ≤$21/≤$0.54 不继承。
- **未启动**：Q7 不启动；M0-2 最迟 M2-1 重决；M1-4 修复、M1-5 DRAFT。

> 无法核实：M1-4 未通过预审；task72 归因待改；成本台账待重算；κ/P/R/F1 未测；A-001 残值/正式账单未对账；K3.1 全项未测；DSH 未验。
