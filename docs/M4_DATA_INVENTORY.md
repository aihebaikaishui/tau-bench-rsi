# M4-0 历史工件可用性清单 + B4+ 核查（2026-12-05，Dev）

- 哈希口径：`scripts/validate_trace.py`（canonical-lines 契约，v1 权威）；「git」= 在版本库内，「LOCAL-ONLY」= 仅本机磁盘（路径在 `experiments/<dir>/`，迁移/备份时须保 sha）。零付费、只读、未改任何原始结果。
- 记录组成以实测 `record_kind` 计数为准（本文表格只列关键计数）。

## 1. 历史轨迹（v1 trace，sha 契约全 OK）

| 工件 | 格数/记录 | trace_sha256（前 16） | git | 完整性 | 可用于 |
|---|---|---|---|---|---|
| m2-4-b4（B 组 Test50×3 正式） | 150 格/4522 条，message 4091、judge_call 48、db_snapshot 150 | `8b9e6501…` | LOCAL-ONLY | 契约 OK | E2 跨轨迹对照（B4 基线行为）、失败库候选抽取（仅 Dev/Reg 子集）；**Test50 格不进 M4 调优** |
| m2-5-b4-rollout（B4 Dev/Reg 46 格） | 46 格/1383 条 | `762e0387…` | LOCAL-ONLY | 契约 OK；①②③④判据过、3 GAP 挂账（仅 final 快照/零断言格/correction=0） | **E1/E2 主料**：单轨迹归因输入、九维诊断参考、跨轨迹对照；E3 前缀重放的 v1 侧 |
| m2-5-b1/b2/b3-rollout（LOO 基臂） | 各 46 格/1374–1393 条 | `120c30f7/afa2922a/9096febb…` | LOCAL-ONLY | 契约 OK | E2 跨轨迹参考（不同模块配置下的行为差异）；**不直接证明因果**（计划 §7.1） |
| m1-8-rollout-dev2（A 组 Dev） | 25 格/783 条 | `7ddd6ca0…` | LOCAL-ONLY | 契约 OK | E2 成功/失败跨轨迹对照（原生 A 臂） |
| m1-8-rollout-reg（A 组 Reg16） | 16 格/493 条 | `574334c9…` | LOCAL-ONLY | 契约 OK | 同上（Reg16 按划分只作回归） |
| m1-k3-A-002（K3 基线 150 格） | 150 格/4473 条 | `85c7b4a4…` | LOCAL-ONLY | 契约 OK | 历史对照背景（K3 版本治理须单列） |
| m2-6-loo-dc / loo-sk（单模块 LOO 30 格） | 各 30 格/881/889 条 | `c46e291a/9e76edbf…` | LOCAL-ONLY | 契约 OK | 仅探索性参考：**单 trial、Test50 上跑的**，不进 M4 标定与失败库 |
| m3-6 trace（C 组 Dev/Reg 46 格，DSH 臂） | 46 格/1395 条 | `dd0052e4…`（raw） | LOCAL-ONLY | **无 db_snapshot/judge_call**（run_group TRACE_OUT 路径未落） | 仅工程口径参考；**不同架构分账，不与 B4 并列统计** |
| m1-9 judge 复评 | recheck.json（非 v1 trace 格式） | — | LOCAL-ONLY | 无 trace.jsonl（**UNKNOWN**：judge 复评为 json 台账非轨迹） | judge 重评证据参考，不作轨迹输入 |

## 2. 机制/统计产物

| 工件 | 状态 | 可用于 |
|---|---|---|
| m31-rework/paired_keys.json（46 键） | git，sha `a7363eaa…` | M3.1 配对协议参考；M4 配对键用 `pairing.py`（`_history_sha` 口径） |
| m2-5/nine_dim_*.json（A/B1–B4 184 次九维） | 本机在 | E1 旧版评测器（EV0）的现成输出对照 |
| m4-p4-probe（10 格官方评分 + 台账 + ck + 4/5 干净在线 trace） | git+本机 | B4+ 首批真实样本；**b4plus-101 污染样本已列入 EXCLUDED_SAMPLES.json**（判据复跑实证 INCONSISTENT×2，其余 4 格 CLEAN），不进标定 |
| m4-p0/p1/p2p3/p4-eval 验证脚本 | git | 独立验收复跑材料 |

## 3. B4+ 核查（P4 结档 `81555f0` 至今无 src 变更）

- **P4Orchestrator**：正式链路（官方 `_finalize`/Evaluator）+ wall/llm/harness 分账，`run_p4()`。
- **预算闸**：`BudgetLedger.check_budget`（≥cap 拒发）主循环/fork/judge 三路同台账；**门禁⑤挂账项「Fork 费用延迟入账」仍在**——driver 须逐调用 `record` 实付（P4 driver 已接线，M4 复用前按 §4.4 复核）。
- **在线 trace**：三挂点 + 三分关联键 + 逐 step db 锚；**本次 M4-0 已补 run 级文件隔离**（`RETAIL_TRACE_V2_OUT` 指目录 → 按 run_id/task/trial 分文件，P4 b4plus-101 append 污染的机制整改）。
- **checkpoint/fork**：四要素恢复 + config_sha/invariants + 只读 fork 通道。
- 五条 M4 门禁现状：③v1/v2 联合完整性+run 隔离——**本轮落地**（见 §4）；①真实 LLM 替换、②Fork 语义一致性+官方 Evaluator 接入、⑤逐调用预算——挂账待对应实验前关闭；④C0 原始记录——VOID_NOTE.md 原样保留。

## 4. M4-0 门禁工程（本轮交付）

1. **v1/v2 联合完整性**：`check_trace_completeness.py --joint`（`check_joint_cell` 判据 J1–J5：model_call 数+sha 复算、tool call/result 侧对账、step 序单调、在线侧声明边界）；污染样本经 `--exclude` 清单跳过并显式 EXCLUDED。
2. **run 级文件隔离**：emitter 目录模式（见 §3）；隔离测试断言两次不同 run_id 的同格重跑写不同文件。
3. **污染排除机制**：`experiments/m4-p4-probe/EXCLUDED_SAMPLES.json`（b4plus-101，原因/判据证据/机制整改注记齐全）。
4. **判据边界修正**：`check(v2_online_only=True)` 模式——在线侧 evaluation 缺失按 P0 声明边界记 PASS 注记（联合校验时由 v1 对账），不再误报 INCONSISTENT。
5. 实测：P4 b4plus 5 格 v2 trace 复跑——**101 INCONSISTENT×2（污染实证，与 VOID_NOTE 一致）、27/37/57/7 全 CLEAN**。

## 5. 已知缺口（UNKNOWN，如实标注）

- **P4 探针无 v1 trace**（driver 未捕，REPORT 注记 B）→ v1/v2 联合校验在 P4 样本上**不可执行**（联判对象缺失）；M4 新轨迹必须 v1+v2 双落盘（已列入 runner 要求）。
- m1-9 无标准 v1 trace 格式（judge 复评台账）。
- m2-4-b4 等 LOCAL-ONLY 工件建议随 M4-0 收尾入 git-lfs 或备份（PM/Chief 决策，超出本文档范围）。
