# M0-2 终决材料（DSH 工具执行归属与连通性）

- 日期：2026-11-28（PM 依 G2 证据整理）；**状态：CLOSED（2026-11-28，用户确认方案 A 成立）**
- 性质：M0-2 当初裁决为「NO-GO / 后置」（ADR-0012、Chief 2026-11-24；用户 2026-11-25 验收 M0 时接受后置）。本文汇总 M3 G1/G2 证据链；用户已于 2026-11-28 确认终决。

## 1. M0-2 是什么、当初为何后置

M0-2 = DSH 能力核实 + 工具执行归属 spike + 后端连通性。当初 NO-GO 的根因：两个 Runtime（τ² orchestrator、DSH loop）都把「模型返回 tool-call → 执行 → 回填」当自己 loop 的一步，没有「DSH 只决策、τ² 执行」的现成模式（ADR-0020 事实 1–3）；硬接会出现同一写操作双写。M0 验收时用户接受后置，约定「C/D 组方案前由用户重新决定」（PC-024 定为 G2）。

## 2. ADR-0020 方案 A 如何解

用户 2026-11-27 拍板**方案 A**：DSH 拥有完整 loop 与工具执行，τ² retail 环境经 MCP 暴露成工具，DB 只在 τ² environment 侧执行一次；单执行者 + 单次 DB 写 + 隔离白名单。M3 把它落成 bridge spike。

## 3. G1/G2 证据链（全部可查）

| 门 | 证据 | 关键数字 |
|---|---|---|
| G1 bridge 机制 | Dev `9c511bc`（16 工具经 `Environment.get_response` 单路径）+ 复核 54（`c6fcac9`，0 BLOCKER，机制可行）；CallToolResult 出栈 `7291d5e`（复核 `45c1b66` 0/0/0）；description/冲突自纠修复 `1c9109e`（复核 `2c1dfb4` 0/0/0） | $0；262 tests passed |
| M3-2 smoke | Evaluator `0286411`/`403fc67`，`experiments/m3-2/smoke_report.md`：五判据全过（读+写链路、1 CALL→1 RESULT 单执行者、一笔退款一次写、台账可审计、成本分列） | $0.1200/$1.0 |
| 负向/隔离 | ①一次写恰一次 DB 变更；②读 data/shell/file 12 类名字全拒留 denied 台账；③无环境方法通道；④trace 按 (task,trial) 对齐 | 26→262 tests 全绿 |
| M3-3 C0 等价 | 重跑 run `20261128T092235Z-m3-3-c0-rerun`（HEAD `af9cb4d`，执行 `d7dce75`）：5/5 三级判定 PASS（级1 官方 db_check strict 重放、级2 reward 5/5 全 1.0==B4、级3 写台账 1/1/1/2/1 与 B4 一致） | $0.6433/$1.5；$0.1287/cell ≤$0.16；cache 86.2–94.7% ≥60%；0 触闸 |
| 事故与兜底 | task0 失控（$1.9812，R23）后：Dev 修 description/冲突提示、Evaluator 加**三重硬闸**（单 cell 40 LLM 调用/600s/$0.35；batch $1.5，`0204b32`，桩自测全过） | 事故 $1.9812 已记账、留证 |

## 4. 结论建议

**机制成立：DSH 承载 C 组在隔离、单执行、成本可控三方面均有实测证据 → M0-2 以「方案 A 成立，CLOSED（C 组可进 G3）」终决（用户 2026-11-28「1 确认」）。** C 组按 C1 中性 core 路线进 G3（C 组 150 格 $27 届时另批）。

## 5. 残余风险（如实）

- DSH headless 单次调用内无 step 上限 → 单 cell 成本可失控（task0 实证 $1.9812）；已加三重硬闸兜底，但闸门阈值是经验值，C 组大批量仍需盯触闸日志。
- bridge 只覆盖 retail 16 个工具的当前形态；τ² 升级或工具增减需同步白名单。
- 驱动侧 `db_sha256` 字段曾为 `replay_error:TypeError`（Evaluator 已按 Chief 指令零成本重算，证据以级1 官方 db_check 为准）；C1 阶段该字段须可用。

**依据**：ADR-0020（ACCEPTED）、`docs/M3_CHARTER.md`（APPROVED）、`experiments/m3-2/smoke_report.md`、`experiments/m3-3/20261128T092235Z-m3-3-c0-rerun.json`、`experiments/m3-3/INCIDENT_task0_runaway.md`、RISKS R23、例外 9。
