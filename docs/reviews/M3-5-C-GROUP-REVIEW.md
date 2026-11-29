# M3-5 C 组 150 格结项复核（复核 65，2026-11-29）

- 审核人：Reviewer（独立复核，零付费，全部命令自跑）
- 对象：`experiments/m3-5/`（runs 20261128T153849Z / 173439Z / 175422Z / 230606Z，结批 commit `d971e11`）
- Chief 派单：m01922，8 项检查
- 结论：**0 BLOCKER / 0 MAJOR / 5 MINOR — C 组 150/150 结项通过**

## 一、八项检查结果

### 1. 150 格齐全、(task,trial) 与 B4 完全一致 ✓

- `experiments/m3-5/cells/` 150 文件、50 task × 3 trial 无缺无重；task 集合 == `data/splits/retail50/test.json` task_ids（n=50）。
- C 组 (task,trial) 集合 == B4 reward 记录集合（`experiments/m2-4-b4/trace.jsonl` record_kind=reward 150 条），逐对相等。

### 2. guard 6 格 manifest 真实 ✓

- 6 格：42:0（llm_calls 41>40，$0.405815）、74:0（41>40，$0.440105）、63:0（cell_cost $0.453926>$0.45）、102:2（$0.458297）、104:1（$0.459775）、104:2（$0.465193）。
- 每格均有 guard_tripped / guard_detail / termination_reason / reward_basis=guard_interrupt_scored_zero；6 格 usage=None（runner kill 后不取 usage）。
- 时间线独立核对：`m3-5-logs/` 逐格 `loop end; tripped=…` 与 cell JSON 一致（42:0 278.8s/41 calls；63:0 37 calls $0.453926；104:2 在 230606Z run spent=$27.9031）。
- **42:0 死循环独立实证**（session-c0dec239，mtime 01:49）：41 条 assistant 消息 = 41 llm_calls；41 个 tool/call 仅 get_order_details×28 / get_user_details×7 / find_user_id_by_email×6，唯一参数签名仅 4 个；0 个 mutating 调用；12 次 loop-detection 注入；任务身份 mei_patel_7272 改地址（tasks.json id 42）。**确定性死循环成立，判 0 非 infra 正确。**
- runner（8199964）触闸就地改写逻辑核对：仅对 reward=None + guard_tripped 格写 0；cells/ 中 infra_error 格 = guard 格（6/6），无事后改数痕迹。

### 3. 30:0 补跑与作废单列 ✓

- 补跑格在 cells/（run 175422Z，reward 1.0，$0.367524，user_stop，[DB, NL]），新闸 $0.35→$0.45 下放行属实。
- 首次触闸 $0.3667 在 `void-20261128/cells-cgroup-trip/`（153849Z，cost_exceeded 0.3667>0.35，result=None），单列不混入 150 格。
- VOID_SKIP 过渡历史已核（8fc64f54 加入 → 8199964 清空，无残留影响）。误启 173218Z <$0.03 未混入（该 run 无 cells 产物）。

### 4. 双口径 TSR + 21 真实失败格 ✓

- 主口径 123/150 = 0.8200（123 格 reward 1.0、27 格 0.0、0 格未评分）；敏感性 123/144 = 0.8542（剔 6 触闸格）。复算一致。
- 真实失败 21 格与 Evaluator 披露清单逐条一致：105:0/1/2、59:0/1/2、74:1/74:2、104:0、107:0、13:2、18:2、22:2、26:1、30:2、49:1、64:0、78:0、79:2、80:2、97:2；全部 term=user_stop、reward_basis=[DB, NL_ASSERTION]（DB 或 NL 判 0，有依据）。

### 5. 账目对账 ✓

- cells 逐格求和 $28.9268 == 230606Z run json spent $28.926763。
- BUDGET_EXCEEDED.json {spent 27.437933, max 27.8, next_cell_estimate 0.45} 与 log 一致；硬停上调 $27.8→$29.0（8258616，Chief 裁定）后补跑 4 格新增 $1.4890 ≤ $1.6 ✓（104:2 闸 $0.4652 记 0、105:2 真败 $0.372961、107:2 1.0 $0.2437、112:2 1.0 $0.4070）。
- 四 run 分账自洽：153849Z 14 格 $2.3883 + void 30:0 $0.3667 = $2.754957；173439Z 6 格 $1.3345；175422Z 126 格 $23.7152；230606Z 4 格 $1.4888。preload 链 14→20→146 格逐级衔接，30:0 作废格正确排除。
- 统计复算：cost mean $0.1928 / p50 $0.1709 / p90 $0.3238 / max $0.4652；wall p50 98.8s / p90 211.1s / max 414.1s；cache_read mean 0.933（n=144，6 guard 格 usage=None 不计）。

### 6. 配对复算 ✓（数值可复现，CI 上界略异）

- C 任务级均值 0.8200 vs B4 0.8133，diff +0.0067；胜负 12/11/27；全过任务 C 31/50 vs B4 33/50——全部复算一致。
- 我方 bootstrap（seed 20261124，10k，任务级配对）CI [−0.0800, +0.0933]；Evaluator 报 [−0.0800, +0.0867]，上界差一档（抽样顺序/方法差异），两侧均跨 0，结论「不显著」不受影响。**配对脚本未入 git，M3-7 必须交脚本+seed+顺序（M65-4）。**

### 7. 隔离 ✓

- cells 150 格全部 ⊂ Test50；state/230606Z 残留全部 task-104/105/107 ⊂ Test50；无 Dev/Reg/Holdout 涉及。
- 0 attach 失败、0 5xx、0 judge error、0 preflight-failed；tool calls 1033、错误 12（1.16%），错误格 105:2/19×3/36:2/38:1/39×2/68×3/89:1，均单错且双前缀归一化正确（raw `Error: Error: …` → 单前缀，raw 保留）；除 105:2 外全部 reward 1.0。

### 8. C1 core 一致性 ✓

- 四个 run json 全部 c1_core_commit=50bf8d1。
- `git diff 50bf8d1..HEAD -- src/retail_lab/dsh_core.py` 为空；f0943b2..d971e11 期间无 src/tests/configs 提交；run_group.py 变更逐 diff 核对，均为 Chief 已裁定的 guard 语义（触闸记 0 续批）/VOID_SKIP/硬停调整。A-002/B4 frozen 未动。

## 二、发现的问题（5 MINOR，均不阻塞结项）

- **M65-1（口径）**：M3 总账两口径并存——Evaluator 39.51 用 R24=$4.287（21 格 net），PM DASHBOARD 39.71 用 $4.49（含 ~$0.2 kill 损失）。M3-7 报告须统一口径（建议按含损失 $4.49 报 $39.71，或明确 $4.287 为格内净额），且例外 12 追加后的余量按统一口径重算。
- **M65-2（账目）**：误启 173218Z「<$0.03」仍是估算，未按 gateway usage 精确核账（VOID_NOTE 自身承诺过）；M3-7 须给出精确数或明确标注「估算」。
- **M65-3（口径）**：Evaluator 报 median $0.1716 是把 void 30:0 也计入的 n=151 口径，与 150 格 median $0.1709 不同，报告须注明分母。
- **M65-4（可复现性）**：配对 bootstrap 只报了数字，脚本未入 git；M3-7 须交脚本+seed+重采样顺序，CI 上界差异（+0.0867 vs 我方 +0.0933）才能归因。
- **M65-5（证据链）**：6 个 guard 格 usage=None，cost 仅来自 runner 计数（log 一致，可接受）；M3-7 须注明该 6 格成本口径为 runner 计数、非 gateway usage 对账。

## 三、放行意见

**C 组 150/150 结项通过**：主口径 TSR 0.8200 / 敏感性 0.8542、$28.9268 ≤ $30、0 attach/5xx/judge error、guard 口径执行正确、隔离与 C1 同源均核验成立。5 条 MINOR 全部落到 M3-7 报告层修正，不涉及数据有效性。可进 M3-6（九维，46 Dev/Reg rollout + judge，cap ≤$10.2，例外 12 总盘 ≤$50）。
