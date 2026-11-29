# M3 验收清单（一页）

> 2026-11-29，PM 起草，复核 66 后定稿。状态：**已验收 ACCEPTED（用户 2026-11-29 确认「接受」）**——M3-7 报告 `f9f91ba`+`5e20cae` 经 Reviewer 复核 66（`a6919ec`，REVIEW.md；`01a941d`，docs/reviews/M3-7-Report-Review.md）判 **0 BLOCKER/0 MAJOR/4 MINOR（注记级）** 通过。数字以 `reports/m3-7-report.md` 与复核 65/66 为准。

## 1. 要做什么

用 DSH 承载 C 组（与 B4 同等七模块增强、C1 中性 core `50bf8d1`），在 Test50 与 B4/A 公平对照；先过零成本 bridge 与等价性（G1–G3），再跑 C 组 150 格与 Dev/Reg 46 条九维；顺带 M0-2 终决。总盘 ≤$50（例外 12）。

**交付物**：`reports/m3-7-report.md`（`f9f91ba`+`5e20cae`+`ea0db7e`）、`docs/EXPERIMENTS.md` §24、复核 65 `03a170d` + 复核 66 `a6919ec`/`01a941d`（均 0 BLOCKER/0 MAJOR）、可复现材料 `experiments/m3-6/REPRODUCE.md`（Dev `0493edb`）。

## 2. 阶段门与结果（真实数据）

| 项 | 结果 | 状态 |
|---|---|---|
| G1 bridge | 16 工具单路径 `9c511bc`/`7291d5e`/`1c9109e`，复核 0 BLOCKER | ✅ |
| G2 smoke+C0 | smoke PASS $0.1200；C0 5/5 等价（$0.1287/cell、cache 86–95%）；M0-2 **CLOSED（方案 A 成立）** | ✅ |
| G3 C1 parity | 5/5 硬判据全等（DB sha == B4 trial0、复核 60/61/62） | ✅ |
| M3-5 C 组 | 150/150；**0.8200**（123/150）/ 剔 6 guard 格 **0.8542**（123/144）；$28.9268 ≤$30；复核 65 **0/0/5** | ✅ |
| M3-6 rollout+九维 | 46/46 mean **0.8478** vs B4 0.7826；九维 **Good 30/Imp 12/Bad 3/Unc 1**（0 error）；总 $10.0751 ≤$10.2 | ✅ |
| M3-7 报告 | C vs B4 **+0.0067、CI [−0.0800,+0.0933]** 跨 0 不显著（MDE ±8.9pp）；per-success $0.2352 vs $0.1566；DevReg46 +0.0652 不显著；九维 30/12/3/1 vs 26/15/5/0（升 12/降 7）；M65 五条+抽查四修正全落实；复核 66 **0/0/4** | ✅ |

## 3. 成本总账

- M3 总 **$49.9333 / ≤$50**（例外 12；前段 $39.51 + M3-6 $10.0751；余 ≈$0.07。复核 66 逐项求和复算一致；M65-2 误启成本按 usage 精确核 ≈$0.18（原估 <$0.03）后上修）。
- 分项：C 组 $28.9268/≤$30、M3-6 $10.0751/≤$10.2（judge $1.5762708 ≤$1.7 例外 13）、作废 $4.49 单列。

## 4. 约束遵守

- Test50 只作评估集；九维只用 Dev30+Reg16；**Holdout 未碰**；B4/A frozen 未改；key 只走环境变量。
- C1 中性 core `50bf8d1` 全程使用；guard 6 格按 0 计、manifest 留档。

## 5. 残余风险

- **R23**：headless 模式无 step 上限，靠驱动闸（单格 40 calls/600s/$0.45）缓解；M3-5/M3-6 触闸 7 格为模型失败类（K3 确定性死循环），非 infra。
- M3-6 trace 为轻量 schema（已零成本回填 run_meta/run_end，统计以 cells/*.json 与 run json 为准）；配对结论 CI 均跨 0，**不得写「C 优于 B4」**。
- Test 九维未跑（C 组 Test50 只报原生指标）；C1 core `50bf8d1` 全程、B4/A-002 frozen 未改。

## 6. 交付后注记（复核 66 的 4 条 MINOR，已由 Evaluator 零成本补丁关闭，commit **`ea0db7e`**）

- M66-1 ✓：`experiments/m3-5/paired_vs_b4.json` 按 (task_id,trial) 精确键重生成（内嵌 note），bootstrap 复跑逐字不变（+0.0067、CI [−0.0800,+0.0933]）；报告 §7 加注。
- M66-2 ✓：MCP 延迟口径全公开（152 sessions 窗口、只计 mcp__retail__* 1175、配对后 **n=1172**），复算 p50 **0.014s**/p95 **0.200s**/max 0.45s，报告 :41 同步。
- M66-3 ✓：「session 持续 78.0s（agent 请求跨度 69.2s）」措辞统一（报告 :84 + VOID_NOTE:118）。
- M66-4 ✓：cache 两侧字段约定注明（B4 input 含 cached ratio=0.8969；C exclusive ratio=cr/(cr+in)=0.9326；报告 :40）。
- 数字结论零变化；未重跑任何付费实验。

## 7. 用户确认

**已确认：接受（2026-11-29，用户在项目群回复「接受」）**。签字请求依据：报告 `f9f91ba`/`5e20cae`/`ea0db7e` + Reviewer 复核 65 `03a170d`、复核 66 `a6919ec`/`01a941d`（均 0 BLOCKER/0 MAJOR）。M3 置 ACCEPTED。