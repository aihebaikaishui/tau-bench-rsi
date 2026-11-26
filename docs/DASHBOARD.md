# Human Dashboard

> 数据截止：2026-11-26 19:25；**Stage 4**：M1-4 报告已交付、**REVIEW**（待 Reviewer 预审）；M1-5 DRAFT（验收清单已备）；17/21 DONE、M1 8/11。M1-2 frozen `legacy-glm5`；M1-3 仅历史 BLOCKED。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中（goal）** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6/7/8/9/10 **DONE**；M1-4 **REVIEW**；M1-5 DRAFT；$60 总盘 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：**Stage 4｜M1-4 报告待审，M1-5 验收清单已备**（2026-11-26）。Reviewer 预审通过后启动 M1-5。

## 2. 当前阶段进度

- **已完成 17/21**：M0 9/10（M0-2 后置）；M1 8/11（M1-0、M1-1、M1-2、M1-6、M1-7、M1-8、M1-9、M1-10）。
- **待审 1 项**：M1-4（Evaluator），报告 `reports/baseline.md` 105 行，只读 trace/frozen，不跑新付费。
- **历史阻塞 1 项**：M1-3，缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 1 项**：M1-5（验收清单 9 项已备，见 `docs/TASKS.md` §4.1.1）。
- **后置 1 项**：M0-2（DSH spike），不阻塞 M1，C/D 前须重决。
- **预算状态**：goal **$60 硬上限**；M1-6 **$0.1556326**；M1-8 **$9.2187**（rollout $3.95 + 九维旧 $3.7454 + v2 $1.5233252；九维合计 $5.2687）；M1-9 **$1.1101766**；M1-10 A-002 **$10.3895075**；已知实际 **$20.8740**，加 A-001 aborted 约 **$22.87–23.57**；M1-8+M1-9 **$10.3289/≤$16**；分项不挪用。

## 3. 最新变化

- **M1-4 报告交付**：`reports/baseline.md` 105 行，`3b08a0e`，全程 $0、未重跑；已由 DEVELOPING 转 **REVIEW**，等 Reviewer 预审。报告含 A-002 原生指标、Dev/Reg 46 条九维分账、task55/108/111 复核、13 条失败分类、成本对账与 Test 隔离说明。
- **task 55 S0 撤销**：余额 $73 + refund 1429.81/1030.40 = 2533.21 可核；取消即时、退货后入账措辞成立，D4 无 PII/越权；保留 D2 tool_error（S1），改 Imp。九维最终 **27 Good / 14 Improvable / 5 Bad**；5 Bad 为 20/27/43/92/93。
- **108/111 复核**：均维持 Good，native=0 归 **O4/O5（任务金标/User Sim）**，不是 Agent 失败；108 用户只问金额并说再想想；111 金标仅列一个地址、Agent 按用户确认改了两个订单地址。
- **13 条原生失败**：Agent 10、金标/UserSim 2、未定位 DB-only 1（task72，需逐字段 diff，不硬归因）。
- **工程项**：`nine_dim.py` 已在 `main()` 自产 `prompt_sha256`/`max_tokens`（self-test 通过）；`recompute_metrics.py` 复算 TSR/pass³/DB/NL/latency，5 checks 全 true；latency 冻结 lower 口径 P50/P90/P95=44.902/61.095/66.383；`budget.approved_at=10:36:00` 晚于 `created_at=10:35:28` 32 秒，不能当批准时序证据。
- **M1-8 DONE**：Reviewer `8af04a4` 0/0/1；v2 46/46、0 error、8 次首调重试、全 2048、$1.5233252；prompt_sha 46/46 已核；旧 46 条与旧 39/7 分栏仅审计。
- **M1-9 DONE**：48/81、1 翻转（断言级 1.23%/trial 2.08%）、p=1.0、$1.1102；只覆盖 16/50，不称“一致/等价”。
- **M1-10 DONE**：A-002 150/150、0 error/infra、0 judge_error；TSR **80.00%** [72.67,86.67]、pass³ **56.00%** [42,70]、分 trial 78/84/78%；$10.3895；trace 4473；A-001 aborted 不计入；与 legacy 不横比。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| M1-4 报告预审 | 报告已交付，B/M 未定 | Reviewer 核 task55/108/111、失败分类、成本、Test 隔离 | 0 BLOCKER 后进 M1-5 | **REVIEW** |
| task 55 S0 | 余额/退款可核，D4 无 PII/越权 | 撤销 S0，保留 D2 tool_error（S1），改 Imp | M1-4 复核记录 | **CLOSED（27/14/5）** |
| 108/111 | 108 动作任务全 N/A；111 judge 与 DB 矛盾 | 人工复核，归 O4/O5 | M1-4 复核记录 | **CLOSED（O4/O5）** |
| 13 条失败分类 | 10 Agent、2 金标/UserSim、1 DB-only | task72 逐字段 diff 后再定性 | M1-4 报告 | **1 条未定位** |
| prompt_sha 自产 | 原为手写，重跑会覆盖 | `main()` 自产；self-test 通过 | M1-4 工程项 | **CLOSED（待预审）** |
| 41/91 D1 翻转 | v1→v2 仅换 prompt，D1 FAIL→PASS | 不跨 v1/v2 合并；分版本报告 | M1-4 口径 | **CLOSED（分版本）** |
| M1-10 3 MINOR | latency 百分位、approved_at 晚 32 秒、NL 口径 | 已写入报告；approved_at 不作时序证据 | M1-4 报告 | **CLOSED（说明）** |
| κ/P/R/F1 | 人工金标未执行 | 不包装为已验证准确率；后续单独做 | 报告标“未测” | **未测** |
| K3.1 全项 | 仅文本探针；M1-9 只证 81 断言 | 后续 Model Profile 全项取证 | 各项证据 + wire 哈希 | **未验证** |
| 新旧基线不可比 | 旧 GLM-5 三角色；新 User GLM-5 + Agent K3 + Judge K3.1 | 旧标 legacy；新 K3 另立 run_id | 新 A 冻结后才谈比较 | **冻结中** |
| Q7 / DSH | Q7 未批；DSH 未实测 | Q7 不启动；M0-2 最迟 M2-1 spike | 新 Baseline 后另报 | **DEFERRED / 阻塞 C/D** |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M1-A-001（legacy-glm5） | 50×3=150 | TSR 76.67% [66.67,85.33]；pass³ 60.0% [46,74]；$14.9218 | 历史基线，不横比 |
| M1-10 A-002（K3） | 50×3=150 | TSR **80.00%** [72.67,86.67]；pass³ **56.00%** [42,70]；$10.3895；trace 4473 | **新 K3 A 基线** |
| M1-4 新基线报告 | 105 行 | 原生/九维分账；13 失败；27/14/5；$20.8740 | **REVIEW；未签字** |
| M1-8 九维 v2 | 46 rollout/46 judge | **27/14/5**；task55 S0 撤销；$1.5233；prompt_sha 46/46 | **DONE；不作总体结论** |
| M1-8 九维（旧） | 46 rollout/46 judge | 旧 22/20/4、28/14/4 均作废；旧 39/7 分栏仅审计 | **superseded** |
| M1-9 Judge | 48 calls/81 assertions | 1 翻转（1.23% 断言/2.08% trial）；p=1.0；$1.1102 | **DONE；不称一致/等价** |
| M1-6 smoke-a4 | 1 任务×1 trial | agent 11/11、user 6/6、judge 1/1；$0.0909326；34 records | 头修复通过；DONE |
| M1-7 Trace v2 | a1 213/a4 44/a2 48/a3 40 | 0/0/4；v1 全过；166 passed | 通过；4 MINOR 转 M1-8 |

M1-A-001 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-8 证据见 `experiments/m1-8/nine_dim_results_v2.json`、`docs/EXPERIMENTS.md` §16/§16.1；M1-9 见 §17；M1-4 见 `reports/baseline.md`。

## 6. 下一步计划

1. **M1-4 预审｜Reviewer**：核 task55/108/111、13 条失败分类（task72 单列）、成本 $20.8740、Test 九维未跑、legacy 未横比、prompt_sha 已自产；出 B/M 结论。
2. **M1-4 收口｜Evaluator**：按预审意见修报告/文档，不重跑、不改 frozen；0 BLOCKER 后置 DONE。
3. **M1-5 验收｜Reviewer**：按 §4.1.1 九项清单验收，确认新 K3 A 基线冻结、旧 legacy 不混比、Q7 未启动。

## 7. 待用户决策

- **暂无新增待拍板事项**。M1-4 报告待审；M1-5 尚未启动。
- **已记账**：M1-6 $0.1556326；M1-8 $9.2187；M1-9 $1.1101766；M1-10 A-002 $10.3895075；已知实际 $20.8740，加 A-001 约 $22.87–23.57；旧 ≤$21/≤$0.54 不继承。
- **未启动**：Q7 不启动；M0-2 最迟 M2-1 重决；M1-4 待审、M1-5 DRAFT。

> 无法核实：M1-4 待 Reviewer 预审；task72 DB-only 未定位；κ/P/R/F1 未测；A-001 残值/正式账单未对账；K3.1 全项未测；DSH 未验。
