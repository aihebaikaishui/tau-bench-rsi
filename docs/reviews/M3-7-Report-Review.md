# M3-7 报告复核（复核 66，2026-11-29）

- 审核人：Reviewer（独立复核，零付费，全部数字自算/复跑）
- 对象：`reports/m3-7-report.md`（commits `f9f91ba` + `5e20cae`）+ `docs/EXPERIMENTS.md` §24
- 结论：**0 BLOCKER / 0 MAJOR / 4 MINOR — 报告通过，可转 M3-8 用户验收**

## 一、独立复算证据（全部命令自跑）

### 1. 主比较（§2）— 通过

- `experiments/m3-5/paired_bootstrap.py` 复跑输出逐字一致：`point diff +0.0067, CI [−0.0800,+0.0933], significant: False, MDE +0.0887, C mean 0.8200 B4 mean 0.8133`。
- **权威源独立重建**：我直接从 `experiments/m3-5/cells/*.json`（150 格）与 `experiments/m2-4-b4/trace.jsonl`（150 reward 记录）构建任务级 3-trial 均值差，同 seed 20261124/10k/percentile 复算 → **同样得到 diff +0.0067、CI [−0.0800,+0.0933]、MDE ±0.0887**。脚本入 git（M65-4 关闭），结论不依赖单一中间文件。
- 胜负 12/11/27、全过 31 vs 33、TSR 0.8200/0.8133 均从权威源复算一致。
- 工具错误率：C 12/1033=1.16%（cells 汇总）；B4 从 trace message 记录逐条数出 assistant tool_calls 1088、tool_error 13 = 1.19% ✓。
- cache 对比口径核查：B4 trace usage 的 `input_tokens` **含** cached（ADR-0017 三段分账实证），B4 命中份额 = 21796209/24302498 = **0.8969**；C 侧 DSH usage 事件为 exclusive（input 与 cache_read 分开计价），C 份额 = cache_read/(cache_read+input) = **0.9326**（cell 字段自带）。两侧语义均为「cache 命中占全部 prompt 的份额」，+3.6pp 可比 ✓。
- per-success：C $28.9268/123 = $0.2352；B4 我从 trace 独立数出 122 个 reward=1.0、message+judge cost 求和 = **$19.1085 精确**，122 成功 → $0.1566 ✓。+50.2% 除法口径两侧一致（每成功成本=组总花费/组成功数）。

### 2. Dev/Reg 46（§3）— 通过

- C 0.8478（39×1+7×0）vs B4 0.7826（36×1+10×0，从 m2-5-b4-rollout trace 数出）✓；diff +0.0652、7/4/35 复算一致。
- bootstrap n=46 同法复算 → CI [−0.0652,+0.1957] ✓、MDE ±0.1454（t_{0.975,45}=2.0129）✓。
- 7 个 0 逐格：55:0 guard 41>40 $0.289029；2/91 零写；27 writes=[return,exchange]（exchange 失败双前缀归一化）；41 三写内容不符；99 [exchange×2,cancel]；111 modify 一项不符——全部与 cell JSON 实证一致 ✓。
- max $0.331554 ≤$0.45、sum == run json $8.498823（复核 65 已验，本批复查不变）。

### 3. 九维（§4）— 通过

- 46/46、Good 30/Imp 12/Bad 3/Unc 1、0 error、prompt_sha256 46/46 唯一 ✓（复核 65/66 前置抽查已验）。
- 配对：同类 27 / 升 12 / 降 7（55 = B4 Imp → C Unc 按降档计），我按同序（Bad<Unc<Imp<Good）复算 **UP 12 / DOWN 7 / same 27**，与附录 A 逐条全等 ✓。
- native×九维 2×2：C native=1 → Good 30/Imp 8/Bad 1；native=0 → Imp 4（27/41/91/111）/Bad 2（2/99）/Unc 1（55）✓；B4 native=1 判 Bad 恰 1 条 = task 46 ✓（逐格交叉表复算）。
- 27/84 重试口径：`nine_dim_c.json`（5e20cae 后）summary retries=2、errors 块含 4 次失败尝试（0.0770804+0.0771844+0.0733764+0.0569604 = **$0.2846016**）+ retry_note；$1.2916692 + $0.2846016 = **$1.5762708** 精确对账 ✓。
- B4 侧 $1.2394516/49 次调用/3 重试（summary 字段核对）✓。

### 4. 成本总账（§5）— 通过

- 逐项求和：2.7495+1.5873+0.2348+0.897786+0.428694+4.2866+0.20+0.3667+0.18+28.9268+10.0751 = **$49.9333** ≈ 报告 ≈$49.93 ≤$50 ✓（各项均与前序复核对账一致）。
- M65-1：两口径已统一为逐项显式表，$39.51 与 $39.71 差异全部展开归因（R24 $4.2866 21 格净额 + 22:0/47:0 ≈$0.20 估算 + 误启 $0.03→$0.18 修正），无黑箱合计 ✓。
- M65-2：误启 session-dc6b372b 实存（我独立 zstdcat 取证：7 个 request/header、assistant 消息 15 条、请求跨度 69.2s）；估算 ≈$0.18（区间 $0.05–0.54）已标「est」✓。
- M65-3：median $0.1709/p90 $0.3141/max $0.4652（n=150，线性插值）我复算逐位一致；n=151 旧口径已注明 ✓。
- M65-5：guard 6 格合计 $2.6831 逐格求和精确相等；事件计数口径已注明 ✓。
- guard 格 $0.4058+0.4401+0.4539+0.4583+0.4598+0.4652 = $2.6831 ✓。

### 5. 完整性与收口（§1/§6/§7）— 通过

- 21 真实失败格逐格列表 == 我从 cells 独立提取的列表（13:2/18:2/22:2/26:1/30:2/49:1/59:0/1/2/64:0/74:1/2/78:0/79:2/80:2/97:2/104:0/105:0/1/2/107:0）；10 格 B4 同 trial 同挂、11 格 C 独有——我用 B4 trace 按 (task,trial) 精确配对复算 **10/11** ✓；零写失败格 26:1/80:2/105:0/105:1 四格 cell 实证 write_ledger=[] ✓；59/105 三 trial 全挂 ✓。
- B4 canonical trace sha：`compute_trace_sha256(trace.jsonl)` 复算 = `8b9e6501f359f1e662dee61e62ad30d390daa014826af7af7fc324a1a760f658` == frozen.json ✓。
- M0-2：CLOSED（2026-11-28 用户确认）与 `docs/M0-2_FINAL.md`/TASKS 一致；C0/C1 证据引述准确；R23 残余风险如实（6+1 触闸全部被闸拦截、阈值 M4 前复核）✓。
- lite-trace 口径：run_end 已按 5e20cae 修正为 `n_scored=45 / n_not_evaluated=1`（我读盘核验）✓；tokens_by_role 非统计源注记 ✓；trace 不入库/export 入库（.gitignore:53）表述与仓库实际一致 ✓。
- Test 九维未跑（C 只报原生+devreg46 九维）、Holdout 全程未碰（devreg46 ∩ Test = ∩ Holdout = 0）✓；C1 core 50bf8d1、A-002/B4 frozen 未改（git diff 核验）✓。
- EXPERIMENTS.md §24 存在且与报告数字一致 ✓。

## 二、MINOR（4 条，报告层注记，不阻塞验收）

- **M66-1（复现输入数据错误）**：`experiments/m3-5/paired_vs_b4.json` C 侧 10 个任务（13/18/22/26/42/49/64/78/97/107）的 20/150 个 trial 值与 cells 的 trial 标签错位（任务内多集不变；B4 侧 150/150 逐 trial 全对）。报告所有统计为任务级/置换不变量——我已从权威源独立重建 bootstrap 得相同 CI，**结论不受影响**——但该文件已入 git 作为复现输入，trial 级使用会得到错数据。修法：重生成（按 trial 字段对齐）或文件内加注记「c 数组 trial 顺序不代表官方 (task,trial)」。
- **M66-2（口径缺失）**：§2 MCP 延迟「n=1172 调用，M3-5 窗口 152 sessions」未给出 session 过滤规则。我按 retail-only 工具、全窗 246 sessions 复算得 2045 对、p50 0.015s/p95 0.196s——量级与报告（0.01/0.20）一致，但 n=1172 不可复现。须补「哪些 run_id/时间窗」或改用可复现口径。
- **M66-3（措辞）**：§5 M65-2 写「实测 78.0s」——session 请求跨度实测 69.2s，78.0 应为含 session 建立的另一读数；该条本为估算项，建议统一表述「session 取证估算（请求跨度 69.2s，7 请求）」。
- **M66-4（防误读备注）**：§2 cache 表建议加一句「两侧 usage 字段约定不同（B4 inclusive、C exclusive），两行均为 cache 命中占全部 prompt 的份额」，防止后续读者用 cr/in 或 cr/(cr+in) 混算得出 0.47 之类的错误对照。

## 三、放行意见

M3-7 报告**通过**：主结论（C vs B4 不显著，+0.0067 CI [−0.0800,+0.0933]，MDE ±8.9pp；devreg46 +0.0652 不显著）可交用户验收；4 条 MINOR 均为注记级，可由 Evaluator 零成本补丁（M66-1 重生成 paired_vs_b4.json、M66-2 补过滤口径、M66-3/4 措辞），不必重跑任何付费实验。建议 M3-8 验收页引用本复核与复核 65。
