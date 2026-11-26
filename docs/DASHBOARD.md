# Human Dashboard

> 数据截止：2026-11-26 19:20；**Stage 4**：M1-4 **DEVELOPING**（原生/九维分账、成本对账、task55/108/111 人工复核、41/91 不跨版、M1-9/M1-10 MINOR、`nine_dim.py` 自产 sha）；M1-5 DRAFT（验收清单已备）；17/21 DONE、M1 8/11。M1-2 frozen `legacy-glm5`；M1-3 仅历史 BLOCKED。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 执行中（goal）** | 旧 M1-2 为 legacy；M1-3 历史 BLOCKED；M1-6/7/8/9/10 **DONE**；M1-4 **DEVELOPING**；M1-5 DRAFT；$60 总盘 |
| M2–M6 | 未启动 | 须待 M1 V2.1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：**Stage 4｜M1-4 新基线报告（DEVELOPING），M1-5 验收清单已备**（2026-11-26）。M1-4 报告经 Reviewer 预审通过后启动 M1-5。

## 2. 当前阶段进度

- **已完成 17/21**：M0 9/10（M0-2 后置）；M1 8/11（M1-0、M1-1、M1-2、M1-6、M1-7、M1-8、M1-9、M1-10）。
- **进行中 1 项**：M1-4（Evaluator），已启动，只读 trace/frozen，不跑新付费。
- **历史阻塞 1 项**：M1-3，缺 key/401；**0 判定/$0**，不再恢复 GLM-5 judge 重跑。
- **DRAFT 1 项**：M1-5（验收清单已备，待 M1-4）。
- **后置 1 项**：M0-2（DSH spike），不阻塞 M1，C/D 前须重决。
- **预算状态**：goal **$60 硬上限**；M1-6 **$0.1556326**；M1-8 rollout $3.95 + 九维旧 $3.7454 + v2 **$1.5233252** = **$9.2187**（九维 $5.2687；v2 cap $2.4）；M1-9 **$1.1101766**；M1-10 A-002 **$10.3895075**；已知实际 **$20.8740**，加 A-001 aborted 约 **$22.87–23.57**；M1-8+M1-9 **$10.3289/≤$16**；分项不挪用。

## 3. 最新变化

- **Stage 4 启动**：M1-4 置 **DEVELOPING**（Evaluator），只读 `frozen/trace`、不跑新付费；范围含原生/九维分账、成本对账、task55/108/111 人工复核、41/91 不跨版、M1-9/M1-10 MINOR、`nine_dim.py` 自产 sha/max_tokens。M1-5 验收清单已备（`docs/TASKS.md` §4.1.1）。
- **M1-8 DONE**：Reviewer `cf4aa38` 的 1 MAJOR 由 `d839a55` 关闭；`8af04a4` 终判 **0 BLOCKER/0 MAJOR/1 MINOR**。46 条输入与旧 run 逐条同 `(task_id, run)`，只换 prompt；成本 **$1.5233252**；8 条第二次才拿到合法 JSON、0 error；derive_case 重算 **27/13/6**；S0 门禁 v2 真生效（v1 全空）。`prompt_sha256` 46/46 由 `build_plan()` 重算一致（task 0=`3b4c561f…c80a`），max_tokens 全 2048；旧 summary 已修为 27/15/4/$3.7454 且标 superseded。
- **task 55 撤回增量结论**：trace 用户资料有 `gift_card_3491931.balance=73.0`，m39/m42 取消记录 refund 1429.81/1030.40，2533.21 可加出；m49 也说明退货后入账，非编造/即时承诺；S0 挂 D4 疑错位（应为 D5/D6）。改为待人工复核；若 S0 不成立，分布 **27/14/5**，复核前不作“九维优于原生”证据。
- **M1-8 唯一 MINOR**：`prompt_sha256`/`max_tokens` 是手写进 JSON，`nine_dim.py` 无 sha256 代码，下次重跑会覆盖；M1-4 引用以本次已核值为准，后续重跑由 `main()` 自产。41/91 的 D1 在 v1→v2 翻转，M1-4 不跨版本合并。
- **M1-9 DONE**：48/81、1 翻转（断言级 1.23%/trial 2.08%）、p=1.0、$1.1102；只覆盖 16/50，不称“一致/等价”。
- **M1-10 DONE**：A-002 150/150、0 error/infra、0 judge_error；TSR **80.00%** [72.67,86.67]、pass³ **56.00%** [42,70]、分 trial 78/84/78%；$10.3895；trace 4473；A-001 aborted 不计入。
- **M1-7 终审通过**：`3585d4c` 0/0/4；166 passed；a1 213、a4 44、a2/a3 48/40；4 MINOR 转 M1-8。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| M1-8 结论文本 | §16.1 task55 增量结论、旧 summary、缺 prompt_sha | 已删增量结论、补 27/14/5 备选、补 sha、修 summary | Reviewer `8af04a4` 0/0/1 | **CLOSED（M1-8 DONE）** |
| prompt_sha 自产 | sha/max_tokens 手写，脚本重跑会覆盖 | M1-4 用已核值；后续 `main()` 自产 | 重跑时脚本复算 | **OPEN（M1-4）** |
| task 55 S0 | 余额/退款来自用户资料/取消记录，D4 无 PII/越权 | 人工复核 S0 是否成立；不成立则 27/14/5 | 复核记录入 M1-4 | **OPEN（M1-4）** |
| 108/111 | 108 动作任务全 N/A；111 judge 与 DB 矛盾 | 人工复核后决定是否降级 | 复核记录入 M1-4 | **OPEN（M1-4）** |
| 41/91 D1 翻转 | v1→v2 仅换 prompt，D1 FAIL→PASS | 不跨 v1/v2 合并；分版本报告 | M1-4 口径 | **OPEN（M1-4）** |
| 旧 46 条 prompt | 无 S1/S2 定义，severity 未校准；一致率 30/46 | 已标 superseded，保留审计；不作结论 | 仅审计 | **CLOSED（不作为结果）** |
| 旧 39/7 分栏 | 旧 run 39 条 1024、7 条 2048 | v2 全 46 条统一 2048；旧分栏只审计 | M1-4 引用说明 | **CLOSED（旧 run）** |
| M1-9 3 MINOR | gateway 头全空；分母口径；16/50 范围 | response_model 48/48；标断言级/trial 级 | Reviewer `34773ba` 复核 | **CLOSED** |
| M1-10 3 MINOR | latency 百分位、approved_at 晚 32 秒、NL 断言口径 | 转 M1-4 前置修正 | M1-4 报告复核 | **OPEN（M1-4）** |
| K3.1 全项未测 | 仅文本探针；M1-9 只证 81 断言 | 后续 Model Profile 全项取证 | 各项证据 + wire 哈希 | **未验证** |
| 新旧基线不可比 | 旧 GLM-5 三角色；新 User GLM-5 + Agent K3 + Judge K3.1 | 旧标 legacy；新 K3 另立 run_id | 新 A 冻结后才谈比较 | **冻结中** |
| Q7 / DSH | Q7 未批；DSH 未实测 | Q7 不启动；M0-2 最迟 M2-1 spike | 新 Baseline 后另报 | **DEFERRED / 阻塞 C/D** |

## 5. 核心实验

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M1-A-001（legacy-glm5） | 50×3=150 | TSR 76.67% [66.67,85.33]；pass³ 60.0% [46,74]；$14.9218 | 历史基线，不横比 |
| M1-10 A-002（K3） | 50×3=150 | TSR **80.00%** [72.67,86.67]；pass³ **56.00%** [42,70]；$10.3895；trace 4473 | **新 K3 A 基线** |
| M1-8 九维（旧） | 46 rollout/46 judge | 旧 22/20/4、28/14/4 均作废；零成本重算 27/15/4；$3.7454 | **superseded；不作结论** |
| M1-8 九维 v2 | 46 rollout/46 judge | **27/13/6 暂定**；55 待核，若 S0 不成立 27/14/5；$1.5233；33/46 一致；prompt_sha 46/46 已核 | **DONE；不作总体结论** |
| M1-9 Judge | 48 calls/81 assertions | 1 翻转（1.23% 断言/2.08% trial）；p=1.0；$1.1102 | **DONE；不称一致/等价** |
| M1-6 smoke-a4 | 1 任务×1 trial | agent 11/11、user 6/6、judge 1/1；$0.0909326；34 records | 头修复通过；DONE |
| M1-7 Trace v2 | a1 213/a4 44/a2 48/a3 40 | 0/0/4；v1 全过；166 passed | 通过；4 MINOR 转 M1-8 |

M1-A-001 CI 为任务级 cluster bootstrap（10,000 次，seed 20261124）；trace_sha256=`a9220740…a8381`。M1-8 证据见 `experiments/m1-8/nine_dim_results_v2.json`、`docs/EXPERIMENTS.md` §16/§16.1；M1-9 见 §17。

## 6. 下一步计划

1. **M1-4 报告｜Evaluator**：处理 task55/108/111 人工复核、41/91 不跨版、M1-9 3 MINOR、M1-10 3 MINOR；报告用 27/13/6 暂定 + 27/14/5 备选，引用 Reviewer `8af04a4` 已核的 `prompt_sha256`/max_tokens；旧 46 条只作审计。
2. **M1-4 收口｜Evaluator/Dev**：`nine_dim.py` 在 `main()` 自产 sha256/max_tokens，零成本；不重跑、不改 frozen。
3. **M1-5 验收｜Reviewer**：M1-4 完成后做 0 BLOCKER 验收，确认新 K3 A 基线冻结、旧 legacy 不混比、Test 九维关闭。

## 7. 待用户决策

- **暂无新增待拍板事项**。v2 重跑 cap $2.4 已由 Chief 批准，实际 $1.5233；M1-8+M1-9 约 $10.33/≤$16，总盘仍 ≤$60。
- **已记账**：M1-6 $0.1556326；M1-8 rollout $3.95 + 九维旧 $3.7454 + v2 $1.5233252；M1-9 $1.1101766；M1-10 A-002 $10.3895075；已知实际 $20.8740，加 A-001 约 $22.87–23.57；旧 ≤$21/≤$0.54 不继承。
- **未启动**：Q7 不启动；M0-2 最迟 M2-1 重决；M1-4/5 待启动。

> 无法核实：task55 S0 待人工判定；108/111 待复核；41/91 不跨版；旧 46 条仅审计；A-001 残值/正式账单未对账；K3.1 全项未测；DSH 未验。
