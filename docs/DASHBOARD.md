# Human Dashboard

> 数据截止：2026-11-26 19:31；**Stage 5**：M1-4 **DONE**（Reviewer `9d2ff10` 0/0/2）；M1-5 **REVIEW**（Reviewer `07f985f` 0 BLOCKER/2 MAJOR/2 MINOR；成本已对账，待最终 PASS）；18/21 DONE、M1 9/11。M1-2 frozen `legacy-glm5`；M1-3 仅历史 BLOCKED；known 成本 **$21.6363**。

## 1. 整体进度

| 里程碑 | 状态 | 结论 |
|---|---|---|
| M0 | **ACCEPTED（2026-11-25）** | M0-8 终审 0/0/4 MINOR，已修；M0-2 后置、最迟 M2-1 重决 |
| M1 | **V2.1 收口（goal）** | M1-3 历史 BLOCKED；M1-6/7/8/9/10 DONE；M1-4 DONE；M1-5 REVIEW；$60 总盘 |
| M2–M6 | 未启动 | 待 M1 验收与用户确认；新 A 基线冻结前不做 B/C/D 正式对比 |

当前阶段：**Stage 5｜M1-5 验收与收口**（2026-11-26）。Reviewer `07f985f` 给 0 BLOCKER/2 MAJOR/2 MINOR；成本已由 `db1501f` 修正，待最终 PASS。

## 2. 当前阶段进度

- **已完成 18/21**：M0 9/10（M0-2 后置）；M1 9/11（M1-0/1/2/4/6/7/8/9/10）。
- **待审 1 项**：M1-5（Reviewer），按 `docs/TASKS.md` §4.1.1 九项验收。
- **历史阻塞 1 项**：M1-3，缺 key/401；0 判定/$0，不再恢复 GLM-5 judge 重跑。
- **后置 1 项**：M0-2（DSH spike），不阻塞 M1，C/D 前须重决。
- **预算**：goal **$60 硬上限**；known **$21.6363**（旧台账 $20.8704 + 补计 $0.7659：a1/a2+探针 0.4863、Test 探针 0.1660、judge 稳定性 0.1136）；含 A-001 估 **$23.64–24.34**；余量 **$35.66–36.36 / $60**；M1-8+9 **$10.3252/16**；`$0.46` 已含在 rollout `3.9463094`，不得重复加；分项不挪用。

## 3. 最新变化

- **M1-4 DONE**：Reviewer `9d2ff10` 0 BLOCKER/0 MAJOR/2 MINOR；`c54e045` 关闭 `ae91b41` 的 1 MAJOR/5 MINOR；报告 `reports/baseline.md` 105 行、$0、未重跑。A-002 原生 TSR **80.00%**（120/150）[72.67,86.67]、pass³ **56.0%**（28/50）[42,70]；Dev/Reg 46 条原生 71.74%；九维 **27/14/5**；13 失败=Agent 10 + O4/O5 2 + task72 1（Agent 多一步 paypal，626.94 双笔录）；task55 S0 撤销；108/111 归 O4/O5。报告旧台账 $20.8704，最终 known **$21.6363**。
- **M1-5 REVIEW**：Reviewer `07f985f` 0 BLOCKER/2 MAJOR/2 MINOR；`db1501f` 已把重复计入的 $0.46 删除，对账改为 **$23.64–24.34/$60**，头版统一 known **$21.6363** 并指向 `reports/m1-cost-reconciliation.md`；待最终 PASS。
- **Stage 4 收口**：M1-8 v2 `27/14/5`（task55 S0 撤销，108/111 O4/O5）；M1-9 48/81、1 翻转（1.23% 断言/2.08% trial）、p=1.0；M1-10 A-002 150/150、0 infra；M1-6/7 已在 Stage 3 收口。

## 4. 关键问题

| 问题 | 原因 | 方案 | 验证 | 状态 |
|---|---|---|---|---|
| 成本旧台账少计 | 旧台账 $20.8704 漏 a1/a2+探针 0.4863、Test 探针 0.1660、judge 稳定性 0.1136 | 已改为 known $21.6363；含 A-001 估 $23.64–24.34；$0.46 不得重复加 | `db1501f`、`reports/m1-cost-reconciliation.md` | **已修正；待最终 PASS** |
| manual_review 静默失效 | self-test 未覆盖 override；键名错误无报错 | 补 55 断言，M1-5 验收覆盖 | 单测/Reviewer | **已知瑕疵（M1-5）** |
| κ/P/R/F1 未测 | 人工金标未执行 | 不包装为已验证准确率 | 报告标“未测” | **未测** |
| K3.1 全项/新旧基线 | 仅文本探针；旧新组合不同 | 后续全项取证；旧标 legacy、不横比 | wire/run_id | **未验证/冻结** |
| Q7 / DSH | Q7 未批；DSH 未实测 | Q7 不启动；M0-2 最迟 M2-1 spike | 另报 | **DEFERRED / 阻塞 C/D** |
| M1-5 终审 | Reviewer 已给 0 B/2 MAJOR/2 MINOR；成本 MAJOR 已修 | 按 9 项清单核最终文本 | REVIEW 结论 | **REVIEW/待 PASS** |

## 5. 核心实验与证据索引

| 实验 | n | 结果 | 结论 |
|---|---|---|---|
| M1-A-001（legacy-glm5） | 50×3=150 | TSR 76.67%；pass³ 60.0%；$14.9218 | 历史基线，不横比 |
| M1-10 A-002（K3） | 50×3=150 | TSR **80.00%** [72.67,86.67]；pass³ **56.00%** [42,70]；$10.3895 | 新 K3 A 基线 |
| M1-4 报告 | 105 行 | 原生/九维分账；27/14/5；13 失败；旧台账 $20.8704 → known **$21.6363** | **DONE；0/0/2** |
| M1-8 九维 v2 | 46/46 | **27/14/5**；task55 S0 撤销；$1.5233 | DONE；不作总体结论 |
| M1-9 Judge | 48 calls/81 assertions | 1 翻转（1.23%/2.08%）；p=1.0；$1.1102 | DONE；不称一致/等价 |
| M1-6 smoke-a4 | 1 任务×1 trial | 11/11、6/6、1/1 有 wire 头；$0.0909 | DONE |

- **run_id**：主基线 `m1-k3-A-002`；A-001 aborted 不计入；M1-6 `m1-smoke-a4`；M1-8 `m1-8-cal-pilot`/`m1-8-rollout-reg`/`m1-8-rollout-dev2` + `nine-dim-v2-20261126`；M1-9 `m1-9` recheck。
- **证据**：`reports/baseline.md`、`reports/m1-cost-reconciliation.md`、`experiments/m1-5/cost_reconciliation.json`、`docs/REVIEW.md` 复核 26（`9d2ff10`）、`docs/EXPERIMENTS.md` §16/§17/§18、`experiments/m1-k3-A-002/`、`experiments/m1-8/nine_dim_results_v2.json`、`experiments/m1-9/recheck.json`、`docs/TASKS.md` §4.1.1。

## 6. 下一步计划

1. **M1-5 终审｜Reviewer**：九项逐条核，覆盖 2 个已知瑕疵；0 BLOCKER 才关闭 M1。
2. **M1 收口｜PM**：Reviewer 放行后置 M1-5 DONE、更新看板与任务计数；`REPORT_STATE` 由 Chief 落盘。
3. **M1 交付｜Chief**：合并四条结论向用户交付；未确认前不启 M2、不动 Q7。

## 7. 待用户决策

- **暂无新增预算/范围事项**：M1-5 只做文档验收，$0；M1 总盘 ≤$60。
- **已记账**：known $21.6363；含 A-001 估 $23.64–24.34；余量 $35.66–36.36/$60；M1-8+9 $10.3252；$0.46 不重复加。
- **未启动**：Q7；M0-2 最迟 M2-1 重决；M2+ 待 M1 用户确认。

> 无法核实：M1-5 未 PASS；κ/P/R/F1 未测；A-001 正式账单未对账；K3.1 全项未测；DSH 未验。
